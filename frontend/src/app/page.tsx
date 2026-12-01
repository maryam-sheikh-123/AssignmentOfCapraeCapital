"use client";

import { useCallback, useEffect, useState } from "react";
import {
  FiAlertCircle,
  FiCheckCircle,
  FiDownload,
  FiFlag,
  FiLayout,
  FiMail,
  FiRefreshCw,
  FiSearch,
  FiSliders,
  FiTrash2,
} from "react-icons/fi";
import { AnalyticsCharts } from "@/components/AnalyticsCharts";
import { KpiCards } from "@/components/KpiCards";
import { LeadDrawer } from "@/components/LeadDrawer";
import { ScoringPanel } from "@/components/ScoringPanel";
import { ScraperPanel } from "@/components/ScraperPanel";
import {
  addAndVerifyDomain,
  clearLeads,
  discoverLiveBusinesses,
  enrichLeads,
  fetchLeads,
  fetchStats,
  importSampleDataset,
  rescoreLeads,
  uploadCsvFile,
} from "@/lib/api";
import type { Lead, ScoringWeights, Stats } from "@/lib/types";

const DEFAULT_WEIGHTS: ScoringWeights = {
  verification: 30,
  icp_fit: 25,
  transformation_upside: 25,
  growth_contact: 20,
};

type ActiveTab = "overview" | "scraper" | "scoring";

