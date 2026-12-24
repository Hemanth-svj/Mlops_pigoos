import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  AlertTriangle,
  ArrowRightLeft,
  BarChart3,
  CheckCircle2,
  ClipboardCheck,
  DoorOpen,
  Download,
  LogOut,
  MapPin,
  Pencil,
  Plus,
  RotateCcw,
  Search,
  ShieldAlert,
  Sparkles,
  Users,
} from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import {
  completeCleaningTask,
  exportBiosecurityCsv,
  getBiosecurityAnalytics,
  getBiosecuritySummary,
  getQuarantineOverview,
  listAnimalMovements,
  listBiosecurityEvents,
  listCleaningTasks,
  listVisitors,
  recordVisitorExit,
  resolveBiosecurityEvent,
} from "../api/biosecurityService";
import { extractApiError } from "../api/client";
import { listLocations } from "../api/locationService";
import { listPigs } from "../api/pigService";
import BiosecurityEventModal from "../components/biosecurity/BiosecurityEventModal";
import CleaningTaskModal from "../components/biosecurity/CleaningTaskModal";
import LocationFormModal from "../components/biosecurity/LocationFormModal";
import MovementFormModal from "../components/biosecurity/MovementFormModal";
import QuarantineStartModal from "../components/biosecurity/QuarantineStartModal";
import VisitorFormModal from "../components/biosecurity/VisitorFormModal";
import ChartCard from "../components/common/ChartCard";
import DataTable from "../components/common/DataTable";
import EmptyState from "../components/common/EmptyState";
import ErrorMessage from "../components/common/ErrorMessage";
import LoadingSpinner from "../components/common/LoadingSpinner";
import StatCard from "../components/common/StatCard";
import StatusBadge from "../components/common/StatusBadge";
import ToastBanner from "../components/common/ToastBanner";
import QuarantineReleaseModal from "../components/health/QuarantineReleaseModal";
import AppLayout from "../components/layout/AppLayout";
import { useAuth } from "../context/AuthContext";
import {
  BIOSECURITY_CATEGORY_OPTIONS,
  BIOSECURITY_SEVERITY_OPTIONS,
  CLEANING_STATUS_OPTIONS,
  formatDate,
  LOCATION_STATUS_OPTIONS,
  LOCATION_ZONE_OPTIONS,
  RESOLUTION_STATUS_OPTIONS,
} from "../utils/formatters";

const SEV_COLORS = {
  critical: "#991b1b",
  high: "#dc2626",
  medium: "#d97706",
  low: "#0284c7",
  info: "#15803d",
};

