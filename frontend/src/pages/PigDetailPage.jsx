import { useCallback, useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import {
  ArrowLeft,
  Info,
  Pencil,
  Scale,
  Trash2,
} from "lucide-react";
import { listBreeds } from "../api/breedService";
import { extractApiError } from "../api/client";
import { listLocations } from "../api/locationService";
import { addPigWeight, deleteOrArchivePig, getPigHistory } from "../api/pigService";
import ConfirmDialog from "../components/common/ConfirmDialog";
import DataTable from "../components/common/DataTable";
import ErrorMessage from "../components/common/ErrorMessage";
import LoadingSpinner from "../components/common/LoadingSpinner";
import StatusBadge from "../components/common/StatusBadge";
import ToastBanner from "../components/common/ToastBanner";
import AppLayout from "../components/layout/AppLayout";
import PigFormModal from "../components/pigs/PigFormModal";
import { useAuth } from "../context/AuthContext";
import { calculateAgeLabel, formatCurrency, formatDate } from "../utils/formatters";

export default function PigDetailPage() {
  const { pigId } = useParams();
  const navigate = useNavigate();
  const { hasRole } = useAuth();
  const canManagePigs = hasRole(["admin", "farm_manager"]);

  const [history, setHistory] = useState(null);
  const [breeds, setBreeds] = useState([]);
  const [locations, setLocations] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [toast, setToast] = useState("");

  const [editOpen, setEditOpen] = useState(false);
  const [deleteConfirm, setDeleteConfirm] = useState(false);
  const [archiveConfirm, setArchiveConfirm] = useState(false);

  const [weightKg, setWeightKg] = useState("");
  const [weightDate, setWeightDate] = useState(() => new Date().toISOString().split("T")[0]);
  const [weightError, setWeightError] = useState("");
  const [savingWeight, setSavingWeight] = useState(false);

  const loadData = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [hist, breedRows, locRows] = await Promise.all([
        getPigHistory(pigId),
        listBreeds({ include_inactive: true }),
        listLocations(),
      ]);
      setHistory(hist);
      setBreeds(breedRows);
      setLocations(locRows);
    } catch (err) {
      setError(extractApiError(err, "Failed to load pig details."));
    } finally {
      setLoading(false);
    }
  }, [pigId]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const handleAddWeight = async (e) => {
    e.preventDefault();
    setWeightError("");
    const num = Number(weightKg);
    if (!weightKg || Number.isNaN(num) || num <= 0) {
      setWeightError("Enter a valid positive weight in kg.");
      return;
    }
    setSavingWeight(true);
    try {
      await addPigWeight(pigId, {
        measured_date: weightDate,
        weight_kg: num,
        measurement_method: "scale",
      });
      setWeightKg("");
      setToast("New weight measurement recorded.");
      loadData();
    } catch (err) {
      setWeightError(extractApiError(err, "Unable to record weight."));
    } finally {
      setSavingWeight(false);
    }
  };

  const handleDelete = async () => {
    setDeleteConfirm(false);
    try {
      await deleteOrArchivePig(pigId, { archive: false });
      navigate("/pigs", { replace: true });
    } catch (err) {
      if (err?.response?.status === 409) {
        setArchiveConfirm(true);
      } else {
        setError(extractApiError(err, "Failed to delete pig."));
      }
    }
  };

  const handleArchive = async () => {
    setArchiveConfirm(false);
    try {
      const res = await deleteOrArchivePig(pigId, { archive: true });
      setToast(res.message || "Pig safely archived.");
      loadData();
    } catch (err) {
      setError(extractApiError(err, "Failed to archive pig."));
    }
  };

  const pig = history?.pig;
  const breed = breeds.find((b) => b.id === pig?.breed_id);
  const location = locations.find((l) => l.id === pig?.current_location_id);

  return (
    <AppLayout pageTitle={pig ? `Pig Profile · ${pig.pig_code}` : "Pig Profile"}>
      <div className="space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <Link
            to="/pigs"
            className="inline-flex items-center gap-1.5 text-xs font-medium text-emerald-800 hover:text-emerald-950"
          >
            <ArrowLeft className="w-4 h-4" />
            Back to Pig Management
          </Link>

          {pig && canManagePigs && (
            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={() => setEditOpen(true)}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-slate-200 bg-white text-xs font-medium text-slate-700 hover:bg-slate-50"
              >
                <Pencil className="w-3.5 h-3.5" />
                Edit Pig
              </button>
              <button
                type="button"
                onClick={() => setDeleteConfirm(true)}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-rose-200 bg-rose-50 text-xs font-medium text-rose-700 hover:bg-rose-100"
              >
                <Trash2 className="w-3.5 h-3.5" />
                Delete / Archive
              </button>
            </div>
          )}
        </div>

        <ToastBanner message={toast} onDismiss={() => setToast("")} />
        {error && <ErrorMessage message={error} onRetry={loadData} />}

        {loading ? (
          <div className="bg-white rounded-xl border border-slate-200 p-10">
            <LoadingSpinner label="Loading pig profile and history..." size="lg" />
          </div>
        ) : pig ? (
          <>
            {/* Profile Summary Card */}
            <section className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 pb-4">
                <div>
                  <div className="flex items-center gap-2.5">
                    <h2 className="text-xl font-semibold text-slate-900">{pig.pig_code}</h2>
                    <StatusBadge label={pig.health_status} variant={pig.health_status} />
                    {!pig.is_active && <StatusBadge label="Inactive" variant="neutral" />}
                  </div>
                  <p className="text-xs text-slate-500 mt-0.5">
                    {pig.name_or_tag ? `Tag/Name: ${pig.name_or_tag} · ` : ""}
                    Category: <span className="capitalize">{pig.pig_category}</span> · Registered{" "}
                    {formatDate(pig.created_at)}
                  </p>
                </div>
                <StatusBadge label={`Reproductive: ${pig.reproductive_status}`} variant="info" />
              </div>

              <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-4 text-xs">
                <div>
                  <p className="text-slate-500">Breed</p>
                  <p className="font-semibold text-slate-900 mt-0.5">
                    {breed ? breed.breed_name : `Breed #${pig.breed_id}`}
                  </p>
                </div>
                <div>
                  <p className="text-slate-500">Gender</p>
                  <p className="font-semibold text-slate-900 capitalize mt-0.5">{pig.gender}</p>
                </div>
                <div>
                  <p className="text-slate-500">Date of Birth / Age</p>
                  <p className="font-semibold text-slate-900 mt-0.5">
                    {formatDate(pig.date_of_birth)} ({calculateAgeLabel(pig.date_of_birth)})
                  </p>
                </div>
                <div>
                  <p className="text-slate-500">Current Weight</p>
                  <p className="font-semibold text-slate-900 mt-0.5">
                    {pig.current_weight_kg != null ? `${pig.current_weight_kg} kg` : "—"}
                  </p>
                </div>
                <div>
                  <p className="text-slate-500">Location</p>
                  <p className="font-semibold text-slate-900 mt-0.5">
                    {location ? location.name : "Unassigned"}
                  </p>
                </div>
                <div>
                  <p className="text-slate-500">Parity Count</p>
                  <p className="font-semibold text-slate-900 mt-0.5">{pig.parity_count}</p>
                </div>
              </div>

              {/* Acquisition / Purchase Info */}
              <div className="rounded-lg bg-slate-50 border border-slate-200 p-3.5 text-xs text-slate-700 space-y-2">
                <p className="font-semibold text-slate-900">Source &amp; Acquisition Details</p>
                <p>
                  Source:{" "}
                  <strong className="capitalize">
                    {pig.acquisition_source.replaceAll("_", " ")}
                  </strong>{" "}
                  · Acquisition Date: <strong>{formatDate(pig.acquisition_date)}</strong>
                  {pig.notes ? ` · Notes: ${pig.notes}` : ""}
                </p>

                {history.purchase_visibility_restricted ? (
                  <p className="text-[11px] text-slate-500 flex items-center gap-1.5 pt-0.5">
                    <Info className="w-3.5 h-3.5 text-slate-500 shrink-0" />
                    Financial purchase pricing and supplier details are restricted to authorized farm management and veterinary roles.
                  </p>
                ) : (history.purchase_records || []).length > 0 ? (
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 pt-1">
                    {history.purchase_records.map((pr) => (
                      <div
                        key={pr.id}
                        className="rounded-lg border border-emerald-200 bg-white px-3 py-2 flex items-center justify-between gap-2"
                      >
                        <div>
                          <p className="font-semibold text-slate-900">
                            {pr.purchase_code} · {pr.item_name}
                          </p>
                          <p className="text-[11px] text-slate-600">
                            Purchased: {formatDate(pr.purchase_date)} · Supplier:{" "}
                            {pr.supplier_name || "—"}
                            {pr.batch_or_invoice_no ? ` · Ref: ${pr.batch_or_invoice_no}` : ""}
                          </p>
                        </div>
                        <div className="text-right shrink-0">
                          <p className="font-semibold text-emerald-900">
                            {formatCurrency(pr.final_amount)}
                          </p>
                          <StatusBadge label={pr.payment_status} variant={pr.payment_status} />
                        </div>
                      </div>
                    ))}
                  </div>
                ) : pig.acquisition_source === "purchased" ? (
                  <p className="text-[11px] text-slate-500 flex items-center gap-1.5 pt-0.5">
                    <Info className="w-3.5 h-3.5 text-emerald-700 shrink-0" />
                    No individual livestock purchase record linked yet. You can link one in Purchase Management.
                  </p>
                ) : null}
              </div>
            </section>

            {/* Weight Logging & History */}
            <section className="grid grid-cols-1 lg:grid-cols-3 gap-5">
              <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm space-y-3">
                <div className="flex items-center gap-2">
                  <Scale className="w-4 h-4 text-emerald-800" />
                  <h3 className="text-sm font-semibold text-slate-900">Record New Weight</h3>
                </div>
                <form onSubmit={handleAddWeight} className="space-y-3">
                  <div>
                    <label className="block text-xs font-medium text-slate-700 mb-1">
                      Weight (kg)
                    </label>
                    <input
                      type="number"
                      step="0.1"
                      min="0.1"
                      value={weightKg}
                      onChange={(e) => setWeightKg(e.target.value)}
                      placeholder="e.g. 55.0"
                      className="w-full px-3 py-1.5 rounded-lg border border-slate-300 text-xs"
                    />
                  </div>
                  <div>
                    <label className="block text-xs font-medium text-slate-700 mb-1">
                      Measured Date
                    </label>
                    <input
                      type="date"
                      value={weightDate}
                      onChange={(e) => setWeightDate(e.target.value)}
                      className="w-full px-3 py-1.5 rounded-lg border border-slate-300 text-xs"
                    />
                  </div>
                  {weightError && <p className="text-[11px] text-rose-600">{weightError}</p>}
                  <button
                    type="submit"
                    disabled={savingWeight}
                    className="w-full py-2 rounded-lg bg-emerald-900 hover:bg-emerald-800 disabled:opacity-60 text-white text-xs font-medium"
                  >
                    {savingWeight ? "Saving..." : "Log Weight"}
                  </button>
                </form>
              </div>

              <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm lg:col-span-2">
                <h3 className="text-sm font-semibold text-slate-900 mb-2">Weight History</h3>
                <DataTable
                  columns={[
                    { key: "measured_date", header: "Date", render: (r) => formatDate(r.measured_date) },
                    { key: "weight_kg", header: "Weight (kg)", render: (r) => `${r.weight_kg} kg` },
                    { key: "measurement_method", header: "Method" },
                    { key: "notes", header: "Notes" },
                  ]}
                  rows={history.weight_logs || []}
                  emptyTitle="No weight logs recorded yet."
                />
              </div>
            </section>

            {/* Breeding & Farrowing History */}
            <section className="grid grid-cols-1 lg:grid-cols-2 gap-5">
              <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
                <h3 className="text-sm font-semibold text-slate-900 mb-2">Breeding History</h3>
                <DataTable
                  columns={[
                    { key: "cycle_number", header: "Cycle" },
                    {
                      key: "lifecycle_stage",
                      header: "Stage",
                      render: (r) => <StatusBadge label={r.lifecycle_stage} variant="success" />,
                    },
                    { key: "mating_date", header: "Mating Date", render: (r) => formatDate(r.mating_date) },
                    {
                      key: "expected_farrowing_date",
                      header: "Expected Farrowing",
                      render: (r) => formatDate(r.expected_farrowing_date),
                    },
                  ]}
                  rows={history.breeding_records || []}
                  emptyTitle="No breeding records for this pig."
                />
              </div>

              <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
                <h3 className="text-sm font-semibold text-slate-900 mb-2">Farrowing History</h3>
                <DataTable
                  columns={[
                    {
                      key: "actual_farrowing_date",
                      header: "Farrowed",
                      render: (r) => formatDate(r.actual_farrowing_date),
                    },
                    { key: "total_born", header: "Total" },
                    { key: "born_alive", header: "Alive" },
                    { key: "weaned_count", header: "Weaned" },
                  ]}
                  rows={history.farrowing_records || []}
                  emptyTitle="No farrowing records for this pig."
                />
              </div>
            </section>

            {/* Vaccination & Health Profile */}
            <section className="space-y-4">
              {(() => {
                const vaccRows = history.vaccination_records || [];
                const upcomingVacc = vaccRows.filter(
                  (v) => v.effective_status === "upcoming" || v.effective_status === "due_today"
                );
                const overdueVacc = vaccRows.filter((v) => v.effective_status === "overdue");
                if (upcomingVacc.length === 0 && overdueVacc.length === 0) return null;
                return (
                  <div className="bg-white rounded-xl border border-amber-200 p-4 shadow-sm flex flex-wrap items-center justify-between gap-3 text-xs">
                    <div className="space-y-0.5">
                      <p className="font-semibold text-slate-900">
                        Vaccination Reminders for {pig.pig_code}
                      </p>
                      <p className="text-slate-600">
                        Overdue: <strong>{overdueVacc.length}</strong> · Upcoming / Due Today:{" "}
                        <strong>{upcomingVacc.length}</strong>
                      </p>
                    </div>
                    <div className="flex flex-wrap gap-2">
                      {overdueVacc.map((v) => (
                        <StatusBadge
                          key={`ov-${v.id}`}
                          label={`${v.vaccine_name} overdue (${formatDate(v.scheduled_date)})`}
                          variant="overdue"
                        />
                      ))}
                      {upcomingVacc.map((v) => (
                        <StatusBadge
                          key={`up-${v.id}`}
                          label={`${v.vaccine_name} due ${formatDate(v.scheduled_date)}`}
                          variant={v.effective_status}
                        />
                      ))}
                    </div>
                  </div>
                );
              })()}

              <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
                <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
                  <div className="flex items-center justify-between mb-2">
                    <h3 className="text-sm font-semibold text-slate-900">Vaccination History</h3>
                    <Link
                      to="/vaccinations"
                      className="text-[11px] font-medium text-emerald-800 hover:underline"
                    >
                      Manage Vaccinations
                    </Link>
                  </div>
                  <DataTable
                    columns={[
                      { key: "vaccine_name", header: "Vaccine" },
                      {
                        key: "scheduled_date",
                        header: "Scheduled",
                        render: (r) => formatDate(r.scheduled_date),
                      },
                      {
                        key: "administered_date",
                        header: "Administered",
                        render: (r) => formatDate(r.administered_date),
                      },
                      {
                        key: "next_due_date",
                        header: "Next Due",
                        render: (r) => formatDate(r.next_due_date),
                      },
                      {
                        key: "effective_status",
                        header: "Status",
                        render: (r) => (
                          <StatusBadge
                            label={r.effective_status || r.status}
                            variant={r.effective_status || r.status}
                          />
                        ),
                      },
                    ]}
                    rows={history.vaccination_records || []}
                    emptyTitle="No vaccination records for this pig."
                  />
                </div>

                <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
                  <div className="flex items-center justify-between mb-2">
                    <h3 className="text-sm font-semibold text-slate-900">
                      Health Observations, Diagnoses &amp; Treatments
                    </h3>
                    <Link
                      to="/health"
                      className="text-[11px] font-medium text-emerald-800 hover:underline"
                    >
                      Manage Health
                    </Link>
                  </div>
                  <DataTable
                    columns={[
                      { key: "record_date", header: "Date", render: (r) => formatDate(r.record_date) },
                      {
                        key: "event_type",
                        header: "Type",
                        render: (r) => (
                          <span className="capitalize">
                            {String(r.event_type || "").replaceAll("_", " ")}
                          </span>
                        ),
                      },
                      {
                        key: "diagnosis",
                        header: "Symptoms / Diagnosis",
                        render: (r) =>
                          r.diagnosis
                            ? `Dx: ${r.diagnosis}`
                            : r.suspected_condition || r.symptoms || "—",
                      },
                      {
                        key: "medication_name",
                        header: "Treatment",
                        render: (r) =>
                          r.medication_name
                            ? `${r.medication_name}${r.dosage ? ` (${r.dosage})` : ""}`
                            : r.treatment_given || "—",
                      },
                      {
                        key: "outcome_status",
                        header: "Outcome",
                        render: (r) => (
                          <StatusBadge label={r.outcome_status} variant={r.outcome_status} />
                        ),
                      },
                    ]}
                    rows={history.health_treatment_records || []}
                    emptyTitle="No health or treatment records for this pig."
                  />
                </div>
              </div>
            </section>
          </>
        ) : null}
      </div>

      <PigFormModal
        open={editOpen}
        mode="edit"
        initialPig={pig}
        breeds={breeds}
        locations={locations}
        onClose={() => setEditOpen(false)}
        onSuccess={() => {
          setEditOpen(false);
          setToast("Pig profile updated.");
          loadData();
        }}
      />

      <ConfirmDialog
        open={deleteConfirm}
        title="Delete Pig"
        message={`Delete pig '${pig?.pig_code}'? If linked farm records exist, deletion will be blocked and you can safely archive instead.`}
        confirmLabel="Delete"
        variant="danger"
        onConfirm={handleDelete}
        onCancel={() => setDeleteConfirm(false)}
      />

      <ConfirmDialog
        open={archiveConfirm}
        title="Linked History Found — Archive Pig?"
        message={`Pig '${pig?.pig_code}' has linked farm history. Archive/deactivate it instead?`}
        confirmLabel="Archive Pig"
        onConfirm={handleArchive}
        onCancel={() => setArchiveConfirm(false)}
      />
    </AppLayout>
  );
}
