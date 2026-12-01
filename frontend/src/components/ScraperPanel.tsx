import { useRef, useState } from "react";
import { FiDatabase, FiGlobe, FiMapPin, FiPlus, FiSearch, FiUpload } from "react-icons/fi";

interface ScraperPanelProps {
  busy: string | null;
  onDiscover: (industry: string, location: string) => Promise<void>;
  onAddDomain: (domain: string, industry?: string) => Promise<void>;
  onUploadCsv: (file: File) => Promise<void>;
  onReloadSample: () => Promise<void>;
}

const PRESETS = [
  { industry: "Dentist", location: "Chicago, IL" },
  { industry: "Accounting", location: "Pittsburgh, PA" },
  { industry: "Coffee", location: "Austin, TX" },
];

export function ScraperPanel({
  busy,
  onDiscover,
  onAddDomain,
  onUploadCsv,
  onReloadSample,
}: ScraperPanelProps) {
  const [industry, setIndustry] = useState("Dentist");
  const [location, setLocation] = useState("Chicago, IL");
  const [domainInput, setDomainInput] = useState("");
  const [domainIndustry, setDomainIndustry] = useState("");
  const fileRef = useRef<HTMLInputElement>(null);

  return (
    <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
      {/* Live Business Discovery */}
      <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm lg:col-span-7">
        <div className="flex items-center gap-2.5">
          <div className="rounded-lg bg-indigo-50 p-2 text-indigo-600">
            <FiSearch className="h-4 w-4" />
          </div>
          <div>
            <h2 className="text-sm font-semibold text-slate-900">
              Live Business Scraper (OpenStreetMap)
            </h2>
            <p className="text-xs text-slate-500">
              Searches real businesses online by industry and city, removes duplicates, and verifies their websites.
            </p>
          </div>
        </div>

        <form
          onSubmit={(e) => {
            e.preventDefault();
            if (industry.trim() && location.trim()) {
              onDiscover(industry.trim(), location.trim());
            }
          }}
          className="mt-5 grid grid-cols-1 gap-3 sm:grid-cols-12"
        >
          <div className="sm:col-span-5">
            <label className="block text-xs font-medium text-slate-600">
              Industry or Business Type
            </label>
            <input
              type="text"
              value={industry}
              onChange={(e) => setIndustry(e.target.value)}
              placeholder="e.g. Dentist, Accounting, HVAC"
              className="mt-1.5 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs text-slate-900 placeholder:text-slate-400 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-100"
            />
          </div>
          <div className="sm:col-span-5">
            <label className="block text-xs font-medium text-slate-600">
              City or Region
            </label>
            <div className="relative mt-1.5">
              <FiMapPin className="pointer-events-none absolute left-3 top-2.5 h-3.5 w-3.5 text-slate-400" />
              <input
                type="text"
                value={location}
                onChange={(e) => setLocation(e.target.value)}
                placeholder="e.g. Chicago, IL"
                className="w-full rounded-lg border border-slate-300 bg-white py-2 pl-8 pr-3 text-xs text-slate-900 placeholder:text-slate-400 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-100"
              />
            </div>
          </div>
          <div className="flex items-end sm:col-span-2">
            <button
              type="submit"
              disabled={busy !== null}
              className="w-full rounded-lg bg-indigo-600 px-3 py-2 text-xs font-semibold text-white shadow-sm hover:bg-indigo-700 disabled:opacity-50"
            >
              {busy === "discover" ? "Scraping..." : "Scrape"}
            </button>
          </div>
        </form>

        <div className="mt-4 flex flex-wrap items-center gap-2 text-xs text-slate-500">
          <span>Try preset search:</span>
          {PRESETS.map((p) => (
            <button
              key={`${p.industry}-${p.location}`}
              type="button"
              onClick={() => {
                setIndustry(p.industry);
                setLocation(p.location);
              }}
              className="rounded-md border border-slate-200 bg-slate-50 px-2.5 py-1 text-xs font-medium text-slate-700 hover:border-indigo-300 hover:bg-indigo-50 hover:text-indigo-700"
            >
              {p.industry} in {p.location}
            </button>
          ))}
        </div>
      </div>

      {/* Single Domain + CSV Upload */}
      <div className="space-y-4 lg:col-span-5">
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="flex items-center gap-2">
            <FiGlobe className="h-4 w-4 text-indigo-600" />
            <h2 className="text-sm font-semibold text-slate-900">Check Single Company Website</h2>
          </div>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              if (domainInput.trim()) {
                onAddDomain(domainInput.trim(), domainIndustry.trim() || undefined);
                setDomainInput("");
                setDomainIndustry("");
              }
            }}
            className="mt-3 space-y-2.5"
          >
            <div className="flex gap-2">
              <input
                type="text"
                value={domainInput}
                onChange={(e) => setDomainInput(e.target.value)}
                placeholder="e.g. locustec.com or stripe.com"
                className="flex-1 rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs text-slate-900 placeholder:text-slate-400 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-100"
              />
              <button
                type="submit"
                disabled={busy !== null}
                className="inline-flex items-center gap-1 rounded-lg bg-indigo-600 px-3 py-2 text-xs font-semibold text-white hover:bg-indigo-700 disabled:opacity-50"
              >
                <FiPlus className="h-3.5 w-3.5" />
                {busy === "add-domain" ? "Checking..." : "Verify"}
              </button>
            </div>
            <input
              type="text"
              value={domainIndustry}
              onChange={(e) => setDomainIndustry(e.target.value)}
              placeholder="Optional industry (e.g. Software Development)"
              className="w-full rounded-lg border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs text-slate-700 placeholder:text-slate-400 focus:border-indigo-500 focus:bg-white focus:outline-none"
            />
          </form>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="flex items-center gap-2">
            <FiUpload className="h-4 w-4 text-emerald-600" />
            <h2 className="text-sm font-semibold text-slate-900">Import CSV and Merge Duplicates</h2>
          </div>
          <p className="mt-1 text-xs text-slate-500">
            Upload any CSV export from SaaSquatch, Apollo, or Growjo to merge duplicate company rows and clean missing fields.
          </p>
          <input
            ref={fileRef}
            type="file"
            accept=".csv"
            onChange={(e) => {
              const file = e.target.files?.[0];
              if (file) onUploadCsv(file);
              e.target.value = "";
            }}
            className="hidden"
          />
          <div className="mt-3 flex flex-wrap gap-2">
            <button
              type="button"
              onClick={() => fileRef.current?.click()}
              disabled={busy !== null}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-50"
            >
              <FiUpload className="h-3.5 w-3.5 text-indigo-600" />
              Upload CSV File
            </button>
            <button
              type="button"
              onClick={onReloadSample}
              disabled={busy !== null}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-50"
            >
              <FiDatabase className="h-3.5 w-3.5 text-emerald-600" />
              Reload Sample CSV
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
