import { Link } from "react-router-dom";
import { ArrowLeft, CheckCircle2, Clock } from "lucide-react";
import AppLayout from "../components/layout/AppLayout";

export default function ModulePlaceholderPage({ moduleItem }) {
  const Icon = moduleItem.icon;
  const backendReady = moduleItem.stage === "Stage 4 UI";

  return (
    <AppLayout pageTitle={moduleItem.label}>
      <div className="max-w-2xl mx-auto mt-6 bg-white rounded-2xl border border-slate-200 p-6 sm:p-8 shadow-sm space-y-5">
        <div className="flex items-start justify-between gap-4">
          <div className="flex items-center gap-3">
            <div className="w-11 h-11 rounded-xl bg-emerald-50 border border-emerald-200 flex items-center justify-center">
              <Icon className="w-5 h-5 text-emerald-800" />
            </div>
            <div>
              <h2 className="text-lg font-semibold text-slate-900">{moduleItem.label}</h2>
              <p className="text-xs text-slate-500">Scheduled UI Module · {moduleItem.stage}</p>
            </div>
          </div>

          <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-emerald-50 border border-emerald-200 text-xs font-medium text-emerald-800">
            {backendReady ? (
              <>
                <CheckCircle2 className="w-3.5 h-3.5" /> Backend API Active
              </>
            ) : (
              <>
                <Clock className="w-3.5 h-3.5" /> Planned ({moduleItem.stage})
              </>
            )}
          </span>
        </div>

        <p className="text-sm text-slate-600 leading-relaxed">{moduleItem.description}</p>

        <div className="rounded-xl bg-slate-50 border border-slate-200 p-4 text-xs text-slate-600 space-y-1">
          <p className="font-semibold text-slate-800">Stage 3 Foundation Status</p>
          <p>
            Navigation, authentication, and role-based route protection are active for this
            module. Full interactive forms and tables will be implemented in {moduleItem.stage}
            without any fake or placeholder farm records.
          </p>
        </div>

        <div className="pt-1">
          <Link
            to="/dashboard"
            className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-emerald-900 hover:bg-emerald-800 text-white text-xs font-medium"
          >
            <ArrowLeft className="w-3.5 h-3.5" />
            Back to Dashboard
          </Link>
        </div>
      </div>
    </AppLayout>
  );
}
