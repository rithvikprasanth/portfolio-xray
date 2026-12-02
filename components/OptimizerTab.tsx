"use client";

import { useCallback, useMemo } from "react";
import type { Allocation, OptimizeResult } from "@/lib/api";
import type { ChartTheme } from "@/lib/chart-theme";
import { num, pct } from "@/lib/format";
import PlotlyChart from "./PlotlyChart";
import { Card, Notice, Stat } from "./ui";

type NamedAllocation = { name: string; allocation: Allocation; slot: number; symbol: "diamond" | "star" | "circle" };

/**
 * The portfolios to show, each with a fixed colour slot and marker shape so it
 * looks the same in every chart. (Kept outside the component: the API's
 * "current" field would otherwise be mistaken for a React ref by the linter.)
 */
function namedPortfolios(result: OptimizeResult): NamedAllocation[] {
  const userAllocation = result["current"];
  return [
    ...(userAllocation ? [{ name: "Your allocation", allocation: userAllocation, slot: 0, symbol: "diamond" as const }] : []),
    { name: "Max Sharpe", allocation: result.max_sharpe, slot: 1, symbol: "star" as const },
    { name: "Min volatility", allocation: result.min_volatility, slot: 2, symbol: "circle" as const },
  ];
}

/** Label offsets in pixels (x, y) per colour slot: current, max Sharpe, min volatility. */
const LABEL_OFFSETS: [number, number][] = [
  [70, 45],
  [90, -25],
  [40, 55],
];

/** Scatter of the Monte Carlo cloud with the optimised portfolios marked. */
function scatterChart(result: OptimizeResult, theme: ChartTheme) {
  const named = namedPortfolios(result);
  return {
    data: [
      {
        type: "scattergl" as const,
        mode: "markers" as const,
        name: "Random portfolios",
        x: result.monte_carlo.volatility,
        y: result.monte_carlo.expected_return,
        marker: {
          size: 4,
          color: result.monte_carlo.sharpe_ratio,
          colorscale: theme.sequential,
          opacity: 0.7,
          colorbar: { title: { text: "Sharpe", side: "right" as const }, outlinewidth: 0, tickfont: { color: theme.textSecondary } },
        },
        hovertemplate: "Volatility %{x:.1%}<br>Return %{y:.1%}<br>Sharpe %{marker.color:.2f}<extra>Random portfolio</extra>",
      },
      ...named.map((item) => ({
        type: "scatter" as const,
        mode: "markers" as const,
        name: item.name,
        x: [item.allocation.volatility],
        y: [item.allocation.expected_return],
        marker: { size: 18, symbol: item.symbol, color: theme.series[item.slot], line: { width: 2.5, color: theme.surface } },
        hovertemplate: `${item.name}<br>Volatility %{x:.1%}<br>Return %{y:.1%}<br>Sharpe ${item.allocation.sharpe_ratio.toFixed(2)}<extra></extra>`,
      })),
    ],
    layout: {
      xaxis: { title: { text: "Volatility (per year)" }, tickformat: ".0%", gridcolor: theme.grid, zeroline: false, tickfont: { color: theme.textSecondary } },
      yaxis: { title: { text: "Expected return (per year)" }, tickformat: ".0%", gridcolor: theme.grid, zeroline: false, tickfont: { color: theme.textSecondary } },
      margin: { l: 64, r: 24, t: 16, b: 56 },
      showlegend: true,
      // Boxed labels with arrows, offset so they don't collide when the
      // optimised portfolios sit close together.
      annotations: named.map((item) => ({
        x: item.allocation.volatility,
        y: item.allocation.expected_return,
        text: item.name,
        showarrow: true,
        arrowcolor: theme.textSecondary,
        arrowwidth: 1,
        ax: LABEL_OFFSETS[item.slot][0],
        ay: LABEL_OFFSETS[item.slot][1],
        bgcolor: theme.surface,
        bordercolor: theme.series[item.slot],
        borderpad: 4,
        font: { color: theme.textPrimary, size: 12 },
      })),
    },
  };
}

