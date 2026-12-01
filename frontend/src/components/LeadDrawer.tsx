import { useEffect, useState } from "react";
import {
  FiAlertTriangle,
  FiCheck,
  FiCheckCircle,
  FiCopy,
  FiExternalLink,
  FiGlobe,
  FiMail,
  FiSend,
  FiX,
} from "react-icons/fi";
import { fetchOutreach, syncLeadToCrm } from "@/lib/api";
import type { Lead, OutreachDraft } from "@/lib/types";

interface LeadDrawerProps {
  lead: Lead | null;
  onClose: () => void;
  onVerifyOne: (id: number) => Promise<void>;
  onSynced: () => Promise<void>;
}

export function LeadDrawer({ lead, onClose, onVerifyOne, onSynced }: LeadDrawerProps) {
  const [outreach, setOutreach] = useState<OutreachDraft | null>(null);
  const [loadingOutreach, setLoadingOutreach] = useState(false);
  const [copiedKey, setCopiedKey] = useState<string | null>(null);
  const [webhookUrl, setWebhookUrl] = useState("");
  const [syncing, setSyncing] = useState(false);
  const [syncMsg, setSyncMsg] = useState<string | null>(null);

  useEffect(() => {
    if (!lead) {
      setOutreach(null);
      setSyncMsg(null);
      return;
    }
    setLoadingOutreach(true);
    fetchOutreach(lead.id)
      .then(setOutreach)
      .catch(() => setOutreach(null))
      .finally(() => setLoadingOutreach(false));
  }, [lead]);

  if (!lead) return null;

  const copyText = async (key: string, text: string) => {
    await navigator.clipboard.writeText(text);
    setCopiedKey(key);
    setTimeout(() => setCopiedKey(null), 1500);
  };

  const handleCrmSync = async () => {
    setSyncing(true);
    setSyncMsg(null);
    try {
      await syncLeadToCrm(lead.id, webhookUrl.trim() || undefined);
      setSyncMsg("Synced lead record to CRM payload.");
      await onSynced();
    } catch (err) {
      setSyncMsg(err instanceof Error ? err.message : "Sync failed");
    } finally {
      setSyncing(false);
    }
  };

  const pillars = [
    { label: "Website and MX Verification", val: lead.score_breakdown.verification ?? 0 },
    { label: "Company Fit", val: lead.score_breakdown.icp_fit ?? 0 },
    { label: "Modernization Upside", val: lead.score_breakdown.transformation_upside ?? 0 },
    { label: "Contacts and Hiring", val: lead.score_breakdown.growth_contact ?? 0 },
  ];

  return (
    <div className="fixed inset-0 z-50 flex justify-end bg-slate-900/30 backdrop-blur-[1px]">
      <div className="flex h-full w-full max-w-2xl flex-col border-l border-slate-200 bg-white shadow-2xl">
        {/* Header */}
        <div className="flex items-start justify-between border-b border-slate-200 px-6 py-4">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <h2 className="text-lg font-bold text-slate-900">{lead.company_name}</h2>
              <span className="rounded-md bg-indigo-50 px-2 py-0.5 text-xs font-semibold text-indigo-700">
                Score {lead.score} (Tier {lead.tier})
              </span>
              {lead.merged_count > 1 && (
                <span className="rounded-md bg-emerald-50 px-2 py-0.5 text-xs font-medium text-emerald-700">
                  {lead.merged_count} duplicate rows merged
                </span>
              )}
            </div>
            <div className="mt-1.5 flex flex-wrap items-center gap-3 text-xs text-slate-500">
              {lead.website && (
                <a
                  href={lead.website}
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex items-center gap-1 font-medium text-indigo-600 hover:underline"
                >
                  <FiGlobe className="h-3.5 w-3.5" />
                  {lead.domain || lead.website}
                  <FiExternalLink className="h-3 w-3" />
                </a>
              )}
              <span>{lead.industry || "Unspecified Industry"}</span>
              {lead.city && (
                <span>
                  {lead.city}
                  {lead.state ? `, ${lead.state}` : ""}
                </span>
              )}
            </div>
          </div>
          <button
            onClick={onClose}
            className="rounded-lg border border-slate-200 p-1.5 text-slate-500 hover:bg-slate-100 hover:text-slate-900"
          >
            <FiX className="h-4 w-4" />
          </button>
        </div>

        {/* Body */}
        <div className="flex-1 space-y-4 overflow-y-auto bg-[#f7f8fa] px-6 py-5">
          {/* Live Audit */}
          <section className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
            <div className="flex items-center justify-between">
              <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-600">
                Website and Email Deliverability Check
              </h3>
              <button
                onClick={() => onVerifyOne(lead.id)}
                className="rounded-md border border-indigo-200 bg-indigo-50 px-2.5 py-1 text-xs font-medium text-indigo-700 hover:bg-indigo-100"
              >
                Re-verify Live
              </button>
            </div>

            <div className="mt-3 grid grid-cols-2 gap-2.5 text-xs sm:grid-cols-3">
              <div className="rounded-lg border border-slate-100 bg-slate-50 p-2.5">
                <span className="text-slate-500">HTTP Status</span>
                <div className="mt-1 flex items-center gap-1 font-semibold text-slate-900">
                  {lead.verification_status === "verified" ? (
                    <FiCheckCircle className="h-3.5 w-3.5 text-emerald-600" />
                  ) : (
                    <FiAlertTriangle className="h-3.5 w-3.5 text-amber-500" />
                  )}
                  {lead.http_status ? `${lead.http_status} (${lead.response_ms}ms)` : lead.verification_status}
                </div>
              </div>
              <div className="rounded-lg border border-slate-100 bg-slate-50 p-2.5">
                <span className="text-slate-500">SSL and Mobile</span>
                <div className="mt-1 font-semibold text-slate-900">
                  {lead.ssl_valid ? "HTTPS" : "No HTTPS"} / {lead.mobile_friendly ? "Mobile Ready" : "Not Mobile"}
                </div>
              </div>
              <div className="rounded-lg border border-slate-100 bg-slate-50 p-2.5">
                <span className="text-slate-500">Email Server (MX)</span>
                <div className="mt-1 flex items-center gap-1 font-semibold text-slate-900">
                  <FiMail className={`h-3.5 w-3.5 ${lead.mx_valid ? "text-emerald-600" : "text-rose-500"}`} />
                  {lead.mx_valid ? lead.mail_provider || "Valid MX" : "No MX Found"}
                </div>
              </div>
              <div className="rounded-lg border border-slate-100 bg-slate-50 p-2.5">
                <span className="text-slate-500">DNS Trust (SPF / DMARC)</span>
                <div className="mt-1 font-semibold text-slate-900">
                  {lead.spf_valid ? "SPF" : "No SPF"} / {lead.dmarc_valid ? "DMARC" : "No DMARC"}
                </div>
              </div>
              <div className="rounded-lg border border-slate-100 bg-slate-50 p-2.5">
                <span className="text-slate-500">Ethical Crawl</span>
                <div className="mt-1 font-semibold text-slate-900">
                  {lead.robots_allowed ? "robots.txt OK" : "Restricted"} ({lead.subpages_crawled} subpages)
                </div>
              </div>
              <div className="rounded-lg border border-slate-100 bg-slate-50 p-2.5">
                <span className="text-slate-500">Email Quality</span>
                <div className="mt-1 font-semibold capitalize text-indigo-700">
                  {lead.email_type === "direct"
                    ? "Direct Person"
                    : lead.email_type === "role"
                    ? "Role Inbox"
                    : "None Found"}
                </div>
              </div>
            </div>

            {lead.scraped_title && (
              <p className="mt-3 text-xs text-slate-600">
                <span className="font-semibold text-slate-800">Website Title:</span> {lead.scraped_title}
              </p>
            )}
            {lead.tech_stack.length > 0 && (
              <div className="mt-2.5 flex flex-wrap gap-1.5">
                {lead.tech_stack.map((tech) => (
                  <span
                    key={tech}
                    className="rounded-md border border-slate-200 bg-slate-50 px-2 py-0.5 text-[11px] font-medium text-slate-700"
                  >
                    {tech}
                  </span>
                ))}
              </div>
            )}
            {lead.signal_tags.length > 0 && (
              <div className="mt-2.5 flex flex-wrap gap-1.5">
                {lead.signal_tags.map((tag) => (
                  <span
                    key={tag}
                    className="rounded-full border border-emerald-200 bg-emerald-50 px-2.5 py-0.5 text-[11px] font-medium text-emerald-700"
                  >
                    {tag}
                  </span>
                ))}
              </div>
            )}
            {lead.scraped_emails.length > 0 && (
              <p className="mt-2.5 text-xs text-slate-600">
                <span className="font-semibold text-slate-800">Emails Found on Site:</span>{" "}
                {lead.scraped_emails.join(", ")}
              </p>
            )}
          </section>

          {/* Score Breakdown */}
          <section className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
            <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-600">
              Score Breakdown
            </h3>
            <div className="mt-3 grid grid-cols-2 gap-3">
              {pillars.map((p) => (
                <div key={p.label}>
                  <div className="flex justify-between text-xs">
                    <span className="text-slate-600">{p.label}</span>
                    <span className="font-mono font-semibold text-slate-900">{p.val}/100</span>
                  </div>
                  <div className="mt-1 h-1.5 overflow-hidden rounded-full bg-slate-100">
                    <div
                      className="h-full rounded-full bg-indigo-600"
                      style={{ width: `${p.val}%` }}
                    />
                  </div>
                </div>
              ))}
            </div>
            {lead.score_reasons.length > 0 && (
              <ul className="mt-3 space-y-1 text-xs text-slate-600">
                {lead.score_reasons.map((r) => (
                  <li key={r} className="flex items-center gap-2">
                    <FiCheck className="h-3.5 w-3.5 text-emerald-600" />
                    {r}
                  </li>
                ))}
              </ul>
            )}
            {lead.merged_aliases.length > 0 && (
              <p className="mt-2.5 text-xs text-slate-500">
                Merged duplicate names: {lead.merged_aliases.join(", ")}
              </p>
            )}
          </section>

          {/* Outreach Templates */}
          <section className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
            <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-600">
              Outreach Templates and CRM Export
            </h3>

            {loadingOutreach ? (
              <p className="mt-3 text-xs text-slate-400">Loading templates...</p>
            ) : outreach ? (
              <div className="mt-3 space-y-3">
                <div className="rounded-lg border border-slate-200 bg-slate-50 p-3">
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-semibold text-slate-700">Email Draft</span>
                    <button
                      onClick={() =>
                        copyText("email", `Subject: ${outreach.email_subject}\n\n${outreach.email_body}`)
                      }
                      className="inline-flex items-center gap-1 text-xs font-medium text-indigo-600 hover:text-indigo-800"
                    >
                      {copiedKey === "email" ? <FiCheck className="h-3.5 w-3.5" /> : <FiCopy className="h-3.5 w-3.5" />}
                      {copiedKey === "email" ? "Copied" : "Copy"}
                    </button>
                  </div>
                  <p className="mt-1.5 text-xs font-semibold text-slate-900">
                    Subject: {outreach.email_subject}
                  </p>
                  <pre className="mt-2 whitespace-pre-wrap font-sans text-xs leading-relaxed text-slate-600">
                    {outreach.email_body}
                  </pre>
                </div>

                <div className="rounded-lg border border-slate-200 bg-slate-50 p-3">
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-semibold text-slate-700">LinkedIn Message</span>
                    <button
                      onClick={() => copyText("li", outreach.linkedin_note)}
                      className="inline-flex items-center gap-1 text-xs font-medium text-indigo-600 hover:text-indigo-800"
                    >
                      {copiedKey === "li" ? <FiCheck className="h-3.5 w-3.5" /> : <FiCopy className="h-3.5 w-3.5" />}
                      {copiedKey === "li" ? "Copied" : "Copy"}
                    </button>
                  </div>
                  <p className="mt-1.5 text-xs text-slate-600">{outreach.linkedin_note}</p>
                </div>

                <div className="rounded-lg border border-slate-200 bg-slate-50 p-3">
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-semibold text-slate-700">
                      Send to CRM Webhook {lead.crm_synced ? "(Synced)" : ""}
                    </span>
                  </div>
                  <div className="mt-2 flex gap-2">
                    <input
                      type="url"
                      placeholder="Optional CRM webhook URL (or leave blank to test)"
                      value={webhookUrl}
                      onChange={(e) => setWebhookUrl(e.target.value)}
                      className="flex-1 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs text-slate-900 placeholder:text-slate-400 focus:border-indigo-500 focus:outline-none"
                    />
                    <button
                      onClick={handleCrmSync}
                      disabled={syncing}
                      className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-indigo-700 disabled:opacity-50"
                    >
                      <FiSend className="h-3.5 w-3.5" />
                      {syncing ? "Sending..." : "Push to CRM"}
                    </button>
                  </div>
                  {syncMsg && <p className="mt-1.5 text-xs text-emerald-700">{syncMsg}</p>}
                </div>
              </div>
            ) : null}
          </section>
        </div>
      </div>
    </div>
  );
}
