/**
 * Typed helpers for calling the Python API (api/index.py).
 *
 * In development, next.config.ts forwards /api/* to the FastAPI server on
 * port 8000. On Vercel, /api/* is served by the Python Function directly.
 */

export type Fund = {
  fund_name: string;
  category: string;
  scheme_code: number;
  has_holdings: boolean;
};

export type SharedStock = {
  stock_name: string;
  weight_a: number;
  weight_b: number;
  overlap_contribution: number;
};

export type OverlapPair = {
  fund_a: string;
  fund_b: string;
  common_stocks: number;
  jaccard_pct: number;
  weighted_overlap_pct: number;
  verdict: string;
  top_common_stocks: SharedStock[];
};

export type OverlapResult = {
  funds: string[];
  pairs: OverlapPair[];
  weighted_overlap_matrix: (number | null)[][];
  jaccard_matrix: (number | null)[][];
  clustering: {
    k: number;
    cluster_by_fund: Record<string, number>;
    silhouette_by_k: Record<string, number>;
    inertia_by_k: Record<string, number>;
  } | null;
};

export type FundMetricRow = {
  fund_name: string;
  cagr: number;
  annualized_return: number;
  annualized_volatility: number;
  sharpe_ratio: number;
  max_drawdown: number;
  drawdown_peak_date: string;
  drawdown_trough_date: string;
};

export type MetricsResult = {
  funds: string[];
  start_date: string;
  end_date: string;
  trading_days: number;
  risk_free_rate: number;
  fund_metrics: FundMetricRow[];
  correlation_matrix: number[][];
  explanations: Record<string, string>;
  portfolio: (FundMetricRow & { weights: Record<string, number> }) | null;
};

export type Allocation = {
  weights: Record<string, number>;
  expected_return: number;
  volatility: number;
  sharpe_ratio: number;
};

export type OptimizeResult = {
  funds: string[];
  risk_free_rate: number;
  max_weight: number;
  monte_carlo: {
    expected_return: number[];
    volatility: number[];
    sharpe_ratio: number[];
    best: Allocation;
  };
  max_sharpe: Allocation;
  min_volatility: Allocation;
  current: Allocation | null;
};

export type AnalysisSettings = {
  funds: string[];
  riskFreeRatePct: number;
  maxWeightPct: number;
  currentWeightsPct: number[] | null; // same order as funds
};

/** Build a query string like funds=A&funds=B&risk_free_rate=6.5 */
function buildQuery(params: Record<string, string | number | (string | number)[] | null | undefined>): string {
  const query = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value === null || value === undefined) continue;
    const values = Array.isArray(value) ? value : [value];
    for (const item of values) query.append(key, String(item));
  }
  return query.toString();
}

/** Turn any API error body into one readable sentence. */
function readErrorMessage(body: unknown, status: number): string {
  if (body && typeof body === "object" && "detail" in body) {
    const detail = (body as { detail: unknown }).detail;
    if (typeof detail === "string") return detail;
    if (Array.isArray(detail) && detail.length > 0) {
      const first = detail[0] as { msg?: string; loc?: string[] };
      const field = first.loc?.[first.loc.length - 1];
      return field ? `${field}: ${first.msg}` : first.msg ?? "Invalid request.";
    }
  }
  return `The server returned an error (${status}).`;
}

async function getJson<T>(path: string): Promise<T> {
  let response: Response;
  try {
    response = await fetch(path);
  } catch {
    throw new Error("Could not reach the analysis server. Is it running?");
  }
  const body = await response.json().catch(() => null);
  if (!response.ok) throw new Error(readErrorMessage(body, response.status));
  return body as T;
}

export function fetchFunds(): Promise<{ funds: Fund[]; holdings_are_sample_data: boolean }> {
  return getJson("/api/funds");
}

export function fetchOverlap(settings: AnalysisSettings): Promise<OverlapResult> {
  return getJson(`/api/overlap?${buildQuery({ funds: settings.funds })}`);
}

export function fetchMetrics(settings: AnalysisSettings): Promise<MetricsResult> {
  const query = buildQuery({
    funds: settings.funds,
    risk_free_rate: settings.riskFreeRatePct,
    weights: settings.currentWeightsPct,
  });
  return getJson(`/api/metrics?${query}`);
}

export function fetchOptimization(settings: AnalysisSettings): Promise<OptimizeResult> {
  const query = buildQuery({
    funds: settings.funds,
    risk_free_rate: settings.riskFreeRatePct,
    max_weight: settings.maxWeightPct,
    weights: settings.currentWeightsPct,
  });
  return getJson(`/api/optimize?${query}`);
}
