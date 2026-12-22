import io

import matplotlib

matplotlib.use("Agg")  # Server-side rendering; no display window needed.
import matplotlib.pyplot as plt
import pandas as pd
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    Image,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from app.services import analytics_service as an
from app.services import brand, table_export


COLUMNS = {
    "id": "ID",
    "received_at": "Received (UTC)",
    "subject": "Subject",
    "sender": "Sender",
    "department": "Department",
    "routing_status": "Routing",
    "sentiment": "Sentiment",
    "importance": "Importance",
    "needs_review": "Needs review",
    "is_spam": "Spam",
}


def tidy(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame(columns=list(COLUMNS.values()))
    return df[list(COLUMNS)].rename(columns=COLUMNS)


def to_csv(df: pd.DataFrame, metadata=None) -> bytes:
    return table_export.to_csv(tidy(df), metadata)


def to_xlsx(df: pd.DataFrame, subtitle: str = "Summary") -> bytes:
    summary = an.kpis(df)
    return table_export.to_xlsx(
        [
            ("Summary", pd.DataFrame(list(summary.items()), columns=["Measure", "Value"])),
            ("Mails", tidy(df)),
        ],
        title="HopMail report",
        subtitle=subtitle,
    )


def _pdf_header(title: str, subtitle: str, styles) -> list:
    """Logo beside the report title and date range."""
    heading = ParagraphStyle(
        "HopMailTitle",
        parent=styles["Title"],
        alignment=0,
        fontSize=20,
        leading=24,
        spaceAfter=2,
    )
    text = [Paragraph(title, heading), Paragraph(subtitle, styles["Normal"])]
    png = brand.logo_png()
    if not png:
        return text + [Spacer(1, 8)]

    header = Table(
        [[Image(io.BytesIO(png), width=14 * mm, height=14 * mm), text]],
        colWidths=[18 * mm, None],
    )
    header.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
            ]
        )
    )
    return [header, Spacer(1, 8)]


def _chart(df: pd.DataFrame) -> io.BytesIO:
    counts = an.sentiment_counts(df)
    fig, ax = plt.subplots(figsize=(4, 2.4))
    ax.bar(
        list(counts),
        list(counts.values()),
        color=["#22C55E", "#EF4444", "#9CA3AF"],
    )
    ax.set_title("Sentiment")
    fig.tight_layout()

    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=150)
    plt.close(fig)
    buf.seek(0)
    return buf


def to_pdf(df: pd.DataFrame, title: str, subtitle: str) -> bytes:
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=landscape(A4),
        leftMargin=12 * mm,
        rightMargin=12 * mm,
        topMargin=12 * mm,
        bottomMargin=12 * mm,
    )
    styles = getSampleStyleSheet()
    story = _pdf_header(title, subtitle, styles)

    summary = an.kpis(df)
    totals = Table(
        [
            [
                "Received",
                "Routed",
                "General",
                "Failed",
                "Important",
                "Negative",
            ],
            [
                summary["received"],
                summary["routed"],
                summary["general"],
                summary["failed"],
                summary["important"],
                summary["negative"],
            ],
        ]
    )
    totals.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("BACKGROUND", (0, 0), (-1, 0), colors.lightgrey),
            ]
        )
    )
    story.extend(
        [
            totals,
            Spacer(1, 8),
            Image(_chart(df), width=90 * mm, height=54 * mm),
            Spacer(1, 8),
        ]
    )

    rows = [[
        "Received",
        "Subject",
        "Department",
        "Sentiment",
        "Importance",
    ]]
    for row in tidy(df).head(200).itertuples(index=False):
        rows.append([
            str(row[1])[:16],
            str(row[2])[:70],
            row[4],
            row[6] or "-",
            row[7] or "-",
        ])

    table = Table(
        rows,
        repeatRows=1,
        colWidths=[35 * mm, 120 * mm, 35 * mm, 30 * mm, 35 * mm],
    )
    table.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 0.3, colors.grey),
                ("BACKGROUND", (0, 0), (-1, 0), colors.lightgrey),
                ("FONTSIZE", (0, 0), (-1, -1), 7),
            ]
        )
    )
    story.append(table)

    doc.build(story)
    return buf.getvalue()