import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  Activity,
  AlertTriangle,
  Baby,
  Bot,
  BrainCircuit,
  CalendarClock,
  Camera,
  CheckCircle2,
  Dna,
  HeartPulse,
  Info,
  RefreshCw,
  ShieldAlert,
  Sparkles,
  Stethoscope,
  Syringe,
  Users,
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
import { extractApiError } from "../api/client";
import { fetchDashboardSummary } from "../api/dashboardService";
import { fetchPredictionsOverview } from "../api/predictionsService";
import { useAuth } from "../context/AuthContext";
import ChartCard from "../components/common/ChartCard";
import DataTable from "../components/common/DataTable";
import EmptyState from "../components/common/EmptyState";
import ErrorMessage from "../components/common/ErrorMessage";
import LoadingSpinner from "../components/common/LoadingSpinner";
import StatCard from "../components/common/StatCard";
import StatusBadge from "../components/common/StatusBadge";
import AppLayout from "../components/layout/AppLayout";

const CHART_GREENS = ["#14532d", "#166534", "#15803d", "#22c55e", "#4ade80", "#86efac"];
const HEALTH_COLORS = {
  healthy: "#15803d",
  under_observation: "#d97706",
  under_treatment: "#ea580c",
  sick: "#dc2626",
  quarantined: "#991b1b",
  deceased: "#475569",
  sold: "#94a3b8",
};

