import type { AuthHighlight } from "./AuthPageLayout";

export const REGISTER_STORY = {
  candidate: {
    kicker: "Free to start",
    title: "Create your apply workspace.",
    lead: "Upload a master resume, set LinkedIn preferences, and install the agent when you’re ready to apply.",
    highlights: [
      { title: "AI tailoring", description: "Per-job resumes without invented experience" },
      { title: "Smart skipping", description: "Blacklists and low-match filters first" },
      { title: "Full history", description: "Export applications anytime" },
    ] as AuthHighlight[],
    trustSub: "Built for LinkedIn job search",
  },
  institute: {
    kicker: "Campus & training",
    title: "Run a campus career workspace.",
    lead: "Invite students, manage seats, and track adoption — each student keeps their own login and applies from their machine.",
    highlights: [
      { title: "Seats & invites", description: "Bulk onboarding from one dashboard" },
      { title: "Student-owned", description: "Their login, resumes, and applications stay theirs" },
      { title: "Partner-ready", description: "Optional referral codes at signup" },
    ] as AuthHighlight[],
    trustLabel: "Institute program",
    trustSub: "Reviewed applications · campus onboarding",
    showLinkedInTrust: false,
  },
} as const;
