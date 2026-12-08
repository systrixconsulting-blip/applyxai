import { Loader2, MessageSquare, Mic, Minus, Plus, Sparkles, X } from "lucide-react";
import {
  createContext,
  useContext,
  useEffect,
  useRef,
  useState,
  type ReactNode,
  type PointerEvent as ReactPointerEvent,
} from "react";
import { Badge, Button, cx } from "../components/ui";
import { useLiveInterviewCoach } from "../hooks/useLiveInterviewCoach";
import type { LiveInterviewCoachPhase } from "../lib/liveInterviewDesktop";
import { liveInterviewDesktop } from "../lib/liveInterviewDesktop";
import type { LiveInterviewTurn } from "../types";

const ROLE_LABEL: Record<string, string> = {
  interviewer: "Interviewer",
  candidate: "You",
  suggestion: "Suggested answer",
};

function phaseLabel(phase: LiveInterviewCoachPhase): string {
  if (phase === "waiting") return "Waiting for audio…";
  if (phase === "listening") return "Listening · Indian English";
  if (phase === "answering") return "Drafting answer…";
  if (phase === "problem") return "Needs attention";
  return "Coach";
}

function phaseStatusHint(phase: LiveInterviewCoachPhase): string {
  if (phase === "waiting") return "Connecting capture…";
  if (phase === "listening") return "Listening";
  if (phase === "answering") return "Drafting";
  if (phase === "problem") return "Check audio";
  return "Ready";
}

const DRAG_THRESHOLD_PX = 5;

/** Drag the detached Electron coach window by moving the overlay on screen. */
function useCoachWindowDrag(detached: boolean) {
  const api = detached ? liveInterviewDesktop() : null;
  const dragRef = useRef({ active: false, moved: false, lastScreenX: 0, lastScreenY: 0 });

  const onPointerDown = (event: ReactPointerEvent) => {
    if (!api?.moveCoachWindow) return;
    dragRef.current = {
      active: true,
      moved: false,
      lastScreenX: event.screenX,
      lastScreenY: event.screenY,
    };
    event.currentTarget.setPointerCapture(event.pointerId);
  };

  const onPointerMove = (event: ReactPointerEvent) => {
    if (!dragRef.current.active || !api?.moveCoachWindow) return;
    const dx = event.screenX - dragRef.current.lastScreenX;
    const dy = event.screenY - dragRef.current.lastScreenY;
    if (!dragRef.current.moved && Math.abs(dx) + Math.abs(dy) < DRAG_THRESHOLD_PX) return;
    dragRef.current.moved = true;
    dragRef.current.lastScreenX = event.screenX;
    dragRef.current.lastScreenY = event.screenY;
    void api.moveCoachWindow(dx, dy);
  };

  const endDrag = (event: ReactPointerEvent) => {
    if (!dragRef.current.active) return false;
    const wasClick = !dragRef.current.moved;
    dragRef.current.active = false;
    try {
      event.currentTarget.releasePointerCapture(event.pointerId);
    } catch {
      /* already released */
    }
    return wasClick;
  };

  return { onPointerDown, onPointerMove, endDrag, dragRef };
}

function ChatTurn({ turn }: { turn: LiveInterviewTurn }) {
  const role = turn.role;
  const isSuggestion = role === "suggestion";
  const isCandidate = role === "candidate";
  return (
    <div className={cx("flex w-full", isCandidate ? "justify-end" : "justify-start")}>
      <div
        className={cx(
          "max-w-[92%] rounded-xl px-3 py-2 text-sm shadow-sm backdrop-blur-sm",
          isSuggestion
            ? "border border-emerald-300/45 bg-emerald-400/15 text-emerald-50"
            : isCandidate
              ? "border border-sky-300/35 bg-sky-400/15 text-sky-50"
              : "border border-white/20 bg-white/12 text-slate-50",
        )}
      >
        <p className="text-[10px] font-bold uppercase tracking-wide opacity-80">{ROLE_LABEL[role] ?? role}</p>
        <p className="mt-0.5 whitespace-pre-wrap leading-snug">{turn.text}</p>
      </div>
    </div>
  );
}

function stopHeaderDrag(event: ReactPointerEvent) {
  event.stopPropagation();
}

