import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import StatCard from "../components/StatCard";
import { api, type TradeRow } from "../lib/api";

const NEXT_STATUS: Record<string, string> = {
  sourced: "in_hand",
  in_hand: "listed",
  listed: "sold",
  sold: "shipped",
  shipped: "completed",
};

export default function TradesPage() {
  const qc = useQueryClient();

  const { data: trades, isLoading } = useQuery({
    queryKey: ["trades"],
    queryFn: () => api.trades.list(),
  });

  const { data: summary } = useQuery({
    queryKey: ["trades-summary"],
    queryFn: api.trades.summary,
  });

  const advance = useMutation({
    mutationFn: ({ id, status }: { id: number; status: string }) =>
      api.trades.update(id, { status }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["trades"] });
      qc.invalidateQueries({ queryKey: ["trades-summary"] });
    },
  });

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold">Trades</h1>

      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <StatCard
          label="Completed Trades"
          value={summary?.completed_trades ?? "—"}
        />
        <StatCard
          label="Total Profit"
          value={summary ? `¥${summary.total_profit}` : "—"}
          accent={summary && summary.total_profit > 0 ? "green" : "gray"}
        />
        <StatCard
          label="Avg ROI"
          value={summary ? `${summary.avg_roi_pct}%` : "—"}
          accent="blue"
        />
        <StatCard
          label="Capital Deployed"
          value={summary ? `¥${summary.capital_deployed}` : "—"}
        />
      </div>

      {isLoading ? (
        <p className="text-gray-400">Loading...</p>
      ) : !trades || trades.length === 0 ? (
        <p className="text-gray-400">No trades yet. Approve a lead to create one.</p>
      ) : (
        <div className="overflow-x-auto rounded-xl border border-gray-200 bg-white">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b bg-gray-50 text-left text-gray-500">
                <th className="px-4 py-3 font-medium">#</th>
                <th className="px-4 py-3 font-medium">Buy Price</th>
                <th className="px-4 py-3 font-medium">Sell Price</th>
                <th className="px-4 py-3 font-medium">Profit</th>
                <th className="px-4 py-3 font-medium">ROI</th>
                <th className="px-4 py-3 font-medium">Status</th>
                <th className="px-4 py-3 font-medium">Action</th>
              </tr>
            </thead>
            <tbody>
              {trades.map((t) => (
                <TradeTableRow
                  key={t.id}
                  trade={t}
                  onAdvance={() => {
                    const next = NEXT_STATUS[t.status];
                    if (next) advance.mutate({ id: t.id, status: next });
                  }}
                />
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

function TradeTableRow({
  trade,
  onAdvance,
}: {
  trade: TradeRow;
  onAdvance: () => void;
}) {
  const next = NEXT_STATUS[trade.status];
  return (
    <tr className="border-b last:border-0 hover:bg-gray-50">
      <td className="px-4 py-3 font-mono text-gray-400">#{trade.id}</td>
      <td className="px-4 py-3">¥{trade.buy_price}</td>
      <td className="px-4 py-3">
        {trade.sell_price != null ? `¥${trade.sell_price}` : "—"}
      </td>
      <td className={`px-4 py-3 font-medium ${trade.profit != null && trade.profit > 0 ? "text-emerald-600" : trade.profit != null && trade.profit < 0 ? "text-red-600" : ""}`}>
        {trade.profit != null ? `¥${trade.profit}` : "—"}
      </td>
      <td className="px-4 py-3">
        {trade.roi != null ? `${trade.roi}%` : "—"}
      </td>
      <td className="px-4 py-3">
        <span className={`inline-block rounded-full px-2 py-0.5 text-xs font-medium ${tradeStatusColor(trade.status)}`}>
          {trade.status}
        </span>
      </td>
      <td className="px-4 py-3">
        {next && (
          <button
            onClick={onAdvance}
            className="rounded-md bg-gray-100 px-2 py-1 text-xs font-medium text-gray-700 hover:bg-gray-200 transition"
          >
            → {next}
          </button>
        )}
      </td>
    </tr>
  );
}

function tradeStatusColor(s: string) {
  const m: Record<string, string> = {
    sourced: "bg-yellow-100 text-yellow-700",
    in_hand: "bg-blue-100 text-blue-700",
    listed: "bg-purple-100 text-purple-700",
    sold: "bg-emerald-100 text-emerald-700",
    shipped: "bg-cyan-100 text-cyan-700",
    completed: "bg-gray-100 text-gray-600",
    cancelled: "bg-red-100 text-red-600",
  };
  return m[s] ?? "bg-gray-100 text-gray-600";
}
