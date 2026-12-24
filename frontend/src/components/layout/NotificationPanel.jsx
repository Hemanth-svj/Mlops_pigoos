import { AlertTriangle, Bell, Info, ShieldAlert, X } from "lucide-react";
import StatusBadge from "../common/StatusBadge";

export default function NotificationPanel({ open, alerts = [], onClose }) {
  if (!open) return null;

  const iconForLevel = (level) => {
    if (level === "critical") return <ShieldAlert className="w-4 h-4 text-rose-600 shrink-0 mt-0.5" />;
    if (level === "warning") return <AlertTriangle className="w-4 h-4 text-amber-600 shrink-0 mt-0.5" />;
    return <Info className="w-4 h-4 text-emerald-700 shrink-0 mt-0.5" />;
  };

  return (
    <div
      role="region"
      aria-label="Farm Notifications"
      className="absolute right-4 top-14 z-50 w-80 sm:w-96 max-h-[75vh] flex flex-col rounded-xl border border-slate-200 bg-white shadow-xl"
    >
      <div className="px-4 py-3 border-b border-slate-200 flex items-center justify-between">
        <div className="flex items-center gap-2">
          <Bell className="w-4 h-4 text-emerald-800" />
          <h3 className="text-sm font-semibold text-slate-900">Alerts &amp; Notifications</h3>
        </div>
        <button
          type="button"
          onClick={onClose}
          className="p-1 rounded-md text-slate-400 hover:text-slate-700 hover:bg-slate-100"
          aria-label="Close notifications"
        >
          <X className="w-4 h-4" />
        </button>
      </div>

      <div className="overflow-y-auto divide-y divide-slate-100 p-2">
        {alerts.length === 0 ? (
          <div className="py-8 px-4 text-center text-xs text-slate-500">
            No active alerts from farm database.
          </div>
        ) : (
          alerts.map((alert) => (
            <div key={alert.id} className="p-2.5 rounded-lg hover:bg-slate-50 flex items-start gap-2.5">
              {iconForLevel(alert.level)}
              <div className="min-w-0 flex-1">
                <div className="flex items-center justify-between gap-2">
                  <p className="text-xs font-semibold text-slate-900 truncate">{alert.title}</p>
                  <StatusBadge label={alert.level} variant={alert.level} />
                </div>
                <p className="text-xs text-slate-600 mt-0.5 leading-snug">{alert.description}</p>
              </div>
            </div>
          ))
        )}
      </div>
    </div>
  );
}
