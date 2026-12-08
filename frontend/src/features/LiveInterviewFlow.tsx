import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Headphones, Laptop } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { Select } from "../components/form";
import { Alert, Button, Card } from "../components/ui";
import { useLiveInterviewCoachContext } from "./LiveInterviewCoach";
import {
  desktopAgent,
  hasDesktopAgent,
  hasLiveInterviewDesktop,
  isDesktopBridgeReady,
  isDesktopHost,
  liveInterviewUnavailableMessage,
  waitForDesktopBridge,
} from "../lib/desktop";
import { reconcileDesktopLink } from "../lib/desktopConnect";
import { liveInterviewDesktop } from "../lib/liveInterviewDesktop";
import { errorMessage } from "../services/api";
import { liveInterviews } from "../services/endpoints";
import type { LiveInterviewSession } from "../types";

type Props = {
  compact?: boolean;
  /** Pre-fill token only when resuming an in-progress session. */
  initialToken?: string;
  activeSession?: LiveInterviewSession | null;
  onStarted?: () => void;
  /** When set, parent can trigger resume (Continue in coach). */
  resumeNonce?: number;
};

export function LiveInterviewFlow({
  compact,
  initialToken,
  activeSession,
  onStarted,
  resumeNonce,
}: Props) {
  const queryClient = useQueryClient();
  const coach = useLiveInterviewCoachContext();
  const [applicationId, setApplicationId] = useState("");
  const [localError, setLocalError] = useState("");
  const [statusLine, setStatusLine] = useState("");
  const [starting, setStarting] = useState(false);
  const [bridgeReady, setBridgeReady] = useState(() => isDesktopBridgeReady());
  const [bridgeWaiting, setBridgeWaiting] = useState(() => isDesktopHost && !isDesktopBridgeReady());

  useEffect(() => {
    if (!isDesktopHost || bridgeReady) return;
    let cancelled = false;
    void waitForDesktopBridge(5000).then((ok) => {
      if (cancelled) return;
      if (ok) setBridgeReady(true);
      setBridgeWaiting(false);
    });
    return () => {
      cancelled = true;
    };
  }, [bridgeReady]);

  const appsQuery = useQuery({
    queryKey: ["live-interview-applications"],
    queryFn: liveInterviews.applications,
  });

  const agentStatus = useQuery({
    queryKey: ["desktop-agent-local"],
    queryFn: () => desktopAgent()!.status(),
    enabled: hasDesktopAgent() && Boolean(desktopAgent()),
    refetchInterval: 15_000,
  });

  useEffect(() => {
    if (activeSession?.application_id) setApplicationId(activeSession.application_id);
  }, [activeSession?.application_id]);

  useEffect(() => {
    if (!resumeNonce || !isDesktopHost || coach?.sessionId) return;
    const sessionToken = activeSession?.token?.replace(/\D/g, "").slice(0, 8) || initialToken?.replace(/\D/g, "").slice(0, 8) || "";
    if (!coach?.start) return;
    void (async () => {
      setLocalError("");
      try {
        await coach.start(sessionToken, applicationId || activeSession?.application_id || null, { resume: true });
        await liveInterviewDesktop()?.showCoach?.();
        onStarted?.();
        await queryClient.invalidateQueries({ queryKey: ["live-interviews"] });
      } catch (e) {
        setLocalError(errorMessage(e));
      }
    })();
    // eslint-disable-next-line react-hooks/exhaustive-deps -- resumeNonce is the intentional trigger
  }, [resumeNonce]);

  const appOptions = useMemo(
    () => [
      { value: "", label: "No application linked" },
      ...(appsQuery.data ?? []).map((a) => ({
        value: a.id,
        label: `${a.title} · ${a.company}`,
      })),
    ],
    [appsQuery.data],
  );

  const interviewRunning = Boolean(coach?.sessionId);

  async function ensureComputerLinked(): Promise<void> {
    if (agentStatus.data?.connected) return;
    if (!hasDesktopAgent()) {
      throw new Error("Automation on this PC is still starting. Wait a few seconds and try again.");
    }
    setStatusLine("Linking this computer to your account…");
    await reconcileDesktopLink(false);
    await queryClient.invalidateQueries({ queryKey: ["automation"] });
    await queryClient.invalidateQueries({ queryKey: ["desktop-agent-local"] });
    const fresh = await queryClient.fetchQuery({
      queryKey: ["desktop-agent-local"],
      queryFn: () => desktopAgent()!.status(),
    });
    if (!fresh.connected) {
      throw new Error("This computer is not linked yet. Open Automation and wait for pairing, then try again.");
    }
  }

  async function handleStartLiveInterview() {
    setLocalError("");
    setStatusLine("");
    const bridgeOk = isDesktopBridgeReady() || (await waitForDesktopBridge(4000));
    if (bridgeOk) setBridgeReady(true);
    if (!bridgeOk || !hasLiveInterviewDesktop()) {
      setLocalError(liveInterviewUnavailableMessage());
      return;
    }
    if (!coach?.start) {
      setLocalError("Coach failed to load. Refresh the page and try again.");
      return;
    }
    const desktop = liveInterviewDesktop();

    setStarting(true);
    try {
      await ensureComputerLinked();

      setStatusLine("Checking microphone and call audio…");
      const probe = coach.probeAudio ? await coach.probeAudio() : await desktop!.probeAudio();
      if (!probe.ok) {
        throw new Error(probe.message || "Audio check failed. Allow microphone access and try again.");
      }

      setStatusLine("Connecting to interview coach (AI)…");
      const health = await fetch("/api/health", { credentials: "same-origin" });
      const body = (await health.json()) as { success?: boolean };
      if (!health.ok || !body.success) {
        throw new Error("Can't reach the ApplyXAI API. Check the server on the login screen, then try again.");
      }

      setStatusLine("Starting live interview…");
      // Empty token: API issues a free included session (no purchase).
      const resumeToken = activeSession?.token?.replace(/\D/g, "").slice(0, 8) || "";
      await coach.start(resumeToken, applicationId || null);
      await desktop?.showCoach?.();
      onStarted?.();
      await queryClient.invalidateQueries({ queryKey: ["live-interviews"] });
    } catch (e) {
      setLocalError(errorMessage(e));
    } finally {
      setStarting(false);
      setStatusLine("");
    }
  }

  return (
    <div id="live-interview-flow">
      <Card title={compact ? undefined : "Live interview"} className={compact ? "!p-4" : undefined}>
        {!compact && (
          <p className="mb-4 text-sm text-slate-600">
            Live interviews are included in every plan — unlimited. Pick the job you applied to (optional), then start coaching in one step.
            Speech recognition is tuned for <strong className="font-semibold text-slate-800">Indian English</strong>.
          </p>
        )}

        {localError && (
          <div className="mb-3">
            <Alert kind="error">{localError}</Alert>
          </div>
        )}

        <Select label="Auto-applied job (optional)" value={applicationId} onChange={setApplicationId} options={appOptions} />

        {statusLine && (
          <div className="mt-3">
            <Alert kind="info">{statusLine}</Alert>
          </div>
        )}

        {bridgeWaiting && (
          <div className="mt-3">
            <Alert kind="info">Connecting to ApplyXAI Desktop…</Alert>
          </div>
        )}
        {isDesktopHost && !bridgeReady && !bridgeWaiting && (
          <div className="mt-3">
            <Alert kind="info">{liveInterviewUnavailableMessage()}</Alert>
          </div>
        )}

        <div className="mt-4 flex flex-wrap items-center gap-2">
          {isDesktopHost ? (
            <>
              <Button
                type="button"
                variant="primary"
                onClick={() => void handleStartLiveInterview()}
                loading={starting}
                disabled={interviewRunning || starting}
              >
                <Headphones className="h-4 w-4" aria-hidden />
                {interviewRunning ? "Interview running" : starting ? "Starting…" : "Start live interview"}
              </Button>
              {interviewRunning && (
                <>
                  <Button type="button" variant="secondary" size="sm" onClick={() => void liveInterviewDesktop()?.showCoach?.()}>
                    Show coach window
                  </Button>
                  <Button type="button" variant="secondary" size="sm" onClick={() => void liveInterviewDesktop()?.reconnectAudio?.()}>
                    Reconnect audio
                  </Button>
                </>
              )}
            </>
          ) : (
            <p className="inline-flex items-center gap-2 text-sm text-slate-600">
              <Laptop className="h-4 w-4" aria-hidden />
              Open <strong>ApplyXAI Desktop</strong> to start the live coach.
            </p>
          )}
        </div>

        <p className="mt-4 text-xs text-slate-500">
          Reports appear under{" "}
          <Link to="/app/live-interviews" className="font-medium text-brand-700 underline">
            Live interviews
          </Link>
          . The coach window opens when the interview starts{isDesktopHost ? "" : " (Desktop only)"}.
        </p>
      </Card>
    </div>
  );
}
