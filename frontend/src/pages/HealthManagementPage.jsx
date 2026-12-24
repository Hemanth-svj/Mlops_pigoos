import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  Activity,
  AlertTriangle,
  ClipboardPlus,
  Eye,
  HeartPulse,
  Pencil,
  Pill,
  RotateCcw,
  Search,
  ShieldAlert,
  ShieldCheck,
  Stethoscope,
  Trash2,
} from "lucide-react";
import { extractApiError } from "../api/client";
import {
  deleteHealthRecord,
  getHealthSummary,
  listHealthRecords,
  listQuarantinedPigs,
} from "../api/healthService";
import { listLocations } from "../api/locationService";
import { listPigs } from "../api/pigService";
import ConfirmDialog from "../components/common/ConfirmDialog";
import DataTable from "../components/common/DataTable";
import EmptyState from "../components/common/EmptyState";
import ErrorMessage from "../components/common/ErrorMessage";
import LoadingSpinner from "../components/common/LoadingSpinner";
import Modal from "../components/common/Modal";
import StatCard from "../components/common/StatCard";
import StatusBadge from "../components/common/StatusBadge";
import ToastBanner from "../components/common/ToastBanner";
import HealthObservationModal from "../components/health/HealthObservationModal";
import QuarantineReleaseModal from "../components/health/QuarantineReleaseModal";
import TreatmentFormModal from "../components/health/TreatmentFormModal";
import AppLayout from "../components/layout/AppLayout";
import { useAuth } from "../context/AuthContext";
import {
  formatDate,
  HEALTH_EVENT_TYPE_OPTIONS,
  HEALTH_OUTCOME_OPTIONS,
} from "../utils/formatters";