export default function BiosecurityManagementPage() {
  const { user, hasRole } = useAuth();
  const canManageOps = hasRole(["admin", "farm_manager"]);
  const canManageClinicalBio = hasRole(["admin", "farm_manager", "veterinarian"]);
  const canReleaseQuarantine = hasRole(["admin", "veterinarian"]);

  const [activeTab, setActiveTab] = useState("overview");

  const [summary, setSummary] = useState(null);
  const [locations, setLocations] = useState([]);
  const [pigs, setPigs] = useState([]);
  const [visitors, setVisitors] = useState({ items: [], total: 0 });
  const [events, setEvents] = useState({ items: [], total: 0 });
  const [quarantine, setQuarantine] = useState({ active_cases: [], history_cases: [] });
  const [cleaning, setCleaning] = useState({ items: [], total: 0 });
  const [movements, setMovements] = useState({ items: [], total: 0 });
  const [analytics, setAnalytics] = useState(null);

  // Filters
  const [locSearch, setLocSearch] = useState("");
  const [locTypeFilter, setLocTypeFilter] = useState("");
  const [locStatusFilter, setLocStatusFilter] = useState("");
  const [visSearch, setVisSearch] = useState("");
  const [visPresentOnly, setVisPresentOnly] = useState(false);
  const [evSearch, setEvSearch] = useState("");
  const [evCatFilter, setEvCatFilter] = useState("");
  const [evSevFilter, setEvSevFilter] = useState("");
  const [evResFilter, setEvResFilter] = useState("");
  const [clnLocFilter, setClnLocFilter] = useState("");
  const [clnStatusFilter, setClnStatusFilter] = useState("");
  const [repFrom, setRepFrom] = useState("");
  const [repTo, setRepTo] = useState("");

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [toast, setToast] = useState("");

  // Modals
  const [locModalOpen, setLocModalOpen] = useState(false);
  const [locMode, setLocMode] = useState("create");
  const [editingLoc, setEditingLoc] = useState(null);

  const [visModalOpen, setVisModalOpen] = useState(false);
  const [evModalOpen, setEvModalOpen] = useState(false);
  const [evMode, setEvMode] = useState("create");
  const [editingEv, setEditingEv] = useState(null);

  const [qStartOpen, setQStartOpen] = useState(false);
  const [qReleaseTarget, setQReleaseTarget] = useState(null);
  const [clnModalOpen, setClnModalOpen] = useState(false);
  const [movModalOpen, setMovModalOpen] = useState(false);

  const loadAllData = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const reqs = [
        getBiosecuritySummary(),
        listLocations({
          search: locSearch.trim() || undefined,
          zone_type: locTypeFilter || undefined,
          status: locStatusFilter || undefined,
        }),
        listPigs({ is_active: true, page_size: 100 }),
        listVisitors({
          search: visSearch.trim() || undefined,
          present_only: visPresentOnly || undefined,
          page_size: 50,
        }),
        listBiosecurityEvents({
          search: evSearch.trim() || undefined,
          event_category: evCatFilter || undefined,
          severity: evSevFilter || undefined,
          resolution_status: evResFilter || undefined,
          page_size: 50,
        }),
        getQuarantineOverview(),
        listCleaningTasks({
          location_id: clnLocFilter || undefined,
          status: clnStatusFilter || undefined,
          page_size: 50,
        }),
        listAnimalMovements({ page_size: 50 }),
      ];
      if (canManageClinicalBio) {
        reqs.push(
          getBiosecurityAnalytics({
            date_from: repFrom || undefined,
            date_to: repTo || undefined,
          })
        );
      }

      const [sumRes, locRes, pigRes, visRes, evRes, qRes, clnRes, movRes, anaRes] =
        await Promise.all(reqs);

      setSummary(sumRes);
      setLocations(locRes || []);
      setPigs(pigRes?.items || []);
      setVisitors(visRes);
      setEvents(evRes);
      setQuarantine(qRes);
      setCleaning(clnRes);
      setMovements(movRes);
      if (anaRes) setAnalytics(anaRes);
    } catch (err) {
      setError(extractApiError(err, "Failed to load biosecurity operations data."));
    } finally {
      setLoading(false);
    }
  }, [
    locSearch,
    locTypeFilter,
    locStatusFilter,
    visSearch,
    visPresentOnly,
    evSearch,
    evCatFilter,
    evSevFilter,
    evResFilter,
    clnLocFilter,
    clnStatusFilter,
    repFrom,
    repTo,
    canManageClinicalBio,
  ]);

  useEffect(() => {
    loadAllData();
  }, [loadAllData]);

  const handleVisitorExit = async (visitorId) => {
    try {
      await recordVisitorExit(visitorId, {});
      setToast("Visitor exit time recorded.");
      loadAllData();
    } catch (err) {
      setError(extractApiError(err, "Failed to record visitor exit."));
    }
  };

  const handleResolveEvent = async (evId) => {
    try {
      await resolveBiosecurityEvent(evId, {
        resolution_status: "resolved",
        corrective_action: "Resolved via Biosecurity Operations portal",
      });
      setToast(`Biosecurity event #${evId} marked resolved.`);
      loadAllData();
    } catch (err) {
      setError(extractApiError(err, "Failed to resolve biosecurity event."));
    }
  };

  const handleCompleteCleaning = async (taskId) => {
    try {
      await completeCleaningTask(taskId, {});
      setToast("Cleaning & disinfection task completed and verified.");
      loadAllData();
    } catch (err) {
      setError(extractApiError(err, "Failed to complete cleaning task."));
    }
  };

  const handleExportCsv = async () => {
    try {
      await exportBiosecurityCsv({
        date_from: repFrom || undefined,
        date_to: repTo || undefined,
      });
      setToast("Biosecurity events exported to CSV.");
    } catch (err) {
      setError(extractApiError(err, "Failed to export biosecurity CSV."));
    }
  };

  const tabs = [
    { id: "overview", label: "Overview & Alerts", icon: ShieldAlert },
    { id: "locations", label: `Locations (${locations.length})`, icon: MapPin },
    { id: "visitors", label: `Visitors (${visitors.total})`, icon: Users },
    { id: "events", label: `Events & Incidents (${events.total})`, icon: AlertTriangle },
    {
      id: "quarantine",
      label: `Quarantine (${quarantine.active_cases?.length || 0})`,
      icon: DoorOpen,
    },
    { id: "cleaning", label: `Cleaning (${cleaning.total})`, icon: Sparkles },
    { id: "movements", label: `Movements (${movements.total})`, icon: ArrowRightLeft },
    ...(canManageClinicalBio
      ? [{ id: "reports", label: "Reports & Analytics", icon: BarChart3 }]
      : []),
  ];

  return (
    <AppLayout pageTitle="Biosecurity Management">
      <div className="space-y-5">
        {/* Header Bar */}
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div>
            <h2 className="text-lg font-semibold text-slate-900">
              Farm Biosecurity, Quarantine, Sanitation &amp; Movement Control
            </h2>
            <p className="text-xs text-slate-500">
              Operational biosecurity compliance, visitor screening, cleaning verification, and pig relocation logs.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            {canManageClinicalBio && (
              <button
                type="button"
                onClick={handleExportCsv}
                className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg border border-slate-200 bg-white hover:bg-slate-50 text-slate-700 text-xs font-medium"
              >
                <Download className="w-3.5 h-3.5" />
                Export CSV
              </button>
            )}
            <button
              type="button"
              onClick={() => setVisModalOpen(true)}
              className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg border border-emerald-800 bg-white hover:bg-emerald-50 text-emerald-900 text-xs font-medium"
            >
              <Users className="w-3.5 h-3.5" />
              Register Visitor
            </button>
            <button
              type="button"
              onClick={() => {
                setEvMode("create");
                setEditingEv(null);
                setEvModalOpen(true);
              }}
              className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-emerald-900 hover:bg-emerald-800 text-white text-xs font-medium"
            >
              <Plus className="w-4 h-4" />
              Log Incident
            </button>
          </div>
        </div>

        <ToastBanner message={toast} onDismiss={() => setToast("")} />
        {error && <ErrorMessage message={error} onRetry={loadAllData} />}

        {/* Tab Navigation */}
        <div className="flex flex-wrap gap-2 border-b border-slate-200 pb-2">
          {tabs.map((t) => {
            const Icon = t.icon;
            return (
              <button
                key={t.id}
                type="button"
                onClick={() => setActiveTab(t.id)}
                className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium ${
                  activeTab === t.id
                    ? "bg-emerald-900 text-white"
                    : "bg-white border border-slate-200 text-slate-700 hover:bg-slate-50"
                }`}
              >
                <Icon className="w-3.5 h-3.5" />
                {t.label}
              </button>
            );
          })}
        </div>

        {loading && !summary ? (
          <div className="bg-white rounded-xl border border-slate-200 p-10">
            <LoadingSpinner label="Loading biosecurity operations..." size="lg" />
          </div>
        ) : (
          <>
            {/* 1. OVERVIEW & ALERTS */}
            {activeTab === "overview" && (
              <div className="space-y-5">
                <section className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
                  <StatCard
                    title="Total Biosecurity Events"
                    value={summary?.total_events ?? 0}
                    icon={ShieldAlert}
                  />
                  <StatCard
                    title="Active Quarantine Cases"
                    value={summary?.active_quarantine_cases ?? 0}
                    icon={DoorOpen}
                    tone={(summary?.active_quarantine_cases ?? 0) > 0 ? "critical" : "neutral"}
                  />
                  <StatCard
                    title="Open Incidents"
                    value={summary?.open_incidents ?? 0}
                    icon={AlertTriangle}
                    tone={(summary?.open_incidents ?? 0) > 0 ? "warning" : "neutral"}
                  />
                  <StatCard
                    title="Visitors (Present / Total)"
                    value={`${summary?.present_visitors_count ?? 0} / ${summary?.total_visitors ?? 0}`}
                    subtitle={`Today's entries: ${summary?.recent_entries_count ?? 0}`}
                    icon={Users}
                  />
                  <StatCard
                    title="Pending Cleaning Tasks"
                    value={summary?.pending_cleaning_tasks ?? 0}
                    subtitle={`Overdue: ${summary?.overdue_cleaning_tasks ?? 0}`}
                    icon={Sparkles}
                    tone={(summary?.overdue_cleaning_tasks ?? 0) > 0 ? "warning" : "neutral"}
                  />
                  <StatCard
                    title="Animal Movements"
                    value={summary?.total_movements ?? 0}
                    icon={ArrowRightLeft}
                  />
                </section>

                <section className="grid grid-cols-1 lg:grid-cols-2 gap-5">
                  <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm space-y-3">
                    <h3 className="text-sm font-semibold text-slate-900">
                      Live Biosecurity Alerts ({summary?.alerts?.length ?? 0})
                    </h3>
                    {(summary?.alerts || []).length === 0 ? (
                      <EmptyState
                        title="No active biosecurity alerts."
                        description="Active quarantines, overdue cleaning tasks, high-severity incidents, and on-site visitors appear here."
                      />
                    ) : (
                      <div className="space-y-2 max-h-72 overflow-y-auto">
                        {summary.alerts.map((al) => (
                          <div
                            key={al.id}
                            className={`rounded-lg border p-3 text-xs flex items-center justify-between gap-2 ${
                              al.level === "critical"
                                ? "border-rose-200 bg-rose-50/70"
                                : al.level === "warning"
                                ? "border-amber-200 bg-amber-50/70"
                                : "border-slate-200 bg-slate-50"
                            }`}
                          >
                            <div className="min-w-0">
                              <p className="font-semibold text-slate-900 truncate">{al.title}</p>
                              <p className="text-[11px] text-slate-600 truncate">{al.description}</p>
                            </div>
                            <button
                              type="button"
                              onClick={() => setActiveTab(al.target_tab)}
                              className="px-2.5 py-1 rounded bg-white border border-slate-200 text-[11px] font-medium text-emerald-800 hover:bg-emerald-50 shrink-0"
                            >
                              Open
                            </button>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>

                  <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm space-y-3">
                    <h3 className="text-sm font-semibold text-slate-900">
                      Recent Biosecurity Activities
                    </h3>
                    {(summary?.recent_events || []).length === 0 ? (
                      <EmptyState
                        title="No biosecurity events logged yet."
                        description="Incidents, disinfection completions, visitor entries, and movements appear here."
                      />
                    ) : (
                      <div className="space-y-2 max-h-72 overflow-y-auto">
                        {summary.recent_events.map((ev) => (
                          <div
                            key={ev.id}
                            className="rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-xs flex items-center justify-between gap-2"
                          >
                            <div className="min-w-0">
                              <p className="font-semibold text-slate-900 truncate capitalize">
                                #{ev.id} · {ev.event_category.replaceAll("_", " ")}
                              </p>
                              <p className="text-[11px] text-slate-600 truncate">
                                {formatDate(ev.event_date)} · {ev.description}
                              </p>
                            </div>
                            <StatusBadge label={ev.resolution_status} variant={ev.resolution_status} />
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                </section>
              </div>
            )}

            {/* 2. FARM LOCATIONS */}
            {activeTab === "locations" && (
              <div className="space-y-4">
                <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm flex flex-wrap items-center justify-between gap-3">
                  <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 flex-1">
                    <div className="relative">
                      <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
                      <input
                        type="text"
                        value={locSearch}
                        onChange={(e) => setLocSearch(e.target.value)}
                        placeholder="Search location ID or name..."
                        className="w-full pl-9 pr-3 py-2 rounded-lg border border-slate-300 text-xs"
                      />
                    </div>
                    <select
                      value={locTypeFilter}
                      onChange={(e) => setLocTypeFilter(e.target.value)}
                      className="px-3 py-2 rounded-lg border border-slate-300 text-xs bg-white"
                    >
                      <option value="">All Location Types</option>
                      {LOCATION_ZONE_OPTIONS.map((z) => (
                        <option key={z.value} value={z.value}>
                          {z.label}
                        </option>
                      ))}
                    </select>
                    <select
                      value={locStatusFilter}
                      onChange={(e) => setLocStatusFilter(e.target.value)}
                      className="px-3 py-2 rounded-lg border border-slate-300 text-xs bg-white"
                    >
                      <option value="">All Statuses</option>
                      {LOCATION_STATUS_OPTIONS.map((s) => (
                        <option key={s.value} value={s.value}>
                          {s.label}
                        </option>
                      ))}
                    </select>
                  </div>
                  {canManageOps && (
                    <button
                      type="button"
                      onClick={() => {
                        setLocMode("create");
                        setEditingLoc(null);
                        setLocModalOpen(true);
                      }}
                      className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-emerald-900 hover:bg-emerald-800 text-white text-xs font-medium"
                    >
                      <Plus className="w-4 h-4" />
                      Add Location
                    </button>
                  )}
                </div>

                <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
                  <DataTable
                    columns={[
                      { key: "farm_id", header: "Farm ID" },
                      {
                        key: "location_code",
                        header: "Location ID",
                        render: (l) => <span className="font-semibold text-slate-900">{l.location_code}</span>,
                      },
                      { key: "name", header: "Location Name" },
                      {
                        key: "zone_type",
                        header: "Type",
                        render: (l) => <span className="capitalize">{l.zone_type.replaceAll("_", " ")}</span>,
                      },
                      { key: "capacity", header: "Capacity", render: (l) => l.capacity ?? "—" },
                      {
                        key: "last_sanitized_at",
                        header: "Last Sanitized",
                        render: (l) => formatDate(l.last_sanitized_at),
                      },
                      {
                        key: "status",
                        header: "Status",
                        render: (l) => <StatusBadge label={l.status} variant={l.status} />,
                      },
                      {
                        key: "actions",
                        header: "Actions",
                        render: (l) =>
                          canManageOps ? (
                            <button
                              type="button"
                              onClick={() => {
                                setLocMode("edit");
                                setEditingLoc(l);
                                setLocModalOpen(true);
                              }}
                              className="inline-flex items-center gap-1 px-2 py-1 rounded border border-slate-200 text-[11px] font-medium text-slate-700 hover:bg-slate-50"
                            >
                              <Pencil className="w-3 h-3" />
                              Edit
                            </button>
                          ) : (
                            "—"
                          ),
                      },
                    ]}
                    rows={locations}
                    emptyTitle="No farm locations configured."
                  />
                </div>
              </div>
            )}

            {/* 3. VISITORS */}
            {activeTab === "visitors" && (
              <div className="space-y-4">
                <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm flex flex-wrap items-center justify-between gap-3">
                  <div className="flex flex-wrap items-center gap-3 flex-1">
                    <div className="relative min-w-[220px] flex-1">
                      <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
                      <input
                        type="text"
                        value={visSearch}
                        onChange={(e) => setVisSearch(e.target.value)}
                        placeholder="Search visitor name, code, organization, or purpose..."
                        className="w-full pl-9 pr-3 py-2 rounded-lg border border-slate-300 text-xs"
                      />
                    </div>
                    <label className="inline-flex items-center gap-2 text-xs font-medium text-slate-700">
                      <input
                        type="checkbox"
                        checked={visPresentOnly}
                        onChange={(e) => setVisPresentOnly(e.target.checked)}
                      />
                      Currently Present Only
                    </label>
                  </div>
                  <button
                    type="button"
                    onClick={() => setVisModalOpen(true)}
                    className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-emerald-900 hover:bg-emerald-800 text-white text-xs font-medium"
                  >
                    <Plus className="w-4 h-4" />
                    Register Visitor
                  </button>
                </div>

                <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
                  <DataTable
                    columns={[
                      {
                        key: "visitor_code",
                        header: "Visitor ID",
                        render: (v) => <span className="font-semibold text-slate-900">{v.visitor_code}</span>,
                      },
                      {
                        key: "visitor_name",
                        header: "Visitor & Org",
                        render: (v) => (
                          <div>
                            <p className="font-medium text-slate-900">{v.visitor_name}</p>
                            <p className="text-[11px] text-slate-500">
                              {v.organization || "Independent"} {v.contact_number ? `· ${v.contact_number}` : ""}
                            </p>
                          </div>
                        ),
                      },
                      { key: "purpose_of_visit", header: "Purpose" },
                      {
                        key: "destination_location_name",
                        header: "Destination",
                        render: (v) => v.destination_location_name || "Main Gate",
                      },
                      {
                        key: "entry_time",
                        header: "Entry / Exit",
                        render: (v) => (
                          <div className="text-[11px]">
                            <p>In: {new Date(v.entry_time).toLocaleString()}</p>
                            <p className="text-slate-500">
                              Out: {v.exit_time ? new Date(v.exit_time).toLocaleString() : "Present"}
                            </p>
                          </div>
                        ),
                      },
                      {
                        key: "is_currently_present",
                        header: "Presence",
                        render: (v) => (
                          <StatusBadge
                            label={v.is_currently_present ? "On Site" : "Exited"}
                            variant={v.is_currently_present ? "warning" : "completed"}
                          />
                        ),
                      },
                      {
                        key: "actions",
                        header: "Actions",
                        render: (v) =>
                          v.is_currently_present ? (
                            <button
                              type="button"
                              onClick={() => handleVisitorExit(v.id)}
                              className="inline-flex items-center gap-1 px-2.5 py-1 rounded border border-emerald-200 bg-emerald-50 text-[11px] font-medium text-emerald-800 hover:bg-emerald-100"
                            >
                              <LogOut className="w-3 h-3" />
                              Record Exit
                            </button>
                          ) : (
                            "—"
                          ),
                      },
                    ]}
                    rows={visitors.items || []}
                    emptyTitle="No visitor entries logged."
                  />
                </div>
              </div>
            )}

            {/* 4. BIOSECURITY EVENTS & INCIDENTS */}
            {activeTab === "events" && (
              <div className="space-y-4">
                <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3">
                  <div className="relative">
                    <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
                    <input
                      type="text"
                      value={evSearch}
                      onChange={(e) => setEvSearch(e.target.value)}
                      placeholder="Search description or person..."
                      className="w-full pl-9 pr-3 py-2 rounded-lg border border-slate-300 text-xs"
                    />
                  </div>
                  <select
                    value={evCatFilter}
                    onChange={(e) => setEvCatFilter(e.target.value)}
                    className="px-3 py-2 rounded-lg border border-slate-300 text-xs bg-white"
                  >
                    <option value="">All Categories</option>
                    {BIOSECURITY_CATEGORY_OPTIONS.map((c) => (
                      <option key={c.value} value={c.value}>
                        {c.label}
                      </option>
                    ))}
                  </select>
                  <select
                    value={evSevFilter}
                    onChange={(e) => setEvSevFilter(e.target.value)}
                    className="px-3 py-2 rounded-lg border border-slate-300 text-xs bg-white"
                  >
                    <option value="">All Severities</option>
                    {BIOSECURITY_SEVERITY_OPTIONS.map((s) => (
                      <option key={s.value} value={s.value}>
                        {s.label}
                      </option>
                    ))}
                  </select>
                  <select
                    value={evResFilter}
                    onChange={(e) => setEvResFilter(e.target.value)}
                    className="px-3 py-2 rounded-lg border border-slate-300 text-xs bg-white"
                  >
                    <option value="">All Resolution Statuses</option>
                    {RESOLUTION_STATUS_OPTIONS.map((r) => (
                      <option key={r.value} value={r.value}>
                        {r.label}
                      </option>
                    ))}
                  </select>
                  <button
                    type="button"
                    onClick={() => {
                      setEvSearch("");
                      setEvCatFilter("");
                      setEvSevFilter("");
                      setEvResFilter("");
                    }}
                    className="inline-flex items-center justify-center gap-1 px-3 py-2 rounded-lg border border-slate-200 text-xs font-medium text-slate-700 hover:bg-slate-50"
                  >
                    <RotateCcw className="w-3.5 h-3.5" />
                    Clear
                  </button>
                </div>

                <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
                  <DataTable
                    columns={[
                      { key: "id", header: "ID", render: (e) => `#${e.id}` },
                      { key: "event_date", header: "Date", render: (e) => formatDate(e.event_date) },
                      {
                        key: "event_category",
                        header: "Category",
                        render: (e) => <span className="capitalize">{e.event_category.replaceAll("_", " ")}</span>,
                      },
                      {
                        key: "severity",
                        header: "Severity",
                        render: (e) => <StatusBadge label={e.severity} variant={e.severity} />,
                      },
                      { key: "description", header: "Description" },
                      { key: "assigned_to", header: "Assigned", render: (e) => e.assigned_to || "—" },
                      {
                        key: "resolution_status",
                        header: "Resolution",
                        render: (e) => (
                          <StatusBadge label={e.resolution_status} variant={e.resolution_status} />
                        ),
                      },
                      {
                        key: "actions",
                        header: "Actions",
                        render: (e) =>
                          canManageClinicalBio ? (
                            <div className="flex items-center gap-1.5">
                              <button
                                type="button"
                                onClick={() => {
                                  setEvMode("edit");
                                  setEditingEv(e);
                                  setEvModalOpen(true);
                                }}
                                className="px-2 py-1 rounded border border-slate-200 text-[11px] font-medium text-slate-700 hover:bg-slate-50"
                              >
                                Edit
                              </button>
                              {!e.resolved && (
                                <button
                                  type="button"
                                  onClick={() => handleResolveEvent(e.id)}
                                  className="px-2 py-1 rounded border border-emerald-200 bg-emerald-50 text-[11px] font-medium text-emerald-800 hover:bg-emerald-100"
                                >
                                  Resolve
                                </button>
                              )}
                            </div>
                          ) : (
                            "—"
                          ),
                      },
                    ]}
                    rows={events.items || []}
                    emptyTitle="No biosecurity events or incidents logged."
                  />
                </div>
              </div>
            )}

            {/* 5. QUARANTINE MANAGEMENT */}
            {activeTab === "quarantine" && (
              <div className="space-y-4">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <p className="text-xs text-slate-600">
                    Active isolation cases require authorized clinical release; historical quarantine logs remain preserved.
                  </p>
                  {canManageClinicalBio && (
                    <button
                      type="button"
                      onClick={() => setQStartOpen(true)}
                      className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-rose-700 hover:bg-rose-800 text-white text-xs font-medium"
                    >
                      <DoorOpen className="w-4 h-4" />
                      Start Quarantine
                    </button>
                  )}
                </div>

                <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm space-y-3">
                  <h3 className="text-sm font-semibold text-slate-900">
                    Active &amp; Historical Quarantine Cases
                  </h3>
                  <DataTable
                    columns={[
                      {
                        key: "pig_code",
                        header: "Pig ID",
                        render: (q) => (
                          <Link
                            to={`/pigs/${q.pig_id}`}
                            className="font-semibold text-emerald-800 hover:underline"
                          >
                            {q.pig_code} {q.pig_name ? `(${q.pig_name})` : ""}
                          </Link>
                        ),
                      },
                      { key: "location_name", header: "Isolation Location", render: (q) => q.location_name || "—" },
                      { key: "start_date", header: "Start Date", render: (q) => formatDate(q.start_date) },
                      { key: "release_date", header: "Release Date", render: (q) => formatDate(q.release_date) },
                      { key: "reason", header: "Reason", render: (q) => q.reason || "—" },
                      { key: "responsible_person", header: "Responsible", render: (q) => q.responsible_person || "—" },
                      {
                        key: "status",
                        header: "Case Status",
                        render: (q) => (
                          <StatusBadge
                            label={q.status}
                            variant={q.status === "active" ? "quarantined" : "released"}
                          />
                        ),
                      },
                      {
                        key: "actions",
                        header: "Actions",
                        render: (q) =>
                          q.status === "active" && canReleaseQuarantine ? (
                            <button
                              type="button"
                              onClick={() =>
                                setQReleaseTarget({
                                  pig_id: q.pig_id,
                                  pig_code: q.pig_code,
                                  pig_name: q.pig_name,
                                  quarantine_start_date: q.start_date,
                                  quarantine_reason: q.reason,
                                })
                              }
                              className="px-2.5 py-1 rounded border border-emerald-200 bg-emerald-50 text-[11px] font-medium text-emerald-800 hover:bg-emerald-100"
                            >
                              Release
                            </button>
                          ) : (
                            "—"
                          ),
                      },
                    ]}
                    rows={quarantine.history_cases || []}
                    emptyTitle="No quarantine cases recorded."
                  />
                </div>
              </div>
            )}

            {/* 6. CLEANING & DISINFECTION */}
            {activeTab === "cleaning" && (
              <div className="space-y-4">
                <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm flex flex-wrap items-center justify-between gap-3">
                  <div className="flex flex-wrap items-center gap-3">
                    <select
                      value={clnLocFilter}
                      onChange={(e) => setClnLocFilter(e.target.value)}
                      className="px-3 py-2 rounded-lg border border-slate-300 text-xs bg-white"
                    >
                      <option value="">All Locations</option>
                      {locations.map((l) => (
                        <option key={l.id} value={l.id}>
                          {l.name}
                        </option>
                      ))}
                    </select>
                    <select
                      value={clnStatusFilter}
                      onChange={(e) => setClnStatusFilter(e.target.value)}
                      className="px-3 py-2 rounded-lg border border-slate-300 text-xs bg-white"
                    >
                      <option value="">All Statuses</option>
                      {CLEANING_STATUS_OPTIONS.map((s) => (
                        <option key={s.value} value={s.value}>
                          {s.label}
                        </option>
                      ))}
                    </select>
                  </div>
                  <button
                    type="button"
                    onClick={() => setClnModalOpen(true)}
                    className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-emerald-900 hover:bg-emerald-800 text-white text-xs font-medium"
                  >
                    <Plus className="w-4 h-4" />
                    Schedule Cleaning
                  </button>
                </div>

                <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
                  <DataTable
                    columns={[
                      {
                        key: "task_code",
                        header: "Task ID",
                        render: (c) => <span className="font-semibold text-slate-900">{c.task_code}</span>,
                      },
                      { key: "location_name", header: "Location" },
                      { key: "cleaning_activity", header: "Activity" },
                      {
                        key: "scheduled_date",
                        header: "Scheduled",
                        render: (c) => formatDate(c.scheduled_date),
                      },
                      {
                        key: "completion_date",
                        header: "Completed",
                        render: (c) => formatDate(c.completion_date),
                      },
                      {
                        key: "disinfectant_name",
                        header: "Disinfectant",
                        render: (c) => c.disinfectant_name || "—",
                      },
                      {
                        key: "effective_status",
                        header: "Status",
                        render: (c) => (
                          <StatusBadge label={c.effective_status} variant={c.effective_status} />
                        ),
                      },
                      {
                        key: "actions",
                        header: "Actions",
                        render: (c) =>
                          c.effective_status !== "completed" ? (
                            <button
                              type="button"
                              onClick={() => handleCompleteCleaning(c.id)}
                              className="inline-flex items-center gap-1 px-2.5 py-1 rounded border border-emerald-200 bg-emerald-50 text-[11px] font-medium text-emerald-800 hover:bg-emerald-100"
                            >
                              <ClipboardCheck className="w-3 h-3" />
                              Complete
                            </button>
                          ) : (
                            <span className="text-[11px] text-slate-500">
                              Verified: {c.verified_by || "Yes"}
                            </span>
                          ),
                      },
                    ]}
                    rows={cleaning.items || []}
                    emptyTitle="No cleaning or disinfection tasks scheduled."
                  />
                </div>
              </div>
            )}

            {/* 7. ANIMAL MOVEMENTS */}
            {activeTab === "movements" && (
              <div className="space-y-4">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <p className="text-xs text-slate-600">
                    Recording a movement transactionally updates the pig&apos;s current pen while preserving full relocation history.
                  </p>
                  {canManageClinicalBio && (
                    <button
                      type="button"
                      onClick={() => setMovModalOpen(true)}
                      className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-emerald-900 hover:bg-emerald-800 text-white text-xs font-medium"
                    >
                      <ArrowRightLeft className="w-4 h-4" />
                      Record Movement
                    </button>
                  )}
                </div>

                <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
                  <DataTable
                    columns={[
                      {
                        key: "movement_code",
                        header: "Movement ID",
                        render: (m) => <span className="font-semibold text-slate-900">{m.movement_code}</span>,
                      },
                      {
                        key: "pig_code",
                        header: "Pig ID",
                        render: (m) => (
                          <Link
                            to={`/pigs/${m.pig_id}`}
                            className="font-medium text-emerald-800 hover:underline"
                          >
                            {m.pig_code || `Pig #${m.pig_id}`}
                          </Link>
                        ),
                      },
                      {
                        key: "source_location_name",
                        header: "From",
                        render: (m) => m.source_location_name || "Unassigned",
                      },
                      {
                        key: "destination_location_name",
                        header: "To",
                        render: (m) => m.destination_location_name || "—",
                      },
                      {
                        key: "movement_at",
                        header: "Date & Time",
                        render: (m) => new Date(m.movement_at).toLocaleString(),
                      },
                      { key: "reason", header: "Reason" },
                      { key: "approved_by", header: "Approved By", render: (m) => m.approved_by || "—" },
                    ]}
                    rows={movements.items || []}
                    emptyTitle="No animal movements recorded."
                  />
                </div>
              </div>
            )}

            {/* 8. REPORTS & ANALYTICS */}
            {activeTab === "reports" && canManageClinicalBio && (
              <div className="space-y-5">
                <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm flex flex-wrap items-center gap-3">
                  <span className="text-xs font-medium text-slate-700">Date Range Filter:</span>
                  <input
                    type="date"
                    value={repFrom}
                    onChange={(e) => setRepFrom(e.target.value)}
                    className="px-3 py-1.5 rounded-lg border border-slate-300 text-xs"
                  />
                  <input
                    type="date"
                    value={repTo}
                    onChange={(e) => setRepTo(e.target.value)}
                    className="px-3 py-1.5 rounded-lg border border-slate-300 text-xs"
                  />
                  <button
                    type="button"
                    onClick={() => {
                      setRepFrom("");
                      setRepTo("");
                    }}
                    className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg border border-slate-200 text-xs font-medium text-slate-700 hover:bg-slate-50"
                  >
                    <RotateCcw className="w-3.5 h-3.5" />
                    Reset
                  </button>
                </div>

                <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
                  <ChartCard title="Incidents by Category" subtitle="Recorded biosecurity events">
                    {analytics?.incidents_by_category?.length > 0 ? (
                      <ResponsiveContainer width="100%" height={230}>
                        <BarChart data={analytics.incidents_by_category}>
                          <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                          <XAxis dataKey="category" tick={{ fontSize: 10 }} />
                          <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                          <Tooltip />
                          <Bar dataKey="count" name="Events" fill="#166534" radius={[6, 6, 0, 0]} />
                        </BarChart>
                      </ResponsiveContainer>
                    ) : (
                      <EmptyState title="No events recorded." description="Event category counts will appear here." />
                    )}
                  </ChartCard>

                  <ChartCard title="Incidents by Severity" subtitle="Distribution across severity levels">
                    {analytics?.incidents_by_severity?.length > 0 ? (
                      <ResponsiveContainer width="100%" height={230}>
                        <PieChart>
                          <Pie
                            data={analytics.incidents_by_severity}
                            dataKey="count"
                            nameKey="severity"
                            cx="50%"
                            cy="50%"
                            innerRadius={48}
                            outerRadius={80}
                          >
                            {analytics.incidents_by_severity.map((entry) => (
                              <Cell
                                key={entry.severity}
                                fill={SEV_COLORS[entry.severity] || "#166534"}
                              />
                            ))}
                          </Pie>
                          <Tooltip />
                          <Legend wrapperStyle={{ fontSize: "11px" }} />
                        </PieChart>
                      </ResponsiveContainer>
                    ) : (
                      <EmptyState title="No severity data." description="Biosecurity events will populate severity breakdown." />
                    )}
                  </ChartCard>

                  <ChartCard title="Visitor Activity Over Time" subtitle="Daily registered farm entries">
                    {analytics?.visitor_activity?.length > 0 ? (
                      <ResponsiveContainer width="100%" height={230}>
                        <BarChart data={analytics.visitor_activity}>
                          <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                          <XAxis dataKey="visit_date" tick={{ fontSize: 11 }} />
                          <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                          <Tooltip />
                          <Bar dataKey="visitor_count" name="Visitors" fill="#0284c7" radius={[6, 6, 0, 0]} />
                        </BarChart>
                      </ResponsiveContainer>
                    ) : (
                      <EmptyState title="No visitor data." description="Visitor entries will display daily volume." />
                    )}
                  </ChartCard>

                  <ChartCard title="Cleaning Task Completion" subtitle="Pending, overdue, and completed sanitation">
                    {analytics?.cleaning_completion?.length > 0 ? (
                      <ResponsiveContainer width="100%" height={230}>
                        <BarChart data={analytics.cleaning_completion}>
                          <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                          <XAxis dataKey="status" tick={{ fontSize: 11 }} />
                          <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                          <Tooltip />
                          <Bar dataKey="count" name="Tasks" fill="#15803d" radius={[6, 6, 0, 0]} />
                        </BarChart>
                      </ResponsiveContainer>
                    ) : (
                      <EmptyState title="No cleaning tasks." description="Scheduled cleaning tasks appear here." />
                    )}
                  </ChartCard>
                </div>
              </div>
            )}
          </>
        )}
      </div>

      {/* Modals */}
      <LocationFormModal
        open={locModalOpen}
        mode={locMode}
        initialLocation={editingLoc}
        onClose={() => setLocModalOpen(false)}
        onSuccess={() => {
          setLocModalOpen(false);
          setToast(locMode === "edit" ? "Farm location updated." : "Farm location created.");
          loadAllData();
        }}
      />

      <VisitorFormModal
        open={visModalOpen}
        locations={locations}
        currentUserName={user?.full_name || ""}
        onClose={() => setVisModalOpen(false)}
        onSuccess={() => {
          setVisModalOpen(false);
          setToast("Visitor entry registered.");
          loadAllData();
        }}
      />

      <BiosecurityEventModal
        open={evModalOpen}
        mode={evMode}
        initialEvent={editingEv}
        locations={locations}
        pigs={pigs}
        currentUserName={user?.full_name || ""}
        onClose={() => setEvModalOpen(false)}
        onSuccess={() => {
          setEvModalOpen(false);
          setToast(evMode === "edit" ? "Biosecurity event updated." : "Biosecurity event logged.");
          loadAllData();
        }}
      />

      <QuarantineStartModal
        open={qStartOpen}
        pigs={pigs}
        locations={locations}
        currentUserName={user?.full_name || ""}
        onClose={() => setQStartOpen(false)}
        onSuccess={() => {
          setQStartOpen(false);
          setToast("Quarantine initiated and pig status updated.");
          loadAllData();
        }}
      />

      <QuarantineReleaseModal
        open={Boolean(qReleaseTarget)}
        item={qReleaseTarget}
        onClose={() => setQReleaseTarget(null)}
        onSuccess={() => {
          setQReleaseTarget(null);
          setToast("Quarantine released cleanly.");
          loadAllData();
        }}
      />

      <CleaningTaskModal
        open={clnModalOpen}
        locations={locations}
        currentUserName={user?.full_name || ""}
        onClose={() => setClnModalOpen(false)}
        onSuccess={() => {
          setClnModalOpen(false);
          setToast("Cleaning & disinfection task scheduled.");
          loadAllData();
        }}
      />

      <MovementFormModal
        open={movModalOpen}
        pigs={pigs}
        locations={locations}
        currentUserName={user?.full_name || ""}
        onClose={() => setMovModalOpen(false)}
        onSuccess={() => {
          setMovModalOpen(false);
          setToast("Animal movement recorded and pig location updated.");
          loadAllData();
        }}
      />
    </AppLayout>
  );
}
