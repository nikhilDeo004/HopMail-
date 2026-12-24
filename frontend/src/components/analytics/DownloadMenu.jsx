import { ChevronDown, Download } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import toast from "react-hot-toast";

import {
  downloadPagePdf,
  downloadPng,
  downloadServer,
} from "@/utils/exportReport";
import { Button } from "@/components/ui/ui";


const FORMAT_LABELS = {
  csv: "CSV",
  xlsx: "Excel (.xlsx)",
  pdf: "PDF report",
};


// One download menu for every server-made file in the app.
// - Analytics: <DownloadMenu reportFn={...} params={...} targetRef={ref} />
//   (CSV, Excel, PDF, plus image / page PDF of the screen).
// - Error logs: <DownloadMenu reportFn={...} params={...} formats={["csv", "xlsx"]}
//   heading="Error logs" name="error-logs" />
export default function DownloadMenu({
  reportFn,
  params,
  targetRef,
  formats = ["csv", "xlsx", "pdf"],
  heading = "Data report",
  name = "HopMail_Report",
  note,
}) {
  const [open, setOpen] = useState(false);
  const box = useRef(null);

  useEffect(() => {
    if (!open) return undefined;
    const close = (event) => {
      if (!box.current?.contains(event.target)) setOpen(false);
    };
    document.addEventListener("mousedown", close);
    return () => document.removeEventListener("mousedown", close);
  }, [open]);

  const run = async (download) => {
    setOpen(false);
    const toastId = toast.loading("Preparing file...");

    try {
      await download();
      toast.success("Downloaded", { id: toastId });
    } catch {
      toast.error("Download failed", { id: toastId });
    }
  };

  const itemClass =
    "block w-full px-3 py-2 text-left text-sm hover:bg-surface";

  return (
    <div className="relative" ref={box}>
      <Button variant="outline" onClick={() => setOpen((value) => !value)}>
        <Download className="h-4 w-4" />
        Download
        <ChevronDown className="h-3 w-3" />
      </Button>

      {open && (
        <div className="absolute right-0 z-30 mt-1 w-56 overflow-hidden rounded-lg border border-border bg-bg shadow-xl">
          <p className="px-3 pt-2 text-[11px] uppercase tracking-wide text-muted">
            {heading}
          </p>
          {formats.map((format) => (
            <button
              key={format}
              className={itemClass}
              onClick={() =>
                run(() => downloadServer(reportFn, params, format, name))
              }
            >
              {FORMAT_LABELS[format] || format.toUpperCase()}
            </button>
          ))}
          {note && <p className="px-3 pb-2 text-xs text-muted">{note}</p>}

          {targetRef && (
            <>
              <p className="px-3 pt-2 text-[11px] uppercase tracking-wide text-muted">
                This page
              </p>
              <button
                className={itemClass}
                onClick={() =>
                  run(() => downloadPng(targetRef.current, name))
                }
              >
                Image (PNG)
              </button>
              <button
                className={itemClass}
                onClick={() =>
                  run(() => downloadPagePdf(targetRef.current, name))
                }
              >
                Page as PDF
              </button>
              <button
                className={`${itemClass} cursor-not-allowed text-muted`}
                disabled
              >
                Google Sheet (coming later)
              </button>
            </>
          )}
        </div>
      )}
    </div>
  );
}
