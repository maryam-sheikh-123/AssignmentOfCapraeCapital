import type { Lead, Stats } from "@/lib/types";

export function AnalyticsCharts({ leads, stats }: { leads: Lead[]; stats: Stats | null }) {
  const industryCounts = new Map<string, number>();
  for (const lead of leads) {
    const key = lead.industry || "Other";
    industryCounts.set(key, (industryCounts.get(key) ?? 0) + 1);
  }
  const topIndustries = Array.from(industryCounts.entries())
    .sort((a, b) => b[1] - a[1])
    .slice(0, 4);
  const maxInd = Math.max(1, ...topIndustries.map(([, c]) => c));

  const total = Math.max(1, leads.length);
  const verifiedCount = leads.filter((l) => l.verification_status === "verified").length;
  const protectedCount = leads.filter((l) => l.verification_status === "protected").length;
  const unreachableCount = leads.filter((l) => l.verification_status === "unreachable").length;
  const pendingCount = leads.filter((l) => l.verification_status === "pending").length;

  const tierA = leads.filter((l) => l.tier === "A").length;
  const tierB = leads.filter((l) => l.tier === "B").length;
  const tierC = leads.filter((l) => l.tier === "C").length;

  return (
    <div className="grid grid-cols-1 gap-3.5 lg:grid-cols-3">
      {/* Industry Breakdown */}
      <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
        <div className="flex items-center justify-between">
          <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-600">
            Industries
          </h3>
          <span className="text-xs text-slate-400">{leads.length} companies</span>
        </div>
        <div className="mt-3.5 space-y-3">
          {topIndustries.length === 0 ? (
            <p className="text-xs text-slate-400">No leads match current filter.</p>
          ) : (
            topIndustries.map(([name, count]) => (
              <div key={name}>
                <div className="flex justify-between text-xs">
                  <span className="truncate pr-2 font-medium text-slate-700">{name}</span>
                  <span className="font-mono text-slate-500">{count}</span>
                </div>
                <div className="mt-1.5 h-2 overflow-hidden rounded-full bg-slate-100">
                  <div
                    className="h-full rounded-full bg-indigo-500"
                    style={{ width: `${Math.round((count / maxInd) * 100)}%` }}
                  />
                </div>
              </div>
            ))
          )}
        </div>
      </div>

      {/* Verification Health */}
      <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
        <div className="flex items-center justify-between">
          <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-600">
            Verification Status
          </h3>
          <span className="text-xs text-slate-400">Cache hits: {stats?.cache_hits ?? 0}</span>
        </div>
        <div className="mt-3.5 flex h-2.5 overflow-hidden rounded-full bg-slate-100">
          <div className="bg-emerald-500" style={{ width: `${(verifiedCount / total) * 100}%` }} />
          <div className="bg-amber-400" style={{ width: `${(protectedCount / total) * 100}%` }} />
          <div className="bg-rose-500" style={{ width: `${(unreachableCount / total) * 100}%` }} />
          <div className="bg-slate-300" style={{ width: `${(pendingCount / total) * 100}%` }} />
        </div>
        <div className="mt-4 grid grid-cols-2 gap-2 text-xs">
          <div className="flex items-center justify-between rounded-lg border border-slate-100 bg-slate-50 px-2.5 py-2">
            <span className="flex items-center gap-1.5 text-slate-600">
              <span className="h-2 w-2 rounded-full bg-emerald-500" />
              Live Verified
            </span>
            <span className="font-semibold text-slate-900">{verifiedCount}</span>
          </div>
          <div className="flex items-center justify-between rounded-lg border border-slate-100 bg-slate-50 px-2.5 py-2">
            <span className="flex items-center gap-1.5 text-slate-600">
              <span className="h-2 w-2 rounded-full bg-amber-400" />
              Protected
            </span>
            <span className="font-semibold text-slate-900">{protectedCount}</span>
          </div>
          <div className="flex items-center justify-between rounded-lg border border-slate-100 bg-slate-50 px-2.5 py-2">
            <span className="flex items-center gap-1.5 text-slate-600">
              <span className="h-2 w-2 rounded-full bg-rose-500" />
              Unreachable
            </span>
            <span className="font-semibold text-slate-900">{unreachableCount}</span>
          </div>
          <div className="flex items-center justify-between rounded-lg border border-slate-100 bg-slate-50 px-2.5 py-2">
            <span className="flex items-center gap-1.5 text-slate-600">
              <span className="h-2 w-2 rounded-full bg-slate-400" />
              Pending
            </span>
            <span className="font-semibold text-slate-900">{pendingCount}</span>
          </div>
        </div>
      </div>

      {/* Priority Tiers */}
      <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
        <div className="flex items-center justify-between">
          <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-600">
            Priority Breakdown
          </h3>
          <span className="text-xs text-slate-400">Score out of 100</span>
        </div>
        <div className="mt-3.5 space-y-3">
          {[
            { label: "High Priority (75 to 100)", count: tierA, color: "bg-emerald-500" },
            { label: "Medium Priority (52 to 74)", count: tierB, color: "bg-amber-400" },
            { label: "Low Priority (Under 52)", count: tierC, color: "bg-slate-400" },
          ].map((row) => (
            <div key={row.label}>
              <div className="flex justify-between text-xs">
                <span className="font-medium text-slate-700">{row.label}</span>
                <span className="font-mono text-slate-600">{row.count}</span>
              </div>
              <div className="mt-1.5 h-2 overflow-hidden rounded-full bg-slate-100">
                <div
                  className={`h-full rounded-full ${row.color}`}
                  style={{ width: `${Math.round((row.count / total) * 100)}%` }}
                />
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
