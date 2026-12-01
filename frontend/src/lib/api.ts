import type {
  DiscoverResult,
  EnrichResult,
  ImportSummary,
  Lead,
  OutreachDraft,
  ScoringWeights,
  Stats,
} from "./types";

async function request<T>(url: string, init?: RequestInit): Promise<T> {
  const res = await fetch(url, init);
  if (!res.ok) {
    const body = await res.text();
    throw new Error(body || `Request failed (${res.status})`);
  }
  return res.json() as Promise<T>;
}

export async function fetchLeads(params: {
  search?: string;
  minScore?: number;
  tier?: string;
  verifiedMxOnly?: boolean;
  upside?: string;
}): Promise<Lead[]> {
  const query = new URLSearchParams();
  if (params.search) query.set("search", params.search);
  if (params.minScore && params.minScore > 0) query.set("min_score", String(params.minScore));
  if (params.tier && params.tier !== "ALL") query.set("tier", params.tier);
  if (params.verifiedMxOnly) query.set("verified_mx_only", "true");
  if (params.upside && params.upside !== "all") query.set("upside", params.upside);
  const qs = query.toString();
  return request<Lead[]>(`/api/leads${qs ? `?${qs}` : ""}`);
}

export async function fetchStats(): Promise<Stats> {
  return request<Stats>("/api/leads/stats");
}

export async function importSampleDataset(): Promise<ImportSummary> {
  return request<ImportSummary>("/api/leads/import-sample", { method: "POST" });
}

export async function uploadCsvFile(file: File): Promise<ImportSummary> {
  const form = new FormData();
  form.append("file", file);
  return request<ImportSummary>("/api/leads/upload-csv", { method: "POST", body: form });
}

export async function addAndVerifyDomain(domainOrUrl: string, industry?: string): Promise<Lead> {
  return request<Lead>("/api/leads/add-domain", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      domain_or_url: domainOrUrl,
      industry: industry || null,
      verify_immediately: true,
    }),
  });
}

export async function discoverLiveBusinesses(
  industry: string,
  location: string,
  limit = 8
): Promise<DiscoverResult> {
  return request<DiscoverResult>("/api/leads/discover", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      industry,
      location,
      limit,
      verify_immediately: true,
    }),
  });
}

export async function enrichLeads(leadIds?: number[], forceRefresh = false): Promise<EnrichResult> {
  return request<EnrichResult>("/api/leads/enrich", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ lead_ids: leadIds ?? null, force_refresh: forceRefresh }),
  });
}

export async function rescoreLeads(weights: ScoringWeights): Promise<Lead[]> {
  return request<Lead[]>("/api/leads/rescore", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(weights),
  });
}

export async function fetchOutreach(leadId: number): Promise<OutreachDraft> {
  return request<OutreachDraft>(`/api/leads/${leadId}/outreach`);
}

export async function syncLeadToCrm(leadId: number, webhookUrl?: string): Promise<{ status: string }> {
  return request<{ status: string }>(`/api/leads/${leadId}/crm-sync`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ webhook_url: webhookUrl || null }),
  });
}

export async function clearLeads(): Promise<void> {
  await request("/api/leads", { method: "DELETE" });
}
