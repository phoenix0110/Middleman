import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Play, Plus, Trash2 } from "lucide-react";
import { useState } from "react";

import { api, type CreateScrapeTask } from "../lib/api";

export default function ScraperPage() {
  const qc = useQueryClient();
  const [showForm, setShowForm] = useState(false);

  const { data: tasks } = useQuery({
    queryKey: ["scraper-tasks"],
    queryFn: api.scraper.tasks,
  });

  const { data: accountsData } = useQuery({
    queryKey: ["scraper-accounts"],
    queryFn: api.scraper.accounts,
  });

  const runTask = useMutation({
    mutationFn: (id: number) => api.scraper.runTask(id),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["scraper-tasks"] }),
  });

  const deleteTask = useMutation({
    mutationFn: (id: number) => api.scraper.deleteTask(id),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["scraper-tasks"] }),
  });

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-bold">Scraper</h1>
        <button
          onClick={() => setShowForm(!showForm)}
          className="flex items-center gap-1.5 rounded-lg bg-gray-900 px-3 py-1.5 text-sm font-medium text-white hover:bg-gray-800 transition"
        >
          <Plus size={16} /> New Task
        </button>
      </div>

      {showForm && (
        <TaskForm
          onCreated={() => {
            setShowForm(false);
            qc.invalidateQueries({ queryKey: ["scraper-tasks"] });
          }}
        />
      )}

      <div className="rounded-xl border border-gray-200 bg-white p-5">
        <h2 className="mb-3 text-sm font-medium text-gray-500">
          Accounts ({accountsData?.accounts.length ?? 0})
        </h2>
        {accountsData?.accounts.length ? (
          <div className="flex flex-wrap gap-2">
            {accountsData.accounts.map((a) => (
              <span key={a} className="rounded-full bg-gray-100 px-3 py-1 text-xs font-medium text-gray-600">
                {a}
              </span>
            ))}
          </div>
        ) : (
          <p className="text-sm text-gray-400">No accounts. Import cookies to add one.</p>
        )}
        <CookieImport onDone={() => qc.invalidateQueries({ queryKey: ["scraper-accounts"] })} />
      </div>

      {!tasks || tasks.length === 0 ? (
        <p className="text-gray-400">No scrape tasks configured.</p>
      ) : (
        <div className="overflow-x-auto rounded-xl border border-gray-200 bg-white">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b bg-gray-50 text-left text-gray-500">
                <th className="px-4 py-3 font-medium">Name</th>
                <th className="px-4 py-3 font-medium">Keywords</th>
                <th className="px-4 py-3 font-medium">Price Range</th>
                <th className="px-4 py-3 font-medium">Pages</th>
                <th className="px-4 py-3 font-medium">Last Run</th>
                <th className="px-4 py-3 font-medium">Actions</th>
              </tr>
            </thead>
            <tbody>
              {tasks.map((t) => (
                <tr key={t.id} className="border-b last:border-0 hover:bg-gray-50">
                  <td className="px-4 py-3 font-medium">{t.name}</td>
                  <td className="px-4 py-3 text-gray-600">{t.keywords}</td>
                  <td className="px-4 py-3 text-gray-600">
                    {t.min_price ?? "—"} – {t.max_price ?? "—"}
                  </td>
                  <td className="px-4 py-3">{t.max_pages}</td>
                  <td className="px-4 py-3 text-gray-400 text-xs">
                    {t.last_run_at ? new Date(t.last_run_at).toLocaleString() : "never"}
                  </td>
                  <td className="px-4 py-3">
                    <div className="flex gap-1">
                      <button
                        onClick={() => runTask.mutate(t.id)}
                        className="rounded-md bg-blue-50 p-1.5 text-blue-600 hover:bg-blue-100 transition"
                        title="Run now"
                      >
                        <Play size={14} />
                      </button>
                      <button
                        onClick={() => deleteTask.mutate(t.id)}
                        className="rounded-md bg-red-50 p-1.5 text-red-600 hover:bg-red-100 transition"
                        title="Delete"
                      >
                        <Trash2 size={14} />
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
  );
}

function TaskForm({ onCreated }: { onCreated: () => void }) {
  const [form, setForm] = useState<CreateScrapeTask>({
    name: "",
    keywords: "",
    max_pages: 5,
  });

  const create = useMutation({
    mutationFn: () => api.scraper.createTask(form),
    onSuccess: onCreated,
  });

  return (
    <div className="rounded-xl border border-gray-200 bg-white p-5 space-y-3">
      <div className="grid grid-cols-2 gap-3">
        <input
          placeholder="Task name"
          value={form.name}
          onChange={(e) => setForm({ ...form, name: e.target.value })}
          className="rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-gray-500 focus:outline-none"
        />
        <input
          placeholder="Keywords (comma separated)"
          value={form.keywords}
          onChange={(e) => setForm({ ...form, keywords: e.target.value })}
          className="rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-gray-500 focus:outline-none"
        />
        <input
          type="number"
          placeholder="Min price"
          onChange={(e) => setForm({ ...form, min_price: Number(e.target.value) || undefined })}
          className="rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-gray-500 focus:outline-none"
        />
        <input
          type="number"
          placeholder="Max price"
          onChange={(e) => setForm({ ...form, max_price: Number(e.target.value) || undefined })}
          className="rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-gray-500 focus:outline-none"
        />
      </div>
      <button
        onClick={() => create.mutate()}
        disabled={!form.name || !form.keywords}
        className="rounded-lg bg-gray-900 px-4 py-2 text-sm font-medium text-white hover:bg-gray-800 disabled:opacity-40 transition"
      >
        Create Task
      </button>
    </div>
  );
}

function CookieImport({ onDone }: { onDone: () => void }) {
  const [name, setName] = useState("default");
  const [str, setStr] = useState("");
  const [open, setOpen] = useState(false);

  const importMut = useMutation({
    mutationFn: () => api.scraper.importCookies(name, str),
    onSuccess: () => {
      setStr("");
      setOpen(false);
      onDone();
    },
  });

  if (!open) {
    return (
      <button
        onClick={() => setOpen(true)}
        className="mt-3 text-xs text-blue-600 hover:underline"
      >
        + Import cookies
      </button>
    );
  }

  return (
    <div className="mt-3 space-y-2">
      <input
        placeholder="Account name"
        value={name}
        onChange={(e) => setName(e.target.value)}
        className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm"
      />
      <textarea
        placeholder="Paste cookie string here..."
        value={str}
        onChange={(e) => setStr(e.target.value)}
        rows={3}
        className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm"
      />
      <button
        onClick={() => importMut.mutate()}
        disabled={!str}
        className="rounded-lg bg-gray-900 px-3 py-1.5 text-sm font-medium text-white hover:bg-gray-800 disabled:opacity-40"
      >
        Import
      </button>
    </div>
  );
}
