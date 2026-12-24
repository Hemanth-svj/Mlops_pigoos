import { useCallback, useEffect, useState } from "react";
import {
  Activity,
  Archive,
  Baby,
  BarChart3,
  Database,
  Dna,
  Download,
  FileSpreadsheet,
  FileText,
  HeartPulse,
  Info,
  RotateCcw,
  ShieldAlert,
  ShoppingCart,
  Stethoscope,
  Syringe,
} from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { listBreeds } from "../api/breedService";
import { extractApiError } from "../api/client";
import { listLocations } from "../api/locationService";
import { listPurchaseCategories } from "../api/purchaseService";
import {
  downloadReportExport,
  getDatasetReadiness,
  getReportsOverview,
  listReportArchive,
} from "../api/reportsService";
import { listSuppliers } from "../api/supplierService";
import ChartCard from "../components/common/ChartCard";
import DataTable from "../components/common/DataTable";
import EmptyState from "../components/common/EmptyState";
import ErrorMessage from "../components/common/ErrorMessage";
import LoadingSpinner from "../components/common/LoadingSpinner";
import StatCard from "../components/common/StatCard";
import StatusBadge from "../components/common/StatusBadge";
import ToastBanner from "../components/common/ToastBanner";
import AppLayout from "../components/layout/AppLayout";
import { useAuth } from "../context/AuthContext";
import {
  BIOSECURITY_CATEGORY_OPTIONS,
  formatCurrency,
  formatDate,
  HEALTH_STATUS_OPTIONS,
  VACCINE_REMINDER_FILTERS,
} from "../utils/formatters";

const GREENS = ["#14532d", "#166534", "#15803d", "#22c55e", "#0284c7", "#d97706", "#dc2626"];

const DATE_PRESETS = [
  { value: "all_time", label: "All Time" },
  { value: "today", label: "Today" },
  { value: "last_7_days", label: "Last 7 Days" },
  { value: "last_30_days", label: "Last 30 Days" },
  { value: "current_month", label: "Current Month" },
  { value: "previous_month", label: "Previous Month" },
  { value: "current_year", label: "Current Year" },
  { value: "custom", label: "Custom Date Range" },
];

