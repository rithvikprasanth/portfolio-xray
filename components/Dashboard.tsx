"use client";

/**
 * The main page: fund picker and settings on the left, results in tabs.
 *
 * Clicking "Analyse" calls the three API endpoints in parallel. Each tab shows
 * its own loading state or error, so one failure doesn't hide the others.
 */

import { useEffect, useMemo, useState } from "react";
import {
  fetchFunds,
  fetchMetrics,
  fetchOptimization,
  fetchOverlap,
  type AnalysisSettings,
  type Fund,
  type MetricsResult,
  type OptimizeResult,
  type OverlapResult,
} from "@/lib/api";
import { buildChatContext, type ChatMessage } from "@/lib/chat";
import ChatTab from "./ChatTab";
import MetricsTab from "./MetricsTab";
import OptimizerTab from "./OptimizerTab";
import OverlapTab from "./OverlapTab";
import { Notice, Spinner } from "./ui";

const MIN_FUNDS = 2;
const MAX_FUNDS = 6;
const TABS = ["Overlap", "Metrics", "Optimiser", "Ask AI"] as const;
type Tab = (typeof TABS)[number];

type Loadable<T> = { status: "idle" } | { status: "loading" } | { status: "error"; message: string } | { status: "done"; data: T };

function useLoadable<T>() {
  return useState<Loadable<T>>({ status: "idle" });
}

async function load<T>(request: Promise<T>, setState: (state: Loadable<T>) => void) {
  setState({ status: "loading" });
  try {
    setState({ status: "done", data: await request });
  } catch (error) {
    setState({ status: "error", message: error instanceof Error ? error.message : "Something went wrong." });
  }
}

function TabContent<T>({ state, render, loadingLabel }: { state: Loadable<T>; render: (data: T) => React.ReactNode; loadingLabel: string }) {
  if (state.status === "idle") return <p className="py-10 text-sm text-ink-muted">Pick 2 to 6 funds and click Analyse.</p>;
  if (state.status === "loading") return <Spinner label={loadingLabel} />;
  if (state.status === "error") return <Notice tone="error">{state.message}</Notice>;
  return <>{render(state.data)}</>;
}

