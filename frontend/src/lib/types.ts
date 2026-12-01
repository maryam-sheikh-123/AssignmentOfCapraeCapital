export interface ScoringWeights {
  verification: number;
  icp_fit: number;
  transformation_upside: number;
  growth_contact: number;
}

export interface Lead {
  id: number;
  company_name: string;
  website: string | null;
  domain: string | null;
  industry: string | null;
  product_category: string | null;
  business_type: string | null;
  employees_count: number | null;
  revenue_text: string | null;
  revenue_millions: number | null;
  year_founded: number | null;
  bbb_rating: string | null;
  city: string | null;
  state: string | null;
  company_phone: string | null;
  owner_name: string | null;
  owner_title: string | null;
  owner_email: string | null;
  sources: string | null;
  merged_count: number;
  merged_aliases: string[];

  verification_status: "pending" | "verified" | "protected" | "unreachable";
  http_status: number | null;
  response_ms: number | null;
  ssl_valid: boolean;
  robots_allowed: boolean;
  subpages_crawled: number;
  mx_valid: boolean;
  spf_valid: boolean;
  dmarc_valid: boolean;
  mail_provider: string | null;
  email_syntax_valid: boolean;
  email_type: "direct" | "role" | "none";
  mobile_friendly: boolean;
  scraped_title: string | null;
  scraped_description: string | null;
  scraped_emails: string[];
  scraped_phones: string[];
  linkedin_url: string | null;
  tech_stack: string[];
  copyright_year: number | null;
  has_careers_page: boolean;
  has_analytics: boolean;
  transformation_upside: "high" | "medium" | "low" | "unknown";
  signal_tags: string[];
  audit_error: string | null;
  last_verified_at: string | null;

  score: number;
  tier: "A" | "B" | "C";
  score_breakdown: {
    verification?: number;
    icp_fit?: number;
    transformation_upside?: number;
    growth_contact?: number;
  };
  score_reasons: string[];
  crm_synced: boolean;
  crm_synced_at: string | null;
}

export interface Stats {
  total_unique_leads: number;
  total_raw_records: number;
  duplicates_merged: number;
  verified_count: number;
  mx_verified_count: number;
  direct_email_count: number;
  unreachable_count: number;
  pending_count: number;
  high_priority_count: number;
  high_upside_count: number;
  avg_score: number;
  cache_hits: number;
  cache_misses: number;
}

export interface ImportSummary {
  raw_rows: number;
  unique_leads_after_dedup: number;
  duplicates_merged: number;
  created_count: number;
  updated_count: number;
}

export interface DiscoverResult {
  query: string;
  discovered_count: number;
  created_count: number;
  duplicates_merged: number;
  leads: Lead[];
}

export interface EnrichResult {
  processed: number;
  verified_live: number;
  unreachable: number;
  cache_hits: number;
}

export interface OutreachDraft {
  lead_id: number;
  company_name: string;
  email_subject: string;
  email_body: string;
  linkedin_note: string;
  call_opener: string;
  crm_payload: Record<string, unknown>;
}
