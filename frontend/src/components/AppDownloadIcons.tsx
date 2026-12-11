import { useMutation, useQuery } from "@tanstack/react-query";
import { Monitor, Smartphone } from "lucide-react";
import { useToast } from "./Toast";
import { errorMessage } from "../services/api";
import { automation } from "../services/endpoints";

const iconBtn =
  "relative rounded-lg p-2 text-slate-500 hover:bg-slate-100 hover:text-slate-700 disabled:cursor-not-allowed disabled:opacity-50";

/** Header shortcuts: Windows desktop installer + Android APK (when published). */
export function AppDownloadIcons() {
  const toast = useToast();
  const desktopInfo = useQuery({
    queryKey: ["desktop-agent-info"],
    queryFn: automation.desktopAgentInfo,
    staleTime: 60_000,
  });
  const androidInfo = useQuery({
    queryKey: ["android-app-info"],
    queryFn: automation.androidAppInfo,
    staleTime: 60_000,
  });

  const downloadDesktop = useMutation({
    mutationFn: () => automation.downloadDesktopAgent("exe"),
    onSuccess: () => toast.success("Desktop download started."),
    onError: (e) => toast.error(errorMessage(e)),
  });
  const downloadAndroid = useMutation({
    mutationFn: () => automation.downloadAndroidApp(),
    onSuccess: () => toast.success("Android download started."),
    onError: (e) => toast.error(errorMessage(e)),
  });

  const desktopReady = Boolean(import.meta.env.VITE_AGENT_DOWNLOAD_URL) || desktopInfo.data?.available === true;
  const androidReady =
    Boolean(import.meta.env.VITE_ANDROID_APP_URL) || androidInfo.data?.available === true;

  return (
    <div className="flex items-center gap-0.5">
      <button
        type="button"
        className={iconBtn}
        aria-label="Download ApplyXAI Desktop for Windows"
        title="Download Desktop app (Windows)"
        disabled={downloadDesktop.isPending || (desktopInfo.isFetched && !desktopReady)}
        onClick={() => {
          if (!desktopReady) {
            toast.error("Desktop app is not available for download yet.");
            return;
          }
          downloadDesktop.mutate();
        }}
      >
        <Monitor className="h-5 w-5" aria-hidden />
      </button>
      <button
        type="button"
        className={iconBtn}
        aria-label="Download ApplyXAI Android app"
        title="Download Android app"
        disabled={downloadAndroid.isPending || (androidInfo.isFetched && !androidReady)}
        onClick={() => {
          if (!androidReady) {
            toast.error("Android app is not available for download yet.");
            return;
          }
          downloadAndroid.mutate();
        }}
      >
        <Smartphone className="h-5 w-5" aria-hidden />
      </button>
    </div>
  );
}
