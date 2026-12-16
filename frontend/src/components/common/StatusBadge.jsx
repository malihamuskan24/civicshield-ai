const STATUS_STYLES = {
  open: "bg-red-100 text-red-700 border-red-200",
  in_progress: "bg-amber-100 text-amber-800 border-amber-200",
  resolved: "bg-emerald-100 text-emerald-700 border-emerald-200",
  duplicate: "bg-slate-100 text-slate-700 border-slate-200",
  rejected: "bg-slate-100 text-slate-500 border-slate-200",
};

const STATUS_LABELS = {
  open: "Open",
  in_progress: "In Progress",
  resolved: "Resolved",
  duplicate: "Duplicate",
  rejected: "Rejected",
};

export default function StatusBadge({ status }) {
  const key = (status || "open").toLowerCase();
  const style = STATUS_STYLES[key] || "bg-blue-100 text-blue-700 border-blue-200";
  const label = STATUS_LABELS[key] || status;

  return (
    <span className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-semibold ${style}`}>
      {label}
    </span>
  );
}