export default function ReportsAnalyticsPage() {
  const { hasRole } = useAuth();
  const canViewFinanceAndReadiness = hasRole(["admin", "farm_manager", "veterinarian"]);

  const [activeSection, setActiveSection] = useState("summary");
  const [preset, setPreset] = useState("all_time");
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");

  // Module filters
  const [breedId, setBreedId] = useState("");
  const [gender, setGender] = useState("");
  const [healthStatus, setHealthStatus] = useState("");
  const [locationId, setLocationId] = useState("");
  const [supplierId, setSupplierId] = useState("");
  const [purchaseCat, setPurchaseCat] = useState("");
  const [vaccStatus, setVaccStatus] = useState("");
  const [incidentCat, setIncidentCat] = useState("");
  const [recordStatus, setRecordStatus] = useState("");

  // Reference options
  const [breeds, setBreeds] = useState([]);
  const [locations, setLocations] = useState([]);
  const [suppliers, setSuppliers] = useState([]);
  const [purchaseCategories, setPurchaseCategories] = useState([]);

  const [overview, setOverview] = useState(null);
  const [readiness, setReadiness] = useState(null);
  const [archive, setArchive] = useState([]);

  const [loading, setLoading] = useState(true);
  const [exporting, setExporting] = useState(false);
  const [error, setError] = useState("");
  const [toast, setToast] = useState("");

  const loadRefs = useCallback(async () => {
    try {
      const reqs = [listBreeds({ include_inactive: true }), listLocations(), listPurchaseCategories()];
      if (canViewFinanceAndReadiness) {
        reqs.push(listSuppliers({ page_size: 100 }));
      }
      const [bRes, lRes, cRes, sRes] = await Promise.all(reqs);
      setBreeds(bRes || []);
      setLocations(lRes || []);
      setPurchaseCategories(cRes || []);
      if (sRes) setSuppliers(sRes.items || []);
    } catch {
      // Main loader handles operational errors
    }
  }, [canViewFinanceAndReadiness]);

  const currentFilters = useCallback(
    () => ({
      preset,
      date_from: preset === "custom" ? dateFrom || undefined : undefined,
      date_to: preset === "custom" ? dateTo || undefined : undefined,
      breed_id: breedId || undefined,
      gender: gender || undefined,
      health_status: healthStatus || undefined,
      location_id: locationId || undefined,
      supplier_id: supplierId || undefined,
      purchase_category: purchaseCat || undefined,
      vaccination_status: vaccStatus || undefined,
      incident_category: incidentCat || undefined,
      record_status: recordStatus || undefined,
    }),
    [
      preset,
      dateFrom,
      dateTo,
      breedId,
      gender,
      healthStatus,
      locationId,
      supplierId,
      purchaseCat,
      vaccStatus,
      incidentCat,
      recordStatus,
    ]
  );

  const loadReports = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const reqs = [getReportsOverview(currentFilters())];
      if (canViewFinanceAndReadiness) {
        reqs.push(getDatasetReadiness(), listReportArchive());
      }
      const [ovRes, rdRes, arRes] = await Promise.all(reqs);
      setOverview(ovRes);
      if (rdRes) setReadiness(rdRes);
      if (arRes) setArchive(arRes);
    } catch (err) {
      setError(extractApiError(err, "Failed to load farm reports and analytics."));
    } finally {
      setLoading(false);
    }
  }, [currentFilters, canViewFinanceAndReadiness]);

  useEffect(() => {
    loadRefs();
  }, [loadRefs]);

  useEffect(() => {
    loadReports();
  }, [loadReports]);

  const handleResetFilters = () => {
    setPreset("all_time");
    setDateFrom("");
    setDateTo("");
    setBreedId("");
    setGender("");
    setHealthStatus("");
    setLocationId("");
    setSupplierId("");
    setPurchaseCat("");
    setVaccStatus("");
    setIncidentCat("");
    setRecordStatus("");
  };

  const handleExport = async (module, format) => {
    setExporting(true);
    setError("");
    try {
      await downloadReportExport({ module, format, ...currentFilters() });
      setToast(`Exported ${module.replaceAll("_", " ")} report (${format.toUpperCase()}).`);
      if (canViewFinanceAndReadiness) {
        const arRes = await listReportArchive();
        setArchive(arRes || []);
      }
    } catch (err) {
      setError(extractApiError(err, "Report export failed."));
    } finally {
      setExporting(false);
    }
  };

  const sections = [
    { id: "summary", label: "Farm Summary & Exports", icon: BarChart3 },
    { id: "pig_breed", label: "Pig & Breed", icon: Dna },
    { id: "breeding_farrowing", label: "Breeding & Farrowing", icon: HeartPulse },
    { id: "vacc_health", label: "Vaccination & Health", icon: Stethoscope },
    { id: "purchases", label: "Purchase & Financial", icon: ShoppingCart },
    { id: "biosecurity", label: "Biosecurity & Movement", icon: ShieldAlert },
    ...(canViewFinanceAndReadiness
      ? [{ id: "readiness", label: "AI Dataset Readiness", icon: Database }]
      : []),
  ];

  const pb = overview?.pig_breed;
  const bf = overview?.breeding_farrowing;
  const vh = overview?.vaccination_health;
  const pf = overview?.purchase_financial;
  const bm = overview?.biosecurity_movement;
  const fa = overview?.farm_activity;

  const activeExportModule =
    activeSection === "summary"
      ? "farm_summary"
      : activeSection === "pig_breed"
      ? "pigs"
      : activeSection === "breeding_farrowing"
      ? "breeding"
      : activeSection === "vacc_health"
      ? "vaccinations"
      : activeSection === "purchases"
      ? "purchases"
      : activeSection === "biosecurity"
      ? "biosecurity"
      : "farm_summary";

  return (
    <AppLayout pageTitle="Reports & Analytics">
      <div className="space-y-5">
        {/* Header Bar */}
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div>
            <h2 className="text-lg font-semibold text-slate-900">
              Centralized Farm Reports, Analytics &amp; Export Management
            </h2>
            <p className="text-xs text-slate-500">
              Live database reporting across all 10 operational modules. No AI predictions or fabricated figures.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              disabled={exporting}
              onClick={() => handleExport(activeExportModule, "csv")}
              className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg border border-slate-200 bg-white hover:bg-slate-50 disabled:opacity-60 text-slate-700 text-xs font-medium"
            >
              <Download className="w-3.5 h-3.5" />
              Export CSV
            </button>
            <button
              type="button"
              disabled={exporting}
              onClick={() => handleExport(activeExportModule, "xlsx")}
              className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg border border-emerald-800 bg-white hover:bg-emerald-50 disabled:opacity-60 text-emerald-900 text-xs font-medium"
            >
              <FileSpreadsheet className="w-3.5 h-3.5" />
              Export Excel
            </button>
            <button
              type="button"
              disabled={exporting}
              onClick={() => handleExport(activeExportModule, "pdf")}
              className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-emerald-900 hover:bg-emerald-800 disabled:opacity-60 text-white text-xs font-medium"
            >
              <FileText className="w-3.5 h-3.5" />
              Export PDF
            </button>
          </div>
        </div>

        <ToastBanner message={toast} onDismiss={() => setToast("")} />
        {error && <ErrorMessage message={error} onRetry={loadReports} />}

        {/* Reusable Date Range & Module Filters */}
        <section className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm space-y-3">
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-6 gap-3">
            <select
              aria-label="Date Range Preset"
              value={preset}
              onChange={(e) => setPreset(e.target.value)}
              className="px-3 py-2 rounded-lg border border-slate-300 text-xs bg-white font-medium"
            >
              {DATE_PRESETS.map((p) => (
                <option key={p.value} value={p.value}>
                  {p.label}
                </option>
              ))}
            </select>

            {preset === "custom" && (
              <>
                <input
                  type="date"
                  aria-label="Custom From Date"
                  value={dateFrom}
                  onChange={(e) => setDateFrom(e.target.value)}
                  className="px-3 py-2 rounded-lg border border-slate-300 text-xs"
                />
                <input
                  type="date"
                  aria-label="Custom To Date"
                  value={dateTo}
                  onChange={(e) => setDateTo(e.target.value)}
                  className="px-3 py-2 rounded-lg border border-slate-300 text-xs"
                />
              </>
            )}

            <select
              value={breedId}
              onChange={(e) => setBreedId(e.target.value)}
              className="px-3 py-2 rounded-lg border border-slate-300 text-xs bg-white"
            >
              <option value="">All Breeds</option>
              {breeds.map((b) => (
                <option key={b.id} value={b.id}>
                  {b.breed_name}
                </option>
              ))}
            </select>

            <select
              value={gender}
              onChange={(e) => setGender(e.target.value)}
              className="px-3 py-2 rounded-lg border border-slate-300 text-xs bg-white"
            >
              <option value="">All Genders</option>
              <option value="female">Female</option>
              <option value="male">Male</option>
            </select>

            <select
              value={healthStatus}
              onChange={(e) => setHealthStatus(e.target.value)}
              className="px-3 py-2 rounded-lg border border-slate-300 text-xs bg-white"
            >
              <option value="">All Health Statuses</option>
              {HEALTH_STATUS_OPTIONS.map((h) => (
                <option key={h.value} value={h.value}>
                  {h.label}
                </option>
              ))}
            </select>

            <select
              value={locationId}
              onChange={(e) => setLocationId(e.target.value)}
              className="px-3 py-2 rounded-lg border border-slate-300 text-xs bg-white"
            >
              <option value="">All Farm Locations</option>
              {locations.map((l) => (
                <option key={l.id} value={l.id}>
                  {l.name}
                </option>
              ))}
            </select>

            {canViewFinanceAndReadiness && (
              <select
                value={supplierId}
                onChange={(e) => setSupplierId(e.target.value)}
                className="px-3 py-2 rounded-lg border border-slate-300 text-xs bg-white"
              >
                <option value="">All Suppliers</option>
                {suppliers.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.supplier_name}
                  </option>
                ))}
              </select>
            )}

            <select
              value={purchaseCat}
              onChange={(e) => setPurchaseCat(e.target.value)}
              className="px-3 py-2 rounded-lg border border-slate-300 text-xs bg-white"
            >
              <option value="">All Purchase Categories</option>
              {purchaseCategories.map((c) => (
                <option key={c.code} value={c.code}>
                  {c.label}
                </option>
              ))}
            </select>

            <select
              value={vaccStatus}
              onChange={(e) => setVaccStatus(e.target.value)}
              className="px-3 py-2 rounded-lg border border-slate-300 text-xs bg-white"
            >
              <option value="">All Vaccination Statuses</option>
              {VACCINE_REMINDER_FILTERS.map((v) => (
                <option key={v.value} value={v.value}>
                  {v.label}
                </option>
              ))}
            </select>

            <select
              value={incidentCat}
              onChange={(e) => setIncidentCat(e.target.value)}
              className="px-3 py-2 rounded-lg border border-slate-300 text-xs bg-white"
            >
              <option value="">All Incident Categories</option>
              {BIOSECURITY_CATEGORY_OPTIONS.map((c) => (
                <option key={c.value} value={c.value}>
                  {c.label}
                </option>
              ))}
            </select>

            <button
              type="button"
              onClick={handleResetFilters}
              className="inline-flex items-center justify-center gap-1 px-3 py-2 rounded-lg border border-slate-200 text-xs font-medium text-slate-700 hover:bg-slate-50"
            >
              <RotateCcw className="w-3.5 h-3.5" />
              Reset Filters
            </button>
          </div>
          {overview && (
            <p className="text-[11px] text-slate-500">
              Active Window:{" "}
              <strong>
                {overview.date_from ? overview.date_from : "All"} →{" "}
                {overview.date_to ? overview.date_to : "Present"}
              </strong>{" "}
              · Generated {new Date(overview.generated_at_utc).toLocaleString()}
            </p>
          )}
        </section>

        {/* Section Tabs */}
        <div className="flex flex-wrap gap-2 border-b border-slate-200 pb-2">
          {sections.map((s) => {
            const Icon = s.icon;
            return (
              <button
                key={s.id}
                type="button"
                onClick={() => setActiveSection(s.id)}
                className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium ${
                  activeSection === s.id
                    ? "bg-emerald-900 text-white"
                    : "bg-white border border-slate-200 text-slate-700 hover:bg-slate-50"
                }`}
              >
                <Icon className="w-3.5 h-3.5" />
                {s.label}
              </button>
            );
          })}
        </div>

        {loading && !overview ? (
          <div className="bg-white rounded-xl border border-slate-200 p-10">
            <LoadingSpinner label="Aggregating farm analytics..." size="lg" />
          </div>
        ) : (
          <>
            {/* SECTION 1: FARM SUMMARY & EXPORTS */}
            {activeSection === "summary" && overview && (
              <div className="space-y-5">
                <section className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
                  <StatCard
                    title="Registered Pigs"
                    value={pb?.total_pigs ?? 0}
                    subtitle={`Active: ${pb?.active_pigs ?? 0} · M/F: ${pb?.male_count ?? 0}/${pb?.female_count ?? 0}`}
                    icon={Activity}
                  />
                  <StatCard
                    title="Breeding & Farrowings"
                    value={`${bf?.total_breeding_records ?? 0} / ${bf?.completed_farrowings ?? 0}`}
                    subtitle={`Piglets born: ${bf?.total_piglets_born ?? 0}`}
                    icon={Baby}
                  />
                  <StatCard
                    title="Vaccinations & Health"
                    value={`${vh?.total_vaccinations ?? 0} / ${vh?.total_health_records ?? 0}`}
                    subtitle={`Overdue: ${vh?.overdue_vaccinations ?? 0} · Active Tx: ${vh?.active_treatment_cases ?? 0}`}
                    icon={Syringe}
                  />
                  <StatCard
                    title="Biosecurity & Movements"
                    value={`${bm?.total_biosecurity_events ?? 0} / ${bm?.total_movements ?? 0}`}
                    subtitle={`Open incidents: ${bm?.open_incidents ?? 0} · Quarantine: ${bm?.active_quarantines ?? 0}`}
                    icon={ShieldAlert}
                  />
                </section>

                {/* Module Export Center */}
                <section className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm space-y-3">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div>
                      <h3 className="text-sm font-semibold text-slate-900">
                        Downloadable Farm Summary &amp; Module Exports
                      </h3>
                      <p className="text-xs text-slate-500">
                        Exports apply your selected date range and filters using live database records.
                      </p>
                    </div>
                  </div>
                  <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3 text-xs">
                    {[
                      { mod: "farm_summary", label: "Complete Farm Summary (All 9 Sections)" },
                      { mod: "pigs", label: "Pig Population Registry" },
                      { mod: "breeds", label: "Breed Distribution Catalog" },
                      { mod: "breeding", label: "Breeding Lifecycle Records" },
                      { mod: "farrowing", label: "Farrowing & Litter Outcomes" },
                      { mod: "vaccinations", label: "Vaccination Compliance" },
                      { mod: "health", label: "Health & Treatment Logs" },
                      ...(!pf?.restricted ? [{ mod: "purchases", label: "Purchase & Financial Ledger" }] : []),
                      { mod: "biosecurity", label: "Biosecurity Events & Incidents" },
                      { mod: "movements", label: "Animal Movement History" },
                      { mod: "activity", label: "Farm Activity Summary" },
                    ].map((item) => (
                      <div
                        key={item.mod}
                        className="rounded-lg border border-slate-200 bg-slate-50 px-3 py-2.5 flex items-center justify-between gap-2"
                      >
                        <span className="font-medium text-slate-800">{item.label}</span>
                        <div className="flex items-center gap-1 shrink-0">
                          <button
                            type="button"
                            onClick={() => handleExport(item.mod, "csv")}
                            className="px-2 py-1 rounded bg-white border border-slate-200 text-[11px] font-medium text-slate-700 hover:bg-slate-100"
                          >
                            CSV
                          </button>
                          <button
                            type="button"
                            onClick={() => handleExport(item.mod, "xlsx")}
                            className="px-2 py-1 rounded bg-white border border-emerald-200 text-[11px] font-medium text-emerald-800 hover:bg-emerald-50"
                          >
                            XLSX
                          </button>
                          <button
                            type="button"
                            onClick={() => handleExport(item.mod, "pdf")}
                            className="px-2 py-1 rounded bg-emerald-900 text-[11px] font-medium text-white hover:bg-emerald-800"
                          >
                            PDF
                          </button>
                        </div>
                      </div>
                    ))}
                  </div>
                </section>

                {/* Upcoming Operational Reminders & Activity Summary */}
                <section className="grid grid-cols-1 lg:grid-cols-2 gap-5">
                  <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm space-y-2.5">
                    <h3 className="text-sm font-semibold text-slate-900">
                      Upcoming Operational Reminders ({fa?.upcoming_reminders?.length ?? 0})
                    </h3>
                    {(fa?.upcoming_reminders || []).length === 0 ? (
                      <EmptyState title="No urgent operational reminders." description="Overdue tasks and alerts will surface here." />
                    ) : (
                      <div className="space-y-2">
                        {fa.upcoming_reminders.map((rem, idx) => (
                          <div
                            key={idx}
                            className="rounded-lg border border-amber-200 bg-amber-50/70 px-3 py-2 text-xs flex items-center justify-between gap-2"
                          >
                            <span className="text-slate-800">{rem.message}</span>
                            <StatusBadge label={rem.level} variant={rem.level} />
                          </div>
                        ))}
                      </div>
                    )}
                  </div>

                  <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm space-y-2.5">
                    <div className="flex items-center justify-between">
                      <h3 className="text-sm font-semibold text-slate-900">
                        Farm Activity Summary ({fa?.total_audit_events ?? 0} Actions)
                      </h3>
                      <Archive className="w-4 h-4 text-emerald-700" />
                    </div>
                    <DataTable
                      columns={[
                        { key: "label", header: "Module" },
                        { key: "count", header: "Audit Events" },
                      ]}
                      rows={fa?.modules_breakdown || []}
                      emptyTitle="No farm activity in selected date range."
                    />
                  </div>
                </section>

                {canViewFinanceAndReadiness && archive.length > 0 && (
                  <section className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm space-y-2.5">
                    <h3 className="text-sm font-semibold text-slate-900">Recent Export Archive</h3>
                    <DataTable
                      columns={[
                        { key: "report_code", header: "Report ID" },
                        { key: "title", header: "Title" },
                        { key: "report_type", header: "Format" },
                        {
                          key: "created_at",
                          header: "Generated",
                          render: (r) => new Date(r.created_at).toLocaleString(),
                        },
                      ]}
                      rows={archive.slice(0, 8)}
                    />
                  </section>
                )}
              </div>
            )}

            {/* SECTION 2: PIG & BREED REPORTS */}
            {activeSection === "pig_breed" && pb && (
              <div className="space-y-5">
                <section className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
                  <StatCard title="Total Pigs" value={pb.total_pigs} icon={Activity} />
                  <StatCard title="Active / Inactive" value={`${pb.active_pigs} / ${pb.inactive_pigs}`} icon={Activity} />
                  <StatCard title="Male / Female" value={`${pb.male_count} / ${pb.female_count}`} icon={Dna} />
                  <StatCard title="Configured Breeds" value={pb.breed_catalog_summary.length} icon={Dna} />
                </section>

                <section className="grid grid-cols-1 lg:grid-cols-2 gap-5">
                  <ChartCard title="Pig Population by Breed" subtitle="Filtered herd distribution">
                    {pb.by_breed.length > 0 ? (
                      <ResponsiveContainer width="100%" height={230}>
                        <BarChart data={pb.by_breed}>
                          <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                          <XAxis dataKey="label" tick={{ fontSize: 10 }} />
                          <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                          <Tooltip />
                          <Bar dataKey="count" name="Pigs" fill="#166534" radius={[6, 6, 0, 0]} />
                        </BarChart>
                      </ResponsiveContainer>
                    ) : (
                      <EmptyState title="No pig records available." />
                    )}
                  </ChartCard>

                  <ChartCard title="Gender Distribution" subtitle="Male vs female herd ratio">
                    {pb.by_gender.length > 0 ? (
                      <ResponsiveContainer width="100%" height={230}>
                        <PieChart>
                          <Pie data={pb.by_gender} dataKey="count" nameKey="label" cx="50%" cy="50%" innerRadius={48} outerRadius={80}>
                            {pb.by_gender.map((e, i) => (
                              <Cell key={e.label} fill={GREENS[i % GREENS.length]} />
                            ))}
                          </Pie>
                          <Tooltip />
                          <Legend />
                        </PieChart>
                      </ResponsiveContainer>
                    ) : (
                      <EmptyState title="No gender records available." />
                    )}
                  </ChartCard>

                  <ChartCard title="Health Status Distribution" subtitle="Clinical & quarantine breakdown">
                    {pb.by_health_status.length > 0 ? (
                      <ResponsiveContainer width="100%" height={230}>
                        <BarChart data={pb.by_health_status}>
                          <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                          <XAxis dataKey="label" tick={{ fontSize: 10 }} />
                          <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                          <Tooltip />
                          <Bar dataKey="count" name="Pigs" fill="#15803d" radius={[6, 6, 0, 0]} />
                        </BarChart>
                      </ResponsiveContainer>
                    ) : (
                      <EmptyState title="No health status data." />
                    )}
                  </ChartCard>

                  <ChartCard title="Monthly Pig Registration Trends" subtitle="New pig registrations over time">
                    {pb.monthly_registrations.length > 0 ? (
                      <ResponsiveContainer width="100%" height={230}>
                        <LineChart data={pb.monthly_registrations}>
                          <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                          <XAxis dataKey="month" tick={{ fontSize: 11 }} />
                          <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                          <Tooltip />
                          <Line type="monotone" dataKey="count" name="Registrations" stroke="#14532d" strokeWidth={2} />
                        </LineChart>
                      </ResponsiveContainer>
                    ) : (
                      <EmptyState title="No registration trend data." />
                    )}
                  </ChartCard>
                </section>
              </div>
            )}

            {/* SECTION 3: BREEDING & FARROWING */}
            {activeSection === "breeding_farrowing" && bf && (
              <div className="space-y-5">
                <section className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
                  <StatCard title="Breeding Records" value={bf.total_breeding_records} subtitle={`Confirmed: ${bf.confirmed_pregnancies}`} icon={HeartPulse} />
                  <StatCard
                    title="Conception Rate"
                    value={bf.conception_rate_pct != null ? `${bf.conception_rate_pct}%` : "Insufficient data"}
                    subtitle={bf.breeding_data_note}
                    icon={HeartPulse}
                  />
                  <StatCard title="Completed Farrowings" value={bf.completed_farrowings} subtitle={`Total born: ${bf.total_piglets_born} (Alive: ${bf.total_born_alive})`} icon={Baby} />
                  <StatCard
                    title="Avg Litter Size"
                    value={bf.avg_litter_size != null ? bf.avg_litter_size : "Insufficient data"}
                    subtitle={bf.farrowing_data_note}
                    icon={Baby}
                  />
                </section>

                <section className="grid grid-cols-1 lg:grid-cols-2 gap-5">
                  <ChartCard title="Breeding Activity by Month" subtitle="Recorded mating/heat cycles per month">
                    {bf.breeding_by_month.length > 0 ? (
                      <ResponsiveContainer width="100%" height={230}>
                        <LineChart data={bf.breeding_by_month}>
                          <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                          <XAxis dataKey="month" tick={{ fontSize: 11 }} />
                          <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                          <Tooltip />
                          <Line type="monotone" dataKey="count" name="Breedings" stroke="#166534" strokeWidth={2} />
                        </LineChart>
                      </ResponsiveContainer>
                    ) : (
                      <EmptyState title="No breeding activity in selected range." />
                    )}
                  </ChartCard>

                  <ChartCard title="Pregnancy Check Results" subtitle="Evaluated vs pending pregnancy checks">
                    {bf.total_breeding_records > 0 ? (
                      <ResponsiveContainer width="100%" height={230}>
                        <BarChart data={bf.pregnancy_check_results}>
                          <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                          <XAxis dataKey="label" tick={{ fontSize: 10 }} />
                          <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                          <Tooltip />
                          <Bar dataKey="count" name="Cycles" fill="#15803d" radius={[6, 6, 0, 0]} />
                        </BarChart>
                      </ResponsiveContainer>
                    ) : (
                      <EmptyState title="No pregnancy checks recorded." />
                    )}
                  </ChartCard>
                </section>
              </div>
            )}

            {/* SECTION 4: VACCINATION & HEALTH */}
            {activeSection === "vacc_health" && vh && (
              <div className="space-y-5">
                <div className="rounded-lg bg-slate-50 border border-slate-200 px-3 py-2 text-xs text-slate-600 flex items-center gap-2">
                  <Info className="w-4 h-4 text-emerald-700 shrink-0" />
                  <span>{vh.health_note}</span>
                </div>
                <section className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
                  <StatCard title="Vaccinations (Completed / Total)" value={`${vh.completed_vaccinations} / ${vh.total_vaccinations}`} icon={Syringe} />
                  <StatCard title="Upcoming / Overdue" value={`${vh.upcoming_vaccinations} / ${vh.overdue_vaccinations}`} subtitle={`Due today: ${vh.due_today_vaccinations}`} icon={Syringe} />
                  <StatCard title="Health Records" value={vh.total_health_records} icon={Stethoscope} />
                  <StatCard title="Active Treatments" value={vh.active_treatment_cases} icon={Stethoscope} />
                </section>

                <section className="grid grid-cols-1 lg:grid-cols-2 gap-5">
                  <ChartCard title="Vaccinations by Month" subtitle="Completed vs pending/overdue doses">
                    {vh.vaccinations_by_month.length > 0 ? (
                      <ResponsiveContainer width="100%" height={230}>
                        <BarChart data={vh.vaccinations_by_month}>
                          <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                          <XAxis dataKey="month" tick={{ fontSize: 11 }} />
                          <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                          <Tooltip />
                          <Legend />
                          <Bar dataKey="completed" name="Completed" fill="#15803d" />
                          <Bar dataKey="pending_or_overdue" name="Pending/Overdue" fill="#d97706" />
                        </BarChart>
                      </ResponsiveContainer>
                    ) : (
                      <EmptyState title="No vaccination records in range." />
                    )}
                  </ChartCard>

                  <ChartCard title="Health Records by Category" subtitle="Observations, treatments & quarantine logs">
                    {vh.observations_by_category.length > 0 ? (
                      <ResponsiveContainer width="100%" height={230}>
                        <BarChart data={vh.observations_by_category}>
                          <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                          <XAxis dataKey="label" tick={{ fontSize: 10 }} />
                          <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                          <Tooltip />
                          <Bar dataKey="count" name="Records" fill="#166534" radius={[6, 6, 0, 0]} />
                        </BarChart>
                      </ResponsiveContainer>
                    ) : (
                      <EmptyState title="No health records in range." />
                    )}
                  </ChartCard>
                </section>
              </div>
            )}

            {/* SECTION 5: PURCHASE & FINANCIAL */}
            {activeSection === "purchases" && pf && (
              <div className="space-y-5">
                {pf.restricted ? (
                  <div className="bg-white rounded-xl border border-amber-200 p-6 text-xs text-amber-900">
                    {pf.restriction_reason}
                  </div>
                ) : (
                  <>
                    <section className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
                      <StatCard title="Total Purchases" value={pf.total_purchases} icon={ShoppingCart} />
                      <StatCard title="Total Expenditure" value={formatCurrency(pf.total_expenditure)} icon={ShoppingCart} />
                      <StatCard title="Paid Amount" value={formatCurrency(pf.paid_amount)} subtitle={`Partial records: ${pf.partial_payment_records}`} icon={ShoppingCart} />
                      <StatCard title="Pending Balance" value={formatCurrency(pf.pending_amount)} icon={ShoppingCart} tone={pf.pending_amount > 0 ? "warning" : "neutral"} />
                    </section>

                    <section className="grid grid-cols-1 lg:grid-cols-2 gap-5">
                      <ChartCard title="Monthly Expenditure" subtitle="Total purchase spend over time">
                        {pf.monthly_expenditure.length > 0 ? (
                          <ResponsiveContainer width="100%" height={230}>
                            <LineChart data={pf.monthly_expenditure}>
                              <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                              <XAxis dataKey="month" tick={{ fontSize: 11 }} />
                              <YAxis tick={{ fontSize: 11 }} />
                              <Tooltip formatter={(v) => formatCurrency(v)} />
                              <Line type="monotone" dataKey="amount" name="Spend" stroke="#14532d" strokeWidth={2} />
                            </LineChart>
                          </ResponsiveContainer>
                        ) : (
                          <EmptyState title="No purchase spend in range." />
                        )}
                      </ChartCard>

                      <ChartCard title="Expenditure by Category" subtitle="Category comparison">
                        {pf.by_category.length > 0 ? (
                          <ResponsiveContainer width="100%" height={230}>
                            <BarChart data={pf.by_category}>
                              <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                              <XAxis dataKey="category" tick={{ fontSize: 10 }} />
                              <YAxis tick={{ fontSize: 11 }} />
                              <Tooltip formatter={(v) => formatCurrency(v)} />
                              <Bar dataKey="amount" name="Spend" fill="#166534" radius={[6, 6, 0, 0]} />
                            </BarChart>
                          </ResponsiveContainer>
                        ) : (
                          <EmptyState title="No category spend data." />
                        )}
                      </ChartCard>
                    </section>
                  </>
                )}
              </div>
            )}

            {/* SECTION 6: BIOSECURITY & MOVEMENTS */}
            {activeSection === "biosecurity" && bm && (
              <div className="space-y-5">
                <div className="rounded-lg bg-slate-50 border border-slate-200 px-3 py-2 text-xs text-slate-600 flex items-center gap-2">
                  <Info className="w-4 h-4 text-emerald-700 shrink-0" />
                  <span>{bm.biosecurity_note}</span>
                </div>
                <section className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
                  <StatCard title="Biosecurity Events" value={bm.total_biosecurity_events} subtitle={`Open: ${bm.open_incidents} · Resolved: ${bm.resolved_incidents}`} icon={ShieldAlert} />
                  <StatCard title="Visitors (Present / Total)" value={`${bm.present_visitors} / ${bm.visitor_count}`} icon={ShieldAlert} />
                  <StatCard title="Quarantines (Active / Done)" value={`${bm.active_quarantines} / ${bm.completed_quarantines}`} icon={ShieldAlert} />
                  <StatCard title="Movements / Overdue Clean" value={`${bm.total_movements} / ${bm.overdue_cleaning_tasks}`} icon={ShieldAlert} />
                </section>

                <section className="grid grid-cols-1 lg:grid-cols-2 gap-5">
                  <ChartCard title="Incidents by Category" subtitle="Logged biosecurity event categories">
                    {bm.incidents_by_category.length > 0 ? (
                      <ResponsiveContainer width="100%" height={230}>
                        <BarChart data={bm.incidents_by_category}>
                          <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                          <XAxis dataKey="label" tick={{ fontSize: 10 }} />
                          <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                          <Tooltip />
                          <Bar dataKey="count" name="Events" fill="#166534" radius={[6, 6, 0, 0]} />
                        </BarChart>
                      </ResponsiveContainer>
                    ) : (
                      <EmptyState title="No biosecurity events in range." />
                    )}
                  </ChartCard>

                  <ChartCard title="Cleaning Task Completion" subtitle="Completed vs pending/overdue tasks">
                    {bm.cleaning_completion.length > 0 ? (
                      <ResponsiveContainer width="100%" height={230}>
                        <BarChart data={bm.cleaning_completion}>
                          <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                          <XAxis dataKey="label" tick={{ fontSize: 11 }} />
                          <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                          <Tooltip />
                          <Bar dataKey="count" name="Tasks" fill="#15803d" radius={[6, 6, 0, 0]} />
                        </BarChart>
                      </ResponsiveContainer>
                    ) : (
                      <EmptyState title="No cleaning tasks in range." />
                    )}
                  </ChartCard>
                </section>
              </div>
            )}

            {/* SECTION 7: AI DATASET PREPARATION READINESS */}
            {activeSection === "readiness" && canViewFinanceAndReadiness && readiness && (
              <div className="space-y-4">
                <div className="rounded-xl border border-amber-200 bg-amber-50/70 p-4 text-xs text-amber-950 space-y-1">
                  <p className="font-semibold">Dataset Preparation Readiness Assessment (No Models Trained Yet)</p>
                  <p>{readiness.summary_note}</p>
                </div>

                <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
                  {readiness.domains.map((dom) => (
                    <div
                      key={dom.domain}
                      className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm space-y-2 text-xs"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <h4 className="font-semibold text-slate-900">{dom.domain}</h4>
                        <StatusBadge
                          label={dom.sufficient_for_training ? "Sufficient" : "Insufficient"}
                          variant={dom.sufficient_for_training ? "completed" : "warning"}
                        />
                      </div>
                      <p className="text-slate-600">
                        Source: <strong>{dom.source_table}</strong> · Records:{" "}
                        <strong>
                          {dom.available_records} / {dom.recommended_minimum}
                        </strong>{" "}
                        ({dom.completeness_pct}% complete)
                      </p>
                      <p className="text-slate-700">{dom.assessment_note}</p>
                      <p className="text-[11px] text-slate-500">
                        Missing/Inconsistent:{" "}
                        {dom.missing_or_inconsistent_fields.length > 0
                          ? dom.missing_or_inconsistent_fields.join(", ")
                          : "None"}
                      </p>
                    </div>
                  ))}
                </div>

                <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm text-xs space-y-1.5">
                  <p className="font-semibold text-slate-900">Privacy &amp; Data-Export Restrictions</p>
                  <ul className="list-disc pl-5 text-slate-600 space-y-1">
                    {readiness.privacy_and_export_notes.map((n, i) => (
                      <li key={i}>{n}</li>
                    ))}
                  </ul>
                </div>
              </div>
            )}
          </>
        )}
      </div>
    </AppLayout>
  );
}
