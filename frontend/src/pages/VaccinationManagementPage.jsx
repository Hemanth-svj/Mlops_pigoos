import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  AlertTriangle,
  BellRing,
  CalendarClock,
  CheckCircle2,
  Eye,
  Info,
  Pencil,
  Plus,
  RotateCcw,
  Search,
  ShieldCheck,
  Syringe,
  Trash2,
} from "lucide-react";
import { extractApiError } from "../api/client";
import { listLocations } from "../api/locationService";
import { listPigs } from "../api/pigService";
import {
  deleteVaccination,
  getVaccinationReminders,
  getVaccinationSummary,
  listVaccinations,
} from "../api/vaccinationService";
import ConfirmDialog from "../components/common/ConfirmDialog";
import DataTable from "../components/common/DataTable";
import EmptyState from "../components/common/EmptyState";
import ErrorMessage from "../components/common/ErrorMessage";
import LoadingSpinner from "../components/common/LoadingSpinner";
import Modal from "../components/common/Modal";
import StatCard from "../components/common/StatCard";
import StatusBadge from "../components/common/StatusBadge";
import ToastBanner from "../components/common/ToastBanner";
import AppLayout from "../components/layout/AppLayout";
import VaccinationCompleteModal from "../components/vaccinations/VaccinationCompleteModal";
import VaccinationFormModal from "../components/vaccinations/VaccinationFormModal";
import { useAuth } from "../context/AuthContext";
import { formatDate, VACCINE_REMINDER_FILTERS } from "../utils/formatters";

