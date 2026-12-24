export default function StatCard({ title, value, subtitle, icon: Icon, tone = "default" }) {
  const toneStyles = {
    default: "bg-emerald-50 text-emerald-800",
    warning: "bg-amber-50 text-amber-700",
    critical: "bg-rose-50 text-rose-700",
    neutral: "bg-slate-100 text-slate-700",
  };

  return (
    <div className="bg-white rounded-xl border border-slate-200 p-4 sm:p-5 shadow-sm flex items-start justify-between gap-3">
      <div className="min-w-0">
        <p className="text-xs font-medium text-slate-500 truncate">{title}</p>
        <p className="mt-1.5 text-2xl font-semibold text-slate-900 tracking-tight">{value}</p>
        {subtitle && <p className="mt-1 text-xs text-slate-500 truncate">{subtitle}</p>}
      </div>
      {Icon && (
        <div
          className={`w-10 h-10 rounded-lg flex items-center justify-center shrink-0 ${
            toneStyles[tone] || toneStyles.default
          }`}
        >
          <Icon className="w-5 h-5" />
        </div>
      )}
    </div>
  );
}