export default function HomePage() {
  const [activeTab, setActiveTab] = useState<ActiveTab>("overview");
  const [leads, setLeads] = useState<Lead[]>([]);
  const [stats, setStats] = useState<Stats | null>(null);
  const [selectedLead, setSelectedLead] = useState<Lead | null>(null);
  const [weights, setWeights] = useState<ScoringWeights>(DEFAULT_WEIGHTS);

  const [search, setSearch] = useState("");
  const [tierFilter, setTierFilter] = useState("ALL");
  const [mxOnly, setMxOnly] = useState(false);

  const [banner, setBanner] = useState<string | null>(null);
  const [busy, setBusy] = useState<string | null>(null);

  const refreshData = useCallback(async () => {
    const [leadList, kpis] = await Promise.all([
      fetchLeads({
        search,
        tier: tierFilter,
        verifiedMxOnly: mxOnly,
      }),
      fetchStats(),
    ]);
    setLeads(leadList);
    setStats(kpis);
    setSelectedLead((prev) => (prev ? leadList.find((l) => l.id === prev.id) ?? null : null));
  }, [search, tierFilter, mxOnly]);

  useEffect(() => {
    refreshData().catch((err) => setBanner(err instanceof Error ? err.message : "Failed to load data"));
  }, [refreshData]);

  const handleReloadSample = async () => {
    setBusy("sample");
    try {
      const summary = await importSampleDataset();
      setBanner(
        `Loaded ${summary.raw_rows} rows and merged ${summary.duplicates_merged} duplicates into ${summary.unique_leads_after_dedup} unique leads.`
      );
      await refreshData();
      setActiveTab("overview");
    } catch (err) {
      setBanner(err instanceof Error ? err.message : "Sample import failed");
    } finally {
      setBusy(null);
    }
  };

  const handleUploadCsv = async (file: File) => {
    setBusy("upload");
    try {
      const summary = await uploadCsvFile(file);
      setBanner(
        `Uploaded ${file.name}: ${summary.raw_rows} rows processed, ${summary.duplicates_merged} duplicates merged.`
      );
      await refreshData();
      setActiveTab("overview");
    } catch (err) {
      setBanner(err instanceof Error ? err.message : "CSV upload failed");
    } finally {
      setBusy(null);
    }
  };

  const handleDiscover = async (industry: string, location: string) => {
    setBusy("discover");
    try {
      const res = await discoverLiveBusinesses(industry, location, 8);
      setBanner(
        `Found ${res.discovered_count} businesses for "${res.query}" (${res.created_count} added, ${res.duplicates_merged} duplicates merged).`
      );
      await refreshData();
      setActiveTab("overview");
    } catch (err) {
      setBanner(err instanceof Error ? err.message : "Live discovery failed");
    } finally {
      setBusy(null);
    }
  };

  const handleAddDomain = async (domainOrUrl: string, industry?: string) => {
    setBusy("add-domain");
    try {
      const created = await addAndVerifyDomain(domainOrUrl, industry);
      setBanner(`Verified ${created.domain} live with score ${created.score} (Tier ${created.tier}).`);
      await refreshData();
      setActiveTab("overview");
      setSelectedLead(created);
    } catch (err) {
      setBanner(err instanceof Error ? err.message : "Domain check failed");
    } finally {
      setBusy(null);
    }
  };

  const handleVerifyAll = async () => {
    setBusy("verify");
    try {
      const res = await enrichLeads();
      setBanner(
        `Verified ${res.processed} websites live: ${res.verified_live} reachable, ${res.unreachable} unreachable, ${res.cache_hits} from cache.`
      );
      await refreshData();
    } catch (err) {
      setBanner(err instanceof Error ? err.message : "Verification failed");
    } finally {
      setBusy(null);
    }
  };

  const handleVerifyOne = async (id: number) => {
    setBusy(`verify-${id}`);
    try {
      await enrichLeads([id], true);
      await refreshData();
    } finally {
      setBusy(null);
    }
  };

  const handleRescore = async () => {
    setBusy("rescore");
    try {
      await rescoreLeads(weights);
      setBanner("Updated scoring weights and re-ranked leads.");
      await refreshData();
      setActiveTab("overview");
    } finally {
      setBusy(null);
    }
  };

  const handleClear = async () => {
    setBusy("clear");
    try {
      await clearLeads();
      setSelectedLead(null);
      setBanner("Cleared workspace leads and cache.");
      await refreshData();
    } finally {
      setBusy(null);
    }
  };

  const navItems = [
    { id: "overview" as const, label: "Leads Pipeline", icon: FiLayout },
    { id: "scraper" as const, label: "Live Scraper", icon: FiSearch },
    { id: "scoring" as const, label: "Scoring Rules", icon: FiSliders },
  ];

  const pageTitle =
    activeTab === "overview"
      ? "Leads Pipeline"
      : activeTab === "scraper"
      ? "Live Scraper"
      : "Scoring Rules";

  return (
    <div className="flex min-h-screen bg-[#f7f8fa] text-slate-800">
      {/* ClickUp-Style Left Sidebar */}
      <aside className="hidden w-60 flex-shrink-0 flex-col justify-between border-r border-slate-200 bg-[#fbfcfd] p-4 md:flex">
        <div>
          <div className="flex items-center gap-2.5 px-2 py-1.5">
            <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-indigo-600 text-xs font-bold text-white shadow-sm">
              SQ
            </div>
            <div>
              <div className="text-sm font-bold text-slate-900">SaaSquatch Leads</div>
              <div className="text-[11px] text-slate-500">SmartVerify Workspace</div>
            </div>
          </div>

          <div className="mt-6 space-y-1">
            <div className="px-2 pb-1 text-[11px] font-semibold uppercase tracking-wider text-slate-400">
              Workspace
            </div>
            {navItems.map((item) => {
              const Icon = item.icon;
              const active = activeTab === item.id;
              return (
                <button
                  key={item.id}
                  onClick={() => setActiveTab(item.id)}
                  className={`flex w-full items-center gap-2.5 rounded-lg px-3 py-2 text-xs font-medium transition ${
                    active
                      ? "bg-indigo-50 text-indigo-700"
                      : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"
                  }`}
                >
                  <Icon className={`h-4 w-4 ${active ? "text-indigo-600" : "text-slate-400"}`} />
                  {item.label}
                </button>
              );
            })}
          </div>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-3.5 shadow-sm">
          <div className="text-xs font-semibold text-slate-800">Pipeline Summary</div>
          <div className="mt-2 space-y-1.5 text-xs text-slate-500">
            <div className="flex justify-between">
              <span>Unique Leads</span>
              <span className="font-semibold text-slate-900">{stats?.total_unique_leads ?? 0}</span>
            </div>
            <div className="flex justify-between">
              <span>Duplicates Merged</span>
              <span className="font-semibold text-emerald-600">{stats?.duplicates_merged ?? 0}</span>
            </div>
            <div className="flex justify-between">
              <span>MX Verified</span>
              <span className="font-semibold text-indigo-600">{stats?.mx_verified_count ?? 0}</span>
            </div>
          </div>
          <button
            onClick={handleVerifyAll}
            disabled={busy !== null || leads.length === 0}
            className="mt-3 flex w-full items-center justify-center gap-1.5 rounded-lg bg-indigo-600 px-3 py-2 text-xs font-semibold text-white hover:bg-indigo-700 disabled:opacity-50"
          >
            <FiRefreshCw className={`h-3.5 w-3.5 ${busy === "verify" ? "animate-spin" : ""}`} />
            {busy === "verify" ? "Verifying..." : "Verify All Live"}
          </button>
        </div>
      </aside>

      {/* Main White Workspace */}
      <div className="flex flex-1 flex-col min-w-0">
        {/* Top White Toolbar */}
        <header className="sticky top-0 z-20 flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 bg-white px-5 py-3.5">
          <div className="flex items-center gap-3">
            <h1 className="text-base font-bold text-slate-900">{pageTitle}</h1>
            <div className="flex items-center gap-1 rounded-lg bg-slate-100 p-0.5 md:hidden">
              {navItems.map((item) => (
                <button
                  key={item.id}
                  onClick={() => setActiveTab(item.id)}
                  className={`rounded-md px-2.5 py-1 text-xs font-medium ${
                    activeTab === item.id ? "bg-white text-indigo-700 shadow-sm" : "text-slate-600"
                  }`}
                >
                  {item.label}
                </button>
              ))}
            </div>
          </div>

          <div className="flex items-center gap-2">
            <button
              onClick={handleVerifyAll}
              disabled={busy !== null || leads.length === 0}
              className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3.5 py-2 text-xs font-semibold text-white shadow-sm hover:bg-indigo-700 disabled:opacity-50"
            >
              <FiRefreshCw className={`h-3.5 w-3.5 ${busy === "verify" ? "animate-spin" : ""}`} />
              {busy === "verify" ? "Verifying Live..." : "Verify All Live"}
            </button>

            <a
              href={`/api/leads/export${mxOnly ? "?verified_mx_only=true" : ""}`}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50"
            >
              <FiDownload className="h-3.5 w-3.5 text-slate-500" />
              Export CSV
            </a>

            {leads.length > 0 && (
              <button
                onClick={handleClear}
                disabled={busy !== null}
                title="Clear all leads"
                className="rounded-lg border border-slate-200 bg-white p-2 text-slate-400 hover:border-rose-200 hover:text-rose-600"
              >
                <FiTrash2 className="h-3.5 w-3.5" />
              </button>
            )}
          </div>
        </header>

        {/* Main Scroll Content */}
        <main className="mx-auto w-full max-w-7xl space-y-5 p-5">
          {banner && (
            <div className="flex items-center justify-between rounded-lg border border-indigo-200 bg-indigo-50 px-4 py-2.5 text-xs font-medium text-indigo-800">
              <span>{banner}</span>
              <button onClick={() => setBanner(null)} className="text-indigo-600 hover:text-indigo-900">
                Dismiss
              </button>
            </div>
          )}

          <KpiCards stats={stats} />

          {activeTab === "scraper" && (
            <ScraperPanel
              busy={busy}
              onDiscover={handleDiscover}
              onAddDomain={handleAddDomain}
              onUploadCsv={handleUploadCsv}
              onReloadSample={handleReloadSample}
            />
          )}

          {activeTab === "scoring" && (
            <ScoringPanel
              weights={weights}
              onChange={setWeights}
              onApply={handleRescore}
              busy={busy === "rescore"}
            />
          )}

          {activeTab === "overview" && (
            <>
              <AnalyticsCharts leads={leads} stats={stats} />

              {/* Filter Bar */}
              <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 bg-white px-4 py-3 shadow-sm">
                <div className="flex flex-1 items-center gap-2 rounded-lg border border-slate-200 bg-slate-50 px-3 py-1.5 sm:max-w-sm">
                  <FiSearch className="h-3.5 w-3.5 text-slate-400" />
                  <input
                    type="text"
                    placeholder="Search company, domain, owner, city..."
                    value={search}
                    onChange={(e) => setSearch(e.target.value)}
                    className="w-full bg-transparent text-xs text-slate-900 placeholder:text-slate-400 focus:outline-none"
                  />
                </div>

                <div className="flex flex-wrap items-center gap-2">
                  {(["ALL", "A", "B", "C"] as const).map((tier) => (
                    <button
                      key={tier}
                      onClick={() => setTierFilter(tier)}
                      className={`rounded-md px-2.5 py-1 text-xs font-medium transition ${
                        tierFilter === tier
                          ? "bg-indigo-600 text-white"
                          : "bg-slate-100 text-slate-600 hover:bg-slate-200"
                      }`}
                    >
                      {tier === "ALL" ? "All Priorities" : `Tier ${tier}`}
                    </button>
                  ))}

                  <label className="ml-2 inline-flex cursor-pointer items-center gap-1.5 rounded-md border border-slate-200 bg-slate-50 px-2.5 py-1 text-xs font-medium text-slate-700">
                    <input
                      type="checkbox"
                      checked={mxOnly}
                      onChange={(e) => setMxOnly(e.target.checked)}
                      className="accent-indigo-600"
                    />
                    MX Verified Only
                  </label>
                </div>
              </div>

              {/* Clean ClickUp-Style Table */}
              <div className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm">
                {leads.length === 0 ? (
                  <div className="px-6 py-12 text-center">
                    <p className="text-sm font-semibold text-slate-800">No leads match this filter</p>
                    <p className="mt-1 text-xs text-slate-500">
                      Clear your filters or switch to Live Scraper to load or discover new companies.
                    </p>
                    <button
                      onClick={handleReloadSample}
                      className="mt-4 rounded-lg bg-indigo-600 px-4 py-2 text-xs font-semibold text-white hover:bg-indigo-700"
                    >
                      Load Sample Dataset
                    </button>
                  </div>
                ) : (
                  <div className="overflow-x-auto">
                    <table className="w-full text-left text-xs">
                      <thead className="border-b border-slate-200 bg-slate-50 text-[11px] font-semibold uppercase tracking-wide text-slate-500">
                        <tr>
                          <th className="px-4 py-3">Company</th>
                          <th className="px-4 py-3">Industry and Size</th>
                          <th className="px-4 py-3">Verification</th>
                          <th className="px-4 py-3">Priority Score</th>
                          <th className="px-4 py-3">Contact</th>
                          <th className="px-4 py-3 text-right">Actions</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-100">
                        {leads.map((lead) => (
                          <tr
                            key={lead.id}
                            onClick={() => setSelectedLead(lead)}
                            className="cursor-pointer transition hover:bg-slate-50"
                          >
                            <td className="px-4 py-3">
                              <div className="flex items-center gap-2">
                                <span className="font-semibold text-slate-900">{lead.company_name}</span>
                                {lead.merged_count > 1 && (
                                  <span className="rounded bg-indigo-50 px-1.5 py-0.5 text-[10px] font-semibold text-indigo-700">
                                    {lead.merged_count} merged
                                  </span>
                                )}
                              </div>
                              <div className="mt-0.5 text-[11px] text-slate-500">
                                {lead.domain || "No domain"}
                                {lead.city ? `, ${lead.city}${lead.state ? `, ${lead.state}` : ""}` : ""}
                              </div>
                            </td>

                            <td className="px-4 py-3">
                              <div className="font-medium text-slate-700">{lead.industry || "Unspecified"}</div>
                              <div className="mt-0.5 text-[11px] text-slate-500">
                                {lead.business_type || "B2B"}
                                {lead.employees_count ? `, ${lead.employees_count} employees` : ""}
                                {lead.revenue_text ? `, ${lead.revenue_text}` : ""}
                              </div>
                            </td>

                            <td className="px-4 py-3">
                              <div className="flex flex-wrap items-center gap-1.5">
                                {lead.verification_status === "verified" ? (
                                  <span className="inline-flex items-center gap-1 rounded-full border border-emerald-200 bg-emerald-50 px-2 py-0.5 text-[11px] font-medium text-emerald-700">
                                    <FiCheckCircle className="h-3 w-3" />
                                    {lead.ssl_valid ? "Verified HTTPS" : "Verified HTTP"}
                                  </span>
                                ) : lead.verification_status === "protected" ? (
                                  <span className="inline-flex items-center gap-1 rounded-full border border-amber-200 bg-amber-50 px-2 py-0.5 text-[11px] font-medium text-amber-700">
                                    <FiCheckCircle className="h-3 w-3" />
                                    WAF Protected
                                  </span>
                                ) : lead.verification_status === "unreachable" ? (
                                  <span className="inline-flex items-center gap-1 rounded-full border border-rose-200 bg-rose-50 px-2 py-0.5 text-[11px] font-medium text-rose-700">
                                    <FiAlertCircle className="h-3 w-3" />
                                    Unreachable
                                  </span>
                                ) : (
                                  <span className="rounded-full border border-slate-200 bg-slate-100 px-2 py-0.5 text-[11px] text-slate-600">
                                    Pending
                                  </span>
                                )}

                                {lead.mx_valid && (
                                  <span className="inline-flex items-center gap-1 rounded-full border border-sky-200 bg-sky-50 px-2 py-0.5 text-[11px] font-medium text-sky-700">
                                    <FiMail className="h-3 w-3" />
                                    {lead.mail_provider || "MX Valid"}
                                  </span>
                                )}
                              </div>
                            </td>

                            <td className="px-4 py-3">
                              <div className="flex items-center gap-2">
                                <span
                                  className={`inline-flex items-center gap-1 rounded px-1.5 py-0.5 text-[11px] font-semibold ${
                                    lead.tier === "A"
                                      ? "bg-emerald-50 text-emerald-700"
                                      : lead.tier === "B"
                                      ? "bg-amber-50 text-amber-700"
                                      : "bg-slate-100 text-slate-600"
                                  }`}
                                >
                                  <FiFlag className="h-3 w-3" />
                                  {lead.score} (Tier {lead.tier})
                                </span>
                                <div className="h-1.5 w-14 overflow-hidden rounded-full bg-slate-100">
                                  <div
                                    className="h-full rounded-full bg-indigo-600"
                                    style={{ width: `${lead.score}%` }}
                                  />
                                </div>
                              </div>
                              <p className="mt-1 line-clamp-1 text-[11px] text-slate-500">
                                {lead.score_reasons[0] || "Click Verify All Live to inspect"}
                              </p>
                            </td>

                            <td className="px-4 py-3">
                              <div className="flex items-center gap-1.5">
                                <span className="font-medium text-slate-800">{lead.owner_name || "No contact listed"}</span>
                                {lead.email_type === "direct" && (
                                  <span className="rounded bg-emerald-50 px-1.5 py-0.5 text-[10px] font-medium text-emerald-700">
                                    Direct
                                  </span>
                                )}
                                {lead.email_type === "role" && (
                                  <span className="rounded bg-slate-100 px-1.5 py-0.5 text-[10px] font-medium text-slate-600">
                                    Role
                                  </span>
                                )}
                              </div>
                              <div className="mt-0.5 text-[11px] text-slate-500">
                                {lead.owner_email || lead.scraped_emails[0] || "No email found"}
                              </div>
                            </td>

                            <td className="px-4 py-3 text-right" onClick={(e) => e.stopPropagation()}>
                              <div className="inline-flex items-center gap-1.5">
                                <button
                                  onClick={() => handleVerifyOne(lead.id)}
                                  disabled={busy === `verify-${lead.id}`}
                                  className="rounded-md border border-slate-200 bg-white px-2.5 py-1 text-[11px] font-medium text-slate-700 hover:border-indigo-300 hover:text-indigo-700"
                                >
                                  {busy === `verify-${lead.id}` ? "..." : "Verify"}
                                </button>
                                <button
                                  onClick={() => setSelectedLead(lead)}
                                  className="rounded-md bg-slate-100 px-2.5 py-1 text-[11px] font-semibold text-slate-800 hover:bg-slate-200"
                                >
                                  Inspect
                                </button>
                              </div>
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </div>
            </>
          )}
        </main>
      </div>

      <LeadDrawer
        lead={selectedLead}
        onClose={() => setSelectedLead(null)}
        onVerifyOne={handleVerifyOne}
        onSynced={refreshData}
      />
    </div>
  );
}