function DetachedSupportAgent({
  phase,
  statusMessage,
  transcript,
  suggestion,
  answering,
  onEnd,
  onClose,
  ending,
  canEnd,
  windowDrag,
}: {
  phase: LiveInterviewCoachPhase;
  statusMessage: string;
  transcript: LiveInterviewTurn[];
  suggestion: string;
  answering: boolean;
  onEnd: () => void;
  onClose: () => void;
  ending: boolean;
  canEnd: boolean;
  windowDrag: ReturnType<typeof useCoachWindowDrag>;
}) {
  const desktop = liveInterviewDesktop();
  const transcriptWithoutLiveSuggestion = transcript.filter(
    (t, i) => !(t.role === "suggestion" && i === transcript.length - 1 && suggestion && t.text === suggestion),
  );
  const showLiveSuggestion = (answering || phase === "answering" || suggestion) && !transcript.some(
    (t) => t.role === "suggestion" && t.text === suggestion && suggestion,
  );

  return (
    <div className="flex h-screen min-h-0 w-screen flex-col overflow-hidden border border-sky-200/40 bg-[linear-gradient(165deg,#0b1f3a_0%,#123a66_42%,#0f2847_100%)] shadow-[0_0_0_1px_rgba(14,40,80,0.45)]">
      <header
        className="flex shrink-0 cursor-grab touch-none items-center gap-2 border-b border-white/10 bg-[#0b1f3a]/90 px-2.5 py-2.5 text-white backdrop-blur-md active:cursor-grabbing"
        onPointerDown={windowDrag.onPointerDown}
        onPointerMove={windowDrag.onPointerMove}
        onPointerUp={(event) => windowDrag.endDrag(event)}
        onPointerCancel={(event) => windowDrag.endDrag(event)}
        title="Drag to move"
      >
        <img src="/mascot.png" alt="" className="h-9 w-9 shrink-0 rounded-lg bg-white/10 object-contain ring-1 ring-white/20" />
        <div className="min-w-0 flex-1">
          <p className="truncate text-sm font-semibold leading-tight tracking-tight sm:text-[15px]">
            Live support agent
          </p>
          <p className="mt-0.5 flex flex-wrap items-center gap-1.5 text-[10px] font-medium uppercase tracking-wide text-sky-200/90">
            <span className="inline-flex items-center gap-1 rounded-full bg-sky-400/15 px-1.5 py-0.5 text-sky-100 ring-1 ring-sky-300/30">
              <Sparkles className="h-2.5 w-2.5" aria-hidden />
              Indian English
            </span>
            <span className="opacity-80">{phaseStatusHint(phase)}</span>
          </p>
        </div>
        <button
          type="button"
          onPointerDown={stopHeaderDrag}
          onClick={(event) => {
            event.stopPropagation();
            onEnd();
          }}
          disabled={!canEnd || ending}
          className="shrink-0 rounded-md bg-white px-2.5 py-1 text-xs font-semibold text-slate-900 hover:bg-sky-50 disabled:opacity-50"
        >
          {ending ? "Saving…" : "End"}
        </button>
        <button
          type="button"
          onPointerDown={stopHeaderDrag}
          onClick={(event) => {
            event.stopPropagation();
            onClose();
          }}
          className="flex h-8 w-8 shrink-0 items-center justify-center rounded-md bg-white/10 text-white ring-1 ring-white/20 hover:bg-white/20"
          aria-label="Hide coach"
        >
          <X className="h-4 w-4" aria-hidden />
        </button>
      </header>

      <main className="min-h-0 flex-1 space-y-2 overflow-y-auto px-2.5 py-2.5">
        {phase === "problem" && statusMessage && (
          <p className="rounded-lg border border-red-300/50 bg-red-500/15 px-3 py-2 text-xs text-red-100 backdrop-blur-sm">
            {statusMessage}
          </p>
        )}
        {phase === "waiting" && statusMessage && (
          <p className="rounded-lg border border-white/15 bg-white/10 px-3 py-2 text-xs text-sky-50 backdrop-blur-sm">
            {statusMessage}
          </p>
        )}
        {transcriptWithoutLiveSuggestion.length === 0 && !showLiveSuggestion && phase === "listening" && (
          <p className="rounded-lg border border-dashed border-sky-200/25 bg-white/5 px-3 py-3 text-center text-xs leading-relaxed text-sky-100/85 backdrop-blur-sm">
            Speak naturally — tuned for Indian English. Questions and suggested answers appear here.
          </p>
        )}
        {transcriptWithoutLiveSuggestion.map((turn, index) => (
          <ChatTurn key={`${turn.role}-${index}-${turn.text.slice(0, 12)}`} turn={turn} />
        ))}
        {showLiveSuggestion && (
          <div className="flex justify-start">
            <div className="max-w-[92%] rounded-xl border border-emerald-300/50 bg-emerald-400/15 px-3 py-2 text-sm shadow-sm backdrop-blur-sm">
              <p className="text-[10px] font-bold uppercase tracking-wide text-emerald-200">
                Suggested answer{answering || phase === "answering" ? "…" : ""}
              </p>
              {suggestion ? (
                <p className="mt-0.5 whitespace-pre-wrap leading-snug text-emerald-50">{suggestion}</p>
              ) : (
                <p className="mt-1 flex items-center gap-2 text-emerald-100">
                  <Loader2 className="h-4 w-4 animate-spin" aria-hidden />
                  Drafting…
                </p>
              )}
            </div>
          </div>
        )}
      </main>

      <footer className="flex shrink-0 items-center justify-between gap-2 border-t border-white/10 bg-[#071628]/95 px-2 py-2 text-xs font-medium text-sky-50">
        <div className="flex items-center gap-1">
          <button
            type="button"
            title="Narrow panel"
            aria-label="Narrow panel"
            className="flex h-7 w-7 items-center justify-center rounded-md bg-white/10 hover:bg-white/20"
            onClick={() => void desktop?.resizeCoachWindow?.(-48)}
          >
            <Minus className="h-4 w-4" aria-hidden />
          </button>
          <button
            type="button"
            title="Widen panel"
            aria-label="Widen panel"
            className="flex h-7 w-7 items-center justify-center rounded-md bg-white/10 hover:bg-white/20"
            onClick={() => void desktop?.resizeCoachWindow?.(48)}
          >
            <Plus className="h-4 w-4" aria-hidden />
          </button>
        </div>
        <p className="min-w-0 flex-1 text-center leading-snug text-[11px] text-sky-100/90">
          Answer in your own words
          {phase === "listening" && (
            <span className="ml-1.5 inline-flex items-center gap-1 text-emerald-300">
              <span className="inline-block h-1.5 w-1.5 animate-pulse rounded-full bg-emerald-400" aria-hidden />
              Live
            </span>
          )}
          {phase === "answering" && (
            <span className="ml-1.5 inline-flex items-center gap-1 text-amber-200">
              <Loader2 className="h-3 w-3 animate-spin" aria-hidden />
              AI
            </span>
          )}
        </p>
        <div className="w-[4.5rem]" aria-hidden />
      </footer>
    </div>
  );
}