export default function DashboardPage() {
  const { hasRole } = useAuth();
  const canViewPredictions = hasRole(["admin", "farm_manager", "veterinarian"]);
  const [summary, setSummary] = useState(null);
  const [mlOverview, setMlOverview] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const loadDashboard = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [data, mlData] = await Promise.all([
        fetchDashboardSummary(),
        canViewPredictions ? fetchPredictionsOverview().catch(() => null) : Promise.resolve(null),
      ]);
      setSummary(data);
      setMlOverview(mlData);
    } catch (err) {
      setError(extractApiError(err, "Failed to load dashboard data from backend."));
    } finally {
      setLoading(false);
    }
  }, [canViewPredictions]);

  useEffect(() => {
    loadDashboard();
  }, [loadDashboard]);

  const kpis = summary?.kpis;
  const charts = summary?.charts;
  const alerts = summary?.alerts || [];

  const criticalAlerts = alerts.filter((a) => a.level === "critical");
  const warningAlerts = alerts.filter((a) => a.level === "warning");
  const infoAlerts = alerts.filter((a) => a.level === "info");

  const activityColumns = [
    { key: "action", header: "Action", render: (row) => <StatusBadge label={row.action} variant="info" /> },
    { key: "entity_type", header: "Module / Entity" },
    { key: "entity_id", header: "Record ID" },
    {
      key: "created_at",
      header: "Timestamp",
      render: (row) => new Date(row.created_at).toLocaleString(),
    },
  ];

  const vaccinationColumns = [
    { key: "pig_id", header: "Pig ID" },
    { key: "vaccine_name", header: "Vaccine" },
    { key: "scheduled_date", header: "Scheduled Date" },
    { key: "status", header: "Status", render: (row) => <StatusBadge label={row.status} variant={row.status} /> },
  ];

  const farrowingColumns = [
    { key: "sow_id", header: "Sow ID" },
    { key: "cycle_number", header: "Cycle" },
    { key: "expected_farrowing_date", header: "Expected Date" },
    {
      key: "lifecycle_stage",
      header: "Stage",
      render: (row) => <StatusBadge label={row.lifecycle_stage} variant="success" />,
    },
  ];

  return (
    <AppLayout pageTitle="Farmer Dashboard">
      <div className="space-y-6">
        {/* Header Bar */}
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div>
            <h2 className="text-lg font-semibold text-slate-900">Farm Operations Overview</h2>
            <p className="text-xs text-slate-500">
              Live database metrics from SK Swine Farm tables. Decision support only — not veterinary diagnosis.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2 self-start sm:self-auto">
            <Link
              to="/vision"
              className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg border border-emerald-700 bg-emerald-50 text-emerald-900 text-xs font-medium hover:bg-emerald-100"
            >
              <Camera className="w-3.5 h-3.5" />
              Analyze Pen Media
            </Link>
            <Link
              to="/chatbot"
              className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-emerald-800 text-white text-xs font-medium hover:bg-emerald-900"
            >
              <Bot className="w-3.5 h-3.5" />
              Ask AI Assistant
            </Link>
            <button
              type="button"
              onClick={loadDashboard}
              disabled={loading}
              className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg border border-slate-200 bg-white text-xs font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-60"
            >
              <RefreshCw className={`w-3.5 h-3.5 ${loading ? "animate-spin" : ""}`} />
              Refresh Data
            </button>
          </div>
        </div>

        {error && <ErrorMessage message={error} onRetry={loadDashboard} />}

        {loading && !summary ? (
          <div className="bg-white rounded-xl border border-slate-200 p-10">
            <LoadingSpinner label="Loading live farm metrics..." size="lg" />
          </div>
        ) : (
          <>
            {/* KPI Cards */}
            <section aria-label="Key Performance Indicators" className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
              <StatCard
                title="Total Registered Pigs"
                value={kpis?.total_pigs ?? 0}
                subtitle={`Male: ${kpis?.male_pigs ?? 0} · Female: ${kpis?.female_pigs ?? 0}`}
                icon={Activity}
              />
              <StatCard
                title="Male / Female Pigs"
                value={`${kpis?.male_pigs ?? 0} / ${kpis?.female_pigs ?? 0}`}
                subtitle="Active boars & sows/gilts"
                icon={Users}
              />
              <StatCard
                title="Active Breeds"
                value={kpis?.active_breeds ?? 0}
                subtitle="Configured in Breed Master"
                icon={Dna}
              />
              <StatCard
                title="Healthy Pigs"
                value={kpis?.healthy_pigs ?? 0}
                subtitle="No active health flags"
                icon={Stethoscope}
              />
              <StatCard
                title="Sick Pigs"
                value={kpis?.sick_only_pigs ?? 0}
                subtitle={`Total attention: ${kpis?.sick_pigs ?? 0}`}
                icon={AlertTriangle}
                tone={(kpis?.sick_only_pigs ?? 0) > 0 ? "critical" : "neutral"}
              />
              <StatCard
                title="Under Treatment"
                value={kpis?.under_treatment_pigs ?? 0}
                subtitle="Active medication/clinical care"
                icon={Stethoscope}
                tone={(kpis?.under_treatment_pigs ?? 0) > 0 ? "warning" : "neutral"}
              />
              <StatCard
                title="Quarantined Pigs"
                value={kpis?.quarantined_pigs ?? 0}
                subtitle="Isolated from general herd"
                icon={ShieldAlert}
                tone={(kpis?.quarantined_pigs ?? 0) > 0 ? "critical" : "neutral"}
              />
              <StatCard
                title="Pregnant Sows"
                value={kpis?.pregnant_sows ?? 0}
                subtitle="Confirmed active gestations"
                icon={HeartPulse}
              />
              <StatCard
                title="Active Breeding Records"
                value={kpis?.active_breeding_records ?? 0}
                subtitle="Open reproductive cycles"
                icon={CalendarClock}
              />
              <StatCard
                title="Upcoming Farrowing"
                value={kpis?.upcoming_farrowing ?? 0}
                subtitle="Expected within 14 days"
                icon={Baby}
                tone={(kpis?.upcoming_farrowing ?? 0) > 0 ? "warning" : "neutral"}
              />
              <StatCard
                title="Completed Farrowings"
                value={kpis?.completed_farrowings ?? 0}
                subtitle={`Piglets born: ${kpis?.total_piglets_born ?? 0}`}
                icon={CheckCircle2}
              />
              <StatCard
                title="Total Piglets Born"
                value={kpis?.total_piglets_born ?? 0}
                subtitle="Recorded across farrowings"
                icon={Sparkles}
              />
              <StatCard
                title="Vaccinations Due Today"
                value={kpis?.vaccinations_due_today ?? 0}
                subtitle={`Upcoming (7d): ${kpis?.upcoming_vaccinations_count ?? 0} · Overdue: ${kpis?.overdue_vaccinations_count ?? 0}`}
                icon={Syringe}
                tone={
                  (kpis?.overdue_vaccinations_count ?? 0) > 0
                    ? "critical"
                    : (kpis?.vaccinations_due_today ?? 0) > 0
                    ? "warning"
                    : "neutral"
                }
              />
              <StatCard
                title="Biosecurity Alerts"
                value={kpis?.biosecurity_alerts ?? 0}
                subtitle="Unresolved biosecurity events"
                icon={ShieldAlert}
                tone={(kpis?.biosecurity_alerts ?? 0) > 0 ? "critical" : "neutral"}
              />
            </section>

            {/* 6 Recharts Analytics Sections */}
            <section aria-label="Farm Analytics Charts" className="grid grid-cols-1 lg:grid-cols-2 gap-5">
              {/* 1. Pig population by breed */}
              <ChartCard
                title="Pig Population by Breed"
                subtitle="Active herd distribution across configured breeds"
              >
                {charts?.population_by_breed?.length > 0 ? (
                  <ResponsiveContainer width="100%" height={240}>
                    <BarChart data={charts.population_by_breed} margin={{ top: 10, right: 16, left: -12, bottom: 5 }}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                      <XAxis dataKey="breed_name" tick={{ fontSize: 11 }} />
                      <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                      <Tooltip />
                      <Bar dataKey="count" name="Pigs" fill="#166534" radius={[6, 6, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                ) : (
                  <EmptyState title="No records available yet." description="Register pigs to view breed distribution." />
                )}
              </ChartCard>

              {/* 2. Pig population by health status */}
              <ChartCard
                title="Pig Population by Health Status"
                subtitle="Current clinical and quarantine breakdown"
              >
                {charts?.population_by_health_status?.length > 0 ? (
                  <ResponsiveContainer width="100%" height={240}>
                    <PieChart>
                      <Pie
                        data={charts.population_by_health_status}
                        dataKey="count"
                        nameKey="status"
                        cx="50%"
                        cy="50%"
                        innerRadius={52}
                        outerRadius={82}
                        paddingAngle={2}
                      >
                        {charts.population_by_health_status.map((entry, idx) => (
                          <Cell
                            key={entry.status}
                            fill={HEALTH_COLORS[entry.status] || CHART_GREENS[idx % CHART_GREENS.length]}
                          />
                        ))}
                      </Pie>
                      <Tooltip />
                      <Legend wrapperStyle={{ fontSize: "11px" }} />
                    </PieChart>
                  </ResponsiveContainer>
                ) : (
                  <EmptyState title="No records available yet." description="Health status distribution appears once pigs are added." />
                )}
              </ChartCard>

              {/* 3. Breeding activity by stage */}
              <ChartCard
                title="Breeding Activity by Lifecycle Stage"
                subtitle="Distribution of recorded breeding cycles across stages"
              >
                {charts?.breeding_activity_by_stage?.length > 0 ? (
                  <ResponsiveContainer width="100%" height={240}>
                    <BarChart data={charts.breeding_activity_by_stage} margin={{ top: 10, right: 16, left: -12, bottom: 5 }}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                      <XAxis dataKey="stage" tick={{ fontSize: 11 }} />
                      <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                      <Tooltip />
                      <Bar dataKey="count" name="Cycles" fill="#166534" radius={[6, 6, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                ) : (
                  <EmptyState title="No records available yet." description="Breeding records will populate stage distribution." />
                )}
              </ChartCard>

              {/* 4. Breeding performance overview */}
              <ChartCard
                title="Breeding Performance Overview"
                subtitle="Total breedings and conception rate (%) by breed"
              >
                {charts?.breeding_performance?.length > 0 ? (
                  <ResponsiveContainer width="100%" height={240}>
                    <BarChart data={charts.breeding_performance} margin={{ top: 10, right: 16, left: -12, bottom: 5 }}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                      <XAxis dataKey="breed_name" tick={{ fontSize: 11 }} />
                      <YAxis tick={{ fontSize: 11 }} />
                      <Tooltip />
                      <Legend wrapperStyle={{ fontSize: "11px" }} />
                      <Bar dataKey="total_breedings" name="Breedings" fill="#14532d" radius={[4, 4, 0, 0]} />
                      <Bar dataKey="conception_rate_pct" name="Conception %" fill="#22c55e" radius={[4, 4, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                ) : (
                  <EmptyState title="No records available yet." description="Log breeding cycles to compare breed conception rates." />
                )}
              </ChartCard>

              {/* 4. Monthly farrowing trends */}
              <ChartCard
                title="Monthly Farrowing Trends"
                subtitle="Total born, born alive, and weaned counts per month"
              >
                {charts?.monthly_farrowing_trends?.length > 0 ? (
                  <ResponsiveContainer width="100%" height={240}>
                    <LineChart data={charts.monthly_farrowing_trends} margin={{ top: 10, right: 16, left: -12, bottom: 5 }}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                      <XAxis dataKey="month" tick={{ fontSize: 11 }} />
                      <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                      <Tooltip />
                      <Legend wrapperStyle={{ fontSize: "11px" }} />
                      <Line type="monotone" dataKey="total_born" name="Total Born" stroke="#14532d" strokeWidth={2} />
                      <Line type="monotone" dataKey="born_alive" name="Born Alive" stroke="#16a34a" strokeWidth={2} />
                      <Line type="monotone" dataKey="weaned_count" name="Weaned" stroke="#0284c7" strokeWidth={2} />
                    </LineChart>
                  </ResponsiveContainer>
                ) : (
                  <EmptyState title="No records available yet." description="Farrowing records will populate monthly litter trends." />
                )}
              </ChartCard>

              {/* 5. Vaccination completion trends */}
              <ChartCard
                title="Vaccination Completion Trends"
                subtitle="Monthly completed vs pending or overdue immunizations"
              >
                {charts?.vaccination_completion_trends?.length > 0 ? (
                  <ResponsiveContainer width="100%" height={240}>
                    <BarChart
                      data={charts.vaccination_completion_trends}
                      margin={{ top: 10, right: 16, left: -12, bottom: 5 }}
                    >
                      <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                      <XAxis dataKey="month" tick={{ fontSize: 11 }} />
                      <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                      <Tooltip />
                      <Legend wrapperStyle={{ fontSize: "11px" }} />
                      <Bar dataKey="completed" name="Completed" fill="#15803d" radius={[4, 4, 0, 0]} />
                      <Bar
                        dataKey="pending_or_overdue"
                        name="Pending / Overdue"
                        fill="#d97706"
                        radius={[4, 4, 0, 0]}
                      />
                    </BarChart>
                  </ResponsiveContainer>
                ) : (
                  <EmptyState
                    title="No records available yet."
                    description="Vaccination logs will display completion trends."
                  />
                )}
              </ChartCard>

              {/* 6. Vaccination compliance */}
              <ChartCard
                title="Vaccination Compliance"
                subtitle="Scheduled, completed, overdue, and skipped immunization counts"
              >
                {charts?.vaccination_compliance?.length > 0 ? (
                  <ResponsiveContainer width="100%" height={240}>
                    <BarChart data={charts.vaccination_compliance} margin={{ top: 10, right: 16, left: -12, bottom: 5 }}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                      <XAxis dataKey="status" tick={{ fontSize: 11 }} />
                      <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                      <Tooltip />
                      <Bar dataKey="count" name="Records" fill="#15803d" radius={[6, 6, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                ) : (
                  <EmptyState title="No records available yet." description="Vaccination logs will display immunization status breakdown." />
                )}
              </ChartCard>

              {/* 6. Purchase expenditure */}
              <ChartCard
                title="Purchase Expenditure"
                subtitle="Total recorded spend by procurement category"
              >
                {charts?.purchase_expenditure?.length > 0 ? (
                  <ResponsiveContainer width="100%" height={240}>
                    <BarChart data={charts.purchase_expenditure} margin={{ top: 10, right: 16, left: 0, bottom: 5 }}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                      <XAxis dataKey="category" tick={{ fontSize: 11 }} />
                      <YAxis tick={{ fontSize: 11 }} />
                      <Tooltip />
                      <Bar dataKey="total_spend" name="Total Spend" fill="#166534" radius={[6, 6, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                ) : (
                  <EmptyState title="No records available yet." description="Purchase records will display expenditure per category." />
                )}
              </ChartCard>
            </section>

            {/* Alerts & Action Queues */}
            <section aria-label="Alerts and Notifications" className="grid grid-cols-1 lg:grid-cols-3 gap-5">
              <div className="bg-white rounded-xl border border-slate-200 p-4 sm:p-5 shadow-sm lg:col-span-1 space-y-3">
                <div className="flex items-center justify-between">
                  <h3 className="text-sm font-semibold text-slate-900">Priority Alerts</h3>
                  <div className="flex items-center gap-1.5 text-[11px]">
                    <StatusBadge label={`${criticalAlerts.length} critical`} variant="critical" />
                    <StatusBadge label={`${warningAlerts.length} warn`} variant="warning" />
                    <StatusBadge label={`${infoAlerts.length} info`} variant="info" />
                  </div>
                </div>

                {alerts.length === 0 ? (
                  <EmptyState
                    title="No active alerts."
                    description="Overdue vaccines, farrowing windows, sick pigs, and biosecurity incidents will appear here."
                  />
                ) : (
                  <div className="space-y-2 max-h-72 overflow-y-auto pr-1">
                    {alerts.map((alert) => (
                      <div
                        key={alert.id}
                        className={`p-3 rounded-lg border text-xs flex items-start gap-2.5 ${
                          alert.level === "critical"
                            ? "border-rose-200 bg-rose-50/70"
                            : alert.level === "warning"
                            ? "border-amber-200 bg-amber-50/70"
                            : "border-slate-200 bg-slate-50"
                        }`}
                      >
                        {alert.level === "critical" ? (
                          <ShieldAlert className="w-4 h-4 text-rose-600 shrink-0 mt-0.5" />
                        ) : alert.level === "warning" ? (
                          <AlertTriangle className="w-4 h-4 text-amber-600 shrink-0 mt-0.5" />
                        ) : (
                          <Info className="w-4 h-4 text-emerald-700 shrink-0 mt-0.5" />
                        )}
                        <div className="min-w-0 flex-1">
                          <div className="flex items-center justify-between gap-2">
                            <p className="font-semibold text-slate-900 truncate">{alert.title}</p>
                            <StatusBadge label={alert.level} variant={alert.level} />
                          </div>
                          <p className="text-slate-600 mt-0.5">{alert.description}</p>
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </div>

              <div className="bg-white rounded-xl border border-slate-200 p-4 sm:p-5 shadow-sm lg:col-span-2 space-y-5">
                <div>
                  <h3 className="text-sm font-semibold text-slate-900 mb-2">
                    Overdue, Due Today &amp; Upcoming Vaccinations
                  </h3>
                  <DataTable
                    columns={vaccinationColumns}
                    rows={[
                      ...(summary?.overdue_vaccinations || []),
                      ...(summary?.due_today_vaccinations || []),
                      ...(summary?.upcoming_vaccinations || []),
                    ]}
                    emptyTitle="No overdue, due-today, or upcoming vaccinations."
                    emptyDescription="Scheduled immunizations due today, within 7 days, or overdue will list here."
                  />
                </div>

                <div>
                  <h3 className="text-sm font-semibold text-slate-900 mb-2">
                    Upcoming Farrowing Dates (Next 14 Days)
                  </h3>
                  <DataTable
                    columns={farrowingColumns}
                    rows={summary?.upcoming_farrowings || []}
                    emptyTitle="No upcoming farrowings in the next 14 days."
                    emptyDescription="Pregnant sows nearing expected farrowing will appear here."
                  />
                </div>
              </div>
            </section>

            {/* Health Attention, Unresolved Biosecurity & Recent Activities */}
            <section className="grid grid-cols-1 lg:grid-cols-2 gap-5">
              <div className="bg-white rounded-xl border border-slate-200 p-4 sm:p-5 shadow-sm space-y-4">
                <div>
                  <h3 className="text-sm font-semibold text-slate-900 mb-2">
                    Animals Requiring Health Attention
                  </h3>
                  <DataTable
                    columns={[
                      { key: "pig_code", header: "Pig ID" },
                      {
                        key: "health_status",
                        header: "Status",
                        render: (row) => (
                          <StatusBadge label={row.health_status} variant={row.health_status} />
                        ),
                      },
                      { key: "current_location_id", header: "Location ID" },
                    ]}
                    rows={summary?.animals_requiring_attention || []}
                    emptyTitle="No animals flagged for health attention."
                    emptyDescription="Sick, quarantined, or under-observation pigs will appear here."
                  />
                </div>

                <div>
                  <h3 className="text-sm font-semibold text-slate-900 mb-2">
                    Recent Health &amp; Treatment Activities
                  </h3>
                  <DataTable
                    columns={[
                      { key: "record_date", header: "Date" },
                      { key: "pig_code", header: "Pig ID" },
                      { key: "event_type", header: "Type" },
                      {
                        key: "outcome_status",
                        header: "Outcome",
                        render: (row) => (
                          <StatusBadge label={row.outcome_status} variant={row.outcome_status} />
                        ),
                      },
                    ]}
                    rows={summary?.recent_health_records || []}
                    emptyTitle="No recent health records."
                    emptyDescription="Clinical observations and veterinary treatments will list here."
                  />
                </div>

                <div>
                  <h3 className="text-sm font-semibold text-slate-900 mb-2">
                    Unresolved Biosecurity Incidents
                  </h3>
                  <DataTable
                    columns={[
                      { key: "event_category", header: "Category" },
                      {
                        key: "severity",
                        header: "Severity",
                        render: (row) => (
                          <StatusBadge
                            label={row.severity}
                            variant={row.severity === "high" || row.severity === "critical" ? "critical" : "warning"}
                          />
                        ),
                      },
                      { key: "description", header: "Description" },
                    ]}
                    rows={summary?.unresolved_biosecurity_incidents || []}
                    emptyTitle="No unresolved biosecurity incidents."
                    emptyDescription="Open sanitation breaches or quarantine actions will appear here."
                  />
                </div>
              </div>

              <div className="bg-white rounded-xl border border-slate-200 p-4 sm:p-5 shadow-sm">
                <h3 className="text-sm font-semibold text-slate-900 mb-2">
                  Recent Farm Activities (Audit Trail)
                </h3>
                <DataTable
                  columns={activityColumns}
                  rows={summary?.recent_activities || []}
                  emptyTitle="No recent activities recorded."
                  emptyDescription="Portal actions and record updates are logged here."
                />
              </div>
            </section>

            {/* Stage 13: AI Predictions & Readiness Overview Section */}
            {canViewPredictions && (
              <section
                aria-label="AI Predictions Overview"
                className="bg-white rounded-xl border border-slate-200 p-4 sm:p-5 shadow-sm space-y-4"
              >
                <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                  <div>
                    <h3 className="text-sm font-semibold text-slate-900 flex items-center gap-2">
                      <BrainCircuit className="w-4 h-4 text-emerald-800" />
                      AI Predictions &amp; Model Readiness
                    </h3>
                    <p className="text-xs text-slate-500">
                      Estimates only — not guarantees or veterinary diagnoses. No fake metrics shown when farm training records are insufficient.
                    </p>
                  </div>
                  <Link
                    to="/ai-predictions"
                    className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-emerald-800 text-white text-xs font-medium hover:bg-emerald-900 self-start sm:self-auto"
                  >
                    <BrainCircuit className="w-3.5 h-3.5" />
                    Open AI Prediction Centre
                  </Link>
                </div>

                {mlOverview?.models?.length > 0 ? (
                  <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3">
                    {mlOverview.models.map((m) => (
                      <div key={m.key} className="rounded-lg border border-slate-200 bg-slate-50/70 p-3 space-y-1.5">
                        <p className="text-xs font-semibold text-slate-900 line-clamp-2">{m.title}</p>
                        <StatusBadge
                          label={
                            m.status === "trained"
                              ? "Trained & Ready"
                              : m.status === "baseline_formula_only"
                              ? "114d Baseline Active"
                              : m.status === "alternative_trained_lstm_deferred"
                              ? "Markov Alt Active"
                              : "Insufficient Data"
                          }
                          variant={
                            m.status === "trained"
                              ? "success"
                              : m.status === "baseline_formula_only" || m.status === "alternative_trained_lstm_deferred"
                              ? "warning"
                              : "danger"
                          }
                        />
                        <p className="text-[11px] text-slate-600 line-clamp-2">{m.note}</p>
                      </div>
                    ))}
                  </div>
                ) : (
                  <p className="text-xs text-slate-500">
                    Open the AI Prediction Centre to inspect model training thresholds, run farrowing estimates, and score HotPig behaviour telemetry.
                  </p>
                )}

                {mlOverview?.recent_predictions?.length > 0 && (
                  <div className="pt-2 border-t border-slate-100">
                    <p className="text-xs font-semibold text-slate-700 mb-2">Recent Prediction Logs</p>
                    <div className="grid grid-cols-1 md:grid-cols-3 gap-2.5">
                      {mlOverview.recent_predictions.slice(0, 3).map((pred) => (
                        <div key={pred.id} className="p-2.5 rounded-lg border border-slate-200 text-[11px] space-y-0.5">
                          <p className="font-semibold text-slate-900">{pred.task_name}</p>
                          <p className="text-slate-600">{pred.model_version} · {pred.data_source_label}</p>
                          <p className="font-mono text-emerald-900 truncate">
                            {JSON.stringify(pred.predicted_output)}
                          </p>
                        </div>
                      ))}
                    </div>
                  </div>
                )}
              </section>
            )}
          </>
        )}
      </div>
    </AppLayout>
  );
}
