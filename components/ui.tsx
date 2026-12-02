/** Small presentational building blocks shared by the dashboard. */

import type { ReactNode } from "react";

export function Card({ title, description, children }: { title?: string; description?: ReactNode; children: ReactNode }) {
  return (
    <section className="rounded-xl border border-line bg-surface p-4 shadow-sm sm:p-5">
      {title && <h3 className="text-base font-semibold text-ink">{title}</h3>}
      {description && <p className="mt-1 text-sm text-ink-muted">{description}</p>}
      <div className={title || description ? "mt-4" : ""}>{children}</div>
    </section>
  );
}

export function Notice({ tone, children }: { tone: "info" | "warning" | "error"; children: ReactNode }) {
  const styles = {
    info: "border-accent/30 bg-accent/5 text-ink",
    warning: "border-amber-500/40 bg-amber-500/10 text-ink",
    error: "border-red-500/40 bg-red-500/10 text-ink",
  }[tone];
  const label = { info: "Note", warning: "Sample data", error: "Error" }[tone];
  return (
    <div role={tone === "error" ? "alert" : "note"} className={`rounded-lg border px-4 py-3 text-sm ${styles}`}>
      <span className="font-semibold">{label}: </span>
      {children}
    </div>
  );
}

export function Spinner({ label }: { label: string }) {
  return (
    <div className="flex items-center gap-3 py-10 text-sm text-ink-muted" role="status">
      <span className="h-5 w-5 animate-spin rounded-full border-2 border-line border-t-accent" />
      {label}
    </div>
  );
}

export function Stat({ label, value, hint }: { label: string; value: string; hint?: string }) {
  return (
    <div className="rounded-lg border border-line p-3">
      <div className="text-xs text-ink-muted" title={hint}>
        {label}
      </div>
      <div className="mt-1 text-lg font-semibold tabular-nums text-ink">{value}</div>
    </div>
  );
}

/** Column header with a hover/focus explanation. */
export function InfoHeader({ label, explanation }: { label: string; explanation?: string }) {
  return (
    <span className="inline-flex items-center gap-1">
      {label}
      {explanation && (
        <span
          tabIndex={0}
          title={explanation}
          aria-label={explanation}
          className="inline-flex h-4 w-4 cursor-help items-center justify-center rounded-full border border-line text-[10px] text-ink-muted"
        >
          ?
        </span>
      )}
    </span>
  );
}