export function LiveInterviewCoach({
  open,
  onToggle,
  phase,
  statusMessage,
  transcript,
  suggestion,
  answering,
  onEnd,
  ending,
  detached = false,
  canEnd = true,
}: {
  open: boolean;
  onToggle: () => void;
  phase: LiveInterviewCoachPhase;
  statusMessage: string;
  transcript: LiveInterviewTurn[];
  suggestion: string;
  answering: boolean;
  onEnd: () => void;
  ending: boolean;
  detached?: boolean;
  canEnd?: boolean;
}) {
  const windowDrag = useCoachWindowDrag(detached);

  if (detached) {
    if (!open) return null;
    return (
      <DetachedSupportAgent
        phase={phase}
        statusMessage={statusMessage}
        transcript={transcript}
        suggestion={suggestion}
        answering={answering}
        onEnd={onEnd}
        onClose={onToggle}
        ending={ending}
        canEnd={canEnd}
        windowDrag={windowDrag}
      />
    );
  }

  if (phase === "idle" && !open) return null;

  const anchor = "fixed";

  return (
    <>
      <button
        type="button"
        onClick={onToggle}
        className={cx(
          `${anchor} bottom-4 right-4 z-50 flex h-14 w-14 items-center justify-center rounded-full shadow-lg ring-2 ring-white transition-transform hover:scale-105`,
          phase === "listening"
            ? "bg-emerald-600 text-white"
            : phase === "answering"
              ? "bg-amber-500 text-white"
              : "bg-brand-600 text-white",
        )}
        aria-label={open ? "Hide live interview coach" : "Show live interview coach"}
      >
        {phase === "listening" ? (
          <Mic className="h-6 w-6" aria-hidden />
        ) : phase === "answering" ? (
          <Loader2 className="h-6 w-6 animate-spin" aria-hidden />
        ) : (
          <MessageSquare className="h-6 w-6" aria-hidden />
        )}
      </button>
      {open && (
        <div
          className={`${anchor} bottom-20 right-4 z-50 flex w-[min(24rem,calc(100vw-2rem))] flex-col overflow-hidden rounded-2xl bg-white shadow-2xl ring-1 ring-slate-200`}
        >
          <header className="flex items-center justify-between gap-2 border-b border-slate-100 bg-gradient-to-r from-[#0b1f3a] to-[#123a66] px-4 py-3 text-white">
            <div>
              <p className="text-sm font-semibold tracking-tight">Live support agent</p>
              <p className="mt-0.5 flex items-center gap-1.5 text-[11px] text-sky-200/90">
                <Sparkles className="h-3 w-3" aria-hidden />
                Indian English · {phaseLabel(phase)}
              </p>
            </div>
            <Badge
              tone={
                phase === "listening" ? "green" : phase === "problem" ? "red" : phase === "answering" ? "amber" : "blue"
              }
            >
              {phaseStatusHint(phase)}
            </Badge>
          </header>
          {statusMessage && (
            <p
              className={cx(
                "px-4 py-2 text-xs",
                phase === "problem" ? "bg-red-50 text-red-800" : "bg-slate-50 text-slate-600",
              )}
            >
              {statusMessage}
            </p>
          )}
          <div className="max-h-64 flex-1 space-y-3 overflow-y-auto px-4 py-3 text-sm">
            {transcript.length === 0 && !suggestion && !answering && phase !== "answering" && (
              <p className="text-slate-500">Speak naturally — tuned for Indian English. Q&amp;A appears here.</p>
            )}
            {transcript.map((turn, index) => (
              <div key={`${turn.role}-${index}`}>
                <p className="text-xs font-semibold uppercase tracking-wide text-brand-700">
                  {ROLE_LABEL[turn.role] ?? turn.role}
                </p>
                <p className="mt-0.5 whitespace-pre-wrap text-slate-800">{turn.text}</p>
              </div>
            ))}
            {(answering || phase === "answering" || suggestion) && (
              <div className="rounded-xl border border-emerald-200 bg-emerald-50/80 p-3">
                <p className="text-xs font-semibold uppercase tracking-wide text-emerald-800">
                  Say this{answering || phase === "answering" ? "…" : ""}
                </p>
                {suggestion ? (
                  <p className="mt-1 whitespace-pre-wrap text-emerald-950">{suggestion}</p>
                ) : (
                  <p className="mt-1 flex items-center gap-2 text-emerald-900">
                    <Loader2 className="h-4 w-4 shrink-0 animate-spin" aria-hidden />
                    Drafting your answer…
                  </p>
                )}
              </div>
            )}
          </div>
          <footer className="flex flex-wrap items-center justify-between gap-2 border-t border-slate-100 px-4 py-3">
            <Button variant="secondary" size="sm" onClick={onToggle}>
              <X className="h-4 w-4" aria-hidden /> Hide
            </Button>
            <Button variant="primary" size="sm" onClick={onEnd} loading={ending} disabled={phase === "idle"}>
              End interview
            </Button>
          </footer>
        </div>
      )}
    </>
  );
}

