/**
 * Chat helpers for the AI explainer.
 *
 * Grounding: the model can't see this page, so every request carries a compact
 * summary of the user's current results. buildChatContext() makes that summary
 * small (rounded numbers, top items only) to keep requests cheap.
 */

import type { MetricsResult, OptimizeResult, OverlapResult } from "./api";

export type ChatMessage = { role: "user" | "assistant"; content: string };

export const MAX_QUESTION_CHARS = 500;

const round = (value: number | null | undefined, digits = 3) =>
  value === null || value === undefined ? null : Number(value.toFixed(digits));

function weightsInPercent(weights: Record<string, number>) {
  return Object.fromEntries(Object.entries(weights).map(([fund, weight]) => [fund, round(weight * 100, 1)]));
}

/** A compact, JSON-friendly summary of whatever results are loaded. */
export function buildChatContext(
  overlap: OverlapResult | null,
  metrics: MetricsResult | null,
  optimization: OptimizeResult | null,
): Record<string, unknown> | null {
  if (!overlap && !metrics && !optimization) return null;
  const context: Record<string, unknown> = {
    selected_funds: overlap?.funds ?? metrics?.funds ?? optimization?.funds,
    note: "Holdings are sample data. All figures are historical. Percentages are in %, ratios are plain numbers.",
  };

  if (overlap) {
    context.overlap_pairs = overlap.pairs.map((pair) => ({
      funds: `${pair.fund_a} / ${pair.fund_b}`,
      weighted_overlap_pct: pair.weighted_overlap_pct,
      jaccard_pct: pair.jaccard_pct,
      common_stocks: pair.common_stocks,
      top_shared: pair.top_common_stocks.slice(0, 3).map((stock) => stock.stock_name),
    }));
    if (overlap.clustering) context.fund_groups = overlap.clustering.cluster_by_fund;
  }

  if (metrics) {
    context.period = `${metrics.start_date} to ${metrics.end_date}`;
    context.risk_free_rate_pct = round(metrics.risk_free_rate * 100, 2);
    context.fund_metrics = metrics.fund_metrics.map((row) => ({
      fund: row.fund_name,
      cagr_pct: round(row.cagr * 100, 1),
      volatility_pct: round(row.annualized_volatility * 100, 1),
      sharpe: round(row.sharpe_ratio, 2),
      max_drawdown_pct: round(row.max_drawdown * 100, 1),
    }));
    const correlations: Record<string, number | null> = {};
    metrics.funds.forEach((fundA, i) =>
      metrics.funds.forEach((fundB, j) => {
        if (j > i) correlations[`${fundA} / ${fundB}`] = round(metrics.correlation_matrix[i][j], 2);
      }),
    );
    context.correlations = correlations;
    if (metrics.portfolio) {
      context.user_portfolio = {
        weights_pct: weightsInPercent(metrics.portfolio.weights),
        cagr_pct: round(metrics.portfolio.cagr * 100, 1),
        volatility_pct: round(metrics.portfolio.annualized_volatility * 100, 1),
        sharpe: round(metrics.portfolio.sharpe_ratio, 2),
        max_drawdown_pct: round(metrics.portfolio.max_drawdown * 100, 1),
      };
    }
  }

  if (optimization) {
    const describe = (allocation: OptimizeResult["max_sharpe"]) => ({
      weights_pct: weightsInPercent(allocation.weights),
      expected_return_pct: round(allocation.expected_return * 100, 1),
      volatility_pct: round(allocation.volatility * 100, 1),
      sharpe: round(allocation.sharpe_ratio, 2),
    });
    context.optimiser = {
      max_weight_per_fund_pct: round(optimization.max_weight * 100, 0),
      max_sharpe: describe(optimization.max_sharpe),
      min_volatility: describe(optimization.min_volatility),
      best_of_monte_carlo_sharpe: round(optimization.monte_carlo.best.sharpe_ratio, 2),
    };
  }
  return context;
}

/** Whether the server has an LLM key configured. */
export async function fetchChatStatus(): Promise<boolean> {
  try {
    const response = await fetch("/api/chat/status");
    if (!response.ok) return false;
    return Boolean((await response.json()).configured);
  } catch {
    return false;
  }
}

/** Send the conversation and call onText with each piece of the reply as it streams in. */
export async function streamChat(
  messages: ChatMessage[],
  context: Record<string, unknown> | null,
  onText: (text: string) => void,
): Promise<void> {
  let response: Response;
  try {
    response = await fetch("/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ messages, context }),
    });
  } catch {
    throw new Error("Could not reach the server. Please try again.");
  }
  if (!response.ok || !response.body) {
    const body = await response.json().catch(() => null);
    const detail = body && typeof body.detail === "string" ? body.detail : `The server returned an error (${response.status}).`;
    throw new Error(detail);
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    onText(decoder.decode(value, { stream: true }));
  }
}
