/**
 * Chart colours, chosen by the job each colour does:
 * - categorical (identity): fixed slot order, never cycled
 * - sequential (magnitude): one hue, light -> dark
 * Light and dark values are separate, selected steps of the same hues.
 */

export type ChartTheme = {
  surface: string;
  textPrimary: string;
  textSecondary: string;
  grid: string;
  series: string[]; // categorical slots in fixed order
  sequential: [number, string][]; // Plotly colourscale
};

export const lightTheme: ChartTheme = {
  surface: "#ffffff",
  textPrimary: "#191919",
  textSecondary: "#666666",
  grid: "#e6e6e6",
  series: ["#257de0", "#f47230", "#00b894"],
  sequential: [
    [0, "#cce3fd"],
    [0.25, "#84b9f3"],
    [0.5, "#338ced"],
    [0.75, "#1b64be"],
    [1, "#0e3d7e"],
  ],
};

export const darkTheme: ChartTheme = {
  surface: "#191919",
  textPrimary: "#efefef",
  textSecondary: "#9c9c9c",
  grid: "#2e2e2e",
  series: ["#338ced", "#e76624", "#00a888"],
  sequential: [
    [0, "#0e3d7e"],
    [0.25, "#1757ac"],
    [0.5, "#257de0"],
    [0.75, "#6aabf1"],
    [1, "#cce3fd"],
  ],
};

/**
 * In-cell labels for a heatmap, with dark text on light cells and light text
 * on dark cells so every value stays readable in both themes.
 */
export function heatmapLabels(
  matrix: (number | null)[][],
  labels: string[],
  range: [number, number],
  theme: ChartTheme,
  format: (value: number) => string,
) {
  const [low, high] = range;
  const lightCellsAreLow = theme === lightTheme; // light theme: low = light; dark theme: low = dark
  const annotations = [];
  for (let row = 0; row < matrix.length; row++) {
    for (let column = 0; column < matrix[row].length; column++) {
      const value = matrix[row][column];
      if (value === null) continue;
      const position = (value - low) / (high - low);
      const cellIsLight = lightCellsAreLow ? position < 0.5 : position >= 0.5;
      annotations.push({
        x: labels[column],
        y: labels[row],
        text: format(value),
        showarrow: false,
        font: { color: cellIsLight ? "#191919" : "#ffffff", size: 12 },
      });
    }
  }
  return annotations;
}