type CoachContextValue = ReturnType<typeof useLiveInterviewCoach> & { active: boolean };

const CoachContext = createContext<CoachContextValue | null>(null);

export function LiveInterviewCoachProvider({ children }: { children: ReactNode }) {
  const coach = useLiveInterviewCoach();
  const active = coach.phase !== "idle" || Boolean(coach.sessionId);
  return <CoachContext.Provider value={{ ...coach, active }}>{children}</CoachContext.Provider>;
}

export function useLiveInterviewCoachContext() {
  return useContext(CoachContext);
}

export function LiveInterviewCoachHost({ detached = false }: { detached?: boolean }) {
  const [panelOpen, setPanelOpen] = useState(true);
  const [ending, setEnding] = useState(false);
  const coach = useLiveInterviewCoachContext();
  const desktopCoach = detached ? liveInterviewDesktop() : null;

  useEffect(() => {
    if (!detached || !desktopCoach) return undefined;
    return desktopCoach.onEvent((event) => {
      if (event.type === "coachUi") setPanelOpen(event.panelOpen);
    });
  }, [detached, desktopCoach]);

  useEffect(() => {
    if (coach?.sessionId) setPanelOpen(true);
  }, [coach?.sessionId]);

  function togglePanel() {
    if (detached && desktopCoach) {
      if (panelOpen) void desktopCoach.concealCoach?.();
      else void desktopCoach.showCoach?.();
      return;
    }
    setPanelOpen((open) => !open);
  }

  const canEnd = Boolean(coach?.sessionId) || (coach?.phase ?? "idle") !== "idle";

  if (!coach?.active && !detached) return null;
  return (
    <LiveInterviewCoach
      detached={detached}
      open={panelOpen}
      onToggle={togglePanel}
      phase={coach?.phase ?? "idle"}
      statusMessage={coach?.statusMessage ?? ""}
      transcript={coach?.transcript ?? []}
      suggestion={coach?.suggestion ?? ""}
      answering={coach?.answering ?? false}
      ending={ending}
      canEnd={canEnd}
      onEnd={() => {
        if (!coach?.end) return;
        setEnding(true);
        void coach.end().finally(() => setEnding(false));
      }}
    />
  );
}
