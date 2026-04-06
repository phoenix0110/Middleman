import clsx from "clsx";

interface Props {
  label: string;
  value: string | number;
  sub?: string;
  accent?: "green" | "red" | "blue" | "gray";
}

const ACCENT = {
  green: "text-emerald-600",
  red: "text-rose-600",
  blue: "text-blue-600",
  gray: "text-gray-600",
};

export default function StatCard({ label, value, sub, accent = "gray" }: Props) {
  return (
    <div className="rounded-xl border border-gray-200 bg-white p-5">
      <p className="text-sm text-gray-500">{label}</p>
      <p className={clsx("mt-1 text-2xl font-semibold", ACCENT[accent])}>
        {value}
      </p>
      {sub && <p className="mt-1 text-xs text-gray-400">{sub}</p>}
    </div>
  );
}
