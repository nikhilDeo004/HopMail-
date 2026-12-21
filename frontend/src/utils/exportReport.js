import html2canvas from "html2canvas-pro";
import { jsPDF } from "jspdf";

import { saveBlob } from "@/lib/utils";


async function snap(element) {
  return html2canvas(element, {
    backgroundColor: getComputedStyle(document.body).backgroundColor,
    scale: 2,
    useCORS: true,
  });
}


// Download the page or a chart as an image.
export async function downloadPng(element, name = "HopMail_Report") {
  const canvas = await snap(element);

  canvas.toBlob((blob) => {
    if (blob) saveBlob(blob, `${name}.png`);
  });
}


// Download the page or a chart as a one-page PDF.
export async function downloadPagePdf(element, name = "HopMail_Report") {
  const canvas = await snap(element);
  const pdf = new jsPDF({
    orientation: canvas.width > canvas.height ? "l" : "p",
    unit: "px",
    format: [canvas.width, canvas.height],
  });

  pdf.addImage(
    canvas.toDataURL("image/png"),
    "PNG",
    0,
    0,
    canvas.width,
    canvas.height,
  );
  pdf.save(`${name}.pdf`);
}


// File name the server chose (Content-Disposition), if the browser can read it.
function serverFileName(headers) {
  const header = headers?.["content-disposition"] || "";
  const match = /filename="?([^";]+)"?/i.exec(header);
  return match ? match[1] : null;
}


// Download a server generated CSV, Excel, or PDF file. Shared by the
// analytics reports and the admin error-log export.
export async function downloadServer(
  reportFn,
  params,
  format,
  name = "HopMail_Report",
) {
  const { data, headers } = await reportFn({ ...params, format });
  saveBlob(data, serverFileName(headers) || `${name}.${format}`);
}
