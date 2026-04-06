import { useQuery } from "@tanstack/react-query";
import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import StatCard from "../components/StatCard";
import { api } from "../lib/api";

export default function DashboardPage() {
  const { data: summary } = useQuery({
    queryKey: ["dashboard-summary"],
    queryFn: api.dashboard.summary,
  });

  const { data: recentLeads } = useQuery({
    queryKey: ["dashboard-recent-leads"],
    queryFn: () => api.dashboard.recentLeads(8),
  });

  const { data: profitHistory } = useQuery({
    queryKey: ["dashboard-profit"],
    queryFn: api.dashboard.profitHistory,
  });

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold">Overview</h1>

      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <StatCard
          label="Products Scraped"
          value={summary?.products_scraped ?? "—"}
        />
        <StatCard
          label="Active Leads"
          value={summary?.active_leads ?? "—"}
          accent="blue"
        />
        <StatCard
          label="Active Trades"
          value={summary?.active_trades ?? "—"}
          accent="blue"
        />
        <StatCard
          label="Total Profit"
          value={summary ? `¥${summary.total_profit.toLocaleString()}` : "—"}
          accent={summary && summary.total_profit > 0 ? "green" : "gray"}
          sub={
            summary
              ? `Capital deployed: ¥${summary.capital_deployed.toLocaleString()}`
              : undefined
          }
        />
      </div>

      {profitHistory && profitHistory.length > 0 && (
        <div className="rounded-xl border border-gray-200 bg-white p-5">
          <h2 className="mb-4 text-sm font-medium text-gray-500">
            Cumulative Profit
          </h2>
          <ResponsiveContainer width="100%" height={260}>
            <AreaChart data={profitHistory}>
              <defs>
                <linearGradient id="profitGrad" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="5%" stopColor="#10b981" stopOpacity={0.3} />
                  <stop offset="95%" stopColor="#10b981" stopOpacity={0} />
                </linearGradient>
              </defs>
              <CartesianGrid strokeDasharray="3 3" stroke="#f0f0f0" />
              <XAxis dataKey="date" tick={{ fontSize: 12 }} />
              <YAxis tick={{ fontSize: 12 }} />
              <Tooltip />
              <Area
                type="monotone"
                dataKey="cumulative"
                stroke="#10b981"
                fill="url(#profitGrad)"
                strokeWidth={2}
              />
            </AreaChart>
          </ResponsiveContainer>
        </div>
      )}

      <div className="rounded-xl border border-gray-200 bg-white p-5">
        <h2 className="mb-4 text-sm font-medium text-gray-500">
          Recent Leads
        </h2>
        {!recentLeads || recentLeads.length === 0 ? (
          <p className="text-sm text-gray-400">
            No leads yet. Set up scraper tasks to start collecting data.
          </p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b text-left text-gray-500">
                  <th className="pb-2 font-medium">Product</th>
                  <th className="pb-2 font-medium">Buy</th>
                  <th className="pb-2 font-medium">Sell</th>
                  <th className="pb-2 font-medium">Margin</th>
                  <th className="pb-2 font-medium">Score</th>
                  <th className="pb-2 font-medium">Status</th>
                </tr>
              </thead>
              <tbody>
                {recentLeads.map((l) => (
                  <tr key={l.id} className="border-b last:border-0">
                    <td className="py-2 max-w-[240px] truncate">
                      <a
                        href={l.product_url}
                        target="_blank"
                        rel="noreferrer"
                        className="text-blue-600 hover:underline"
                      >
                        {l.product_title}
                      </a>
                    </td>
                    <td className="py-2">¥{l.estimated_buy_price}</td>
                    <td className="py-2">¥{l.estimated_sell_price}</td>
                    <td className="py-2 text-emerald-600">
                      ¥{l.estimated_margin}
                    </td>
                    <td className="py-2">{l.score}</td>
                    <td className="py-2">
                      <StatusBadge status={l.status} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}

function StatusBadge({ status }: { status: string }) {
  const colors: Record<string, string> = {
    new: "bg-blue-100 text-blue-700",
    reviewing: "bg-yellow-100 text-yellow-700",
    approved: "bg-emerald-100 text-emerald-700",
    executing: "bg-purple-100 text-purple-700",
    completed: "bg-gray-100 text-gray-600",
    expired: "bg-red-100 text-red-600",
  };
  return (
    <span
      className={`inline-block rounded-full px-2 py-0.5 text-xs font-medium ${colors[status] ?? "bg-gray-100 text-gray-600"}`}
    >
      {status}
    </span>
  );
}