export default function VaccinationManagementPage() {
  const { user, hasRole } = useAuth();
  const canCreateOrComplete = hasRole(["admin", "farm_manager", "veterinarian", "staff"]);
  const canEdit = hasRole(["admin", "farm_manager", "veterinarian"]);
  const canDelete = hasRole(["admin", "veterinarian"]);

  const [summary, setSummary] = useState(null);
  const [reminders, setReminders] = useState(null);
  const [tableData, setTableData] = useState({ items: [], total: 0, page: 1, page_size: 10 });
  const [pigs, setPigs] = useState([]);
  const [locations, setLocations] = useState([]);

  const [search, setSearch] = useState("");
  const [reminderFilter, setReminderFilter] = useState("");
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
  const [completingRecord, setCompletingRecord] = useState(null);
  const [viewingRecord, setViewingRecord] = useState(null);
  const [deleteTarget, setDeleteTarget] = useState(null);

  const loadReferenceData = useCallback(async () => {
    try {
      const [pigRes, locRes] = await Promise.all([
        listPigs({ is_active: true, page_size: 100 }),
        listLocations(),
      ]);
      setPigs(pigRes.items || []);
      setLocations(locRes || []);
    } catch {
      // Primary loader reports operational errors
    }
  }, []);

  const loadVaccinations = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [sumRes, remRes, listRes] = await Promise.all([
        getVaccinationSummary(),
        getVaccinationReminders({ window_days: 14 }),
        listVaccinations({
          search: search.trim() || undefined,
          reminder_filter: reminderFilter || undefined,
          date_from: dateFrom || undefined,
          date_to: dateTo || undefined,
          sort_by: sortBy,
          sort_order: sortOrder,
          page,
          page_size: 10,
        }),
      ]);
      setSummary(sumRes);
      setReminders(remRes);
      setTableData(listRes);
    } catch (err) {
      setError(extractApiError(err, "Failed to load vaccination records."));
    } finally {
      setLoading(false);
    }
  }, [search, reminderFilter, dateFrom, dateTo, sortBy, sortOrder, page]);

  useEffect(() => {
    loadReferenceData();
  }, [loadReferenceData]);

  useEffect(() => {
    loadVaccinations();
  }, [loadVaccinations]);

  const handleClearFilters = () => {
    setSearch("");
    setReminderFilter("");
    setDateFrom("");
    setDateTo("");
    setSortBy("id");
    setSortOrder("desc");
    setPage(1);
  };

  const handleDelete = async () => {
    if (!deleteTarget) return;
    try {
      await deleteVaccination(deleteTarget.id);
      setToast(`Vaccination record #${deleteTarget.id} deleted.`);
      setDeleteTarget(null);
      loadVaccinations();
    } catch (err) {
      setError(extractApiError(err, "Unable to delete vaccination record."));
      setDeleteTarget(null);
    }
  };

  const openCreateModal = () => {
    setFormMode("create");
    setEditingRecord(null);
    setFormOpen(true);
  };

  const openEditModal = (rec) => {
    setFormMode("edit");
    setEditingRecord(rec);
    setFormOpen(true);
  };

  const columns = [
    {
      key: "id",
      header: "Record ID",
      render: (r) => <span className="font-semibold text-slate-900">#{r.id}</span>,
    },
    {
      key: "pig_id",
      header: "Pig ID / Tag",
      render: (r) => (
        <Link
          to={`/pigs/${r.pig_id}`}
          className="font-medium text-emerald-800 hover:underline whitespace-nowrap"
        >
          {r.pig_code || `Pig #${r.pig_id}`}
          {r.pig_name ? ` (${r.pig_name})` : ""}
        </Link>
      ),
    },
    {
      key: "vaccine_name",
      header: "Vaccine",
      render: (r) => (
        <div>
          <p className="font-medium text-slate-900">{r.vaccine_name}</p>
          {(r.vaccine_type || r.disease_target) && (
            <p className="text-[11px] text-slate-500">
              {[r.vaccine_type, r.disease_target].filter(Boolean).join(" · ")}
            </p>
          )}
        </div>
      ),
    },
    {
      key: "vaccination_date",
      header: "Vaccination Date",
      render: (r) =>
        r.administered_date
          ? formatDate(r.administered_date)
          : r.scheduled_date
          ? `${formatDate(r.scheduled_date)} (Sched.)`
          : "—",
    },
    {
      key: "next_due_date",
      header: "Next Due Date",
      render: (r) =>
        r.next_due_date ? (
          <div className="flex items-center gap-1.5">
            <span>{formatDate(r.next_due_date)}</span>
            {r.next_due_status && r.next_due_status !== "upcoming" && (
              <StatusBadge label={r.next_due_status} variant={r.next_due_status} />
            )}
          </div>
        ) : (
          "—"
        ),
    },
    {
      key: "effective_status",
      header: "Status",
      render: (r) => <StatusBadge label={r.effective_status || r.status} variant={r.effective_status || r.status} />,
    },
    {
      key: "administered_by",
      header: "Administered By",
      render: (r) => r.administered_by || "—",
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
          {canCreateOrComplete && r.status !== "completed" && r.status !== "skipped" && (
            <button
              type="button"
              onClick={() => setCompletingRecord(r)}
              className="inline-flex items-center gap-1 px-2 py-1 rounded border border-emerald-200 bg-emerald-50 text-[11px] font-medium text-emerald-800 hover:bg-emerald-100"
            >
              <CheckCircle2 className="w-3 h-3" />
              Complete
            </button>
          )}
          {canEdit && (
            <button
              type="button"
              onClick={() => openEditModal(r)}
              className="inline-flex items-center gap-1 px-2 py-1 rounded border border-slate-200 text-[11px] font-medium text-slate-700 hover:bg-slate-50"
            >
              <Pencil className="w-3 h-3" />
              Edit
            </button>
          )}
          {canDelete && (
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
  const dueTodayList = reminders?.due_today || [];
  const overdueList = reminders?.overdue || [];
  const upcomingList = reminders?.upcoming || [];
  const boosterList = reminders?.booster_reminders || [];

  return (
    <AppLayout pageTitle="Vaccination Management">
      <div className="space-y-5">
        {/* Page Header */}
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div>
            <h2 className="text-lg font-semibold text-slate-900">
              Immunization Records &amp; Due-Date Reminders
            </h2>
            <p className="text-xs text-slate-500">
              Track farm-entered vaccine doses, batch traceability, due-today alerts, and overdue schedules.
            </p>
          </div>
          {canCreateOrComplete && (
            <button
              type="button"
              onClick={openCreateModal}
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-emerald-900 hover:bg-emerald-800 text-white text-xs font-medium self-start sm:self-auto"
            >
              <Plus className="w-4 h-4" />
              Add Vaccination Record
            </button>
          )}
        </div>

        <ToastBanner message={toast} onDismiss={() => setToast("")} />
        {error && <ErrorMessage message={error} onRetry={loadVaccinations} />}

        {/* KPI Cards */}
        <section className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
          <StatCard
            title="Total Records"
            value={summary?.total_records ?? 0}
            icon={Syringe}
          />
          <StatCard
            title="Completed"
            value={summary?.completed_count ?? 0}
            icon={CheckCircle2}
          />
          <StatCard
            title="Upcoming"
            value={summary?.upcoming_count ?? 0}
            icon={CalendarClock}
          />
          <StatCard
            title="Due Today"
            value={summary?.due_today_count ?? 0}
            icon={BellRing}
            tone={(summary?.due_today_count ?? 0) > 0 ? "warning" : "neutral"}
          />
          <StatCard
            title="Overdue"
            value={summary?.overdue_count ?? 0}
            icon={AlertTriangle}
            tone={(summary?.overdue_count ?? 0) > 0 ? "critical" : "neutral"}
          />
          <StatCard
            title="Herd Coverage"
            value={
              summary?.total_active_pigs > 0 && summary?.vaccination_coverage_pct != null
                ? `${summary.vaccination_coverage_pct}%`
                : "—"
            }
            subtitle={
              summary?.total_active_pigs > 0
                ? `${summary.vaccinated_active_pigs} / ${summary.total_active_pigs} active pigs`
                : "Add active pigs to calculate"
            }
            icon={ShieldCheck}
          />
        </section>

        {/* Reminder Panels */}
        <section className="grid grid-cols-1 lg:grid-cols-3 gap-4">
          <div className="bg-white rounded-xl border border-rose-200/80 p-4 shadow-sm space-y-2.5">
            <div className="flex items-center justify-between">
              <h3 className="text-xs font-semibold text-rose-900 uppercase tracking-wide">
                Overdue Alerts ({overdueList.length})
              </h3>
              <StatusBadge label="overdue" variant="overdue" />
            </div>
            {overdueList.length === 0 ? (
              <EmptyState title="No overdue vaccinations." description="All recorded schedules are on track." />
            ) : (
              <div className="space-y-2 max-h-52 overflow-y-auto">
                {overdueList.map((item) => (
                  <div
                    key={`ov-${item.id}`}
                    className="rounded-lg border border-rose-200 bg-rose-50/70 px-3 py-2 text-xs flex items-center justify-between gap-2"
                  >
                    <div className="min-w-0">
                      <p className="font-semibold text-slate-900 truncate">
                        {item.pig_code || `Pig #${item.pig_id}`} · {item.vaccine_name}
                      </p>
                      <p className="text-[11px] text-rose-700">
                        Scheduled {formatDate(item.due_date)} ({Math.abs(item.days_offset)}d overdue)
                      </p>
                    </div>
                    {canCreateOrComplete && (
                      <button
                        type="button"
                        onClick={() => {
                          const found = tableData.items.find((r) => r.id === item.id);
                          setCompletingRecord(found || { id: item.id, pig_id: item.pig_id, pig_code: item.pig_code, vaccine_name: item.vaccine_name });
                        }}
                        className="px-2 py-1 rounded bg-white border border-rose-200 text-[11px] font-medium text-rose-800 hover:bg-rose-100 shrink-0"
                      >
                        Complete
                      </button>
                    )}
                  </div>
                ))}
              </div>
            )}
          </div>

          <div className="bg-white rounded-xl border border-amber-200/80 p-4 shadow-sm space-y-2.5">
            <div className="flex items-center justify-between">
              <h3 className="text-xs font-semibold text-amber-900 uppercase tracking-wide">
                Due Today ({dueTodayList.length})
              </h3>
              <StatusBadge label="due_today" variant="due_today" />
            </div>
            {dueTodayList.length === 0 ? (
              <EmptyState title="Nothing due today." description="Vaccinations scheduled for today will highlight here." />
            ) : (
              <div className="space-y-2 max-h-52 overflow-y-auto">
                {dueTodayList.map((item) => (
                  <div
                    key={`dt-${item.id}`}
                    className="rounded-lg border border-amber-200 bg-amber-50/70 px-3 py-2 text-xs flex items-center justify-between gap-2"
                  >
                    <div className="min-w-0">
                      <p className="font-semibold text-slate-900 truncate">
                        {item.pig_code || `Pig #${item.pig_id}`} · {item.vaccine_name}
                      </p>
                      <p className="text-[11px] text-amber-800">Due today ({formatDate(item.due_date)})</p>
                    </div>
                    {canCreateOrComplete && (
                      <button
                        type="button"
                        onClick={() => {
                          const found = tableData.items.find((r) => r.id === item.id);
                          setCompletingRecord(found || { id: item.id, pig_id: item.pig_id, pig_code: item.pig_code, vaccine_name: item.vaccine_name });
                        }}
                        className="px-2 py-1 rounded bg-white border border-amber-300 text-[11px] font-medium text-amber-900 hover:bg-amber-100 shrink-0"
                      >
                        Complete
                      </button>
                    )}
                  </div>
                ))}
              </div>
            )}
          </div>

          <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm space-y-2.5">
            <div className="flex items-center justify-between">
              <h3 className="text-xs font-semibold text-slate-800 uppercase tracking-wide">
                Upcoming &amp; Follow-Up ({upcomingList.length + boosterList.length})
              </h3>
              <StatusBadge label="upcoming" variant="upcoming" />
            </div>
            {upcomingList.length === 0 && boosterList.length === 0 ? (
              <EmptyState title="No upcoming reminders." description="Scheduled doses and next-due boosters within 14 days appear here." />
            ) : (
              <div className="space-y-2 max-h-52 overflow-y-auto">
                {[...upcomingList, ...boosterList].map((item) => (
                  <div
                    key={`${item.reminder_category}-${item.id}`}
                    className="rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-xs flex items-center justify-between gap-2"
                  >
                    <div className="min-w-0">
                      <p className="font-semibold text-slate-900 truncate">
                        {item.pig_code || `Pig #${item.pig_id}`} · {item.vaccine_name}
                      </p>
                      <p className="text-[11px] text-slate-600">
                        {item.reminder_category === "booster_due" ? "Next due booster" : "Scheduled"}:{" "}
                        {formatDate(item.due_date)}
                      </p>
                    </div>
                    <StatusBadge
                      label={item.reminder_category === "booster_due" ? "next due" : "upcoming"}
                      variant="upcoming"
                    />
                  </div>
                ))}
              </div>
            )}
          </div>
        </section>

        <div className="rounded-lg bg-slate-50 border border-slate-200 px-3 py-2 text-[11px] text-slate-600 flex items-center gap-2">
          <Info className="w-4 h-4 text-emerald-700 shrink-0" />
          <span>
            In-portal reminders are derived strictly from recorded vaccination dates and today&apos;s date.
            External SMS, WhatsApp, or email notifications are disabled unless configured separately.
          </span>
        </div>

        {/* Search & Filter Toolbar */}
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
                placeholder="Search Pig ID, vaccine name, batch, or #ID..."
                className="w-full pl-9 pr-3 py-2 rounded-lg border border-slate-300 text-xs"
              />
            </div>

            <select
              value={reminderFilter}
              onChange={(e) => {
                setReminderFilter(e.target.value);
                setPage(1);
              }}
              className="px-3 py-2 rounded-lg border border-slate-300 text-xs bg-white"
            >
              <option value="">All Statuses</option>
              {VACCINE_REMINDER_FILTERS.map((f) => (
                <option key={f.value} value={f.value}>
                  {f.label}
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

            <input
              type="date"
              aria-label="Date To"
              value={dateTo}
              onChange={(e) => {
                setDateTo(e.target.value);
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
                <option value="id:desc">Newest First</option>
                <option value="scheduled_date:asc">Scheduled (Soonest)</option>
                <option value="administered_date:desc">Administered (Latest)</option>
                <option value="next_due_date:asc">Next Due (Soonest)</option>
                <option value="vaccine_name:asc">Vaccine (A–Z)</option>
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

        {/* Vaccination Records Table */}
        <section className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm space-y-4">
          {loading ? (
            <div className="py-10">
              <LoadingSpinner label="Loading vaccination records..." size="lg" />
            </div>
          ) : (
            <>
              <DataTable
                columns={columns}
                rows={tableData.items || []}
                emptyTitle="No vaccination records found."
                emptyDescription="Add a scheduled or completed vaccination record using farm-approved protocols."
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

      {/* Add / Edit Modal */}
      <VaccinationFormModal
        open={formOpen}
        mode={formMode}
        initialRecord={editingRecord}
        pigs={pigs}
        locations={locations}
        currentUserName={user?.full_name || ""}
        onClose={() => setFormOpen(false)}
        onSuccess={() => {
          setFormOpen(false);
          setToast(
            formMode === "edit"
              ? "Vaccination record updated."
              : "Vaccination record saved."
          );
          loadVaccinations();
        }}
      />

      {/* Complete Dose Modal */}
      <VaccinationCompleteModal
        open={Boolean(completingRecord)}
        record={completingRecord}
        currentUserName={user?.full_name || ""}
        onClose={() => setCompletingRecord(null)}
        onSuccess={() => {
          setCompletingRecord(null);
          setToast("Vaccination marked as completed.");
          loadVaccinations();
        }}
      />

      {/* View Detail Modal */}
      <Modal
        open={Boolean(viewingRecord)}
        title={viewingRecord ? `Vaccination Record #${viewingRecord.id}` : "Vaccination Details"}
        subtitle={
          viewingRecord
            ? `${viewingRecord.pig_code || `Pig #${viewingRecord.pig_id}`} · ${viewingRecord.vaccine_name}`
            : ""
        }
        onClose={() => setViewingRecord(null)}
        maxWidth="max-w-lg"
      >
        {viewingRecord && (
          <div className="space-y-3 text-xs">
            <div className="grid grid-cols-2 gap-3">
              <div>
                <p className="text-slate-500">Pig ID</p>
                <p className="font-semibold text-slate-900">
                  {viewingRecord.pig_code || `Pig #${viewingRecord.pig_id}`}
                </p>
              </div>
              <div>
                <p className="text-slate-500">Status</p>
                <StatusBadge
                  label={viewingRecord.effective_status || viewingRecord.status}
                  variant={viewingRecord.effective_status || viewingRecord.status}
                />
              </div>
              <div>
                <p className="text-slate-500">Vaccine Name &amp; Type</p>
                <p className="font-semibold text-slate-900">
                  {viewingRecord.vaccine_name}
                  {viewingRecord.vaccine_type ? ` (${viewingRecord.vaccine_type})` : ""}
                </p>
              </div>
              <div>
                <p className="text-slate-500">Disease Target</p>
                <p className="font-semibold text-slate-900">
                  {viewingRecord.disease_target || "—"}
                </p>
              </div>
              <div>
                <p className="text-slate-500">Dose &amp; Dosage</p>
                <p className="font-semibold text-slate-900">
                  Dose #{viewingRecord.dose_number}
                  {viewingRecord.dosage_ml != null ? ` · ${viewingRecord.dosage_ml} mL` : ""}
                </p>
              </div>
              <div>
                <p className="text-slate-500">Administration Method</p>
                <p className="font-semibold text-slate-900">
                  {viewingRecord.administration_method || "—"}
                </p>
              </div>
              <div>
                <p className="text-slate-500">Scheduled Date</p>
                <p className="font-semibold text-slate-900">
                  {formatDate(viewingRecord.scheduled_date)}
                </p>
              </div>
              <div>
                <p className="text-slate-500">Administered Date</p>
                <p className="font-semibold text-slate-900">
                  {formatDate(viewingRecord.administered_date)}
                </p>
              </div>
              <div>
                <p className="text-slate-500">Next Due Date</p>
                <p className="font-semibold text-slate-900">
                  {formatDate(viewingRecord.next_due_date)}
                </p>
              </div>
              <div>
                <p className="text-slate-500">Batch Number</p>
                <p className="font-semibold text-slate-900">
                  {viewingRecord.batch_number || "—"}
                </p>
              </div>
              <div className="col-span-2">
                <p className="text-slate-500">Administered By</p>
                <p className="font-semibold text-slate-900">
                  {viewingRecord.administered_by || "—"}
                </p>
              </div>
              <div className="col-span-2">
                <p className="text-slate-500">Notes</p>
                <p className="text-slate-800 whitespace-pre-wrap">
                  {viewingRecord.notes || "No notes recorded."}
                </p>
              </div>
            </div>
          </div>
        )}
      </Modal>

      {/* Delete Confirmation */}
      <ConfirmDialog
        open={Boolean(deleteTarget)}
        title="Delete Vaccination Record"
        message={`Delete vaccination record #${deleteTarget?.id} (${deleteTarget?.vaccine_name})? This action is audited.`}
        confirmLabel="Delete"
        variant="danger"
        onConfirm={handleDelete}
        onCancel={() => setDeleteTarget(null)}
      />
    </AppLayout>
  );
}
