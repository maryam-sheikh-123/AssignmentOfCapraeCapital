import { FiSliders } from "react-icons/fi";
import type { ScoringWeights } from "@/lib/types";

interface ScoringPanelProps {
  weights: ScoringWeights;
  onChange: (next: ScoringWeights) => void;
  onApply: () => void;
  busy: boolean;
}

const SLIDERS: Array<{ key: keyof ScoringWeights; label: string; hint: string }> = [
  { key: "verification", label: "Website and MX Verification", hint: "Live HTTPS and valid email server" },
  { key: "icp_fit", label: "Company Size and ICP Fit", hint: "B2B target, employee count, revenue" },
  { key: "transformation_upside", label: "Modernization Upside", hint: "Established firm with legacy web stack" },
  { key: "growth_contact", label: "Contacts and Hiring Signals", hint: "Decision-maker email and open jobs" },
];

export function ScoringPanel({ weights, onChange, onApply, busy }: ScoringPanelProps) {
  const total =
    weights.verification +
    weights.icp_fit +
    weights.transformation_upside +
    weights.growth_contact;

  return (
    <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 pb-4">
        <div className="flex items-center gap-2.5">
          <div className="rounded-lg bg-indigo-50 p-2 text-indigo-600">
            <FiSliders className="h-4 w-4" />
          </div>
          <div>
            <h2 className="text-sm font-semibold text-slate-900">
              Lead Scoring Rules
            </h2>
            <p className="text-xs text-slate-500">
              Customize how leads are ranked out of 100 (weights normalize automatically from total {total}).
            </p>
          </div>
        </div>
        <button
          onClick={onApply}
          disabled={busy}
          className="rounded-lg bg-indigo-600 px-4 py-2 text-xs font-semibold text-white shadow-sm transition hover:bg-indigo-700 disabled:opacity-50"
        >
          {busy ? "Recalculating..." : "Apply Weights and Re-Rank"}
        </button>
      </div>

      <div className="mt-5 grid grid-cols-1 gap-4 sm:grid-cols-2">
        {SLIDERS.map((s) => (
          <div key={s.key} className="rounded-xl border border-slate-200 bg-slate-50/70 p-4">
            <div className="flex items-center justify-between text-xs">
              <span className="font-semibold text-slate-800">{s.label}</span>
              <span className="rounded-md bg-indigo-50 px-2 py-0.5 font-mono font-semibold text-indigo-700">
                {weights[s.key]}%
              </span>
            </div>
            <input
              type="range"
              min={0}
              max={100}
              value={weights[s.key]}
              onChange={(e) => onChange({ ...weights, [s.key]: Number(e.target.value) })}
              className="mt-3 h-1.5 w-full cursor-pointer accent-indigo-600"
            />
            <p className="mt-2 text-xs text-slate-500">{s.hint}</p>
          </div>
        ))}
      </div>
    </div>
  );
}
