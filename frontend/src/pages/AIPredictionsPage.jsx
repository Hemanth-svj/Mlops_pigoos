import { useCallback, useEffect, useState } from "react";
import {
  Activity,
  AlertTriangle,
  Baby,
  BrainCircuit,
  CalendarClock,
  CheckCircle2,
  Database,
  Flame,
  HeartPulse,
  History,
  Info,
  RefreshCw,
  TrendingUp,
} from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { extractApiError } from "../api/client";
import {
  analyzeSequentialBreeding,
  fetchPredictionsOverview,
  predictBreedingSuccess,
  predictFarrowingDate,
  predictHeatStressRisk,
  predictLitterSize,
} from "../api/predictionsService";
import ChartCard from "../components/common/ChartCard";
import EmptyState from "../components/common/EmptyState";
import ErrorMessage from "../components/common/ErrorMessage";
import LoadingSpinner from "../components/common/LoadingSpinner";
import StatusBadge from "../components/common/StatusBadge";
import AppLayout from "../components/layout/AppLayout";

function modelBadgeVariant(status) {
  if (status === "trained" || status === "predicted") return "success";
  if (status === "baseline_formula_only" || status === "alternative_trained_lstm_deferred") {
    return "warning";
  }
  return "danger";
}

function formatStatusLabel(status) {
  if (status === "trained") return "Trained & Ready";
  if (status === "baseline_formula_only") return "114d Baseline Active (ML Pending Data)";
  if (status === "alternative_trained_lstm_deferred") return "Markov Alt Active (LSTM Deferred)";
  return "Insufficient Data (Not Trained)";
}

