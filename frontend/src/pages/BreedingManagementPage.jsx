import { useCallback, useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import {
  Baby,
  CheckCircle2,
  GitBranch,
  HeartPulse,
  Pencil,
  Plus,
  RotateCcw,
  Search,
  Trash2,
  XCircle,
} from "lucide-react";
import {
  deleteBreedingRecord,
  getBreedingSummary,
  listBreedingRecords,
} from "../api/breedingService";
import { listBreeds } from "../api/breedService";
import { extractApiError } from "../api/client";
import { listPigs } from "../api/pigService";
import BreedingFormModal from "../components/breeding/BreedingFormModal";
import BreedingLifecycleModal from "../components/breeding/BreedingLifecycleModal";
import ConfirmDialog from "../components/common/ConfirmDialog";
import DataTable from "../components/common/DataTable";
import ErrorMessage from "../components/common/ErrorMessage";
import LoadingSpinner from "../components/common/LoadingSpinner";
import StatCard from "../components/common/StatCard";
import StatusBadge from "../components/common/StatusBadge";
import ToastBanner from "../components/common/ToastBanner";
import AppLayout from "../components/layout/AppLayout";
import { useAuth } from "../context/AuthContext";
import {
  BREEDING_STAGE_LABELS,
  BREEDING_STAGE_OPTIONS,
  formatDate,
} from "../utils/formatters";

export default function BreedingManagementPage() {
  const { user, hasRole } = useAuth();
  const canManageBreeding = hasRole(["admin", "farm_manager"]);
  const canCheckPregnancy = hasRole(["admin", "farm_manager", "veterinarian"]);

  const [summary, setSummary] = useState(null);
  const [tableData, setTableData] = useState({ items: [], total: 0, page: 1, page_size: 10 });
  const [sows, setSows] = useState([]);
  const [boars, setBoars] = useState([]);
  const [breeds, setBreeds] = useState([]);

  const [search, setSearch] = useState("");
  const [stageFilter, setStageFilter] = useState("");
  const [pregFilter, setPregFilter] = useState("");
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");
  const [sortBy, setSortBy] = useState("id");
  const [sortOrder, setSortOrder] = useState("desc");
  const [page, setPage] = useState(1);

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [toast, setToast] = useState("");

  const [formOpen, setFormOpen] = useState(false);
  const [formMode, setFormMode] = useState("create");
  const [editingRecord, setEditingRecord] = useState(null);
  const [lifecycleRecord, setLifecycleRecord] = useState(null);
  const [deleteTarget, setDeleteTarget] = useState(null);

  const pigMap = useMemo(() => {
    const map = {};
    for (const p of [...sows, ...boars]) map[p.id] = p;
    return map;
  }, [sows, boars]);

  const loadReferenceData = useCallback(async () => {
    try {
      const [sowRes, boarRes, breedRes] = await Promise.all([
        listPigs({ gender: "female", is_active: true, page_size: 100 }),
        listPigs({ gender: "male", is_active: true, page_size: 100 }),
        listBreeds({ include_inactive: true }),
      ]);
      setSows(sowRes.items || []);
      setBoars(boarRes.items || []);
      setBreeds(breedRes || []);
    } catch {
      // Main loader reports errors
    }
  }, []);

  const loadBreeding = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [sumRes, listRes] = await Promise.all([
        getBreedingSummary(),
        listBreedingRecords({
          search: search.trim() || undefined,
          lifecycle_stage: stageFilter || undefined,
          pregnancy_status: pregFilter || undefined,
          mating_date_from: dateFrom || undefined,
          mating_date_to: dateTo || undefined,
          sort_by: sortBy,
          sort_order: sortOrder,
          page,
          page_size: 10,
        }),
      ]);
      setSummary(sumRes);
      setTableData(listRes);
    } catch (err) {
      setError(extractApiError(err, "Failed to load breeding records."));
    } finally {
      setLoading(false);
    }
  }, [search, stageFilter, pregFilter, dateFrom, dateTo, sortBy, sortOrder, page]);

  useEffect(() => {
    loadReferenceData();
  }, [loadReferenceData]);

  useEffect(() => {
    loadBreeding();
  }, [loadBreeding]);

  const handleReset = () => {
    setSearch("");
    setStageFilter("");
    setPregFilter("");
    setDateFrom("");
    setDateTo("");
    setSortBy("id");
    setSortOrder("desc");
    setPage(1);
  };

  const handleDelete = async () => {
    if (!deleteTarget) return;
    const target = deleteTarget;
    setDeleteTarget(null);
    try {
      const res = await deleteBreedingRecord(target.id);
      setToast(res.message || `Breeding record #${target.id} deleted.`);
      loadBreeding();
    } catch (err) {
      setError(extractApiError(err, "Unable to delete breeding record."));
    }
  };

  const renderPigCell = (id, fallback) => {
    if (!id) return fallback;
    const p = pigMap[id];
    if (!p) return `Pig #${id}`;
    return (
      <Link to={`/pigs/${p.id}`} className="font-medium text-emerald-800 hover:underline">
        {p.pig_code} {p.name_or_tag ? `(${p.name_or_tag})` : ""}
      </Link>
    );
  };

  const pregnancyBadge = (row) => {
    if (row.pregnancy_confirmed === true) return <StatusBadge label="Pregnant" variant="healthy" />;
    if (row.pregnancy_confirmed === false) return <StatusBadge label="Not Pregnant" variant="critical" />;
    if (row.mating_date) return <StatusBadge label="Pregnancy Check Pending" variant="warning" />;
    return <StatusBadge label="Not Mated" variant="neutral" />;
  };

  const stageVariant = (stage) => {
    if (stage === "pregnancy" || stage === "farrowing" || stage === "next_breeding") return "healthy";
    if (stage === "closed") return "critical";
    return "warning";
  };

  const totalPages = Math.max(1, Math.ceil((tableData.total || 0) / (tableData.page_size || 10)));

  const columns = [
    { key: "id", header: "ID", render: (r) => `#${r.id}` },
    { key: "sow_id", header: "Sow", render: (r) => renderPigCell(r.sow_id, "—") },
    { key: "boar_id", header: "Boar", render: (r) => renderPigCell(r.boar_id, r.sire_reference || "External AI") },
    { key: "heat_detected_date", header: "Heat Date", render: (r) => formatDate(r.heat_detected_date) },
    { key: "mating_date", header: "Mating Date", render: (r) => formatDate(r.mating_date) },
    { key: "pregnancy", header: "Pregnancy Status", render: pregnancyBadge },
    {
      key: "expected_farrowing_date",
      header: "Est. Farrowing",
      render: (r) => (r.expected_farrowing_date ? `${formatDate(r.expected_farrowing_date)} (Est.)` : "—"),
    },
    {
      key: "lifecycle_stage",
      header: "Breeding Stage",
      render: (r) => (
        <StatusBadge
          label={BREEDING_STAGE_LABELS[r.lifecycle_stage] || r.lifecycle_stage}
          variant={stageVariant(r.lifecycle_stage)}
        />
      ),
    },
    {
      key: "actions",
      header: "Actions",
      render: (r) => (
        <div className="flex items-center gap-1.5">
          {canCheckPregnancy && (
            <button
              type="button"
              onClick={() => setLifecycleRecord(r)}
              className="inline-flex items-center gap-1 px-2 py-1 rounded-md border border-emerald-200 bg-emerald-50 text-emerald-800 hover:bg-emerald-100 text-[11px] font-medium"
              title="Update breeding stage or pregnancy check"
            >
              <GitBranch className="w-3 h-3" />
              Stage
            </button>
          )}
          {canManageBreeding && (
            <>
              <button
                type="button"
                onClick={() => {
                  setFormMode("edit");
                  setEditingRecord(r);
                  setFormOpen(true);
                }}
                className="p-1.5 rounded-md border border-slate-200 text-slate-600 hover:bg-slate-100"
                title="Edit breeding record"
              >
                <Pencil className="w-3.5 h-3.5" />
              </button>
              <button
                type="button"
                onClick={() => setDeleteTarget(r)}
                className="p-1.5 rounded-md border border-rose-200 text-rose-600 hover:bg-rose-50"
                title="Delete breeding record"
              >
                <Trash2 className="w-3.5 h-3.5" />
              </button>
            </>
          )}
        </div>
      ),
    },
  ];

  return (
    <AppLayout pageTitle="Breeding Management">
      <div className="space-y-5">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div>
            <h2 className="text-lg font-semibold text-slate-900">
              Breeding Lifecycle &amp; Pregnancy Tracking
            </h2>
            <p className="text-xs text-slate-500">
              Heat Detection → Mating → Pregnancy Check → Farrowing → Weaning → Next Breeding.
            </p>
          </div>
          {canManageBreeding && (
            <button
              type="button"
              onClick={() => {
                setFormMode("create");
                setEditingRecord(null);
                setFormOpen(true);
              }}
              className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-emerald-900 hover:bg-emerald-800 text-white text-xs font-medium self-start sm:self-auto"
            >
              <Plus className="w-4 h-4" />
              Add Breeding Record
            </button>
          )}
        </div>

        <ToastBanner message={toast} onDismiss={() => setToast("")} />
        {error && <ErrorMessage message={error} onRetry={loadBreeding} />}

        {/* Breeding Dashboard KPIs */}
        <section className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4">
          <StatCard
            title="Total Breeding Records"
            value={summary?.total_breeding_records ?? 0}
            icon={GitBranch}
          />
          <StatCard
            title="Active Breeding Cycles"
            value={summary?.active_breeding_records ?? 0}
            icon={HeartPulse}
          />
          <StatCard
            title="Pregnant Sows"
            value={summary?.pregnant_sows ?? 0}
            icon={Baby}
          />
          <StatCard
            title="Successful Matings"
            value={summary?.successful_matings ?? 0}
            icon={CheckCircle2}
          />
          <StatCard
            title="Unsuccessful Matings"
            value={summary?.unsuccessful_matings ?? 0}
            icon={XCircle}
            tone={(summary?.unsuccessful_matings ?? 0) > 0 ? "warning" : "neutral"}
          />
        </section>

        {/* Search & Filters */}
        <section className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-6 gap-3">
            <div className="relative lg:col-span-2">
              <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
              <input
                type="text"
                value={search}
                onChange={(e) => {
                  setSearch(e.target.value);
                  setPage(1);
                }}
                placeholder="Search by Pig ID or Record ID..."
                aria-label="Search breeding records"
                className="w-full pl-9 pr-3 py-2 rounded-lg border border-slate-300 text-xs"
              />
            </div>

            <select
              value={stageFilter}
              onChange={(e) => {
                setStageFilter(e.target.value);
                setPage(1);
              }}
              aria-label="Filter by breeding stage"
              className="px-3 py-2 rounded-lg border border-slate-300 text-xs bg-white"
            >
              <option value="">All Stages</option>
              {BREEDING_STAGE_OPTIONS.map((opt) => (
                <option key={opt.value} value={opt.value}>
                  {opt.label}
                </option>
              ))}
            </select>

            <select
              value={pregFilter}
              onChange={(e) => {
                setPregFilter(e.target.value);
                setPage(1);
              }}
              aria-label="Filter by pregnancy status"
              className="px-3 py-2 rounded-lg border border-slate-300 text-xs bg-white"
            >
              <option value="">All Pregnancy Results</option>
              <option value="confirmed">Pregnant (Confirmed)</option>
              <option value="pending">Pregnancy Check Pending</option>
              <option value="not_pregnant">Not Pregnant</option>
            </select>

            <input
              type="date"
              value={dateFrom}
              onChange={(e) => {
                setDateFrom(e.target.value);
                setPage(1);
              }}
              aria-label="Mating date from"
              className="px-3 py-2 rounded-lg border border-slate-300 text-xs"
            />

            <div className="flex items-center gap-2">
              <select
                value={`${sortBy}:${sortOrder}`}
                onChange={(e) => {
                  const [col, ord] = e.target.value.split(":");
                  setSortBy(col);
                  setSortOrder(ord);
                  setPage(1);
                }}
                aria-label="Sort breeding records"
                className="flex-1 px-2.5 py-2 rounded-lg border border-slate-300 text-xs bg-white"
              >
                <option value="id:desc">Newest First</option>
                <option value="mating_date:desc">Mating Date (Newest)</option>
                <option value="expected_farrowing_date:asc">Est. Farrowing (Soonest)</option>
              </select>
              <button
                type="button"
                onClick={handleReset}
                className="inline-flex items-center gap-1 px-2.5 py-2 rounded-lg border border-slate-200 text-xs font-medium text-slate-600 hover:bg-slate-50"
              >
                <RotateCcw className="w-3.5 h-3.5" />
                Clear
              </button>
            </div>
          </div>
        </section>

        {/* Breeding Table */}
        <section className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
          {loading ? (
            <div className="p-8">
              <LoadingSpinner label="Loading breeding records..." />
            </div>
          ) : (
            <DataTable
              columns={columns}
              rows={tableData.items || []}
              emptyTitle="No breeding records available yet."
              emptyDescription="Create a breeding record to track heat detection, mating, and pregnancy checks."
            />
          )}

          <div className="px-4 py-3 border-t border-slate-200 bg-slate-50 flex items-center justify-between text-xs text-slate-600">
            <span>
              Total: <strong>{tableData.total || 0}</strong> record(s) · Page {page} of {totalPages}
            </span>
            <div className="flex items-center gap-2">
              <button
                type="button"
                disabled={page <= 1}
                onClick={() => setPage((p) => Math.max(1, p - 1))}
                className="px-3 py-1 rounded-md border border-slate-200 bg-white disabled:opacity-50"
              >
                Previous
              </button>
              <button
                type="button"
                disabled={page >= totalPages}
                onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
                className="px-3 py-1 rounded-md border border-slate-200 bg-white disabled:opacity-50"
              >
                Next
              </button>
            </div>
          </div>
        </section>

        {/* Upcoming Expected Farrowing & Recent Activities */}
        <section className="grid grid-cols-1 lg:grid-cols-2 gap-5">
          <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
            <h3 className="text-sm font-semibold text-slate-900 mb-2">
              Upcoming Expected Farrowing Dates (Estimated)
            </h3>
            <DataTable
              columns={[
                { key: "id", header: "Cycle ID", render: (r) => `#${r.id}` },
                { key: "sow_id", header: "Sow", render: (r) => renderPigCell(r.sow_id, "—") },
                {
                  key: "expected_farrowing_date",
                  header: "Estimated Date",
                  render: (r) => formatDate(r.expected_farrowing_date),
                },
              ]}
              rows={summary?.upcoming_expected_farrowings || []}
              emptyTitle="No upcoming expected farrowings."
            />
          </div>

          <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
            <h3 className="text-sm font-semibold text-slate-900 mb-2">
              Recent Breeding Activities
            </h3>
            <DataTable
              columns={[
                { key: "id", header: "ID", render: (r) => `#${r.id}` },
                { key: "sow_id", header: "Sow", render: (r) => renderPigCell(r.sow_id, "—") },
                {
                  key: "lifecycle_stage",
                  header: "Stage",
                  render: (r) => (
                    <StatusBadge
                      label={BREEDING_STAGE_LABELS[r.lifecycle_stage] || r.lifecycle_stage}
                      variant={stageVariant(r.lifecycle_stage)}
                    />
                  ),
                },
                { key: "updated_at", header: "Updated", render: (r) => formatDate(r.updated_at) },
              ]}
              rows={summary?.recent_records || []}
              emptyTitle="No recent breeding activities."
            />
          </div>
        </section>
      </div>

      <BreedingFormModal
        open={formOpen}
        mode={formMode}
        initialRecord={editingRecord}
        sows={sows}
        boars={boars}
        breeds={breeds}
        onClose={() => setFormOpen(false)}
        onSuccess={(saved) => {
          setFormOpen(false);
          setToast(
            formMode === "edit"
              ? `Updated breeding record #${saved.id}.`
              : `Created breeding record #${saved.id}.`
          );
          loadBreeding();
        }}
      />

      <BreedingLifecycleModal
        open={Boolean(lifecycleRecord)}
        record={lifecycleRecord}
        boars={boars}
        userRole={user?.role || ""}
        onClose={() => setLifecycleRecord(null)}
        onSuccess={(updated) => {
          setLifecycleRecord(null);
          setToast(
            `Breeding record #${updated.id} moved to '${
              BREEDING_STAGE_LABELS[updated.lifecycle_stage] || updated.lifecycle_stage
            }'.`
          );
          loadBreeding();
        }}
      />

      <ConfirmDialog
        open={Boolean(deleteTarget)}
        title="Delete Breeding Record"
        message={`Delete breeding record #${deleteTarget?.id}? Records with a linked farrowing event cannot be deleted.`}
        confirmLabel="Delete"
        variant="danger"
        onConfirm={handleDelete}
        onCancel={() => setDeleteTarget(null)}
      />
    </AppLayout>
  );
}