export default function HealthManagementPage() {
  const { user, hasRole } = useAuth();
  const canLogObservation = hasRole(["admin", "farm_manager", "veterinarian", "staff"]);
  const canManageVetClinical = hasRole(["admin", "veterinarian"]);

  const [summary, setSummary] = useState(null);
  const [quarantined, setQuarantined] = useState([]);
  const [tableData, setTableData] = useState({ items: [], total: 0, page: 1, page_size: 10 });
  const [observationPool, setObservationPool] = useState([]);
  const [pigs, setPigs] = useState([]);
  const [locations, setLocations] = useState([]);

  const [search, setSearch] = useState("");
  const [eventTypeFilter, setEventTypeFilter] = useState("");
  const [outcomeFilter, setOutcomeFilter] = useState("");
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");
  const [sortBy, setSortBy] = useState("record_date");
  const [sortOrder, setSortOrder] = useState("desc");
  const [page, setPage] = useState(1);

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [toast, setToast] = useState("");

  const [obsOpen, setObsOpen] = useState(false);
  const [obsMode, setObsMode] = useState("create");
  const [editingObs, setEditingObs] = useState(null);

  const [treatmentOpen, setTreatmentOpen] = useState(false);
  const [treatmentMode, setTreatmentMode] = useState("create");
  const [editingTreatment, setEditingTreatment] = useState(null);
  const [preselectedPigId, setPreselectedPigId] = useState("");
  const [preselectedHealthId, setPreselectedHealthId] = useState("");

  const [releaseTarget, setReleaseTarget] = useState(null);
  const [viewingRecord, setViewingRecord] = useState(null);
  const [deleteTarget, setDeleteTarget] = useState(null);

  const loadReferenceData = useCallback(async () => {
    try {
      const [pigRes, locRes, obsRes] = await Promise.all([
        listPigs({ is_active: true, page_size: 100 }),
        listLocations(),
        listHealthRecords({ page_size: 100 }),
      ]);
      setPigs(pigRes.items || []);
      setLocations(locRes || []);
      setObservationPool(obsRes.items || []);
    } catch {
      // Main loader reports errors
    }
  }, []);

  const loadHealthData = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [sumRes, qRes, listRes] = await Promise.all([
        getHealthSummary(),
        listQuarantinedPigs(),
        listHealthRecords({
          search: search.trim() || undefined,
          event_type: eventTypeFilter || undefined,
          outcome_status: outcomeFilter || undefined,
          date_from: dateFrom || undefined,
          date_to: dateTo || undefined,
          sort_by: sortBy,
          sort_order: sortOrder,
          page,
          page_size: 10,
        }),
      ]);
      setSummary(sumRes);
      setQuarantined(qRes || []);
      setTableData(listRes);
    } catch (err) {
      setError(extractApiError(err, "Failed to load health and treatment records."));
    } finally {
      setLoading(false);
    }
  }, [search, eventTypeFilter, outcomeFilter, dateFrom, dateTo, sortBy, sortOrder, page]);

  useEffect(() => {
    loadReferenceData();
  }, [loadReferenceData]);

  useEffect(() => {
    loadHealthData();
  }, [loadHealthData]);

  const handleClearFilters = () => {
    setSearch("");
    setEventTypeFilter("");
    setOutcomeFilter("");
    setDateFrom("");
    setDateTo("");
    setSortBy("record_date");
    setSortOrder("desc");
    setPage(1);
  };

  const handleDelete = async () => {
    if (!deleteTarget) return;
    try {
      await deleteHealthRecord(deleteTarget.id);
      setToast(`Health record #${deleteTarget.id} deleted.`);
      setDeleteTarget(null);
      loadHealthData();
      loadReferenceData();
    } catch (err) {
      setError(extractApiError(err, "Unable to delete health record."));
      setDeleteTarget(null);
    }
  };

  const handleEditRecord = (rec) => {
    if (rec.event_type === "treatment") {
      setTreatmentMode("edit");
      setEditingTreatment(rec);
      setPreselectedPigId("");
      setPreselectedHealthId("");
      setTreatmentOpen(true);
    } else {
      setObsMode("edit");
      setEditingObs(rec);
      setObsOpen(true);
    }
  };

  const handleLinkTreatment = (rec) => {
    setTreatmentMode("create");
    setEditingTreatment(null);
    setPreselectedPigId(String(rec.pig_id));
    setPreselectedHealthId(String(rec.id));
    setTreatmentOpen(true);
  };

  const columns = [
    {
      key: "id",
      header: "Record ID",
      render: (r) => <span className="font-semibold text-slate-900">#{r.id}</span>,
    },
    {
      key: "pig_id",
      header: "Pig ID",
      render: (r) => (
        <Link
          to={`/pigs/${r.pig_id}`}
          className="font-medium text-emerald-800 hover:underline whitespace-nowrap"
        >
          {r.pig_code || `Pig #${r.pig_id}`}
        </Link>
      ),
    },
    {
      key: "record_date",
      header: "Observation Date",
      render: (r) => formatDate(r.record_date),
    },
    {
      key: "pig_health_status",
      header: "Health Status",
      render: (r) => (
        <div className="flex flex-wrap items-center gap-1">
          <StatusBadge
            label={r.health_status_recorded || r.pig_health_status || r.event_type}
            variant={r.health_status_recorded || r.pig_health_status || "info"}
          />
          {r.severity && <StatusBadge label={r.severity} variant={r.severity} />}
        </div>
      ),
    },
    {
      key: "symptoms",
      header: "Symptoms / Suspected",
      render: (r) => (
        <div className="max-w-xs">
          <p className="text-slate-800 truncate">{r.symptoms || r.treatment_given || "—"}</p>
          {r.suspected_condition && (
            <p className="text-[11px] text-slate-500 truncate">
              Suspected: {r.suspected_condition}
            </p>
          )}
        </div>
      ),
    },
    {
      key: "diagnosis",
      header: "Vet Diagnosis",
      render: (r) =>
        r.diagnosis ? (
          <span className="font-medium text-slate-900">{r.diagnosis}</span>
        ) : (
          <span className="text-slate-400">—</span>
        ),
    },
    {
      key: "treatment_status",
      header: "Treatment / Outcome",
      render: (r) => (
        <div className="space-y-0.5">
          {r.medication_name && (
            <p className="text-[11px] font-medium text-slate-900">
              {r.medication_name} {r.dosage ? `(${r.dosage})` : ""}
            </p>
          )}
          <StatusBadge label={r.outcome_status} variant={r.outcome_status} />
        </div>
      ),
    },
    {
      key: "recorded_by",
      header: "Recorded By",
      render: (r) => r.veterinarian_name || r.recorded_by || "—",
    },
    {
      key: "actions",
      header: "Actions",
      render: (r) => (
        <div className="flex items-center gap-1.5">
          <button
            type="button"
            onClick={() => setViewingRecord(r)}
            className="inline-flex items-center gap-1 px-2 py-1 rounded border border-slate-200 text-[11px] font-medium text-slate-700 hover:bg-slate-50"
          >
            <Eye className="w-3 h-3" />
            View
          </button>
          {canManageVetClinical && r.event_type !== "treatment" && (
            <button
              type="button"
              onClick={() => handleLinkTreatment(r)}
              className="inline-flex items-center gap-1 px-2 py-1 rounded border border-emerald-200 bg-emerald-50 text-[11px] font-medium text-emerald-800 hover:bg-emerald-100"
              title="Add linked veterinary treatment"
            >
              <Pill className="w-3 h-3" />
              Treat
            </button>
          )}
          {canManageVetClinical && (
            <button
              type="button"
              onClick={() => handleEditRecord(r)}
              className="inline-flex items-center gap-1 px-2 py-1 rounded border border-slate-200 text-[11px] font-medium text-slate-700 hover:bg-slate-50"
            >
              <Pencil className="w-3 h-3" />
              Edit
            </button>
          )}
          {canManageVetClinical && (
            <button
              type="button"
              onClick={() => setDeleteTarget(r)}
              className="inline-flex items-center gap-1 px-2 py-1 rounded border border-rose-200 text-[11px] font-medium text-rose-700 hover:bg-rose-50"
            >
              <Trash2 className="w-3 h-3" />
              Delete
            </button>
          )}
        </div>
      ),
    },
  ];

  const totalPages = Math.max(1, Math.ceil((tableData.total || 0) / (tableData.page_size || 10)));

  return (
    <AppLayout pageTitle="Health & Treatment Management">
      <div className="space-y-5">
        {/* Header Bar */}
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div>
            <h2 className="text-lg font-semibold text-slate-900">
              Clinical Observations, Veterinary Treatments &amp; Quarantine
            </h2>
            <p className="text-xs text-slate-500">
              Separates farm observations from professional veterinary diagnosis and treatment records.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            {canLogObservation && (
              <button
                type="button"
                onClick={() => {
                  setObsMode("create");
                  setEditingObs(null);
                  setObsOpen(true);
                }}
                className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-emerald-900 hover:bg-emerald-800 text-white text-xs font-medium"
              >
                <ClipboardPlus className="w-4 h-4" />
                Add Health Record
              </button>
            )}
            {canManageVetClinical && (
              <button
                type="button"
                onClick={() => {
                  setTreatmentMode("create");
                  setEditingTreatment(null);
                  setPreselectedPigId("");
                  setPreselectedHealthId("");
                  setTreatmentOpen(true);
                }}
                className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg border border-emerald-800 bg-white hover:bg-emerald-50 text-emerald-900 text-xs font-medium"
              >
                <Pill className="w-4 h-4" />
                Add Treatment Record
              </button>
            )}
          </div>
        </div>

        <ToastBanner message={toast} onDismiss={() => setToast("")} />
        {error && <ErrorMessage message={error} onRetry={loadHealthData} />}

        {/* KPI Cards */}
        <section className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
          <StatCard
            title="Healthy Pigs"
            value={summary?.healthy_pigs ?? 0}
            icon={ShieldCheck}
          />
          <StatCard
            title="Sick Pigs"
            value={summary?.sick_pigs ?? 0}
            icon={AlertTriangle}
            tone={(summary?.sick_pigs ?? 0) > 0 ? "critical" : "neutral"}
          />
          <StatCard
            title="Under Treatment"
            value={summary?.under_treatment_pigs ?? 0}
            icon={Pill}
            tone={(summary?.under_treatment_pigs ?? 0) > 0 ? "warning" : "neutral"}
          />
          <StatCard
            title="Quarantined Pigs"
            value={summary?.quarantined_pigs ?? 0}
            icon={ShieldAlert}
            tone={(summary?.quarantined_pigs ?? 0) > 0 ? "critical" : "neutral"}
          />
          <StatCard
            title="Health Records"
            value={summary?.total_health_records ?? 0}
            icon={Stethoscope}
          />
          <StatCard
            title="Active Treatments"
            value={summary?.active_treatment_cases ?? 0}
            icon={HeartPulse}
            tone={(summary?.active_treatment_cases ?? 0) > 0 ? "warning" : "neutral"}
          />
        </section>

        {/* Quarantined Pigs & Recent Health Activities */}
        <section className="grid grid-cols-1 lg:grid-cols-2 gap-4">
          <div className="bg-white rounded-xl border border-rose-200/80 p-4 shadow-sm space-y-3">
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-semibold text-slate-900">
                Quarantined Pigs Tracker ({quarantined.length})
              </h3>
              <StatusBadge label="manual release required" variant="quarantined" />
            </div>
            {quarantined.length === 0 ? (
              <EmptyState
                title="No pigs currently quarantined."
                description="Quarantined animals appear here with isolation start date, reason, and audit-logged release."
              />
            ) : (
              <div className="space-y-2 max-h-64 overflow-y-auto">
                {quarantined.map((q) => (
                  <div
                    key={q.pig_id}
                    className="rounded-lg border border-rose-200 bg-rose-50/60 p-3 text-xs flex flex-col sm:flex-row sm:items-center justify-between gap-2"
                  >
                    <div className="space-y-0.5">
                      <div className="flex items-center gap-2">
                        <Link
                          to={`/pigs/${q.pig_id}`}
                          className="font-semibold text-rose-900 hover:underline"
                        >
                          {q.pig_code} {q.pig_name ? `(${q.pig_name})` : ""}
                        </Link>
                        {q.location_name && (
                          <span className="text-[11px] text-slate-600">· {q.location_name}</span>
                        )}
                      </div>
                      <p className="text-[11px] text-slate-700">
                        Started: {formatDate(q.quarantine_start_date)} · Reason:{" "}
                        {q.quarantine_reason || "Clinical isolation"}
                      </p>
                    </div>
                    {canManageVetClinical && (
                      <button
                        type="button"
                        onClick={() => setReleaseTarget(q)}
                        className="px-3 py-1.5 rounded-lg bg-white border border-rose-300 text-[11px] font-medium text-rose-800 hover:bg-rose-100 self-start sm:self-auto shrink-0"
                      >
                        Release Quarantine
                      </button>
                    )}
                  </div>
                ))}
              </div>
            )}
          </div>

          <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm space-y-3">
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-semibold text-slate-900">Recent Health Activities</h3>
              <Activity className="w-4 h-4 text-emerald-700" />
            </div>
            {(summary?.recent_records || []).length === 0 ? (
              <EmptyState
                title="No recent health records."
                description="Observations, veterinary diagnoses, and treatments will list here."
              />
            ) : (
              <div className="space-y-2 max-h-64 overflow-y-auto">
                {summary.recent_records.map((rec) => (
                  <div
                    key={rec.id}
                    className="rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-xs flex items-center justify-between gap-2"
                  >
                    <div className="min-w-0">
                      <p className="font-semibold text-slate-900 truncate">
                        #{rec.id} · {rec.pig_code || `Pig #${rec.pig_id}`} —{" "}
                        <span className="capitalize">{rec.event_type.replaceAll("_", " ")}</span>
                      </p>
                      <p className="text-[11px] text-slate-600 truncate">
                        {formatDate(rec.record_date)} ·{" "}
                        {rec.diagnosis || rec.medication_name || rec.symptoms || "Recorded"}
                      </p>
                    </div>
                    <StatusBadge label={rec.outcome_status} variant={rec.outcome_status} />
                  </div>
                ))}
              </div>
            )}
          </div>
        </section>

        {/* Search & Filters */}
        <section className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm space-y-3">
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-6 gap-3">
            <div className="relative lg:col-span-2">
              <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
              <input
                type="text"
                value={search}
                onChange={(e) => {
                  setSearch(e.target.value);
                  setPage(1);
                }}
                placeholder="Search Pig ID, symptoms, diagnosis, medication, or #ID..."
                className="w-full pl-9 pr-3 py-2 rounded-lg border border-slate-300 text-xs"
              />
            </div>

            <select
              value={eventTypeFilter}
              onChange={(e) => {
                setEventTypeFilter(e.target.value);
                setPage(1);
              }}
              className="px-3 py-2 rounded-lg border border-slate-300 text-xs bg-white"
            >
              <option value="">All Record Types</option>
              {HEALTH_EVENT_TYPE_OPTIONS.map((opt) => (
                <option key={opt.value} value={opt.value}>
                  {opt.label}
                </option>
              ))}
            </select>

            <select
              value={outcomeFilter}
              onChange={(e) => {
                setOutcomeFilter(e.target.value);
                setPage(1);
              }}
              className="px-3 py-2 rounded-lg border border-slate-300 text-xs bg-white"
            >
              <option value="">All Outcomes</option>
              {HEALTH_OUTCOME_OPTIONS.map((opt) => (
                <option key={opt.value} value={opt.value}>
                  {opt.label}
                </option>
              ))}
            </select>

            <input
              type="date"
              aria-label="Date From"
              value={dateFrom}
              onChange={(e) => {
                setDateFrom(e.target.value);
                setPage(1);
              }}
              className="px-3 py-2 rounded-lg border border-slate-300 text-xs"
            />

            <div className="flex items-center gap-2">
              <select
                value={`${sortBy}:${sortOrder}`}
                onChange={(e) => {
                  const [sb, so] = e.target.value.split(":");
                  setSortBy(sb);
                  setSortOrder(so);
                  setPage(1);
                }}
                className="flex-1 px-2.5 py-2 rounded-lg border border-slate-300 text-xs bg-white"
              >
                <option value="record_date:desc">Latest First</option>
                <option value="record_date:asc">Oldest First</option>
                <option value="event_type:asc">Type (A–Z)</option>
                <option value="outcome_status:asc">Outcome (A–Z)</option>
              </select>
              <button
                type="button"
                onClick={handleClearFilters}
                className="inline-flex items-center gap-1 px-3 py-2 rounded-lg border border-slate-200 text-xs font-medium text-slate-700 hover:bg-slate-50"
              >
                <RotateCcw className="w-3.5 h-3.5" />
                Clear
              </button>
            </div>
          </div>
        </section>

        {/* Health & Treatment Table */}
        <section className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm space-y-4">
          {loading ? (
            <div className="py-10">
              <LoadingSpinner label="Loading health and treatment records..." size="lg" />
            </div>
          ) : (
            <>
              <DataTable
                columns={columns}
                rows={tableData.items || []}
                emptyTitle="No health or treatment records yet."
                emptyDescription="Log clinical observations or authorized veterinary treatments to track herd health."
              />

              <div className="flex items-center justify-between text-xs text-slate-600 pt-2 border-t border-slate-100">
                <span>
                  Total: <strong>{tableData.total}</strong> record(s) · Page {tableData.page} of{" "}
                  {totalPages}
                </span>
                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    disabled={page <= 1}
                    onClick={() => setPage((p) => Math.max(1, p - 1))}
                    className="px-3 py-1 rounded border border-slate-200 disabled:opacity-50 hover:bg-slate-50"
                  >
                    Previous
                  </button>
                  <button
                    type="button"
                    disabled={page >= totalPages}
                    onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
                    className="px-3 py-1 rounded border border-slate-200 disabled:opacity-50 hover:bg-slate-50"
                  >
                    Next
                  </button>
                </div>
              </div>
            </>
          )}
        </section>
      </div>

      {/* Modals */}
      <HealthObservationModal
        open={obsOpen}
        mode={obsMode}
        initialRecord={editingObs}
        pigs={pigs}
        locations={locations}
        userRole={user?.role || "staff"}
        currentUserName={user?.full_name || ""}
        onClose={() => setObsOpen(false)}
        onSuccess={() => {
          setObsOpen(false);
          setToast(obsMode === "edit" ? "Health record updated." : "Health record saved.");
          loadHealthData();
          loadReferenceData();
        }}
      />

      <TreatmentFormModal
        open={treatmentOpen}
        mode={treatmentMode}
        initialRecord={editingTreatment}
        preselectedPigId={preselectedPigId}
        preselectedHealthRecordId={preselectedHealthId}
        pigs={pigs}
        observationRecords={observationPool}
        currentUserName={user?.full_name || ""}
        onClose={() => setTreatmentOpen(false)}
        onSuccess={() => {
          setTreatmentOpen(false);
          setToast(
            treatmentMode === "edit" ? "Treatment record updated." : "Treatment record saved."
          );
          loadHealthData();
          loadReferenceData();
        }}
      />

      <QuarantineReleaseModal
        open={Boolean(releaseTarget)}
        item={releaseTarget}
        onClose={() => setReleaseTarget(null)}
        onSuccess={() => {
          setReleaseTarget(null);
          setToast("Quarantine released and audit trail recorded.");
          loadHealthData();
          loadReferenceData();
        }}
      />

      {/* Detail Modal */}
      <Modal
        open={Boolean(viewingRecord)}
        title={viewingRecord ? `Health Record #${viewingRecord.id}` : "Health Record Details"}
        subtitle={
          viewingRecord
            ? `${viewingRecord.pig_code || `Pig #${viewingRecord.pig_id}`} · ${formatDate(
                viewingRecord.record_date
              )}`
            : ""
        }
        onClose={() => setViewingRecord(null)}
        maxWidth="max-w-2xl"
      >
        {viewingRecord && (
          <div className="space-y-4 text-xs">
            <div className="rounded-lg border border-slate-200 bg-slate-50 p-3 space-y-2">
              <p className="font-semibold text-slate-900">Farm / Clinical Observation</p>
              <div className="grid grid-cols-2 gap-2">
                <div>
                  <span className="text-slate-500">Type: </span>
                  <strong className="capitalize">
                    {viewingRecord.event_type.replaceAll("_", " ")}
                  </strong>
                </div>
                <div>
                  <span className="text-slate-500">Recorded By: </span>
                  <strong>{viewingRecord.recorded_by || "—"}</strong>
                </div>
                <div>
                  <span className="text-slate-500">Suspected Condition: </span>
                  <strong>{viewingRecord.suspected_condition || "—"}</strong>
                </div>
                <div>
                  <span className="text-slate-500">Severity / Body Temp: </span>
                  <strong>
                    {viewingRecord.severity || "—"}
                    {viewingRecord.body_temperature_c != null
                      ? ` · ${viewingRecord.body_temperature_c}°C`
                      : ""}
                  </strong>
                </div>
                <div className="col-span-2">
                  <span className="text-slate-500">Symptoms: </span>
                  <span className="text-slate-800">{viewingRecord.symptoms || "—"}</span>
                </div>
              </div>
            </div>

            <div className="rounded-lg border border-emerald-200 bg-emerald-50/40 p-3 space-y-2">
              <p className="font-semibold text-emerald-950">
                Veterinary Diagnosis &amp; Treatment Details
              </p>
              <div className="grid grid-cols-2 gap-2">
                <div>
                  <span className="text-slate-500">Diagnosis: </span>
                  <strong>{viewingRecord.diagnosis || "—"}</strong>
                </div>
                <div>
                  <span className="text-slate-500">Prescribed By: </span>
                  <strong>{viewingRecord.veterinarian_name || "—"}</strong>
                </div>
                <div>
                  <span className="text-slate-500">Medication / Treatment: </span>
                  <strong>
                    {viewingRecord.medication_name || viewingRecord.treatment_given || "—"}
                  </strong>
                </div>
                <div>
                  <span className="text-slate-500">Dosage &amp; Withdrawal: </span>
                  <strong>
                    {viewingRecord.dosage || "—"} ({viewingRecord.withdrawal_days}d withdrawal)
                  </strong>
                </div>
                <div>
                  <span className="text-slate-500">Treatment End Date: </span>
                  <strong>{formatDate(viewingRecord.treatment_end_date)}</strong>
                </div>
                <div>
                  <span className="text-slate-500">Administered By: </span>
                  <strong>{viewingRecord.administered_by || "—"}</strong>
                </div>
                <div>
                  <span className="text-slate-500">Related Health Record: </span>
                  <strong>
                    {viewingRecord.related_health_record_id
                      ? `#${viewingRecord.related_health_record_id}`
                      : "—"}
                  </strong>
                </div>
                <div>
                  <span className="text-slate-500">Outcome Status: </span>
                  <StatusBadge
                    label={viewingRecord.outcome_status}
                    variant={viewingRecord.outcome_status}
                  />
                </div>
              </div>
            </div>

            {(viewingRecord.quarantine_reason || viewingRecord.quarantine_release_date) && (
              <div className="rounded-lg border border-rose-200 bg-rose-50/50 p-3 space-y-1">
                <p className="font-semibold text-rose-950">Quarantine Details</p>
                <p>Reason: {viewingRecord.quarantine_reason || "—"}</p>
                <p>Release Date: {formatDate(viewingRecord.quarantine_release_date)}</p>
              </div>
            )}

            <div>
              <p className="text-slate-500 mb-1">Notes</p>
              <p className="text-slate-800 whitespace-pre-wrap">
                {viewingRecord.notes || "No additional notes."}
              </p>
            </div>
          </div>
        )}
      </Modal>

      <ConfirmDialog
        open={Boolean(deleteTarget)}
        title="Delete Health Record"
        message={`Delete health record #${deleteTarget?.id}? Historical audit logs remain preserved.`}
        confirmLabel="Delete"
        variant="danger"
        onConfirm={handleDelete}
        onCancel={() => setDeleteTarget(null)}
      />
    </AppLayout>
  );
}