export default function Dashboard() {
  const [funds, setFunds] = useState<Fund[]>([]);
  const [fundsError, setFundsError] = useState<string | null>(null);
  const [selected, setSelected] = useState<string[]>([]);
  const [riskFreeRatePct, setRiskFreeRatePct] = useState(6.5);
  const [maxWeightPct, setMaxWeightPct] = useState(100);
  const [useCurrentAllocation, setUseCurrentAllocation] = useState(false);
  const [currentWeights, setCurrentWeights] = useState<Record<string, number>>({});
  const [activeTab, setActiveTab] = useState<Tab>("Overlap");

  const [overlap, setOverlap] = useLoadable<OverlapResult>();
  const [metrics, setMetrics] = useLoadable<MetricsResult>();
  const [optimization, setOptimization] = useLoadable<OptimizeResult>();
  // Kept here (not in ChatTab) so the conversation survives switching tabs.
  const [chatMessages, setChatMessages] = useState<ChatMessage[]>([]);

  useEffect(() => {
    fetchFunds()
      .then((response) => setFunds(response.funds))
      .catch((error: Error) => setFundsError(error.message));
  }, []);

  const fundsByCategory = useMemo(() => {
    const groups: Record<string, Fund[]> = {};
    for (const fund of funds) (groups[fund.category] ??= []).push(fund);
    return groups;
  }, [funds]);

  const weightTotal = selected.reduce((total, fund) => total + (currentWeights[fund] ?? 0), 0);
  const minimumCap = selected.length > 0 ? Math.ceil(100 / selected.length) : 0;

  const problems: string[] = [];
  if (selected.length < MIN_FUNDS) problems.push(`Select at least ${MIN_FUNDS} funds.`);
  if (useCurrentAllocation && Math.abs(weightTotal - 100) > 0.01) problems.push(`Your weights add up to ${weightTotal.toFixed(1)}%, not 100%.`);
  if (selected.length > 0 && maxWeightPct < minimumCap) problems.push(`With ${selected.length} funds, the cap must be at least ${minimumCap}%.`);

  function toggleFund(name: string) {
    setSelected((current) => {
      if (current.includes(name)) return current.filter((fund) => fund !== name);
      if (current.length >= MAX_FUNDS) return current;
      return [...current, name];
    });
  }

  function splitEvenly() {
    const share = Math.floor((100 / selected.length) * 10) / 10;
    const weights: Record<string, number> = {};
    selected.forEach((fund, index) => {
      weights[fund] = index === selected.length - 1 ? Math.round((100 - share * (selected.length - 1)) * 10) / 10 : share;
    });
    setCurrentWeights(weights);
  }

  function analyse() {
    const settings: AnalysisSettings = {
      funds: selected,
      riskFreeRatePct,
      maxWeightPct,
      currentWeightsPct: useCurrentAllocation ? selected.map((fund) => currentWeights[fund] ?? 0) : null,
    };
    load(fetchOverlap(settings), setOverlap);
    load(fetchMetrics(settings), setMetrics);
    load(fetchOptimization(settings), setOptimization);
  }

  const isLoading = [overlap, metrics, optimization].some((state) => state.status === "loading");

  // The chat's grounding context: a compact summary of whichever results have loaded.
  const chatContext = buildChatContext(
    overlap.status === "done" ? overlap.data : null,
    metrics.status === "done" ? metrics.data : null,
    optimization.status === "done" ? optimization.data : null,
  );

  return (
    <div className="mx-auto grid w-full max-w-7xl gap-6 px-4 py-6 lg:grid-cols-[320px_1fr] lg:px-8">
      {/* Settings */}
      <aside className="grid content-start gap-5">
        <div className="rounded-xl border border-line bg-surface p-4 shadow-sm">
          <h2 className="text-sm font-semibold text-ink">
            Funds <span className="font-normal text-ink-muted">({selected.length}/{MAX_FUNDS})</span>
          </h2>
          {fundsError && <div className="mt-3"><Notice tone="error">{fundsError}</Notice></div>}
          {!fundsError && funds.length === 0 && <Spinner label="Loading funds…" />}
          <div className="mt-3 grid gap-4">
            {Object.entries(fundsByCategory).map(([category, categoryFunds]) => (
              <fieldset key={category}>
                <legend className="mb-1 text-xs font-medium uppercase tracking-wide text-ink-muted">{category}</legend>
                <div className="grid gap-1">
                  {categoryFunds.map((fund) => {
                    const checked = selected.includes(fund.fund_name);
                    const disabled = !checked && selected.length >= MAX_FUNDS;
                    return (
                      <label
                        key={fund.fund_name}
                        className={`flex cursor-pointer items-center gap-2 rounded-md px-2 py-1.5 text-sm ${checked ? "bg-accent/10 text-ink" : "text-ink-muted hover:bg-line/40"} ${disabled ? "cursor-not-allowed opacity-50" : ""}`}
                      >
                        <input type="checkbox" checked={checked} disabled={disabled} onChange={() => toggleFund(fund.fund_name)} className="accent-[var(--accent)]" />
                        {fund.fund_name}
                      </label>
                    );
                  })}
                </div>
              </fieldset>
            ))}
          </div>
        </div>

        <div className="grid gap-4 rounded-xl border border-line bg-surface p-4 shadow-sm text-sm">
          <h2 className="font-semibold text-ink">Settings</h2>
          <label className="grid gap-1">
            <span className="text-ink-muted">Risk-free rate (% per year)</span>
            <input
              type="number" min={0} max={20} step={0.1} value={riskFreeRatePct}
              onChange={(event) => setRiskFreeRatePct(Number(event.target.value))}
              className="rounded-lg border border-line bg-surface px-3 py-2 text-ink"
            />
          </label>
          <label className="grid gap-1">
            <span className="text-ink-muted">Maximum weight per fund: <strong className="text-ink">{maxWeightPct}%</strong></span>
            <input type="range" min={10} max={100} step={5} value={maxWeightPct} onChange={(event) => setMaxWeightPct(Number(event.target.value))} className="accent-[var(--accent)]" />
          </label>
          <label className="flex items-center gap-2">
            <input type="checkbox" checked={useCurrentAllocation} onChange={(event) => setUseCurrentAllocation(event.target.checked)} className="accent-[var(--accent)]" />
            <span className="text-ink">Compare with my current allocation</span>
          </label>
          {useCurrentAllocation && (
            <div className="grid gap-2">
              {selected.length === 0 && <p className="text-xs text-ink-muted">Select funds first.</p>}
              {selected.map((fund) => (
                <label key={fund} className="flex items-center justify-between gap-2">
                  <span className="truncate text-ink-muted">{fund}</span>
                  <span className="flex items-center gap-1">
                    <input
                      type="number" min={0} max={100} step={1}
                      value={currentWeights[fund] ?? 0}
                      onChange={(event) => setCurrentWeights({ ...currentWeights, [fund]: Number(event.target.value) })}
                      className="w-20 rounded-lg border border-line bg-surface px-2 py-1 text-right text-ink"
                    />
                    %
                  </span>
                </label>
              ))}
              {selected.length > 0 && (
                <div className="flex items-center justify-between text-xs">
                  <span className={Math.abs(weightTotal - 100) > 0.01 ? "text-red-600 dark:text-red-400" : "text-ink-muted"}>Total: {weightTotal.toFixed(1)}%</span>
                  <button type="button" onClick={splitEvenly} className="text-accent hover:underline">Split evenly</button>
                </div>
              )}
            </div>
          )}
        </div>

        <button
          type="button"
          onClick={analyse}
          disabled={problems.length > 0 || isLoading}
          className="rounded-xl bg-accent px-4 py-3 text-sm font-semibold text-white shadow-sm transition hover:opacity-90 disabled:cursor-not-allowed disabled:opacity-50"
        >
          {isLoading ? "Analysing…" : "Analyse"}
        </button>
        {problems.length > 0 && selected.length > 0 && (
          <ul className="-mt-2 grid gap-1 text-xs text-ink-muted">{problems.map((problem) => <li key={problem}>{problem}</li>)}</ul>
        )}
      </aside>

      {/* Results */}
      <main className="min-w-0">
        <div role="tablist" aria-label="Results" className="mb-5 flex gap-1 overflow-x-auto border-b border-line">
          {TABS.map((tab) => (
            <button
              key={tab}
              role="tab"
              type="button"
              aria-selected={activeTab === tab}
              onClick={() => setActiveTab(tab)}
              className={`-mb-px whitespace-nowrap border-b-2 px-4 py-2 text-sm font-medium ${activeTab === tab ? "border-accent text-ink" : "border-transparent text-ink-muted hover:text-ink"}`}
            >
              {tab}
            </button>
          ))}
        </div>

        <div role="tabpanel">
          {activeTab === "Overlap" && <TabContent state={overlap} loadingLabel="Comparing holdings…" render={(data) => <OverlapTab result={data} />} />}
          {activeTab === "Metrics" && <TabContent state={metrics} loadingLabel="Fetching NAV history and calculating metrics…" render={(data) => <MetricsTab result={data} />} />}
          {activeTab === "Optimiser" && <TabContent state={optimization} loadingLabel="Running 10,000 simulations and the optimiser…" render={(data) => <OptimizerTab result={data} />} />}
          {activeTab === "Ask AI" && <ChatTab context={chatContext} messages={chatMessages} setMessages={setChatMessages} />}
        </div>
      </main>
    </div>
  );
}