/** Grouped bars: each fund's weight in each portfolio. */
function weightsChart(result: OptimizeResult, theme: ChartTheme) {
  const named = namedPortfolios(result);
  return {
    data: named.map((item) => ({
      type: "bar" as const,
      name: item.name,
      x: result.funds,
      y: result.funds.map((fund) => item.allocation.weights[fund] ?? 0),
      marker: { color: theme.series[item.slot], cornerradius: 4 },
      hovertemplate: `${item.name}<br>%{x}: %{y:.1%}<extra></extra>`,
    })),
    layout: {
      barmode: "group" as const,
      bargap: 0.25,
      bargroupgap: 0.08,
      yaxis: { tickformat: ".0%", range: [0, 1] as [number, number], gridcolor: theme.grid, tickfont: { color: theme.textSecondary } },
      xaxis: { tickfont: { color: theme.textSecondary } },
      margin: { l: 56, r: 24, t: 16, b: 80 },
    },
  };
}

export default function OptimizerTab({ result }: { result: OptimizeResult }) {
  const buildScatter = useCallback((theme: ChartTheme) => scatterChart(result, theme), [result]);
  const buildWeights = useCallback((theme: ChartTheme) => weightsChart(result, theme), [result]);
  const portfolios = useMemo(() => namedPortfolios(result), [result]);

  return (
    <div className="grid gap-5">
      <Notice tone="info">
        Optimised weights are the ones that would have worked best over the historical period. They are not a forecast
        or a recommendation.
      </Notice>

      <div className="grid gap-3 sm:grid-cols-3">
        {portfolios.map(({ name, allocation, slot }) => (
          <div key={name} className="rounded-xl border border-line bg-surface p-4">
            <div className="flex items-center gap-2 text-sm font-semibold text-ink">
              <span className="h-3 w-3 rounded-full" style={{ background: `var(--series-${slot + 1})` }} aria-hidden />
              {name}
            </div>
            <div className="mt-3 grid grid-cols-3 gap-2">
              <Stat label="Return" value={pct(allocation.expected_return)} />
              <Stat label="Volatility" value={pct(allocation.volatility)} />
              <Stat label="Sharpe" value={num(allocation.sharpe_ratio)} />
            </div>
          </div>
        ))}
      </div>

      <Card
        title="Risk vs return of 10,000 random portfolios"
        description="Each dot is a random mix of the selected funds, coloured by Sharpe ratio. The best mixes sit on the upper-left edge; the exact optimiser finds them directly."
      >
        <PlotlyChart build={buildScatter} height={460} ariaLabel="Scatter plot of random portfolios by volatility and expected return, with optimal portfolios marked" />
        <p className="mt-2 text-xs text-ink-muted">
          Best random portfolio: Sharpe {num(result.monte_carlo.best.sharpe_ratio)}. Exact optimiser: Sharpe{" "}
          {num(result.max_sharpe.sharpe_ratio)}.
          {result.max_weight < 1 && ` Each fund is capped at ${pct(result.max_weight, 0)}.`}
        </p>
      </Card>

      <Card title="Allocation comparison" description="Weight of each fund in each portfolio.">
        <PlotlyChart build={buildWeights} height={380} ariaLabel="Bar chart comparing fund weights across portfolios" />
        <div className="mt-4 overflow-x-auto">
          <table className="w-full min-w-[480px] text-sm tabular-nums">
            <thead className="text-left text-xs text-ink-muted">
              <tr>
                <th className="py-2 pr-3 font-medium">Fund</th>
                {portfolios.map(({ name }) => (
                  <th key={name} className="py-2 pr-3 text-right font-medium">{name}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {result.funds.map((fund) => (
                <tr key={fund} className="border-t border-line">
                  <td className="py-2 pr-3 text-ink">{fund}</td>
                  {portfolios.map(({ name, allocation }) => (
                    <td key={name} className="py-2 pr-3 text-right">{pct(allocation.weights[fund] ?? 0)}</td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  );
}
