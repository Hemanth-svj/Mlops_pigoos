import { ShieldBan } from "lucide-react";
import { Link } from "react-router-dom";
import AppLayout from "../components/layout/AppLayout";
import { ROLE_LABELS } from "../config/navigation";
import { useAuth } from "../context/AuthContext";

export default function AccessDeniedPage({ requiredRoles = [] }) {
  const { user } = useAuth();

  return (
    <AppLayout pageTitle="Access Denied">
      <div className="max-w-lg mx-auto mt-10 bg-white rounded-2xl border border-slate-200 p-6 sm:p-8 text-center shadow-sm space-y-4">
        <div className="w-12 h-12 rounded-full bg-rose-50 border border-rose-200 flex items-center justify-center mx-auto">
          <ShieldBan className="w-6 h-6 text-rose-600" />
        </div>
        <h2 className="text-lg font-semibold text-slate-900">Access Restricted</h2>
        <p className="text-sm text-slate-600">
          Your current role (
          <strong>{ROLE_LABELS[user?.role] || user?.role || "Unknown"}</strong>) does not have
          permission to view this section.
        </p>
        {requiredRoles.length > 0 && (
          <p className="text-xs text-slate-500">
            Permitted roles:{" "}
            {requiredRoles.map((r) => ROLE_LABELS[r] || r).join(", ")}
          </p>
        )}
        <div className="pt-2">
          <Link
            to="/dashboard"
            className="inline-flex items-center justify-center px-4 py-2 rounded-lg bg-emerald-900 hover:bg-emerald-800 text-white text-xs font-medium"
          >
            Return to Dashboard
          </Link>
        </div>
      </div>
    </AppLayout>
  );
}
