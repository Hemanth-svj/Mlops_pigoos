import { useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { ArrowLeft, Info } from "lucide-react";
import { extractApiError } from "../api/client";
import { getFarrowingDetails } from "../api/farrowingService";
import ErrorMessage from "../components/common/ErrorMessage";
import LoadingSpinner from "../components/common/LoadingSpinner";
import StatCard from "../components/common/StatCard";
import StatusBadge from "../components/common/StatusBadge";
import AppLayout from "../components/layout/AppLayout";
import { BREEDING_STAGE_LABELS, formatDate } from "../utils/formatters";

export default function FarrowingDetailPage() {
  const { farrowingId } = useParams();
  const [details, setDetails] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const loadDetails = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const data = await getFarrowingDetails(farrowingId);
      setDetails(data);
    } catch (err) {
      setError(extractApiError(err, "Failed to load farrowing record details."));
    } finally {
      setLoading(false);
    }
  }, [farrowingId]);

  useEffect(() => {
    loadDetails();
  }, [loadDetails]);

  const farrowing = details?.farrowing;
  const sow = details?.sow;
  const breeding = details?.breeding_record;

  return (
    <AppLayout pageTitle={farrowing ? `Farrowing #${farrowing.id}` : "Farrowing Details"}>
      <div className="space-y-5">
        <Link
          to="/farrowing"
          className="inline-flex items-center gap-1.5 text-xs font-medium text-emerald-800 hover:text-emerald-950"
        >
          <ArrowLeft className="w-4 h-4" />
          Back to Farrowing Management
        </Link>

        {error && <ErrorMessage message={error} onRetry={loadDetails} />}

        {loading ? (
          <div className="bg-white rounded-xl border border-slate-200 p-10">
            <LoadingSpinner label="Loading farrowing details..." size="lg" />
          </div>
        ) : farrowing ? (
          <>
            {/* Litter Statistics KPIs */}
            <section className="grid grid-cols-2 sm:grid-cols-4 gap-4">
              <StatCard title="Total Piglets Born" value={farrowing.total_born} />
              <StatCard title="Live Piglets" value={farrowing.born_alive} />
              <StatCard
                title="Stillborn / Mummified"
                value={`${farrowing.stillborn} / ${farrowing.mummified}`}
                tone={farrowing.stillborn + farrowing.mummified > 0 ? "warning" : "neutral"}
              />
              <StatCard
                title="Male / Female"
                value={
                  farrowing.male_piglets != null || farrowing.female_piglets != null
                    ? `${farrowing.male_piglets ?? "—"} / ${farrowing.female_piglets ?? "—"}`
                    : "Not Recorded"
                }
              />
            </section>

            {/* Sow & Breeding Linkage */}
            <section className="grid grid-cols-1 lg:grid-cols-2 gap-5">
              <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm space-y-3">
                <div className="flex items-center justify-between">
                  <h3 className="text-sm font-semibold text-slate-900">Sow Profile Summary</h3>
                  <Link
                    to={`/pigs/${sow.id}`}
                    className="text-xs font-medium text-emerald-800 hover:underline"
                  >
                    Open Full Pig Profile
                  </Link>
                </div>
                <div className="grid grid-cols-2 gap-3 text-xs">
                  <div>
                    <p className="text-slate-500">Pig ID</p>
                    <p className="font-semibold text-slate-900">{sow.pig_code}</p>
                  </div>
                  <div>
                    <p className="text-slate-500">Name / Tag</p>
                    <p className="font-semibold text-slate-900">{sow.name_or_tag || "—"}</p>
                  </div>
                  <div>
                    <p className="text-slate-500">Parity Count</p>
                    <p className="font-semibold text-slate-900">{sow.parity_count}</p>
                  </div>
                  <div>
                    <p className="text-slate-500">Health Status</p>
                    <StatusBadge label={sow.health_status} variant={sow.health_status} />
                  </div>
                </div>
              </div>

              <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm space-y-3">
                <div className="flex items-center justify-between">
                  <h3 className="text-sm font-semibold text-slate-900">Related Breeding History</h3>
                  <StatusBadge
                    label={BREEDING_STAGE_LABELS[breeding.lifecycle_stage] || breeding.lifecycle_stage}
                    variant="healthy"
                  />
                </div>
                <div className="grid grid-cols-2 gap-3 text-xs">
                  <div>
                    <p className="text-slate-500">Breeding Record</p>
                    <p className="font-semibold text-slate-900">
                      #{breeding.id} (Cycle {breeding.cycle_number})
                    </p>
                  </div>
                  <div>
                    <p className="text-slate-500">Mating Date &amp; Method</p>
                    <p className="font-semibold text-slate-900">
                      {formatDate(breeding.mating_date)} ({breeding.mating_type})
                    </p>
                  </div>
                  <div>
                    <p className="text-slate-500">Expected Farrowing (Est.)</p>
                    <p className="font-semibold text-slate-900">
                      {formatDate(breeding.expected_farrowing_date)}
                    </p>
                  </div>
                  <div>
                    <p className="text-slate-500">Actual Farrowing Date</p>
                    <p className="font-semibold text-slate-900">
                      {formatDate(farrowing.actual_farrowing_date)}
                    </p>
                  </div>
                </div>
              </div>
            </section>

            {/* Farrowing Notes, Weaning & Audit Metadata */}
            <section className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm space-y-4 text-xs">
              <h3 className="text-sm font-semibold text-slate-900">
                Delivery, Weaning &amp; Record Audit Details
              </h3>
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
                <div>
                  <p className="text-slate-500">Farrowing Pen</p>
                  <p className="font-semibold text-slate-900 mt-0.5">
                    {details.pen_name || "Unassigned"}
                  </p>
                </div>
                <div>
                  <p className="text-slate-500">Avg Birth Weight</p>
                  <p className="font-semibold text-slate-900 mt-0.5">
                    {farrowing.avg_birth_weight_kg != null
                      ? `${farrowing.avg_birth_weight_kg} kg`
                      : "—"}
                  </p>
                </div>
                <div>
                  <p className="text-slate-500">Weaning Date / Count</p>
                  <p className="font-semibold text-slate-900 mt-0.5">
                    {farrowing.weaning_date
                      ? `${formatDate(farrowing.weaning_date)} (${farrowing.weaned_count ?? "—"} weaned)`
                      : "Not weaned yet"}
                  </p>
                </div>
                <div>
                  <p className="text-slate-500">Sow Condition</p>
                  <p className="font-semibold text-slate-900 mt-0.5">
                    {farrowing.post_farrowing_sow_condition || "—"}
                  </p>
                </div>
              </div>

              <div className="rounded-lg bg-slate-50 border border-slate-200 p-3 text-slate-700 space-y-1">
                <p className="font-semibold text-slate-900">Farrowing Notes</p>
                <p>{farrowing.notes || "No notes recorded."}</p>
              </div>

              <div className="flex flex-wrap gap-6 text-[11px] text-slate-500 pt-1">
                <span>Recorded By: {details.recorded_by_name || "Authorized User"}</span>
                <span>Created: {new Date(farrowing.created_at).toLocaleString()}</span>
                {farrowing.updated_at && (
                  <span>Updated: {new Date(farrowing.updated_at).toLocaleString()}</span>
                )}
              </div>

              <div className="rounded-lg bg-slate-50 border border-slate-200 p-3 text-[11px] text-slate-600 flex items-start gap-2">
                <Info className="w-4 h-4 text-emerald-700 shrink-0 mt-0.5" />
                <span>
                  Individual piglet profiles are not auto-created from farrowing litters. Register
                  retained piglets individually in Pig Management when ear-tagged.
                </span>
              </div>
            </section>
          </>
        ) : null}
      </div>
    </AppLayout>
  );
}
