import { FiCheckCircle, FiFlag, FiLayers, FiMail } from "react-icons/fi";
import type { Stats } from "@/lib/types";

export function KpiCards({ stats }: { stats: Stats | null }) {
  const cards = [
    {
      label: "Unique Leads",
      value: stats?.total_unique_leads ?? 0,
      sub: stats ? `From ${stats.total_raw_records} raw rows` : "Loading",
      icon: FiLayers,
      tone: "text-indigo-600 bg-indigo-50 border-indigo-100",
    },
    {
      label: "Duplicates Merged",
      value: stats?.duplicates_merged ?? 0,
      sub: "Saved enrichment credits",
      icon: FiCheckCircle,
      tone: "text-emerald-600 bg-emerald-50 border-emerald-100",
    },
    {
      label: "MX Email Verified",
      value: stats?.mx_verified_count ?? 0,
      sub: `${stats?.direct_email_count ?? 0} direct contacts, ${stats?.unreachable_count ?? 0} dead sites`,
      icon: FiMail,
      tone: "text-sky-600 bg-sky-50 border-sky-100",
    },
    {
      label: "High Priority Leads",
      value: stats?.high_priority_count ?? 0,
      sub: `Average score ${stats?.avg_score ?? 0} out of 100`,
      icon: FiFlag,
      tone: "text-amber-600 bg-amber-50 border-amber-100",
    },
  ];

  return (
    <div className="grid grid-cols-1 gap-3.5 sm:grid-cols-2 xl:grid-cols-4">
      {cards.map((card) => {
        const Icon = card.icon;
        return (
          <div
            key={card.label}
            className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm transition hover:border-slate-300"
          >
            <div className="flex items-center justify-between">
              <span className="text-xs font-medium text-slate-500">{card.label}</span>
              <span className={`rounded-lg border p-2 ${card.tone}`}>
                <Icon className="h-4 w-4" />
              </span>
            </div>
            <div className="mt-2 text-2xl font-bold tracking-tight text-slate-900">
              {card.value}
            </div>
            <p className="mt-1 text-xs text-slate-500">{card.sub}</p>
          </div>
        );
      })}
    </div>
  );
}
