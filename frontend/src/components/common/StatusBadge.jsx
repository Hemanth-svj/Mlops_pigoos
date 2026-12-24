const VARIANT_STYLES = {
  success: "bg-emerald-50 text-emerald-800 border-emerald-200",
  healthy: "bg-emerald-50 text-emerald-800 border-emerald-200",
  completed: "bg-emerald-50 text-emerald-800 border-emerald-200",
  recovered: "bg-emerald-50 text-emerald-800 border-emerald-200",
  paid: "bg-emerald-50 text-emerald-800 border-emerald-200",
  received: "bg-emerald-50 text-emerald-800 border-emerald-200",
  active: "bg-emerald-50 text-emerald-800 border-emerald-200",
  warning: "bg-amber-50 text-amber-800 border-amber-200",
  scheduled: "bg-amber-50 text-amber-800 border-amber-200",
  upcoming: "bg-amber-50 text-amber-800 border-amber-200",
  pending: "bg-amber-50 text-amber-800 border-amber-200",
  partial: "bg-amber-50 text-amber-800 border-amber-200",
  partially_paid: "bg-amber-50 text-amber-800 border-amber-200",
  due_today: "bg-orange-50 text-orange-800 border-orange-200",
  under_observation: "bg-amber-50 text-amber-800 border-amber-200",
  under_treatment: "bg-orange-50 text-orange-800 border-orange-200",
  ongoing: "bg-orange-50 text-orange-800 border-orange-200",
  moderate: "bg-amber-50 text-amber-800 border-amber-200",
  critical: "bg-rose-50 text-rose-800 border-rose-200",
  sick: "bg-rose-50 text-rose-800 border-rose-200",
  quarantined: "bg-rose-50 text-rose-800 border-rose-200",
  isolated: "bg-rose-50 text-rose-800 border-rose-200",
  severe: "bg-rose-50 text-rose-800 border-rose-200",
  overdue: "bg-rose-50 text-rose-800 border-rose-200",
  deceased: "bg-slate-200 text-slate-800 border-slate-300",
  chronic: "bg-amber-50 text-amber-800 border-amber-200",
  skipped: "bg-slate-100 text-slate-600 border-slate-200",
  inactive: "bg-slate-100 text-slate-600 border-slate-200",
  mild: "bg-emerald-50 text-emerald-800 border-emerald-200",
  open: "bg-amber-50 text-amber-800 border-amber-200",
  in_progress: "bg-orange-50 text-orange-800 border-orange-200",
  resolved: "bg-emerald-50 text-emerald-800 border-emerald-200",
  closed: "bg-slate-100 text-slate-700 border-slate-200",
  released: "bg-emerald-50 text-emerald-800 border-emerald-200",
  high: "bg-rose-50 text-rose-800 border-rose-200",
  medium: "bg-amber-50 text-amber-800 border-amber-200",
  low: "bg-slate-100 text-slate-700 border-slate-200",
  info: "bg-slate-100 text-slate-700 border-slate-200",
  neutral: "bg-slate-100 text-slate-700 border-slate-200",
};

export default function StatusBadge({ label, variant = "neutral" }) {
  const key = String(variant || "neutral").toLowerCase();
  const style = VARIANT_STYLES[key] || VARIANT_STYLES.neutral;
  return (
    <span
      className={`inline-flex items-center px-2 py-0.5 rounded-md border text-[11px] font-medium capitalize ${style}`}
    >
      {String(label || variant).replaceAll("_", " ")}
    </span>
  );
}
