export interface HBProjectSummary {
  id: string;
  name: string;
  client_name: string;
  venue_name: string;
  event_type: string;
  style: string;
  width_m: number;
  depth_m: number;
  tax_rate: number;
  effect_image_path: string;
  updated_at: string;
}

export interface HBProject extends HBProjectSummary {
  brief: string;
  ceiling_m: number;
  budget: number;
  status: string;
  venue_photo_path: string;
  floorplan_photo_path: string;
  plan_summary: string;
  created_at: string;
}

export interface HBPricebookItem {
  sku_code: string;
  name: string;
  category: string;
  material: string;
  unit: string;
  unit_price: number;
  pricing_mode: "area" | "unit";
  default_bleed_mm: number;
  min_dpi: number;
  notes: string;
  updated_at?: string;
}

export interface HBPoint {
  id?: number;
  project_id?: string;
  point_code: string;
  name: string;
  zone: string;
  sku_code: string;
  material: string;
  width_m: number;
  height_m: number;
  qty: number;
  unit: string;
  pricing_mode: "area" | "unit";
  unit_price: number;
  x_m: number;
  y_m: number;
  bleed_mm: number;
  min_dpi: number;
}

export interface HBQuoteRow {
  point_code: string;
  name: string;
  zone: string;
  sku_code: string;
  material: string;
  width_m: number;
  height_m: number;
  area_sqm: number;
  qty: number;
  unit: string;
  pricing_mode: "area" | "unit";
  unit_price: number;
  line_total: number;
  x_m?: number;
  y_m?: number;
}

export interface HBQuote {
  rows: HBQuoteRow[];
  tax_rate: number;
  subtotal: number;
  tax_amount: number;
  grand_total: number;
  rmb_upper: string;
}

export interface HBAuditIssue {
  severity: "high" | "medium";
  type: string;
  point_code: string;
  field: string;
  message: string;
  expected: string | number;
  actual: string | number;
}

export interface HBAuditReport {
  passed: boolean;
  issue_count: number;
  issues: HBAuditIssue[];
  computed: {
    tax_rate: number;
    subtotal: number;
    tax_amount: number;
    grand_total: number;
    rmb_upper: string;
  };
  full_fixed: HBQuote;
  missing_count: number;
  redline_notice: string;
}

export interface HBProgressItem {
  point_code: string;
  name: string;
  zone: string;
  width_m: number;
  height_m: number;
  material: string;
  x_m: number;
  y_m: number;
  verdict: "passed" | "mismatch" | "missing";
  worker_name: string | null;
  photo_path: string | null;
  note: string;
  similarity_score: number | null;
  color_match: number | null;
  edge_match: number | null;
  diff_summary: string;
  suggestion: string;
  checked_at: string | null;
}

export interface HBProgress {
  total: number;
  passed: number;
  mismatch: number;
  missing: number;
  completion_pct: number;
  manager_brief: string;
  items: HBProgressItem[];
  recent_checkins: Array<{
    id: number;
    point_code: string;
    worker_name: string;
    photo_path: string;
    verdict: string;
    similarity_score: number;
    diff_summary: string;
    created_at: string;
  }>;
}

export interface HBPrintJob {
  id: number;
  project_id: string;
  point_code: string;
  material_code: string;
  title: string;
  width_mm: number;
  height_mm: number;
  bleed_mm: number;
  material: string;
  source_image_path: string;
  source_px_w: number;
  source_px_h: number;
  effective_dpi: number;
  min_dpi: number;
  dpi_ok: boolean;
  dpi_standard_label: string;
  output_pdf_path: string;
  output_filename: string;
  status: string;
  created_at: string;
}

export interface HBBootstrap {
  projects: HBProjectSummary[];
  project: HBProject;
  points: HBPoint[];
  pricebook: HBPricebookItem[];
  quote: HBQuote;
  progress: HBProgress;
  print_jobs: HBPrintJob[];
}

