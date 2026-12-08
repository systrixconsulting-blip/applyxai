/** Course fee for a student the campus adds. Amounts are rupees, before GST. */

export const STUDENT_GST_RATE = 0.18;
export const STUDENT_ADVANCE_RATE = 0.1;

export const STUDENT_FEES = [
  { id: "non_it_fresher", label: "Non-IT Fresher", rupees: 50_000 },
  { id: "non_it_experienced", label: "Non-IT Experienced", rupees: 100_000 },
  { id: "it_fresher", label: "IT Fresher", rupees: 10_000 },
  { id: "it_below_5", label: "IT Below 5 Years EXP", rupees: 150_000 },
  { id: "it_above_5", label: "IT Above 5 Years EXP", rupees: 200_000 },
] as const;

/** Legacy campus form values that still map to a current package. */
const FEE_ALIASES: Record<string, (typeof STUDENT_FEES)[number]["id"]> = {
  it_up_to_5: "it_below_5",
};

export type StudentFeeId = (typeof STUDENT_FEES)[number]["id"];

export type StudentFeeQuote = {
  id: StudentFeeId;
  label: string;
  rupees: number;
  feeCents: number;
  gstCents: number;
  totalCents: number;
  advanceCents: number;
  balanceCents: number;
};

export function studentFeeQuote(id: string | undefined): StudentFeeQuote | null {
  const resolved = (id && FEE_ALIASES[id]) || id;
  const row = STUDENT_FEES.find((fee) => fee.id === resolved);
  if (!row) return null;
  const feeCents = row.rupees * 100;
  const gstCents = Math.round(feeCents * STUDENT_GST_RATE);
  const totalCents = feeCents + gstCents;
  const advanceCents = Math.round(totalCents * STUDENT_ADVANCE_RATE);
  return {
    id: row.id,
    label: row.label,
    rupees: row.rupees,
    feeCents,
    gstCents,
    totalCents,
    advanceCents,
    balanceCents: totalCents - advanceCents,
  };
}
