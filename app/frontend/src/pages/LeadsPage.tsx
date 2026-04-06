import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";

import { api, type LeadRow } from "../lib/api";

const STATUSES = ["all", "new", "reviewing", "approved", "executing", "completed", "expired"];

export default function LeadsPage() {
  const [filter, setFilter] = useState("all");
  const qc = useQueryClient();

  const { data: leads, isLoading } = useQuery({
    queryKey: ["leads", filter],
    queryFn: () => api.leads.list(filter === "all" ? undefined : filter),
  });

  const mutation = useMutation({
    mutationFn: ({ id, status }: { id: number; status: string }) =>
      api.leads.update(id, status),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["leads"] }),
  });

  const createTrade = useMutation({
    mutationFn: (leadId: number) => api.trades.create(leadId),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["leads"] });
      qc.invalidateQueries({ queryKey: ["trades"] });
    },
  });

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-bold">Leads</h1>
        <div className="flex gap-1">
          {STATUSES.map((s) => (
            <button
              key={s}
              onClick={() => setFilter(s)}
              className={`rounded-lg px-3 py-1 text-xs font-medium transition ${
                filter === s
                  ? "bg-gray-900 text-white"
                  : "bg-gray-100 text-gray-600 hover:bg-gray-200"
              }`}
            >
              {s}
            </button>
          ))}
        </div>
      </div>

      {isLoading ? (
        <p className="text-gray-400">Loading...</p>
      ) : !leads || leads.length === 0 ? (
        <p className="text-gray-400">No leads found.</p>
      ) : (
        <div className="overflow-x-auto rounded-xl border border-gray-200 bg-white">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b bg-gray-50 text-left text-gray-500">
                <th className="px-4 py-3 font-medium">Product</th>
                <th className="px-4 py-3 font-medium">Buy</th>
                <th className="px-4 py-3 font-medium">Sell</th>
                <th className="px-4 py-3 font-medium">Margin</th>
                <th className="px-4 py-3 font-medium">Score</th>
                <th className="px-4 py-3 font-medium">Status</th>
                <th className="px-4 py-3 font-medium">Actions</th>
              </tr>
            </thead>
            <tbody>
              {leads.map((l) => (
                <LeadTableRow
                  key={l.id}
                  lead={l}
                  onApprove={() => mutation.mutate({ id: l.id, status: "approved" })}
                  onReject={() => mutation.mutate({ id: l.id, status: "expired" })}
                  onExecute={() => createTrade.mutate(l.id)}
                />
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

function LeadTableRow({
  lead,
  onApprove,
  onReject,
  onExecute,
}: {
  lead: LeadRow;
  onApprove: () => void;
  onReject: () => void;
  onExecute: () => void;
}) {
  return (
    <tr className="border-b last:border-0 hover:bg-gray-50">
      <td className="px-4 py-3 max-w-[260px] truncate">
        <a
          href={lead.product_url}
          target="_blank"
          rel="noreferrer"
          className="text-blue-600 hover:underline"
        >
          {lead.product_title}
        </a>
        <div className="text-xs text-gray-400">
          {new Date(lead.detected_at).toLocaleDateString()}
        </div>
      </td>
      <td className="px-4 py-3">¥{lead.estimated_buy_price}</td>
      <td className="px-4 py-3">¥{lead.estimated_sell_price}</td>
      <td className="px-4 py-3 font-medium text-emerald-600">
        ¥{lead.estimated_margin}
      </td>
      <td className="px-4 py-3">{lead.score}</td>
      <td className="px-4 py-3">
        <span
          className={`inline-block rounded-full px-2 py-0.5 text-xs font-medium ${statusColor(lead.status)}`}
        >
          {lead.status}
        </span>
      </td>
      <td className="px-4 py-3">
        <div className="flex gap-1">
          {lead.status === "new" && (
            <>
              <Btn onClick={onApprove} color="green">Approve</Btn>
              <Btn onClick={onReject} color="red">Skip</Btn>
            </>
          )}
          {lead.status === "approved" && (
            <Btn onClick={onExecute} color="blue">Execute</Btn>
          )}
        </div>
      </td>
    </tr>
  );
}

function Btn({
  onClick,
  color,
  children,
}: {
  onClick: () => void;
  color: "green" | "red" | "blue";
  children: React.ReactNode;
}) {
  const cls: Record<string, string> = {
    green: "bg-emerald-50 text-emerald-700 hover:bg-emerald-100",
    red: "bg-red-50 text-red-700 hover:bg-red-100",
    blue: "bg-blue-50 text-blue-700 hover:bg-blue-100",
  };
  return (
    <button
      onClick={onClick}
      className={`rounded-md px-2 py-1 text-xs font-medium transition ${cls[color]}`}
    >
      {children}
    </button>
  );
}

function statusColor(s: string) {
  const m: Record<string, string> = {
    new: "bg-blue-100 text-blue-700",
    reviewing: "bg-yellow-100 text-yellow-700",
    approved: "bg-emerald-100 text-emerald-700",
    executing: "bg-purple-100 text-purple-700",
    completed: "bg-gray-100 text-gray-600",
    expired: "bg-red-100 text-red-600",
  };
  return m[s] ?? "bg-gray-100 text-gray-600";
}
