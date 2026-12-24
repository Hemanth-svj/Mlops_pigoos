import { useCallback, useEffect, useMemo, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import {
  Baby,
  CalendarClock,
  CheckCircle2,
  Eye,
  Pencil,
  Plus,
  RotateCcw,
  Search,
  Sparkles,
  Trash2,
} from "lucide-react";
import { listBreedingRecords } from "../api/breedingService";
import { extractApiError } from "../api/client";
import {
  deleteFarrowingRecord,
  getFarrowingSummary,
  listFarrowingRecords,
} from "../api/farrowingService";
import { listLocations } from "../api/locationService";
import { listPigs } from "../api/pigService";
import ConfirmDialog from "../components/common/ConfirmDialog";
import DataTable from "../components/common/DataTable";
import ErrorMessage from "../components/common/ErrorMessage";
import LoadingSpinner from "../components/common/LoadingSpinner";
import StatCard from "../components/common/StatCard";
import StatusBadge from "../components/common/StatusBadge";
import ToastBanner from "../components/common/ToastBanner";
import FarrowingFormModal from "../components/farrowing/FarrowingFormModal";
import AppLayout from "../components/layout/AppLayout";
import { useAuth } from "../context/AuthContext";
import { formatDate } from "../utils/formatters";

export default function FarrowingManagementPage() {
  const { hasRole } = useAuth();
  const canManageFarrowing = hasRole(["admin", "farm_manager"]);
  const [searchParams, setSearchParams] = useSearchParams();

  const [summary, setSummary] = useState(null);
  const [tableData, setTableData] = useState({ items: [], total: 0, page: 1, page_size: 10 });
  const [sows, setSows] = useState([]);
  const [locations, setLocations] = useState([]);
  const [breedingMap, setBreedingMap] = useState({});

  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [dateFrom, setDateFrom] = useState("");
  const [sortBy, setSortBy] = useState("actual_farrowing_date");
  const [sortOrder, setSortOrder] = useState("desc");
  const [page, setPage] = useState(1);

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [toast, setToast] = useState("");

  const [formOpen, setFormOpen] = useState(false);
  const [formMode, setFormMode] = useState("create");
  const [editingRecord, setEditingRecord] = useState(null);
  const [preselectedSowId, setPreselectedSowId] = useState("");
  const [preselectedBreedingId, setPreselectedBreedingId] = useState("");
  const [deleteTarget, setDeleteTarget] = useState(null);

  const sowMap = useMemo(() => Object.fromEntries(sows.map((s) => [s.id, s])), [sows]);

  const loadReferences = useCallback(async () => {
    try {
      const [sowRes, locRes, brRes] = await Promise.all([
        listPigs({ gender: "female", is_active: true, page_size: 100 }),
        listLocations(),
        listBreedingRecords({ page_size: 100 }),
      ]);
      setSows(sowRes.items || []);
      setLocations(locRes || []);
      setBreedingMap(Object.fromEntries((brRes.items || []).map((b) => [b.id, b])));
    } catch {
      // Main loader reports errors
    }
  }, []);

  const loadFarrowings = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [sumRes, listRes] = await Promise.all([
        getFarrowingSummary(),
        listFarrowingRecords({
          search: search.trim() || undefined,
          farrowing_status: statusFilter || undefined,
          date_from: dateFrom || undefined,
          sort_by: sortBy,
          sort_order: sortOrder,
          page,
          page_size: 10,
        }),
      ]);
      setSummary(sumRes);
      setTableData(listRes);
    } catch (err) {
      setError(extractApiError(err, "Failed to load farrowing records."));
    } finally {
      setLoading(false);
    }
  }, [search, statusFilter, dateFrom, sortBy, sortOrder, page]);

  useEffect(() => {
    loadReferences();
  }, [loadReferences]);

  useEffect(() => {
    loadFarrowings();
  }, [loadFarrowings]);

  useEffect(() => {
    const brId = searchParams.get("breeding_id");
    const sowId = searchParams.get("sow_id");
    if (brId && sowId && canManageFarrowing) {
      setPreselectedBreedingId(brId);
      setPreselectedSowId(sowId);
      setFormMode("create");
      setEditingRecord(null);
      setFormOpen(true);
      setSearchParams({}, { replace: true });
    }
  }, [searchParams, setSearchParams, canManageFarrowing]);

  const handleReset = () => {
    setSearch("");
    setStatusFilter("");
    setDateFrom("");
    setSortBy("actual_farrowing_date");
    setSortOrder("desc");
    setPage(1);
  };

  const handleDelete = async () => {
    if (!deleteTarget) return;
    const target = deleteTarget;
    setDeleteTarget(null);
    try {
      const res = await deleteFarrowingRecord(target.id);
      setToast(res.message || `Farrowing record #${target.id} deleted.`);
      loadFarrowings();
      loadReferences();
    } catch (err) {
      setError(extractApiError(err, "Unable to delete farrowing record."));
    }
  };

  const totalPages = Math.max(1, Math.ceil((tableData.total || 0) / (tableData.page_size || 10)));

  const columns = [
    {
      key: "id",
      header: "ID",
      render: (r) => (
        <Link to={`/farrowing/${r.id}`} className="font-semibold text-emerald-800 hover:underline">
          #{r.id}
        </Link>
      ),
    },
    {
      key: "sow_id",
      header: "Sow ID",
      render: (r) => {
        const s = sowMap[r.sow_id];
        return (
          <Link to={`/pigs/${r.sow_id}`} className="text-emerald-800 hover:underline font-medium">
            {s ? `${s.pig_code}` : `Pig #${r.sow_id}`}
          </Link>
        );
      },
    },
    { key: "breeding_record_id", header: "Breeding ID", render: (r) => `#${r.breeding_record_id}` },
    {
      key: "expected_farrowing_date",
      header: "Expected Date",
      render: (r) => formatDate(breedingMap[r.breeding_record_id]?.expected_farrowing_date),
    },
    {
      key: "actual_farrowing_date",
      header: "Actual Date",
      render: (r) => formatDate(r.actual_farrowing_date),
    },
    { key: "total_born", header: "Total Born" },
    { key: "born_alive", header: "Live Piglets" },
    { key: "stillborn", header: "Stillborn" },
    {
      key: "status",
      header: "Farrowing Status",
      render: (r) =>
        r.weaning_date ? (
          <StatusBadge label="Weaned" variant="healthy" />
        ) : (
          <StatusBadge label="Farrowed" variant="info" />
        ),
    },
    {
      key: "actions",
      header: "Actions",
      render: (r) => (
        <div className="flex items-center gap-1.5">
          <Link
            to={`/farrowing/${r.id}`}
            className="p-1.5 rounded-md border border-slate-200 text-slate-600 hover:bg-slate-100"
            title="View farrowing details"
          >
            <Eye className="w-3.5 h-3.5" />
          </Link>
          {canManageFarrowing && (
            <>
              <button
                type="button"
                onClick={() => {
                  setFormMode("edit");
                  setEditingRecord(r);
                  setFormOpen(true);
                }}
                className="p-1.5 rounded-md border border-slate-200 text-slate-600 hover:bg-slate-100"
                title="Edit farrowing record"
              >
                <Pencil className="w-3.5 h-3.5" />
              </button>
              <button
                type="button"
                onClick={() => setDeleteTarget(r)}
                className="p-1.5 rounded-md border border-rose-200 text-rose-600 hover:bg-rose-50"
                title="Delete farrowing record"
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
    <AppLayout pageTitle="Farrowing Management">
      <div className="space-y-5">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div>
            <h2 className="text-lg font-semibold text-slate-900">
              Farrowing Outcomes &amp; Litter Tracking
            </h2>
            <p className="text-xs text-slate-500">
              Record births linked to breeding cycles, track live/stillborn/sex counts, and log weaning.
            </p>
          </div>
          {canManageFarrowing && (
            <button
              type="button"
              onClick={() => {
                setPreselectedBreedingId("");
                setPreselectedSowId("");
                setFormMode("create");
                setEditingRecord(null);
                setFormOpen(true);
              }}
              className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-emerald-900 hover:bg-emerald-800 text-white text-xs font-medium self-start sm:self-auto"
            >
              <Plus className="w-4 h-4" />
              Add Farrowing Record
            </button>
          )}
        </div>

        <ToastBanner message={toast} onDismiss={() => setToast("")} />
        {error && <ErrorMessage message={error} onRetry={loadFarrowings} />}

        {/* Farrowing Dashboard KPIs */}
        <section className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4">
          <StatCard
            title="Total Farrowing Records"
            value={summary?.total_farrowing_records ?? 0}
            icon={Baby}
          />
          <StatCard
            title="Upcoming Farrowings"
            value={summary?.upcoming_farrowing_events ?? 0}
            subtitle="Pregnant cycles awaiting birth"
            icon={CalendarClock}
          />
          <StatCard
            title="Completed Farrowings"
            value={summary?.completed_farrowing_records ?? 0}
            icon={CheckCircle2}
          />
          <StatCard
            title="Total Piglets Born"
            value={summary?.total_piglets_born ?? 0}
            subtitle={`Born alive: ${summary?.total_born_alive ?? 0}`}
            icon={Sparkles}
          />
          <StatCard
            title="Average Litter Size"
            value={summary?.avg_litter_size != null ? summary.avg_litter_size : "—"}
            subtitle={
              summary?.avg_litter_size != null
                ? "Piglets per litter"
                : "Insufficient farrowing records"
            }
          />
        </section>

        {/* Search & Filters */}
        <section className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3">
            <div className="relative lg:col-span-2">
              <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
              <input
                type="text"
                value={search}
                onChange={(e) => {
                  setSearch(e.target.value);
                  setPage(1);
                }}
                placeholder="Search by Sow Pig ID or Record ID..."
                aria-label="Search farrowing records"
                className="w-full pl-9 pr-3 py-2 rounded-lg border border-slate-300 text-xs"
              />
            </div>

            <select
              value={statusFilter}
              onChange={(e) => {
                setStatusFilter(e.target.value);
                setPage(1);
              }}
              aria-label="Filter by farrowing status"
              className="px-3 py-2 rounded-lg border border-slate-300 text-xs bg-white"
            >
              <option value="">All Statuses</option>
              <option value="farrowed">Farrowed (Lactating)</option>
              <option value="weaned">Weaned</option>
            </select>

            <input
              type="date"
              value={dateFrom}
              onChange={(e) => {
                setDateFrom(e.target.value);
                setPage(1);
              }}
              aria-label="Farrowing date from"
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
                aria-label="Sort farrowing records"
                className="flex-1 px-2.5 py-2 rounded-lg border border-slate-300 text-xs bg-white"
              >
                <option value="actual_farrowing_date:desc">Farrow Date (Newest)</option>
                <option value="actual_farrowing_date:asc">Farrow Date (Oldest)</option>
                <option value="total_born:desc">Total Born (High–Low)</option>
                <option value="born_alive:desc">Born Alive (High–Low)</option>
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

        {/* Farrowing Table */}
        <section className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
          {loading ? (
            <div className="p-8">
              <LoadingSpinner label="Loading farrowing records..." />
            </div>
          ) : (
            <DataTable
              columns={columns}
              rows={tableData.items || []}
              emptyTitle="No farrowing records available yet."
              emptyDescription="Record a farrowing event linked to a confirmed pregnant breeding cycle."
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

        {/* Upcoming Expected Farrowing Queue & Recent Farrowings */}
        <section className="grid grid-cols-1 lg:grid-cols-2 gap-5">
          <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
            <h3 className="text-sm font-semibold text-slate-900 mb-2">
              Upcoming Farrowing Events (Ready to Record)
            </h3>
            <DataTable
              columns={[
                { key: "breeding_record_id", header: "Breeding ID", render: (r) => `#${r.breeding_record_id}` },
                {
                  key: "sow_id",
                  header: "Sow",
                  render: (r) => sowMap[r.sow_id]?.pig_code || `Pig #${r.sow_id}`,
                },
                {
                  key: "expected_farrowing_date",
                  header: "Expected Date (Est.)",
                  render: (r) => formatDate(r.expected_farrowing_date),
                },
                ...(canManageFarrowing
                  ? [
                      {
                        key: "action",
                        header: "Action",
                        render: (r) => (
                          <button
                            type="button"
                            onClick={() => {
                              setPreselectedBreedingId(String(r.breeding_record_id));
                              setPreselectedSowId(String(r.sow_id));
                              setFormMode("create");
                              setEditingRecord(null);
                              setFormOpen(true);
                            }}
                            className="px-2.5 py-1 rounded-md bg-emerald-900 text-white text-[11px] font-medium hover:bg-emerald-800"
                          >
                            Record Farrowing
                          </button>
                        ),
                      },
                    ]
                  : []),
              ]}
              rows={summary?.upcoming_events || []}
              emptyTitle="No upcoming farrowing events."
            />
          </div>

          <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
            <h3 className="text-sm font-semibold text-slate-900 mb-2">
              Recent Farrowing Activities
            </h3>
            <DataTable
              columns={[
                { key: "id", header: "ID", render: (r) => `#${r.id}` },
                {
                  key: "sow_id",
                  header: "Sow",
                  render: (r) => sowMap[r.sow_id]?.pig_code || `Pig #${r.sow_id}`,
                },
                { key: "actual_farrowing_date", header: "Farrowed", render: (r) => formatDate(r.actual_farrowing_date) },
                { key: "born_alive", header: "Live / Total", render: (r) => `${r.born_alive} / ${r.total_born}` },
              ]}
              rows={summary?.recent_records || []}
              emptyTitle="No recent farrowing activities."
            />
          </div>
        </section>
      </div>

      <FarrowingFormModal
        open={formOpen}
        mode={formMode}
        initialRecord={editingRecord}
        preselectedSowId={preselectedSowId}
        preselectedBreedingId={preselectedBreedingId}
        sows={sows}
        locations={locations}
        onClose={() => setFormOpen(false)}
        onSuccess={(saved) => {
          setFormOpen(false);
          setToast(
            formMode === "edit"
              ? `Updated farrowing record #${saved.id}.`
              : `Recorded farrowing #${saved.id} (${saved.born_alive}/${saved.total_born} live piglets).`
          );
          loadFarrowings();
          loadReferences();
        }}
      />

      <ConfirmDialog
        open={Boolean(deleteTarget)}
        title="Delete Farrowing Record"
        message={`Are you sure you want to delete farrowing record #${deleteTarget?.id}?`}
        confirmLabel="Delete"
        variant="danger"
        onConfirm={handleDelete}
        onCancel={() => setDeleteTarget(null)}
      />
    </AppLayout>
  );
}
