import { useMutation } from "@tanstack/react-query";
import { Monitor, Smartphone } from "lucide-react";
import { useToast } from "./Toast";
import { errorMessage } from "../services/api";
import { automation } from "../services/endpoints";

const iconBtn =
  "relative rounded-lg p-2 text-slate-500 hover:bg-slate-100 hover:text-slate-700 disabled:cursor-not-allowed disabled:opacity-50";

/** Header shortcuts: Windows desktop installer + Android (coming soon). */
export function AppDownloadIcons() {
  const toast = useToast();

  const downloadDesktop = useMutation({
    mutationFn: () => automation.downloadDesktopAgent("exe"),
    onSuccess: () => toast.success("Desktop download started."),
    onError: (e) => toast.error(errorMessage(e)),
  });

  return (
    <div className="flex items-center gap-0.5">
      <button
        type="button"
        className={iconBtn}
        aria-label="Download ApplyXAI Desktop for Windows"
        title="Download Desktop app (Windows)"
        disabled={downloadDesktop.isPending}
        onClick={() => downloadDesktop.mutate()}
      >
        <Monitor className="h-5 w-5" aria-hidden />
      </button>
      <button
        type="button"
        className={`${iconBtn} cursor-default`}
        aria-label="Android app coming soon"
        title="Android app — Coming soon"
        disabled
      >
        <Smartphone className="h-5 w-5" aria-hidden />
      </button>
    </div>
  );
}
