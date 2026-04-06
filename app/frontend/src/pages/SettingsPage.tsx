import { useQuery } from "@tanstack/react-query";
import { CheckCircle, XCircle } from "lucide-react";

import { api } from "../lib/api";

export default function SettingsPage() {
  const { data: settings } = useQuery({
    queryKey: ["settings"],
    queryFn: api.settings.get,
  });

  if (!settings) return <p className="text-gray-400">Loading settings...</p>;

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold">Settings</h1>

      <Section title="AI Model">
        <Row label="Base URL" value={settings.openai_base_url} />
        <Row label="Model" value={settings.openai_model_name} />
        <Row
          label="API Key"
          value={
            <StatusIcon ok={settings.has_api_key} label={settings.has_api_key ? "Configured" : "Missing"} />
          }
        />
      </Section>

      <Section title="Scraper">
        <Row label="Headless Mode" value={settings.run_headless ? "On" : "Off"} />
        <Row label="Delay" value={`${settings.scrape_delay_min}–${settings.scrape_delay_max}s`} />
      </Section>

      <Section title="Notifications">
        <Row
          label="ntfy.sh"
          value={<StatusIcon ok={settings.notifications.ntfy_configured} />}
        />
        <Row
          label="Bark"
          value={<StatusIcon ok={settings.notifications.bark_configured} />}
        />
        <Row
          label="Telegram"
          value={<StatusIcon ok={settings.notifications.telegram_configured} />}
        />
      </Section>

      <div className="rounded-xl border border-gray-200 bg-white p-5">
        <p className="text-sm text-gray-500">
          Settings are configured via environment variables in <code className="text-xs bg-gray-100 px-1 py-0.5 rounded">.env</code>.
          Edit the file and restart the backend to apply changes.
        </p>
      </div>
    </div>
  );
}

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <div className="rounded-xl border border-gray-200 bg-white p-5">
      <h2 className="mb-3 text-sm font-medium text-gray-500">{title}</h2>
      <div className="space-y-2">{children}</div>
    </div>
  );
}

function Row({ label, value }: { label: string; value: React.ReactNode }) {
  return (
    <div className="flex items-center justify-between py-1.5">
      <span className="text-sm text-gray-600">{label}</span>
      <span className="text-sm font-medium">{value}</span>
    </div>
  );
}

function StatusIcon({ ok, label }: { ok: boolean; label?: string }) {
  return (
    <span className={`flex items-center gap-1 text-sm ${ok ? "text-emerald-600" : "text-gray-400"}`}>
      {ok ? <CheckCircle size={16} /> : <XCircle size={16} />}
      {label ?? (ok ? "Configured" : "Not configured")}
    </span>
  );
}
