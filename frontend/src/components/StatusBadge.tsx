import type { DataStatus } from "@/types/market";

interface StatusBadgeProps {
  status: DataStatus;
  source?: string;
  delayMinutes?: number | null;
}

const STYLES: Record<DataStatus, string> = {
  live: "bg-emerald-950/80 text-emerald-300 border-emerald-800/70",
  delayed: "bg-sky-950/80 text-sky-300 border-sky-800/70",
  stale: "bg-amber-950/80 text-amber-300 border-amber-800/70",
  unavailable: "bg-slate-900 text-slate-400 border-slate-700",
};

export function StatusBadge({ status, source, delayMinutes }: StatusBadgeProps) {
  const label =
    status === "delayed" && delayMinutes
      ? `DELAYED ~${delayMinutes}m`
      : status.toUpperCase();

  return (
    <span className="inline-flex items-center gap-1.5">
      <span
        className={`rounded border px-1.5 py-0.5 font-mono text-[10px] font-medium ${STYLES[status]}`}
      >
        {label}
      </span>
      {source && (
        <span className="font-mono text-[10px] text-slate-400">{source}</span>
      )}
    </span>
  );
}

export function formatNumber(val: number | null | undefined, decimals = 2): string {
  if (val === null || val === undefined || Number.isNaN(val)) return "—";
  return val.toLocaleString(undefined, {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  });
}

export function formatUtcShort(iso: string | null | undefined): string {
  if (!iso) return "—";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return "—";
  return d.toLocaleString(undefined, {
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}
