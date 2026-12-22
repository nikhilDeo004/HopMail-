"""Shared CSV / Excel file builder for every table HopMail lets people download.

Used by the analytics reports (report_service) and the admin error-log export,
so both files get the same safety rules, the same branded first sheet and the
same download headers.
"""

import io
from collections.abc import Sequence

import pandas as pd
from fastapi import Response

from app.services import brand


MEDIA = {
    "csv": "text/csv",
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "pdf": "application/pdf",
}

# Spreadsheets run a cell that starts with one of these as a formula.
# Mail subjects, senders and error text can come from outside the company, so
# a value like '=HYPERLINK("http://evil.example","click")' must stay plain text.
_FORMULA_START = ("=", "+", "-", "@", "\t", "\r")


def _plain_text(value):
    if isinstance(value, str) and value.startswith(_FORMULA_START):
        return "'" + value
    return value


def spreadsheet_safe(df: pd.DataFrame) -> pd.DataFrame:
    """Prefix formula-like text with an apostrophe so it is shown, not run."""
    safe = df.copy()
    for column in safe.columns:
        # _plain_text leaves numbers, dates and booleans unchanged.
        safe[column] = safe[column].map(_plain_text)
    return safe


def to_csv(df: pd.DataFrame, metadata=None) -> bytes:
    """One table as CSV, optionally preceded by a small report-context block."""
    body = spreadsheet_safe(df).to_csv(index=False)
    if metadata:
        context = pd.DataFrame(
            [(_plain_text(str(key)), _plain_text(str(value))) for key, value in metadata],
            columns=["Report detail", "Value"],
        ).to_csv(index=False)
        body = f"{context}\n{body}"
    return body.encode("utf-8-sig")


def to_xlsx(
    sheets: Sequence[tuple[str, pd.DataFrame]],
    title: str,
    subtitle: str,
) -> bytes:
    """Excel workbook. The first sheet gets the HopMail logo, title and subtitle
    above its table; every sheet gets readable column widths."""
    buf = io.BytesIO()

    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        for index, (name, df) in enumerate(sheets):
            spreadsheet_safe(df).to_excel(
                writer,
                sheet_name=name[:31],
                index=False,
                startrow=3 if index == 0 else 0,
            )
        _brand_sheet(writer.book.worksheets[0], title, subtitle)

        for worksheet in writer.book.worksheets:
            for column in worksheet.columns:
                width = max(len(str(cell.value or "")) for cell in column[:50])
                worksheet.column_dimensions[column[0].column_letter].width = min(
                    60, width + 2
                )

    return buf.getvalue()


def _brand_sheet(sheet, title: str, subtitle: str) -> None:
    """HopMail logo and title above the first table."""
    from openpyxl.styles import Font

    sheet["B1"] = title
    sheet["B1"].font = Font(size=16, bold=True)
    sheet["B2"] = subtitle
    sheet["B2"].font = Font(size=10, color="6B7280")
    sheet.row_dimensions[1].height = 24

    png = brand.logo_png()
    if not png:
        return
    try:
        from openpyxl.drawing.image import Image as SheetImage

        logo = SheetImage(io.BytesIO(png))
        logo.width = logo.height = 36
        sheet.add_image(logo, "A1")
    except Exception:
        # A missing image library must never stop the download.
        pass


def file_response(data: bytes, fmt: str, filename: str) -> Response:
    """Send a built file as a download."""
    return Response(
        data,
        media_type=MEDIA[fmt],
        headers={"Content-Disposition": f'attachment; filename="{filename}.{fmt}"'},
    )
