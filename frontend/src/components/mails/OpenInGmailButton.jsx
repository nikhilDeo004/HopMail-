import { ExternalLink } from "lucide-react";
import toast from "react-hot-toast";

import { errorMessage } from "@/api/client";
import { mailApi } from "@/api/endpoints";


export default function OpenInGmailButton({
  mailId,
  className = "",
}) {
  const open = async (event) => {
    event.stopPropagation();

    // Open the tab from the click handler so the browser doesn't block it.
    const tab = window.open("", "_blank");

    try {
      const { data } = await mailApi.gmailLink(mailId);

      if (tab) {
        tab.opener = null;
        tab.location.href = data.url;
      } else {
        window.open(data.url, "_blank", "noopener,noreferrer");
      }
    } catch (error) {
      if (tab) tab.close();
      toast.error(errorMessage(error, "Could not build the Gmail link"));
    }
  };

  return (
    <button
      onClick={open}
      title="Open in Gmail (new tab)"
      aria-label="Open in Gmail"
      className={`rounded p-1 text-muted hover:bg-bg hover:text-text ${className}`}
    >
      <ExternalLink className="h-3.5 w-3.5" />
    </button>
  );
}