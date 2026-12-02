"use client";

import { useCallback } from "react";
import type { FundMetricRow, MetricsResult } from "@/lib/api";
import { heatmapLabels, type ChartTheme } from "@/lib/chart-theme";
import { date, num, pct } from "@/lib/format";
import PlotlyChart from "./PlotlyChart";
import { Card, InfoHeader, Notice } from "./ui";

function MetricRow({ row, emphasise = false }: { row: FundMetricRow; emphasise?: boolean }) {
  return (
    <tr className={`border-t border-line ${emphasise ? "font-semibold" : ""}`}>
      <td className="py-2 pr-3 text-ink">{row.fund_name}</td>
      <td className="py-2 pr-3 text-right">{pct(row.cagr)}</td>
      <td className="py-2 pr-3 text-right">{pct(row.annualized_volatility)}</td>
      <td className="py-2 pr-3 text-right">{num(row.sharpe_ratio)}</td>
      <td className="py-2 pr-3 text-right">{pct(row.max_drawdown)}</td>
      <td className="py-2 text-right text-ink-muted">
        {date(row.drawdown_peak_date)} → {date(row.drawdown_trough_date)}
      </td>
    </tr>
  );
}

export default function MetricsTab({ result }: { result: MetricsResult }) {
  const explain = result.explanations;

  const buildCorrelation = useCallback(
    (theme: ChartTheme) => ({
      data: [
        {
          type: "heatmap" as const,
          z: result.correlation_matrix,
          x: result.funds,
          y: result.funds,
          zmin: 0,
          zmax: 1,
          colorscale: theme.sequential,
          xgap: 2,
          ygap: 2,
          hovertemplate: "%{y}<br>%{x}<br>Correlation: %{z:.2f}<extra></extra>",
          colorbar: { outlinewidth: 0, tickfont: { color: theme.textSecondary } },
        },
      ],
      layout: {
        margin: { l: 170, r: 24, t: 8, b: 120 },
        xaxis: { tickangle: -30, tickfont: { color: theme.textSecondary }, showgrid: false },
        yaxis: { autorange: "reversed" as const, tickfont: { color: theme.textSecondary }, showgrid: false },
        annotations: heatmapLabels(result.correlation_matrix, result.funds, [0, 1], theme, (value) => value.toFixed(2)),
      },
    }),
    [result],
  );

  return (
    <div className="grid gap-5">
      <Notice tone="info">
        Based on {result.trading_days.toLocaleString("en-IN")} common trading days from {date(result.start_date)} to{" "}
        {date(result.end_date)}, with a risk-free rate of {pct(result.risk_free_rate)}. Past performance does not
        guarantee future results.
      </Notice>

      <Card title="Risk and return" description="Hover the ? next to each column for an explanation.">
        <div className="overflow-x-auto">
          <table className="w-full min-w-[640px] text-sm tabular-nums">
            <thead className="text-left text-xs text-ink-muted">
              <tr>
                <th className="py-2 pr-3 font-medium">Fund</th>
                <th className="py-2 pr-3 text-right font-medium"><InfoHeader label="CAGR" explanation={explain.cagr} /></th>
                <th className="py-2 pr-3 text-right font-medium"><InfoHeader label="Volatility" explanation={explain.annualized_volatility} /></th>
                <th className="py-2 pr-3 text-right font-medium"><InfoHeader label="Sharpe" explanation={explain.sharpe_ratio} /></th>
                <th className="py-2 pr-3 text-right font-medium"><InfoHeader label="Max drawdown" explanation={explain.max_drawdown} /></th>
                <th className="py-2 text-right font-medium">Worst fall (peak → bottom)</th>
              </tr>
            </thead>
            <tbody>
              {result.fund_metrics.map((row) => (
                <MetricRow key={row.fund_name} row={row} />
              ))}
              {result.portfolio && <MetricRow row={{ ...result.portfolio, fund_name: "Your portfolio" }} emphasise />}
            </tbody>
          </table>
        </div>
        {!result.portfolio && (
          <p className="mt-3 text-xs text-ink-muted">Enter your current allocation in the sidebar to see metrics for your combined portfolio.</p>
        )}
      </Card>

      <Card title="Correlation of daily returns" description={explain.correlation}>
        <PlotlyChart build={buildCorrelation} height={380 + result.funds.length * 20} ariaLabel="Heatmap of correlations between fund returns" />
      </Card>
    </div>
  );
}