async function req<T>(url: string, init?: RequestInit): Promise<T> {
  const res = await fetch(url, init);
  if (!res.ok) {
    let msg = `请求失败 (${res.status})`;
    try {
      const err = await res.json();
      if (err?.detail) msg = String(err.detail);
    } catch {
      /* ignore */
    }
    throw new Error(msg);
  }
  return res.json() as Promise<T>;
}

export const hbApi = {
  bootstrap(projectId?: string) {
    const q = projectId ? `?project_id=${encodeURIComponent(projectId)}` : "";
    return req<HBBootstrap>(`/api/hb/bootstrap${q}`);
  },
  generateProject(form: FormData) {
    return req<HBBootstrap>("/api/hb/projects/generate", { method: "POST", body: form });
  },
  updatePoints(projectId: string, points: HBPoint[], taxRate?: number) {
    return req<HBBootstrap>(`/api/hb/projects/${encodeURIComponent(projectId)}/points`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ points, tax_rate: taxRate }),
    });
  },
  upsertPricebook(item: HBPricebookItem) {
    return req<{ ok: boolean }>("/api/hb/pricebook", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(item),
    });
  },
  deletePricebook(skuCode: string) {
    return req<{ ok: boolean }>(`/api/hb/pricebook/${encodeURIComponent(skuCode)}`, { method: "DELETE" });
  },
  auditQuote(
    projectId: string,
    payload: {
      rows: HBQuoteRow[];
      tax_rate: number;
      declared_subtotal?: number;
      declared_tax?: number;
      declared_total?: number;
      declared_upper?: string;
    },
  ) {
    return req<HBAuditReport>(`/api/hb/projects/${encodeURIComponent(projectId)}/quote/audit`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
  },
  inject5Errors(projectId: string) {
    return req<{
      corrupted: {
        rows: HBQuoteRow[];
        tax_rate: number;
        declared_subtotal: number;
        declared_tax: number;
        declared_total: number;
        declared_upper: string;
        injected_summary: string[];
      };
      audit: HBAuditReport;
    }>(`/api/hb/projects/${encodeURIComponent(projectId)}/quote/inject-5-errors`, { method: "POST" });
  },
  auditQuoteXlsx(projectId: string, file: File) {
    const fd = new FormData();
    fd.append("file", file);
    return req<{ parsed: any; audit: HBAuditReport }>(
      `/api/hb/projects/${encodeURIComponent(projectId)}/quote/audit-xlsx`,
      { method: "POST", body: fd },
    );
  },
  submitCheckin(projectId: string, form: FormData) {
    return req<{ checkin: any; progress: HBProgress }>(
      `/api/hb/projects/${encodeURIComponent(projectId)}/checkins`,
      { method: "POST", body: form },
    );
  },
  generateAllPrintPdfs(projectId: string, bleedOverride?: number) {
    const q = bleedOverride !== undefined ? `?bleed_override_mm=${bleedOverride}` : "";
    return req<HBBootstrap>(`/api/hb/projects/${encodeURIComponent(projectId)}/print-jobs/generate-all${q}`, {
      method: "POST",
    });
  },
  uploadCustomArtwork(projectId: string, form: FormData) {
    return req<HBBootstrap>(`/api/hb/projects/${encodeURIComponent(projectId)}/print-jobs/upload`, {
      method: "POST",
      body: form,
    });
  },
  mediaUrl(rel: string) {
    return `/api/hb/media/${rel}`;
  },
  exportPlanDocxUrl(projectId: string) {
    return `/api/hb/projects/${encodeURIComponent(projectId)}/export/plan.docx`;
  },
  exportQuoteXlsxUrl(projectId: string) {
    return `/api/hb/projects/${encodeURIComponent(projectId)}/export/quote.xlsx`;
  },
  exportProgressXlsxUrl(projectId: string) {
    return `/api/hb/projects/${encodeURIComponent(projectId)}/export/progress.xlsx`;
  },
  exportPrintZipUrl(projectId: string) {
    return `/api/hb/projects/${encodeURIComponent(projectId)}/export/print-pack.zip`;
  },
  printPdfUrl(jobId: number) {
    return `/api/hb/print-jobs/${jobId}/pdf`;
  },
};