export default function AIPredictionsPage() {
  const [overview, setOverview] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [activeTab, setActiveTab] = useState("reproductive");

  // Reproductive forms
  const [reproForm, setReproForm] = useState({
    sow_id: "",
    boar_id: "",
    breed_id: "",
    cycle_number: "1",
    mating_type: "natural",
    mating_date: new Date().toISOString().slice(0, 10),
  });
  const [reproBusy, setReproBusy] = useState(false);
  const [reproError, setReproError] = useState("");
  const [conceptionRes, setConceptionRes] = useState(null);
  const [litterRes, setLitterRes] = useState(null);
  const [farrowRes, setFarrowRes] = useState(null);
  const [seqRes, setSeqRes] = useState(null);

  // HotPig Behavioral Heat-Stress Form
  const [hotpigForm, setHotpigForm] = useState({
    mean_feed_g_per_min: "1.8",
    mean_standing_pct: "14.0",
    mean_seating_pct: "6.0",
    mean_lying_pct: "74.0",
    mean_eating_pct: "4.0",
    mean_drinking_pct: "8.5",
    mean_cuddling_pct: "1.5",
    mean_curious_pct: "2.0",
    idle_rate: "0.72",
    active_rate: "0.18",
    is_day_share: "1.0",
  });
  const [hotpigBusy, setHotpigBusy] = useState(false);
  const [hotpigError, setHotpigError] = useState("");
  const [hotpigRes, setHotpigRes] = useState(null);

  const loadOverview = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const data = await fetchPredictionsOverview();
      setOverview(data);
      const sows = data?.form_options?.sows || [];
      const breeds = data?.form_options?.breeds || [];
      setReproForm((prev) => ({
        ...prev,
        sow_id: prev.sow_id || (sows[0] ? String(sows[0].id) : ""),
        breed_id: prev.breed_id || (breeds[0] ? String(breeds[0].id) : ""),
      }));
    } catch (err) {
      setError(extractApiError(err, "Failed to load AI Prediction Centre overview."));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadOverview();
  }, [loadOverview]);

  const handleFarrowingEstimate = async (e) => {
    e.preventDefault();
    setReproError("");
    setReproBusy(true);
    try {
      const payload = {
        mating_date: reproForm.mating_date,
        breed_id: reproForm.breed_id ? Number(reproForm.breed_id) : undefined,
        sow_id: reproForm.sow_id ? Number(reproForm.sow_id) : undefined,
        cycle_number: reproForm.cycle_number ? Number(reproForm.cycle_number) : undefined,
        mating_type: reproForm.mating_type,
      };
      const out = await predictFarrowingDate(payload);
      setFarrowRes(out);
      await loadOverview();
    } catch (err) {
      setReproError(extractApiError(err, "Failed to estimate farrowing date."));
    } finally {
      setReproBusy(false);
    }
  };

  const handleRunReproductiveSuite = async () => {
    if (!reproForm.sow_id) {
      setReproError("Register at least one active female pig (sow) in Pig Management to run sow-specific predictions.");
      return;
    }
    setReproError("");
    setReproBusy(true);
    try {
      const basePayload = {
        sow_id: Number(reproForm.sow_id),
        boar_id: reproForm.boar_id ? Number(reproForm.boar_id) : undefined,
        breed_id: reproForm.breed_id ? Number(reproForm.breed_id) : undefined,
        cycle_number: reproForm.cycle_number ? Number(reproForm.cycle_number) : undefined,
        mating_type: reproForm.mating_type,
        mating_date: reproForm.mating_date || undefined,
      };
      const [cOut, lOut, fOut, sOut] = await Promise.all([
        predictBreedingSuccess(basePayload),
        predictLitterSize(basePayload),
        predictFarrowingDate({
          mating_date: reproForm.mating_date,
          breed_id: basePayload.breed_id,
          sow_id: basePayload.sow_id,
          cycle_number: basePayload.cycle_number,
          mating_type: basePayload.mating_type,
        }),
        analyzeSequentialBreeding({ sow_id: Number(reproForm.sow_id) }),
      ]);
      setConceptionRes(cOut);
      setLitterRes(lOut);
      setFarrowRes(fOut);
      setSeqRes(sOut);
      await loadOverview();
    } catch (err) {
      setReproError(extractApiError(err, "Failed to execute reproductive predictions."));
    } finally {
      setReproBusy(false);
    }
  };

  const handleHotpigSubmit = async (e) => {
    e.preventDefault();
    setHotpigError("");
    setHotpigBusy(true);
    try {
      const numericPayload = {};
      Object.entries(hotpigForm).forEach(([k, v]) => {
        numericPayload[k] = Number(v);
      });
      const out = await predictHeatStressRisk(numericPayload);
      setHotpigRes(out);
      await loadOverview();
    } catch (err) {
      setHotpigError(extractApiError(err, "Failed to score behavioral heat-stress telemetry."));
    } finally {
      setHotpigBusy(false);
    }
  };

  const applyHotpigPreset = (preset) => {
    if (preset === "heat_stress") {
      setHotpigForm({
        mean_feed_g_per_min: "0.7",
        mean_standing_pct: "7.0",
        mean_seating_pct: "5.0",
        mean_lying_pct: "84.0",
        mean_eating_pct: "2.0",
        mean_drinking_pct: "14.5",
        mean_cuddling_pct: "0.2",
        mean_curious_pct: "1.0",
        idle_rate: "0.78",
        active_rate: "0.10",
        is_day_share: "1.0",
      });
    } else {
      setHotpigForm({
        mean_feed_g_per_min: "4.5",
        mean_standing_pct: "38.0",
        mean_seating_pct: "12.0",
        mean_lying_pct: "36.0",
        mean_eating_pct: "14.0",
        mean_drinking_pct: "3.0",
        mean_cuddling_pct: "8.0",
        mean_curious_pct: "9.0",
        idle_rate: "0.35",
        active_rate: "0.45",
        is_day_share: "1.0",
      });
    }
  };

  const models = overview?.models || [];
  const hotpigModel = models.find((m) => m.key === "heat_stress_behaviour");
  const comparisonData = hotpigModel?.metrics
    ? [
        { model: "XGBoost", accuracy: +(hotpigModel.metrics.xgboost.accuracy * 100).toFixed(1), f1: +(hotpigModel.metrics.xgboost.f1_score * 100).toFixed(1) },
        { model: "Random Forest", accuracy: +(hotpigModel.metrics.random_forest.accuracy * 100).toFixed(1), f1: +(hotpigModel.metrics.random_forest.f1_score * 100).toFixed(1) },
        { model: "Logistic Reg", accuracy: +(hotpigModel.metrics.logistic_regression.accuracy * 100).toFixed(1), f1: +(hotpigModel.metrics.logistic_regression.f1_score * 100).toFixed(1) },
        { model: "Majority Base", accuracy: +(hotpigModel.metrics.dummy_majority.accuracy * 100).toFixed(1), f1: +(hotpigModel.metrics.dummy_majority.f1_score * 100).toFixed(1) },
      ]
    : [];

  const sows = overview?.form_options?.sows || [];
  const boars = overview?.form_options?.boars || [];
  const breeds = overview?.form_options?.breeds || [];
  const recentPredictions = overview?.recent_predictions || [];

  return (
    <AppLayout pageTitle="AI Prediction Centre">
      <div className="space-y-6">
        {/* Top Banner & Refresh */}
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div>
            <h2 className="text-lg font-semibold text-slate-900">
              AI / ML Prediction & Readiness Centre
            </h2>
            <p className="text-xs text-slate-500">
              All outputs are statistical estimates for farm decision support only — never biological guarantees or clinical diagnoses.
            </p>
          </div>
          <button
            type="button"
            onClick={loadOverview}
            disabled={loading}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg border border-slate-200 bg-white text-xs font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-60 self-start sm:self-auto"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${loading ? "animate-spin" : ""}`} />
            Refresh ML Status
          </button>
        </div>

        {/* Scientific Integrity Notice */}
        <div className="rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 flex items-start gap-2.5 text-xs text-amber-950">
          <AlertTriangle className="w-4 h-4 text-amber-700 shrink-0 mt-0.5" />
          <div>
            <p className="font-semibold">Honest Training & Prediction Policy</p>
            <p className="mt-0.5">
              Models A, B, and D require real historical SK Swine Farm breeding/farrowing records before training — zero synthetic farm data is ever fabricated. Model C provides verified biological 114-day gestation estimation, and Model E runs live XGBoost inference trained on 16,056 pig-grouped observation windows from INRAE HotPig (`Zenodo 17090997`).
            </p>
          </div>
        </div>

        {error && <ErrorMessage message={error} onRetry={loadOverview} />}

        {loading && !overview ? (
          <div className="bg-white rounded-xl border border-slate-200 p-10">
            <LoadingSpinner label="Inspecting saved ML artifacts & DB readiness..." size="lg" />
          </div>
        ) : (
          <>
            {/* Model Registry & Readiness Cards */}
            <section className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
              {models.map((m) => (
                <div
                  key={m.key}
                  className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm flex flex-col justify-between space-y-3"
                >
                  <div className="space-y-1.5">
                    <div className="flex items-start justify-between gap-2">
                      <h3 className="text-sm font-semibold text-slate-900">{m.title}</h3>
                      <StatusBadge
                        label={formatStatusLabel(m.status)}
                        variant={modelBadgeVariant(m.status)}
                      />
                    </div>
                    <p className="text-[11px] font-medium text-emerald-800">{m.algorithm}</p>
                    <p className="text-xs text-slate-600 leading-relaxed">{m.note}</p>
                  </div>
                  <div className="pt-2 border-t border-slate-100 flex items-center justify-between text-[11px] text-slate-500">
                    <span>
                      Samples: <strong>{m.available_samples}</strong> / {m.required_minimum}
                    </span>
                    <span className="truncate max-w-[170px]" title={m.dataset_source}>
                      {m.dataset_source}
                    </span>
                  </div>
                </div>
              ))}
            </section>

            {/* Interactive Tabs */}
            <div className="flex flex-wrap gap-2 border-b border-slate-200 pb-2">
              <button
                type="button"
                onClick={() => setActiveTab("reproductive")}
                className={`inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg text-xs font-medium ${
                  activeTab === "reproductive"
                    ? "bg-emerald-800 text-white"
                    : "bg-white border border-slate-200 text-slate-700 hover:bg-slate-50"
                }`}
              >
                <HeartPulse className="w-4 h-4" />
                Reproductive & Farrowing Predictions (A–D)
              </button>
              <button
                type="button"
                onClick={() => setActiveTab("hotpig")}
                className={`inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg text-xs font-medium ${
                  activeTab === "hotpig"
                    ? "bg-emerald-800 text-white"
                    : "bg-white border border-slate-200 text-slate-700 hover:bg-slate-50"
                }`}
              >
                <Flame className="w-4 h-4" />
                Heat-Stress Behaviour Model (Model E — Live XGBoost)
              </button>
              <button
                type="button"
                onClick={() => setActiveTab("history")}
                className={`inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg text-xs font-medium ${
                  activeTab === "history"
                    ? "bg-emerald-800 text-white"
                    : "bg-white border border-slate-200 text-slate-700 hover:bg-slate-50"
                }`}
              >
                <History className="w-4 h-4" />
                Prediction History ({recentPredictions.length})
              </button>
            </div>

            {activeTab === "reproductive" && (
              <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
                {/* Input Form */}
                <div className="lg:col-span-5 bg-white rounded-xl border border-slate-200 p-5 shadow-sm space-y-4">
                  <div className="flex items-center gap-2">
                    <BrainCircuit className="w-4 h-4 text-emerald-800" />
                    <h3 className="text-sm font-semibold text-slate-900">
                      Reproductive Forecast & Gestation Estimator
                    </h3>
                  </div>

                  {reproError && <ErrorMessage message={reproError} />}

                  <form onSubmit={handleFarrowingEstimate} className="space-y-3">
                    <div>
                      <label className="block text-xs font-medium text-slate-700 mb-1">
                        Sow (Female Pig) {sows.length === 0 && <span className="text-amber-700">(0 registered yet)</span>}
                      </label>
                      <select
                        value={reproForm.sow_id}
                        onChange={(e) => setReproForm((p) => ({ ...p, sow_id: e.target.value }))}
                        className="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs text-slate-900"
                      >
                        <option value="">-- Optional for 114d Farrowing Estimate --</option>
                        {sows.map((s) => (
                          <option key={s.id} value={s.id}>
                            {s.pig_code} {s.name_or_tag ? `(${s.name_or_tag})` : ""}
                          </option>
                        ))}
                      </select>
                    </div>

                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                      <div>
                        <label className="block text-xs font-medium text-slate-700 mb-1">
                          Boar (Optional)
                        </label>
                        <select
                          value={reproForm.boar_id}
                          onChange={(e) => setReproForm((p) => ({ ...p, boar_id: e.target.value }))}
                          className="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs text-slate-900"
                        >
                          <option value="">-- Unspecified --</option>
                          {boars.map((b) => (
                            <option key={b.id} value={b.id}>
                              {b.pig_code}
                            </option>
                          ))}
                        </select>
                      </div>

                      <div>
                        <label className="block text-xs font-medium text-slate-700 mb-1">
                          Breed
                        </label>
                        <select
                          value={reproForm.breed_id}
                          onChange={(e) => setReproForm((p) => ({ ...p, breed_id: e.target.value }))}
                          className="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs text-slate-900"
                        >
                          {breeds.map((br) => (
                            <option key={br.id} value={br.id}>
                              {br.breed_code} ({br.avg_gestation_days}d)
                            </option>
                          ))}
                        </select>
                      </div>
                    </div>

                    <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                      <div>
                        <label className="block text-xs font-medium text-slate-700 mb-1">
                          Mating Date
                        </label>
                        <input
                          type="date"
                          required
                          value={reproForm.mating_date}
                          onChange={(e) => setReproForm((p) => ({ ...p, mating_date: e.target.value }))}
                          className="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs text-slate-900"
                        />
                      </div>
                      <div>
                        <label className="block text-xs font-medium text-slate-700 mb-1">
                          Cycle #
                        </label>
                        <input
                          type="number"
                          min={1}
                          max={25}
                          value={reproForm.cycle_number}
                          onChange={(e) => setReproForm((p) => ({ ...p, cycle_number: e.target.value }))}
                          className="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs text-slate-900"
                        />
                      </div>
                      <div>
                        <label className="block text-xs font-medium text-slate-700 mb-1">
                          Mating Type
                        </label>
                        <select
                          value={reproForm.mating_type}
                          onChange={(e) => setReproForm((p) => ({ ...p, mating_type: e.target.value }))}
                          className="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs text-slate-900"
                        >
                          <option value="natural">Natural</option>
                          <option value="artificial_insemination">Artificial Insemination</option>
                        </select>
                      </div>
                    </div>

                    <div className="flex flex-wrap gap-2 pt-2">
                      <button
                        type="submit"
                        disabled={reproBusy}
                        className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-emerald-800 text-white text-xs font-medium hover:bg-emerald-900 disabled:opacity-60"
                      >
                        <CalendarClock className="w-3.5 h-3.5" />
                        Estimate Farrowing Date
                      </button>
                      <button
                        type="button"
                        disabled={reproBusy}
                        onClick={handleRunReproductiveSuite}
                        className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg border border-emerald-700 text-emerald-900 bg-emerald-50 text-xs font-medium hover:bg-emerald-100 disabled:opacity-60"
                      >
                        <Activity className="w-3.5 h-3.5" />
                        Run Full Sow Suite (A–D)
                      </button>
                    </div>
                  </form>
                </div>

                {/* Outputs Panel */}
                <div className="lg:col-span-7 space-y-4">
                  {/* Model C Farrowing Output */}
                  <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm space-y-3">
                    <div className="flex items-center justify-between">
                      <div className="flex items-center gap-2">
                        <CalendarClock className="w-4 h-4 text-emerald-800" />
                        <h4 className="text-sm font-semibold text-slate-900">
                          Expected Farrowing Date Result
                        </h4>
                      </div>
                      {farrowRes && (
                        <StatusBadge
                          label={farrowRes.status === "predicted" ? "ML Refined" : "114d Baseline"}
                          variant={farrowRes.status === "predicted" ? "success" : "warning"}
                        />
                      )}
                    </div>
                    {farrowRes ? (
                      <div className="space-y-2 text-xs text-slate-700">
                        <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                          <div className="p-3 rounded-lg bg-emerald-50 border border-emerald-200">
                            <p className="text-[11px] text-emerald-800 font-medium">Expected Date</p>
                            <p className="text-base font-bold text-emerald-950">
                              {farrowRes.ml_expected_date || farrowRes.baseline_expected_date}
                            </p>
                            <p className="text-[11px] text-slate-600">
                              {farrowRes.ml_estimated_gestation_days || farrowRes.baseline_gestation_days} days from mating
                            </p>
                          </div>
                          <div className="p-3 rounded-lg bg-slate-50 border border-slate-200">
                            <p className="text-[11px] text-slate-500 font-medium">Normal Biological Window</p>
                            <p className="text-xs font-semibold text-slate-900 mt-1">
                              {farrowRes.biological_window_start} to {farrowRes.biological_window_end}
                            </p>
                            <p className="text-[11px] text-slate-500">111 to 117 days range</p>
                          </div>
                          <div className="p-3 rounded-lg bg-slate-50 border border-slate-200">
                            <p className="text-[11px] text-slate-500 font-medium">DB Actual Comparison</p>
                            <p className="text-xs font-semibold text-slate-900 mt-1">
                              {farrowRes.historical_actual_comparison?.paired_cycles || 0} completed cycles
                            </p>
                            <p className="text-[11px] text-slate-500">
                              {farrowRes.historical_actual_comparison?.baseline_mae_days != null
                                ? `Baseline MAE: ${farrowRes.historical_actual_comparison.baseline_mae_days}d`
                                : "No actual farrowing pairs yet"}
                            </p>
                          </div>
                        </div>
                        <p className="text-[11px] text-slate-600">{farrowRes.limitation}</p>
                      </div>
                    ) : (
                      <p className="text-xs text-slate-500">
                        Select a mating date and breed, then click <strong>Estimate Farrowing Date</strong> to compute expected farrowing window and check actual farm history comparisons.
                      </p>
                    )}
                  </div>

                  {/* Models A, B, D Result Cards */}
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                    <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm space-y-2">
                      <div className="flex items-center justify-between">
                        <h4 className="text-xs font-semibold text-slate-900">
                          A. Breeding Success (XGBoost)
                        </h4>
                        {conceptionRes && (
                          <StatusBadge
                            label={conceptionRes.status === "predicted" ? `${(conceptionRes.conception_probability * 100).toFixed(1)}%` : "Unavailable"}
                            variant={conceptionRes.status === "predicted" ? "success" : "danger"}
                          />
                        )}
                      </div>
                      {conceptionRes ? (
                        conceptionRes.status === "predicted" ? (
                          <div className="text-xs space-y-1 text-slate-700">
                            <p>
                              Outcome Estimate:{" "}
                              <strong>{conceptionRes.predicted_conception_success ? "Likely Conception" : "Elevated Return Risk"}</strong>{" "}
                              ({conceptionRes.confidence_band})
                            </p>
                            <p className="text-[11px] text-slate-500">{conceptionRes.disclaimer}</p>
                          </div>
                        ) : (
                          <p className="text-xs text-amber-800">{conceptionRes.limitation}</p>
                        )
                      ) : (
                        <p className="text-xs text-slate-500">
                          Run Sow Suite after registering pigs/breeding history to view status or probability.
                        </p>
                      )}
                    </div>

                    <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm space-y-2">
                      <div className="flex items-center justify-between">
                        <h4 className="text-xs font-semibold text-slate-900">
                          B. Litter Size Estimate (XGBRegressor)
                        </h4>
                        {litterRes && (
                          <StatusBadge
                            label={litterRes.status === "predicted" ? `${litterRes.estimated_total_born} piglets` : "Unavailable"}
                            variant={litterRes.status === "predicted" ? "success" : "danger"}
                          />
                        )}
                      </div>
                      {litterRes ? (
                        litterRes.status === "predicted" ? (
                          <div className="text-xs space-y-1 text-slate-700">
                            <p>
                              Estimated Total Born: <strong>{litterRes.estimated_total_born}</strong>{" "}
                              (interval {litterRes.prediction_interval?.low}–{litterRes.prediction_interval?.high})
                            </p>
                            <p className="text-[11px] text-slate-500">{litterRes.disclaimer}</p>
                          </div>
                        ) : (
                          <p className="text-xs text-amber-800">{litterRes.limitation}</p>
                        )
                      ) : (
                        <p className="text-xs text-slate-500">
                          Requires at least 150 completed farrowing records in DB before estimating litter sizes.
                        </p>
                      )}
                    </div>
                  </div>

                  {/* Model D Sequential Breeding Check */}
                  <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm space-y-2">
                    <div className="flex items-center justify-between">
                      <h4 className="text-xs font-semibold text-slate-900 flex items-center gap-1.5">
                        <TrendingUp className="w-4 h-4 text-emerald-800" />
                        D. Sequential Breeding Analysis (LSTM Feasibility Check)
                      </h4>
                      <StatusBadge
                        label={seqRes?.lstm_feasible ? "LSTM Active" : "LSTM Deferred Honestly"}
                        variant="warning"
                      />
                    </div>
                    {seqRes ? (
                      <div className="text-xs text-slate-700 space-y-1">
                        <p>{seqRes.lstm_limitation_reason}</p>
                        <p className="text-slate-600">
                          Sow <strong>{seqRes.sow_pig_code}</strong> recorded cycles: <strong>{seqRes.total_sow_cycles}</strong>
                          {seqRes.alternative_next_cycle_probability != null && (
                            <> · Markov transition estimate: <strong>{(seqRes.alternative_next_cycle_probability * 100).toFixed(1)}%</strong></>
                          )}
                        </p>
                      </div>
                    ) : (
                      <p className="text-xs text-slate-500">
                        Evaluates per-sow parity sequences; refuses to train an LSTM below 500 multi-cycle sequences across &gt;=80 sows.
                      </p>
                    )}
                  </div>
                </div>
              </div>
            )}

            {activeTab === "hotpig" && (
              <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
                {/* Live HotPig Simulator / Inference Form */}
                <div className="lg:col-span-6 bg-white rounded-xl border border-slate-200 p-5 shadow-sm space-y-4">
                  <div className="flex items-center justify-between gap-2 flex-wrap">
                    <div>
                      <h3 className="text-sm font-semibold text-slate-900">
                        Observable Heat-Stress Behaviour Risk (XGBoost)
                      </h3>
                      <p className="text-[11px] text-slate-500">
                        Trained on INRAE HotPig 30-min observation windows (Zenodo 17090997, P1–P16 train / P21–P24 unseen test pigs).
                      </p>
                    </div>
                    <div className="flex gap-1.5">
                      <button
                        type="button"
                        onClick={() => applyHotpigPreset("heat_stress")}
                        className="px-2.5 py-1 rounded border border-amber-300 bg-amber-50 text-[11px] font-medium text-amber-900 hover:bg-amber-100"
                      >
                        Load HS Pattern
                      </button>
                      <button
                        type="button"
                        onClick={() => applyHotpigPreset("thermo_neutral")}
                        className="px-2.5 py-1 rounded border border-emerald-300 bg-emerald-50 text-[11px] font-medium text-emerald-900 hover:bg-emerald-100"
                      >
                        Load TN Pattern
                      </button>
                    </div>
                  </div>

                  {hotpigError && <ErrorMessage message={hotpigError} />}

                  <form onSubmit={handleHotpigSubmit} className="space-y-3">
                    <div className="grid grid-cols-2 sm:grid-cols-3 gap-2.5 text-xs">
                      {[
                        ["mean_feed_g_per_min", "Feed (g/min)"],
                        ["mean_lying_pct", "Lying (%)"],
                        ["mean_standing_pct", "Standing (%)"],
                        ["mean_drinking_pct", "Drinking (%)"],
                        ["mean_eating_pct", "Eating (%)"],
                        ["mean_seating_pct", "Sitting (%)"],
                        ["mean_cuddling_pct", "Cuddling (%)"],
                        ["mean_curious_pct", "Curious (%)"],
                        ["idle_rate", "Idle Rate (0-1)"],
                        ["active_rate", "Active Rate (0-1)"],
                        ["is_day_share", "Day Share (0-1)"],
                      ].map(([field, label]) => (
                        <div key={field}>
                          <label className="block text-[11px] font-medium text-slate-700 mb-1">
                            {label}
                          </label>
                          <input
                            type="number"
                            step="any"
                            min="0"
                            required
                            value={hotpigForm[field]}
                            onChange={(e) =>
                              setHotpigForm((prev) => ({ ...prev, [field]: e.target.value }))
                            }
                            className="w-full rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs text-slate-900"
                          />
                        </div>
                      ))}
                    </div>

                    <button
                      type="submit"
                      disabled={hotpigBusy}
                      className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-emerald-800 text-white text-xs font-medium hover:bg-emerald-900 disabled:opacity-60"
                    >
                      <Flame className="w-3.5 h-3.5" />
                      {hotpigBusy ? "Scoring..." : "Predict Behavioural Heat-Stress Risk"}
                    </button>
                  </form>

                  {hotpigRes && (
                    <div className="rounded-xl border border-emerald-200 bg-emerald-50/70 p-4 space-y-2">
                      <div className="flex items-center justify-between">
                        <span className="text-xs font-semibold text-slate-900">
                          {hotpigRes.model_used}
                        </span>
                        <StatusBadge
                          label={`${hotpigRes.risk_band} (${(hotpigRes.heat_stress_shift_probability * 100).toFixed(1)}%)`}
                          variant={
                            hotpigRes.heat_stress_shift_probability >= 0.68
                              ? "danger"
                              : hotpigRes.heat_stress_shift_probability >= 0.42
                              ? "warning"
                              : "success"
                          }
                        />
                      </div>
                      <p className="text-[11px] text-slate-700">{hotpigRes.disclaimer}</p>
                    </div>
                  )}
                </div>

                {/* Evaluation Metrics & Baseline Comparison */}
                <div className="lg:col-span-6 space-y-4">
                  <ChartCard
                    title="Held-Out Test Evaluation (Unseen Pigs P21–P24, N=2,688 Windows)"
                    subtitle="Actual measured Accuracy (%) & F1-Score (%) comparing XGBoost against baselines"
                  >
                    {comparisonData.length > 0 ? (
                      <div className="h-56">
                        <ResponsiveContainer width="100%" height="100%">
                          <BarChart data={comparisonData}>
                            <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                            <XAxis dataKey="model" tick={{ fontSize: 11 }} />
                            <YAxis domain={[0, 100]} tick={{ fontSize: 11 }} />
                            <Tooltip />
                            <Bar dataKey="accuracy" name="Accuracy (%)" fill="#166534" radius={[4, 4, 0, 0]} />
                            <Bar dataKey="f1" name="F1 Score (%)" fill="#4ade80" radius={[4, 4, 0, 0]} />
                          </BarChart>
                        </ResponsiveContainer>
                      </div>
                    ) : (
                      <EmptyState message="No trained model evaluation metrics recorded yet." />
                    )}
                  </ChartCard>

                  {hotpigModel?.metrics?.xgboost && (
                    <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm text-xs space-y-2">
                      <p className="font-semibold text-slate-900">
                        XGBoost Test Metrics (`hotpig_heatstress_xgb.joblib`)
                      </p>
                      <div className="grid grid-cols-2 sm:grid-cols-5 gap-2 text-center">
                        {[
                          ["Accuracy", `${(hotpigModel.metrics.xgboost.accuracy * 100).toFixed(2)}%`],
                          ["Precision", `${(hotpigModel.metrics.xgboost.precision * 100).toFixed(2)}%`],
                          ["Recall", `${(hotpigModel.metrics.xgboost.recall * 100).toFixed(2)}%`],
                          ["F1-Score", `${(hotpigModel.metrics.xgboost.f1_score * 100).toFixed(2)}%`],
                          ["ROC-AUC", `${hotpigModel.metrics.xgboost.roc_auc}`],
                        ].map(([lbl, val]) => (
                          <div key={lbl} className="p-2 rounded-lg bg-slate-50 border border-slate-200">
                            <p className="text-[10px] text-slate-500">{lbl}</p>
                            <p className="font-bold text-slate-900">{val}</p>
                          </div>
                        ))}
                      </div>
                      <p className="text-[11px] text-slate-500">
                        Confusion Matrix `[TN, HS]`: `[[{hotpigModel.metrics.xgboost.confusion_matrix[0].join(", ")}], [{hotpigModel.metrics.xgboost.confusion_matrix[1].join(", ")}]]`
                      </p>
                    </div>
                  )}
                </div>
              </div>
            )}

            {activeTab === "history" && (
              <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
                <h3 className="text-sm font-semibold text-slate-900 mb-3">
                  Persisted AI Prediction Audit History (`ai_predictions`)
                </h3>
                {recentPredictions.length === 0 ? (
                  <EmptyState message="No predictions have been logged yet. Run a Farrowing Estimate or Heat-Stress Behavioural evaluation above." />
                ) : (
                  <div className="overflow-x-auto">
                    <table className="min-w-full text-xs text-left border-collapse">
                      <thead>
                        <tr className="border-b border-slate-200 text-slate-500">
                          <th className="py-2 pr-3">Task</th>
                          <th className="py-2 pr-3">Model Version</th>
                          <th className="py-2 pr-3">Data Source</th>
                          <th className="py-2 pr-3">Predicted Output</th>
                          <th className="py-2">Timestamp</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-100">
                        {recentPredictions.map((item) => (
                          <tr key={item.id}>
                            <td className="py-2 pr-3 font-medium text-slate-900">{item.task_name}</td>
                            <td className="py-2 pr-3 text-slate-700">{item.model_version}</td>
                            <td className="py-2 pr-3 text-slate-600">{item.data_source_label}</td>
                            <td className="py-2 pr-3 font-mono text-[11px] text-emerald-900">
                              {JSON.stringify(item.predicted_output)}
                            </td>
                            <td className="py-2 text-slate-500">
                              {new Date(item.created_at).toLocaleString()}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </div>
            )}
          </>
        )}
      </div>
    </AppLayout>
  );
}
