import { useMutation, useQuery } from "@tanstack/react-query";
import { Monitor, Smartphone } from "lucide-react";
import { useToast } from "./Toast";
import { errorMessage } from "../services/api";
import { automation } from "../services/endpoints";

const iconBtn =
  "relative rounded-lg p-2 text-slate-500 hover:bg-slate-100 hover:text-slate-700 disabled:cursor-not-allowed disabled:opacity-50";

/** Header shortcuts: Windows desktop installer + Android APK. */
export function AppDownloadIcons() {
  const toast = useToast();

  const androidInfo = useQuery({
    queryKey: ["automation", "android-app-info"],
    queryFn: automation.androidAppInfo,
    staleTime: 60_000,
    retry: false,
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

  const androidReady = Boolean(androidInfo.data?.available) || Boolean(import.meta.env.VITE_ANDROID_APP_URL);
  const androidPending = androidInfo.isLoading && !import.meta.env.VITE_ANDROID_APP_URL;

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
        className={iconBtn}
        aria-label={androidReady ? "Download ApplyXAI Android app" : "Android app coming soon"}
        title={androidReady ? "Download Android app (APK)" : "Android app — Coming soon"}
        disabled={!androidReady || androidPending || downloadAndroid.isPending}
        onClick={() => {
          if (!androidReady) return;
          downloadAndroid.mutate();
        }}
      >
        <Smartphone className="h-5 w-5" aria-hidden />
      </button>
    </div>
  );
}
