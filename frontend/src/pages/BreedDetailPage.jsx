import { useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { Activity, ArrowLeft, Dna, Users } from "lucide-react";
import { getBreedSummary } from "../api/breedService";
import { extractApiError } from "../api/client";
import { listPigs } from "../api/pigService";
import DataTable from "../components/common/DataTable";
import EmptyState from "../components/common/EmptyState";
import ErrorMessage from "../components/common/ErrorMessage";
import LoadingSpinner from "../components/common/LoadingSpinner";
import StatCard from "../components/common/StatCard";
import StatusBadge from "../components/common/StatusBadge";
import AppLayout from "../components/layout/AppLayout";
import { calculateAgeLabel, formatDate } from "../utils/formatters";

export default function BreedDetailPage() {
  const { breedId } = useParams();
  const [summary, setSummary] = useState(null);
  const [pigs, setPigs] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const loadBreedDetail = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [sumRes, pigRes] = await Promise.all([
        getBreedSummary(breedId),
        listPigs({ breed_id: breedId, is_active: undefined, page_size: 100 }),
      ]);
      setSummary(sumRes);
      setPigs(pigRes.items || []);
    } catch (err) {
      setError(extractApiError(err, "Failed to load breed details."));
    } finally {
      setLoading(false);
    }
  }, [breedId]);

  useEffect(() => {
    loadBreedDetail();
  }, [loadBreedDetail]);

  const breed = summary?.breed;
  const healthEntries = Object.entries(summary?.health_status_distribution || {});

  return (
    <AppLayout pageTitle={breed ? `Breed · ${breed.breed_name}` : "Breed Details"}>
      <div className="space-y-5">
        <Link
          to="/breeds"
          className="inline-flex items-center gap-1.5 text-xs font-medium text-emerald-800 hover:text-emerald-950"
        >
          <ArrowLeft className="w-4 h-4" />
          Back to Breed Management
        </Link>

        {error && <ErrorMessage message={error} onRetry={loadBreedDetail} />}

        {loading ? (
          <div className="bg-white rounded-xl border border-slate-200 p-10">
            <LoadingSpinner label="Loading breed details..." size="lg" />
          </div>
        ) : breed ? (
          <>
            {/* Breed Overview Card */}
            <section className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 pb-3">
                <div>
                  <div className="flex items-center gap-2.5">
                    <h2 className="text-xl font-semibold text-slate-900">{breed.breed_name}</h2>
                    <StatusBadge
                      label={breed.is_active ? "Active" : "Inactive"}
                      variant={breed.is_active ? "healthy" : "neutral"}
                    />
                  </div>
                  <p className="text-xs text-slate-500 mt-0.5">
                    Breed Code: <strong>{breed.breed_code}</strong> · Origin:{" "}
                    {breed.origin_region || "Not specified"}
                  </p>
                </div>
                <StatusBadge
                  label={
                    breed.data_origin === "configurable_placeholder"
                      ? "Configurable Placeholder"
                      : "Farm Verified"
                  }
                  variant={breed.data_origin === "configurable_placeholder" ? "warning" : "success"}
                />
              </div>

              <div className="grid grid-cols-2 sm:grid-cols-4 gap-4 text-xs">
                <div>
                  <p className="text-slate-500">Avg Gestation Days</p>
                  <p className="font-semibold text-slate-900 mt-0.5">
                    {breed.avg_gestation_days} days
                  </p>
                </div>
                <div>
                  <p className="text-slate-500">Target Weaning Days</p>
                  <p className="font-semibold text-slate-900 mt-0.5">
                    {breed.target_weaning_days ?? "—"} days
                  </p>
                </div>
                <div>
                  <p className="text-slate-500">Benchmark Litter Size</p>
                  <p className="font-semibold text-slate-900 mt-0.5">
                    {breed.avg_litter_size ?? "—"}
                  </p>
                </div>
                <div>
                  <p className="text-slate-500">Created</p>
                  <p className="font-semibold text-slate-900 mt-0.5">
                    {formatDate(breed.created_at)}
                  </p>
                </div>
              </div>

              <div className="rounded-lg bg-slate-50 border border-slate-200 p-3 text-xs text-slate-700">
                <p className="font-semibold text-slate-900 mb-0.5">Description &amp; Notes</p>
                <p>{breed.notes || "No description or notes recorded."}</p>
              </div>
            </section>

            {/* KPIs: Total, Male, Female */}
            <section className="grid grid-cols-1 sm:grid-cols-3 gap-4">
              <StatCard
                title="Total Registered Pigs"
                value={summary.total_pigs}
                subtitle={`${summary.active_pigs} active`}
                icon={Dna}
              />
              <StatCard
                title="Male Pigs"
                value={summary.male_count}
                subtitle="Boars & male growers"
                icon={Users}
              />
              <StatCard
                title="Female Pigs"
                value={summary.female_count}
                subtitle="Sows, gilts & female growers"
                icon={Activity}
              />
            </section>

            {/* Health Distribution */}
            <section className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm space-y-3">
              <h3 className="text-sm font-semibold text-slate-900">
                Health-Status Distribution
              </h3>
              {healthEntries.length === 0 ? (
                <EmptyState
                  title="No pigs registered under this breed yet."
                  description="Health-status counts will appear once pigs are linked to this breed."
                />
              ) : (
                <div className="flex flex-wrap gap-3">
                  {healthEntries.map(([statusName, cnt]) => (
                    <div
                      key={statusName}
                      className="flex items-center gap-2 px-3 py-2 rounded-lg border border-slate-200 bg-slate-50"
                    >
                      <StatusBadge label={statusName} variant={statusName} />
                      <span className="text-sm font-semibold text-slate-900">{cnt}</span>
                    </div>
                  ))}
                </div>
              )}
            </section>

            {/* Linked Pigs Table */}
            <section className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm space-y-3">
              <h3 className="text-sm font-semibold text-slate-900">
                Pigs Belonging to {breed.breed_name}
              </h3>
              <DataTable
                columns={[
                  {
                    key: "pig_code",
                    header: "Pig ID",
                    render: (r) => (
                      <Link
                        to={`/pigs/${r.id}`}
                        className="font-semibold text-emerald-800 hover:underline"
                      >
                        {r.pig_code}
                      </Link>
                    ),
                  },
                  { key: "gender", header: "Gender", render: (r) => <span className="capitalize">{r.gender}</span> },
                  { key: "pig_category", header: "Category", render: (r) => <span className="capitalize">{r.pig_category}</span> },
                  { key: "age", header: "Age", render: (r) => calculateAgeLabel(r.date_of_birth) },
                  {
                    key: "current_weight_kg",
                    header: "Weight",
                    render: (r) => (r.current_weight_kg != null ? `${r.current_weight_kg} kg` : "—"),
                  },
                  {
                    key: "health_status",
                    header: "Health Status",
                    render: (r) => <StatusBadge label={r.health_status} variant={r.health_status} />,
                  },
                ]}
                rows={pigs}
                emptyTitle="No pigs belong to this breed yet."
                emptyDescription="Register pigs under Pig Management to link them to this breed."
              />
            </section>
          </>
        ) : null}
      </div>
    </AppLayout>
  );
}
