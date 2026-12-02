"use client";

/**
 * A small wrapper around Plotly.js.
 *
 * Plotly is large, so it is loaded only in the browser, the first time a chart
 * is shown. The chart is redrawn when the data or the light/dark mode changes.
 */

import { useEffect, useRef, useSyncExternalStore } from "react";
import type { Config, Data, Layout } from "plotly.js-dist-min";
import { darkTheme, lightTheme, type ChartTheme } from "@/lib/chart-theme";

type PlotlyChartProps = {
  /** Builds the traces and layout for the current theme. */
  build: (theme: ChartTheme) => { data: Data[]; layout: Partial<Layout> };
  height?: number;
  ariaLabel: string;
};

const DARK_QUERY = "(prefers-color-scheme: dark)";

function subscribeToColorScheme(onChange: () => void): () => void {
  const query = window.matchMedia(DARK_QUERY);
  query.addEventListener("change", onChange);
  return () => query.removeEventListener("change", onChange);
}

/** True when the system is in dark mode; updates live if the user switches. */
function usePrefersDark(): boolean {
  return useSyncExternalStore(
    subscribeToColorScheme,
    () => window.matchMedia(DARK_QUERY).matches,
    () => false, // on the server, assume light
  );
}

export default function PlotlyChart({ build, height = 420, ariaLabel }: PlotlyChartProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const prefersDark = usePrefersDark();

  useEffect(() => {
    const container = containerRef.current;
    if (!container) return;
    let cancelled = false;

    import("plotly.js-dist-min").then((Plotly) => {
      if (cancelled) return;
      const theme = prefersDark ? darkTheme : lightTheme;
      const { data, layout } = build(theme);

      const baseLayout: Partial<Layout> = {
        height,
        paper_bgcolor: theme.surface,
        plot_bgcolor: theme.surface,
        font: { family: "var(--font-geist-sans), system-ui, sans-serif", color: theme.textPrimary, size: 12 },
        margin: { l: 56, r: 24, t: 16, b: 48 },
        hoverlabel: { bgcolor: theme.surface, bordercolor: theme.grid, font: { color: theme.textPrimary } },
        legend: { orientation: "h", y: -0.18, font: { color: theme.textSecondary } },
      };
      const config: Partial<Config> = { responsive: true, displaylogo: false, modeBarButtonsToRemove: ["lasso2d", "select2d"] };

      Plotly.react(container, data, { ...baseLayout, ...layout }, config);
    });

    return () => {
      cancelled = true;
    };
  }, [build, height, prefersDark]);

  useEffect(() => {
    const container = containerRef.current;
    return () => {
      if (container) import("plotly.js-dist-min").then((Plotly) => Plotly.purge(container));
    };
  }, []);

  return <div ref={containerRef} role="img" aria-label={ariaLabel} style={{ minHeight: height }} className="w-full" />;
}
