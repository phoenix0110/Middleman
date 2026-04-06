const BASE = "/api";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE}${path}`, {
    headers: { "Content-Type": "application/json" },
    ...init,
  });
  if (!res.ok) {
    const body = await res.text();
    throw new Error(`${res.status}: ${body}`);
  }
  return res.json();
}

export const api = {
  dashboard: {
    summary: () => request<DashboardSummary>("/dashboard/summary"),
    recentLeads: (limit = 10) =>
      request<LeadRow[]>(`/dashboard/recent-leads?limit=${limit}`),
    profitHistory: () => request<ProfitPoint[]>("/dashboard/profit-history"),
  },
  leads: {
    list: (status?: string) =>
      request<LeadRow[]>(`/leads/${status ? `?status=${status}` : ""}`),
    get: (id: number) => request<LeadDetail>(`/leads/${id}`),
    update: (id: number, status: string) =>
      request(`/leads/${id}`, {
        method: "PATCH",
        body: JSON.stringify({ status }),
      }),
  },
  trades: {
    list: (status?: string) =>
      request<TradeRow[]>(`/trades/${status ? `?status=${status}` : ""}`),
    create: (leadId: number, buyPrice?: number) =>
      request("/trades/", {
        method: "POST",
        body: JSON.stringify({ lead_id: leadId, buy_price: buyPrice }),
      }),
    update: (id: number, data: TradeUpdate) =>
      request(`/trades/${id}`, {
        method: "PATCH",
        body: JSON.stringify(data),
      }),
    summary: () => request<TradeSummary>("/trades/summary"),
  },
  scraper: {
    tasks: () => request<ScrapeTaskRow[]>("/scraper/tasks"),
    createTask: (data: CreateScrapeTask) =>
      request("/scraper/tasks", {
        method: "POST",
        body: JSON.stringify(data),
      }),
    runTask: (id: number) =>
      request(`/scraper/tasks/${id}/run`, { method: "POST" }),
    deleteTask: (id: number) =>
      request(`/scraper/tasks/${id}`, { method: "DELETE" }),
    accounts: () => request<{ accounts: string[] }>("/scraper/accounts"),
    importCookies: (accountName: string, cookiesStr: string) =>
      request("/scraper/accounts/import-cookies", {
        method: "POST",
        body: JSON.stringify({
          account_name: accountName,
          cookies_str: cookiesStr,
        }),
      }),
    categories: () => request<CategoryRow[]>("/scraper/categories"),
    createCategory: (data: { name: string; description?: string }) =>
      request("/scraper/categories", {
        method: "POST",
        body: JSON.stringify(data),
      }),
  },
  settings: {
    get: () => request<AppSettings>("/settings/"),
  },
};

// ---- Types ----

export interface DashboardSummary {
  products_scraped: number;
  total_leads: number;
  active_leads: number;
  active_trades: number;
  completed_trades: number;
  total_profit: number;
  capital_deployed: number;
}

export interface LeadRow {
  id: number;
  product_title: string;
  product_url: string;
  score: number;
  estimated_buy_price: number;
  estimated_sell_price: number;
  estimated_margin: number;
  status: string;
  detected_at: string;
  product_id?: number;
  product_price?: number;
  opportunity_size?: number;
  risk_score?: number;
  capital_score?: number;
  ai_analysis?: string;
}

export interface LeadDetail extends LeadRow {
  product: {
    id: number;
    title: string;
    price: number;
    description: string;
    url: string;
    seller_name: string;
    location: string;
    image_urls: string;
  } | null;
}

export interface TradeRow {
  id: number;
  lead_id: number | null;
  buy_price: number;
  sell_price: number | null;
  profit: number | null;
  roi: number | null;
  status: string;
  notes: string;
  bought_at: string | null;
  sold_at: string | null;
  created_at: string;
}

export interface TradeUpdate {
  status: string;
  buy_price?: number;
  sell_price?: number;
  sell_fees?: number;
  shipping_cost?: number;
  notes?: string;
}

export interface TradeSummary {
  completed_trades: number;
  total_profit: number;
  avg_roi_pct: number;
  active_trades: number;
  capital_deployed: number;
}

export interface ProfitPoint {
  date: string;
  profit: number;
  cumulative: number;
}

export interface ScrapeTaskRow {
  id: number;
  name: string;
  keywords: string;
  min_price: number | null;
  max_price: number | null;
  region: string;
  cron_expression: string;
  max_pages: number;
  is_active: boolean;
  last_run_at: string | null;
  created_at: string;
}

export interface CreateScrapeTask {
  name: string;
  keywords: string;
  min_price?: number;
  max_price?: number;
  region?: string;
  cron_expression?: string;
  max_pages?: number;
}

export interface CategoryRow {
  id: number;
  name: string;
  description: string;
  is_active: boolean;
}

export interface AppSettings {
  openai_base_url: string;
  openai_model_name: string;
  has_api_key: boolean;
  run_headless: boolean;
  scrape_delay_min: number;
  scrape_delay_max: number;
  notifications: {
    ntfy_configured: boolean;
    bark_configured: boolean;
    telegram_configured: boolean;
  };
}
