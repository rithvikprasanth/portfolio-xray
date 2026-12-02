/** Number formatting used across the UI. */

/** 0.1234 -> "12.3%" */
export function pct(decimal: number | null | undefined, digits = 1): string {
  if (decimal === null || decimal === undefined || Number.isNaN(decimal)) return "–";
  return `${(decimal * 100).toFixed(digits)}%`;
}

/** 12.34 (already a percentage) -> "12.3%" */
export function pctValue(value: number | null | undefined, digits = 1): string {
  if (value === null || value === undefined || Number.isNaN(value)) return "–";
  return `${value.toFixed(digits)}%`;
}

/** 0.8765 -> "0.88" */
export function num(value: number | null | undefined, digits = 2): string {
  if (value === null || value === undefined || Number.isNaN(value)) return "–";
  return value.toFixed(digits);
}

/** "2020-03-23" -> "23 Mar 2020" */
export function date(isoDate: string): string {
  return new Date(`${isoDate}T00:00:00`).toLocaleDateString("en-GB", {
    day: "numeric",
    month: "short",
    year: "numeric",
  });
}
