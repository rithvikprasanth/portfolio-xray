import Dashboard from "@/components/Dashboard";

export default function Home() {
  return (
    <div className="flex min-h-screen flex-col">
      <header className="border-b border-line bg-surface">
        <div className="mx-auto w-full max-w-7xl px-4 py-5 lg:px-8">
          <h1 className="text-xl font-semibold tracking-tight text-ink sm:text-2xl">Portfolio X-Ray</h1>
          <p className="mt-1 max-w-3xl text-sm text-ink-muted">
            See how much your mutual funds overlap, compare their historical risk and return, and find the allocation
            that would have balanced the two best.
          </p>
        </div>
      </header>

      <div className="mx-auto w-full max-w-7xl px-4 pt-5 lg:px-8">
        <div className="rounded-lg border border-amber-500/40 bg-amber-500/10 px-4 py-3 text-sm text-ink">
          <strong>Sample data.</strong> Fund holdings are illustrative, not official AMC disclosures. NAV history is
          live from mfapi.in.
        </div>
      </div>

      <Dashboard />

      <footer className="mt-auto border-t border-line">
        <div className="mx-auto w-full max-w-7xl px-4 py-5 text-xs text-ink-muted lg:px-8">
          Educational tool only, not financial advice. All results use historical data, and past performance does not
          guarantee future results.
        </div>
      </footer>
    </div>
  );
}
