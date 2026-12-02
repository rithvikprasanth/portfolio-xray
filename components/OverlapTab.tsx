"use client";

import { useCallback, useState } from "react";
import type { OverlapResult } from "@/lib/api";
import { heatmapLabels, type ChartTheme } from "@/lib/chart-theme";
import { pctValue } from "@/lib/format";
import PlotlyChart from "./PlotlyChart";
import { Card, Notice } from "./ui";

type Measure = "weighted" | "jaccard";

export default function OverlapTab({ result }: { result: OverlapResult }) {
  const [measure, setMeasure] = useState<Measure>("weighted");
  const [selectedPairIndex, setSelectedPairIndex] = useState(0);
  const selectedPair = result.pairs[selectedPairIndex];

  const buildHeatmap = useCallback(
    (theme: ChartTheme) => {
      const matrix = measure === "weighted" ? result.weighted_overlap_matrix : result.jaccard_matrix;
      const label = measure === "weighted" ? "Weighted overlap" : "Jaccard similarity";
      return {
        data: [
          {
            type: "heatmap" as const,
            z: matrix,
            x: result.funds,
            y: result.funds,
            zmin: 0,
            zmax: 100,
            colorscale: theme.sequential,
            xgap: 2,
            ygap: 2,
            hoverongaps: false,
            hovertemplate: `%{y}<br>%{x}<br>${label}: %{z:.1f}%<extra></extra>`,
            colorbar: { title: { text: "%", side: "right" as const }, outlinewidth: 0, tickfont: { color: theme.textSecondary } },
          },
        ],
        layout: {
          margin: { l: 170, r: 24, t: 8, b: 120 },
          xaxis: { tickangle: -30, tickfont: { color: theme.textSecondary }, showgrid: false },
          yaxis: { autorange: "reversed" as const, tickfont: { color: theme.textSecondary }, showgrid: false },
          annotations: heatmapLabels(matrix, result.funds, [0, 100], theme, (value) => pctValue(value, 0)),
        },
      };
    },
    [measure, result],
  );

  return (
    <div className="grid gap-5">
      <Notice tone="warning">
        Holdings come from a sample file listing each fund&apos;s top holdings only, so these overlap figures are
        lower bounds.
      </Notice>

      <Card title="Verdicts" description="Pairs ordered from most to least overlap by weight.">
        <ul className="grid gap-2">
          {result.pairs.map((pair) => (
            <li key={`${pair.fund_a}-${pair.fund_b}`} className="flex gap-3 text-sm">
              <span className="w-14 shrink-0 text-right font-semibold tabular-nums text-ink">
                {pctValue(pair.weighted_overlap_pct, 0)}
              </span>
              <span className="text-ink-muted">{pair.verdict}</span>
            </li>
          ))}
        </ul>
      </Card>

      <Card
        title="Overlap heatmap"
        description={
          measure === "weighted"
            ? "Weighted overlap: for each shared stock, the smaller of the two weights, added up. This is the share of money invested in the same stocks."
            : "Jaccard similarity: shared stocks divided by all distinct stocks. Counts names only, ignoring position size."
        }
      >
        <div className="mb-3 inline-flex rounded-lg border border-line p-1 text-sm" role="group" aria-label="Overlap measure">
          {(["weighted", "jaccard"] as const).map((option) => (
            <button
              key={option}
              type="button"
              onClick={() => setMeasure(option)}
              aria-pressed={measure === option}
              className={`rounded-md px-3 py-1 ${measure === option ? "bg-accent text-white" : "text-ink-muted hover:text-ink"}`}
            >
              {option === "weighted" ? "Weighted overlap" : "Jaccard similarity"}
            </button>
          ))}
        </div>
        <PlotlyChart build={buildHeatmap} height={380 + result.funds.length * 20} ariaLabel="Heatmap of overlap between each pair of funds" />
      </Card>

      <div className="grid gap-5 lg:grid-cols-2">
        <Card title="Shared stocks" description="The stocks behind a pair's overlap, largest contribution first.">
          <label className="mb-3 block text-sm">
            <span className="sr-only">Fund pair</span>
            <select
              value={selectedPairIndex}
              onChange={(event) => setSelectedPairIndex(Number(event.target.value))}
              className="w-full rounded-lg border border-line bg-surface px-3 py-2 text-ink"
            >
              {result.pairs.map((pair, index) => (
                <option key={`${pair.fund_a}-${pair.fund_b}`} value={index}>
                  {pair.fund_a} vs {pair.fund_b} ({pctValue(pair.weighted_overlap_pct, 0)})
                </option>
              ))}
            </select>
          </label>
          {selectedPair && selectedPair.top_common_stocks.length > 0 ? (
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead className="text-left text-xs text-ink-muted">
                  <tr>
                    <th className="py-2 pr-3 font-medium">Stock</th>
                    <th className="py-2 pr-3 text-right font-medium">{selectedPair.fund_a}</th>
                    <th className="py-2 pr-3 text-right font-medium">{selectedPair.fund_b}</th>
                    <th className="py-2 text-right font-medium">Common</th>
                  </tr>
                </thead>
                <tbody className="tabular-nums">
                  {selectedPair.top_common_stocks.map((stock) => (
                    <tr key={stock.stock_name} className="border-t border-line">
                      <td className="py-2 pr-3 text-ink">{stock.stock_name}</td>
                      <td className="py-2 pr-3 text-right text-ink-muted">{pctValue(stock.weight_a)}</td>
                      <td className="py-2 pr-3 text-right text-ink-muted">{pctValue(stock.weight_b)}</td>
                      <td className="py-2 text-right font-medium text-ink">{pctValue(stock.overlap_contribution)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <p className="text-sm text-ink-muted">These two funds share no stocks among their listed holdings.</p>
          )}
        </Card>

        <Card
          title="Fund groups"
          description="K-means clustering on each fund's holdings. The number of groups is chosen by the best silhouette score."
        >
          {result.clustering ? (
            <div className="grid gap-3 text-sm">
              {Array.from(new Set(Object.values(result.clustering.cluster_by_fund)))
                .sort()
                .map((group) => (
                  <div key={group} className="rounded-lg border border-line p-3">
                    <div className="text-xs font-medium text-ink-muted">Group {group}</div>
                    <div className="mt-1 text-ink">
                      {Object.entries(result.clustering!.cluster_by_fund)
                        .filter(([, fundGroup]) => fundGroup === group)
                        .map(([fund]) => fund)
                        .join(", ")}
                    </div>
                  </div>
                ))}
              <p className="text-xs text-ink-muted">
                Silhouette score by number of groups:{" "}
                {Object.entries(result.clustering.silhouette_by_k)
                  .map(([k, score]) => `k=${k}: ${score.toFixed(2)}`)
                  .join(", ")}
                . Closer to 1 means more clearly separated groups.
              </p>
            </div>
          ) : (
            <p className="text-sm text-ink-muted">Select at least 3 funds to group them.</p>
          )}
        </Card>
      </div>
    </div>
  );
}
