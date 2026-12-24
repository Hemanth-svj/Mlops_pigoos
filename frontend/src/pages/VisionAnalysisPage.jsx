import { useCallback, useEffect, useRef, useState } from "react";
import {
  Activity,
  AlertTriangle,
  Camera,
  CheckCircle2,
  Download,
  Eye,
  Film,
  Image as ImageIcon,
  RefreshCw,
  ShieldAlert,
  Trash2,
  Upload,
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
import { listLocations } from "../api/locationService";
import { listPigs } from "../api/pigService";
import {
  analyzeImageUpload,
  analyzeVideoUpload,
  deleteVisionAnalysis,
  fetchAuthenticatedMediaBlobUrl,
  fetchVisionAnalyses,
  fetchVisionAnalysis,
  fetchVisionStatus,
} from "../api/visionService";
import ChartCard from "../components/common/ChartCard";
import ConfirmDialog from "../components/common/ConfirmDialog";
import EmptyState from "../components/common/EmptyState";
import ErrorMessage from "../components/common/ErrorMessage";
import LoadingSpinner from "../components/common/LoadingSpinner";
import StatusBadge from "../components/common/StatusBadge";
import AppLayout from "../components/layout/AppLayout";
import { useAuth } from "../context/AuthContext";

const IMAGE_EXTS = ["jpg", "jpeg", "png", "webp", "bmp"];
const VIDEO_EXTS = ["mp4", "avi", "mov", "mkv", "webm"];

function inferMediaKind(filename) {
  const ext = (filename || "").split(".").pop().toLowerCase();
  if (IMAGE_EXTS.includes(ext)) return "image";
  if (VIDEO_EXTS.includes(ext)) return "video";
  return null;
}

export default function VisionAnalysisPage() {
  const { user, hasRole } = useAuth();
  const [cvStatus, setCvStatus] = useState(null);
  const [analyses, setAnalyses] = useState([]);
  const [selected, setSelected] = useState(null);
  const [pigs, setPigs] = useState([]);
  const [locations, setLocations] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  // Upload form state
  const [fileObj, setFileObj] = useState(null);
  const [localPreviewUrl, setLocalPreviewUrl] = useState("");
  const [pigId, setPigId] = useState("");
  const [locationId, setLocationId] = useState("");
  const [confThreshold, setConfThreshold] = useState("");
  const [uploading, setUploading] = useState(false);
  const [uploadError, setUploadError] = useState("");

  // Authenticated blob URLs for selected result
  const [origBlobUrl, setOrigBlobUrl] = useState("");
  const [annBlobUrl, setAnnBlobUrl] = useState("");
  const [annVideoUrl, setAnnVideoUrl] = useState("");
  const [deleteTarget, setDeleteTarget] = useState(null);

  const pollTimerRef = useRef(null);

  const loadAll = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [st, list, pigsRes, locsRes] = await Promise.all([
        fetchVisionStatus(),
        fetchVisionAnalyses({ limit: 20 }),
        listPigs({ page_size: 100 }).catch(() => ({ items: [] })),
        listLocations({ page_size: 100 }).catch(() => ({ items: [] })),
      ]);
      setCvStatus(st);
      setAnalyses(list);
      setPigs(pigsRes?.items || []);
      setLocations(locsRes?.items || []);
      if (list.length > 0 && !selected) {
        setSelected(list[0]);
      }
    } catch (err) {
      setError(extractApiError(err, "Failed to load Computer Vision status."));
    } finally {
      setLoading(false);
    }
  }, [selected]);

  useEffect(() => {
    loadAll();
  }, []);

  // Poll background video job until completed or failed
  useEffect(() => {
    if (pollTimerRef.current) {
      clearInterval(pollTimerRef.current);
      pollTimerRef.current = null;
    }
    if (selected && selected.status === "processing") {
      pollTimerRef.current = setInterval(async () => {
        try {
          const fresh = await fetchVisionAnalysis(selected.id);
          if (fresh.status !== "processing") {
            clearInterval(pollTimerRef.current);
            pollTimerRef.current = null;
            setSelected(fresh);
            const list = await fetchVisionAnalyses({ limit: 20 });
            setAnalyses(list);
          }
        } catch {
          // ignore transient poll errors
        }
      }, 1500);
    }
    return () => {
      if (pollTimerRef.current) {
        clearInterval(pollTimerRef.current);
        pollTimerRef.current = null;
      }
    };
  }, [selected]);

  // Fetch authenticated original & annotated media blobs when selected record updates
  useEffect(() => {
    let active = true;
    const urlsToRevoke = [];

    setOrigBlobUrl("");
    setAnnBlobUrl("");
    setAnnVideoUrl("");

    if (!selected) return;

    (async () => {
      try {
        const uOrig = await fetchAuthenticatedMediaBlobUrl(selected.id, "original");
        if (!active) {
          URL.revokeObjectURL(uOrig);
          return;
        }
        urlsToRevoke.push(uOrig);
        setOrigBlobUrl(uOrig);

        if (selected.status === "completed") {
          if (selected.has_preview_image) {
            const uPrev = await fetchAuthenticatedMediaBlobUrl(selected.id, "preview");
            if (active) {
              urlsToRevoke.push(uPrev);
              setAnnBlobUrl(uPrev);
            } else {
              URL.revokeObjectURL(uPrev);
            }
          }
          if (selected.media_type === "video" && selected.has_annotated_output) {
            const uVid = await fetchAuthenticatedMediaBlobUrl(selected.id, "annotated");
            if (active) {
              urlsToRevoke.push(uVid);
              setAnnVideoUrl(uVid);
            } else {
              URL.revokeObjectURL(uVid);
            }
          }
        }
      } catch {
        // leave blank if blob unavailable
      }
    })();

    return () => {
      active = false;
      urlsToRevoke.forEach((u) => URL.revokeObjectURL(u));
    };
  }, [selected?.id, selected?.status, selected?.has_preview_image, selected?.has_annotated_output]);

  const handleFileChange = (e) => {
    const f = e.target.files?.[0];
    setUploadError("");
    if (!f) {
      setFileObj(null);
      setLocalPreviewUrl("");
      return;
    }
    setFileObj(f);
    if (localPreviewUrl) URL.revokeObjectURL(localPreviewUrl);
    setLocalPreviewUrl(URL.createObjectURL(f));
  };

  const handleUploadAnalyze = async (e) => {
    e.preventDefault();
    if (!fileObj) {
      setUploadError("Select or capture a mobile RGB image or video file first.");
      return;
    }
    const kind = inferMediaKind(fileObj.name);
    if (!kind) {
      setUploadError(
        `Unsupported file type for "${fileObj.name}". Allowed images: ${IMAGE_EXTS.join(", ")}. Allowed videos: ${VIDEO_EXTS.join(", ")}.`
      );
      return;
    }

    setUploadError("");
    setUploading(true);
    try {
      const fd = new FormData();
      fd.append("file", fileObj);
      if (pigId) fd.append("pig_id", pigId);
      if (locationId) fd.append("location_id", locationId);
      if (confThreshold) fd.append("confidence_threshold", confThreshold);

      const created =
        kind === "image" ? await analyzeImageUpload(fd) : await analyzeVideoUpload(fd);
      setSelected(created);
      const list = await fetchVisionAnalyses({ limit: 20 });
      setAnalyses(list);
    } catch (err) {
      setUploadError(extractApiError(err, "Upload or analysis failed."));
    } finally {
      setUploading(false);
    }
  };

  const handleConfirmDelete = async () => {
    if (!deleteTarget) return;
    const targetId = deleteTarget.id;
    setDeleteTarget(null);
    try {
      await deleteVisionAnalysis(targetId);
      const list = await fetchVisionAnalyses({ limit: 20 });
      setAnalyses(list);
      if (selected?.id === targetId) {
        setSelected(list[0] || null);
      }
    } catch (err) {
      setError(extractApiError(err, "Failed to delete vision analysis."));
    }
  };

  const detEval = cvStatus?.detector_evaluation?.test_metrics_iou_050;
  const behEval = cvStatus?.behavior_evaluation?.test_metrics?.xgboost;
  const behaviorCounts = selected?.behaviour_summary?.counts || {};
  const behaviorChartData = Object.entries(behaviorCounts).map(([behavior, count]) => ({
    behavior,
    count,
  }));
  const detections = selected?.behaviour_summary?.detections || [];
  const lightingInfo = selected?.behaviour_summary?.lighting;
  const welfareFlags = selected?.behaviour_summary?.welfare_flags || [];

  const canDeleteRecord = (item) =>
    hasRole(["admin", "farm_manager"]) || item?.uploaded_by_user_id === user?.id;

  return (
    <AppLayout pageTitle="Image & Video Analysis">
      <div className="space-y-6">
        {/* Header */}
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div>
            <h2 className="text-lg font-semibold text-slate-900">
              Mobile RGB Pig Detection &amp; Observable Behaviour Analysis
            </h2>
            <p className="text-xs text-slate-500">
              Analyze pen photos and mobile camera clips for pig counts, bounding boxes, and observable behaviours (`UFMG 24226319`).
            </p>
          </div>
          <button
            type="button"
            onClick={loadAll}
            disabled={loading}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg border border-slate-200 bg-white text-xs font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-60 self-start sm:self-auto"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${loading ? "animate-spin" : ""}`} />
            Refresh
          </button>
        </div>

        {/* Strict Scientific & Medical Limitations Banner */}
        <div className="rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 flex items-start gap-2.5 text-xs text-amber-950">
          <ShieldAlert className="w-4 h-4 text-amber-700 shrink-0 mt-0.5" />
          <div className="space-y-0.5">
            <p className="font-semibold">RGB Camera &amp; Veterinary Safety Boundaries</p>
            <p>
              Normal mobile phone RGB cameras <strong>cannot measure core body temperature, heart rate, or internal illnesses</strong>. Observed behaviours (`walking`, `running`, `eating`, `drinking`, `lying awake`, `sleeping`, `exploring`) and welfare review flags are non-diagnostic aids for human/veterinary inspection. Approximate visual weight is disabled until calibrated scale-truth weights are trained.
            </p>
          </div>
        </div>

        {error && <ErrorMessage message={error} onRetry={loadAll} />}

        {/* Model Readiness & Real Unseen Test Metrics */}
        {cvStatus && (
          <section className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm space-y-2">
              <div className="flex items-center justify-between gap-2">
                <h3 className="text-xs font-semibold text-slate-900">
                  Pig Object Detector (`{cvStatus.active_detector_model || "Unavailable"}`)
                </h3>
                <StatusBadge
                  label={cvStatus.detector_loaded ? "Weights Loaded" : "Not Trained"}
                  variant={cvStatus.detector_loaded ? "success" : "danger"}
                />
              </div>
              {detEval ? (
                <div className="grid grid-cols-4 gap-2 text-center text-[11px]">
                  <div className="p-2 rounded bg-slate-50 border border-slate-200">
                    <p className="text-slate-500">Precision</p>
                    <p className="font-bold text-slate-900">{(detEval.precision * 100).toFixed(1)}%</p>
                  </div>
                  <div className="p-2 rounded bg-slate-50 border border-slate-200">
                    <p className="text-slate-500">Recall</p>
                    <p className="font-bold text-slate-900">{(detEval.recall * 100).toFixed(1)}%</p>
                  </div>
                  <div className="p-2 rounded bg-slate-50 border border-slate-200">
                    <p className="text-slate-500">mAP@0.5</p>
                    <p className="font-bold text-slate-900">{(detEval.mAP_50 * 100).toFixed(1)}%</p>
                  </div>
                  <div className="p-2 rounded bg-slate-50 border border-slate-200">
                    <p className="text-slate-500">Count MAE</p>
                    <p className="font-bold text-slate-900">{detEval.count_mae}</p>
                  </div>
                </div>
              ) : (
                <p className="text-xs text-slate-500">Run detector evaluation to record test mAP metrics.</p>
              )}
              <p className="text-[11px] text-slate-500">
                Evaluated on unseen UFMG sessions (`v15` + `v17`, {detEval?.frames_evaluated || 0} held-out keyframes).
              </p>
            </div>

            <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm space-y-2">
              <div className="flex items-center justify-between gap-2">
                <h3 className="text-xs font-semibold text-slate-900">
                  Temporal Behaviour Classifier (`{cvStatus.active_behavior_model || "Unavailable"}`)
                </h3>
                <StatusBadge
                  label={cvStatus.behavior_loaded ? "Weights Loaded" : "Not Trained"}
                  variant={cvStatus.behavior_loaded ? "success" : "danger"}
                />
              </div>
              {behEval ? (
                <div className="grid grid-cols-4 gap-2 text-center text-[11px]">
                  <div className="p-2 rounded bg-slate-50 border border-slate-200">
                    <p className="text-slate-500">Accuracy</p>
                    <p className="font-bold text-slate-900">{(behEval.accuracy * 100).toFixed(1)}%</p>
                  </div>
                  <div className="p-2 rounded bg-slate-50 border border-slate-200">
                    <p className="text-slate-500">Macro F1</p>
                    <p className="font-bold text-slate-900">{(behEval.macro_f1 * 100).toFixed(1)}%</p>
                  </div>
                  <div className="p-2 rounded bg-slate-50 border border-slate-200">
                    <p className="text-slate-500">Weighted F1</p>
                    <p className="font-bold text-slate-900">{(behEval.weighted_f1 * 100).toFixed(1)}%</p>
                  </div>
                  <div className="p-2 rounded bg-slate-50 border border-slate-200">
                    <p className="text-slate-500">Test Clips</p>
                    <p className="font-bold text-slate-900">48 unseen</p>
                  </div>
                </div>
              ) : (
                <p className="text-xs text-slate-500">Run behavior evaluation to record unseen clip F1 metrics.</p>
              )}
              <p className="text-[11px] text-slate-500">{cvStatus.unsupported_classes_note}</p>
            </div>
          </section>
        )}

        {/* Main Workspace: Upload Form + Detection Results */}
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
          {/* Upload & Capture Card */}
          <div className="lg:col-span-4 bg-white rounded-xl border border-slate-200 p-5 shadow-sm space-y-4">
            <div className="flex items-center gap-2">
              <Camera className="w-4 h-4 text-emerald-800" />
              <h3 className="text-sm font-semibold text-slate-900">Upload or Capture Media</h3>
            </div>

            {uploadError && <ErrorMessage message={uploadError} />}

            <form onSubmit={handleUploadAnalyze} className="space-y-3">
              <div>
                <label className="block text-xs font-medium text-slate-700 mb-1.5">
                  Image or Video File (Max {cvStatus?.max_image_size_mb || 10}MB img / {cvStatus?.max_video_size_mb || 50}MB vid)
                </label>
                <label className="flex flex-col items-center justify-center border-2 border-dashed border-slate-300 rounded-xl p-4 text-center cursor-pointer hover:border-emerald-600 hover:bg-emerald-50/30 transition-colors">
                  <Upload className="w-6 h-6 text-emerald-800 mb-1.5" />
                  <span className="text-xs font-medium text-slate-800">
                    {fileObj ? fileObj.name : "Choose mobile RGB photo or video clip"}
                  </span>
                  <span className="text-[11px] text-slate-500 mt-0.5">
                    JPG, PNG, WEBP, MP4, MKV, AVI, MOV
                  </span>
                  <input
                    type="file"
                    accept="image/*,video/*"
                    onChange={handleFileChange}
                    className="hidden"
                  />
                </label>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-1 gap-3">
                <div>
                  <label className="block text-xs font-medium text-slate-700 mb-1">
                    Farm Pen / Location (Optional)
                  </label>
                  <select
                    value={locationId}
                    onChange={(e) => setLocationId(e.target.value)}
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs text-slate-900"
                  >
                    <option value="">-- Unassigned --</option>
                    {locations.map((loc) => (
                      <option key={loc.id} value={loc.id}>
                        {loc.location_code} — {loc.name}
                      </option>
                    ))}
                  </select>
                </div>

                <div>
                  <label className="block text-xs font-medium text-slate-700 mb-1">
                    Individual Pig Reference (Optional)
                  </label>
                  <select
                    value={pigId}
                    onChange={(e) => setPigId(e.target.value)}
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs text-slate-900"
                  >
                    <option value="">-- Group Pen / Multiple Pigs --</option>
                    {pigs.map((p) => (
                      <option key={p.id} value={p.id}>
                        {p.pig_code} {p.name_or_tag ? `(${p.name_or_tag})` : ""}
                      </option>
                    ))}
                  </select>
                </div>

                <div>
                  <label className="block text-xs font-medium text-slate-700 mb-1">
                    Confidence Override (Optional, 0.20–0.99)
                  </label>
                  <input
                    type="number"
                    step="0.02"
                    min="0.20"
                    max="0.99"
                    placeholder="Auto (trained F1 threshold)"
                    value={confThreshold}
                    onChange={(e) => setConfThreshold(e.target.value)}
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs text-slate-900"
                  />
                </div>
              </div>

              <button
                type="submit"
                disabled={uploading || !fileObj}
                className="w-full inline-flex items-center justify-center gap-2 px-4 py-2.5 rounded-lg bg-emerald-800 text-white text-xs font-medium hover:bg-emerald-900 disabled:opacity-50"
              >
                <Activity className="w-4 h-4" />
                {uploading ? "Analyzing Media..." : "Analyze Pigs & Behaviour"}
              </button>
            </form>

            {/* Analysis History Sidebar List */}
            <div className="pt-3 border-t border-slate-200 space-y-2">
              <h4 className="text-xs font-semibold text-slate-700">
                Recent Media Analyses ({analyses.length})
              </h4>
              <div className="max-h-64 overflow-y-auto space-y-1.5">
                {analyses.length === 0 ? (
                  <p className="text-[11px] text-slate-500">No uploads analyzed yet.</p>
                ) : (
                  analyses.map((item) => (
                    <div
                      key={item.id}
                      onClick={() => setSelected(item)}
                      className={`flex items-center justify-between gap-2 p-2.5 rounded-lg border text-xs cursor-pointer ${
                        selected?.id === item.id
                          ? "bg-emerald-50 border-emerald-300 text-emerald-950"
                          : "bg-white border-slate-200 hover:bg-slate-50"
                      }`}
                    >
                      <div className="min-w-0 flex-1">
                        <div className="flex items-center gap-1.5">
                          {item.media_type === "video" ? (
                            <Film className="w-3.5 h-3.5 text-emerald-800 shrink-0" />
                          ) : (
                            <ImageIcon className="w-3.5 h-3.5 text-emerald-800 shrink-0" />
                          )}
                          <span className="font-semibold truncate">{item.original_filename}</span>
                        </div>
                        <p className="text-[11px] text-slate-500 mt-0.5">
                          {item.status === "processing"
                            ? "Processing in background..."
                            : item.status === "failed"
                            ? "Failed"
                            : `Count: ${item.detected_pig_count ?? 0} · ${item.processing_time_ms ?? 0}ms`}
                        </p>
                      </div>
                      {canDeleteRecord(item) && (
                        <button
                          type="button"
                          onClick={(e) => {
                            e.stopPropagation();
                            setDeleteTarget(item);
                          }}
                          className="p-1 text-slate-400 hover:text-rose-600"
                          aria-label={`Delete analysis ${item.original_filename}`}
                        >
                          <Trash2 className="w-3.5 h-3.5" />
                        </button>
                      )}
                    </div>
                  ))
                )}
              </div>
            </div>
          </div>

          {/* Selected Analysis Viewer */}
          <div className="lg:col-span-8 space-y-4">
            {!selected ? (
              <div className="bg-white rounded-xl border border-slate-200 p-10 shadow-sm">
                <EmptyState
                  title="No Media Analysis Selected"
                  description="Upload a mobile phone RGB image or pen video clip on the left to detect pigs, count animals, and classify observable behaviours."
                />
              </div>
            ) : selected.status === "processing" ? (
              <div className="bg-white rounded-xl border border-slate-200 p-10 shadow-sm text-center space-y-3">
                <LoadingSpinner
                  label={`Processing video "${selected.original_filename}" safely in background worker...`}
                  size="lg"
                />
                <p className="text-xs text-slate-500">
                  The rest of the portal remains responsive while frames are sampled, tracked, and classified.
                </p>
              </div>
            ) : (
              <>
                {/* KPI Summary Row */}
                <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
                  <div className="bg-white rounded-xl border border-slate-200 p-3.5 shadow-sm">
                    <p className="text-[11px] text-slate-500">Visible Pig Count</p>
                    <p className="text-xl font-bold text-emerald-900">
                      {selected.detected_pig_count ?? 0}
                    </p>
                    <p className="text-[11px] text-slate-500">
                      {selected.media_type === "video"
                        ? `Peak: ${selected.behaviour_summary?.max_pigs_in_frame ?? 0} · Tracks: ${selected.behaviour_summary?.unique_tracks_assigned ?? 0}`
                        : "Single-frame count"}
                    </p>
                  </div>

                  <div className="bg-white rounded-xl border border-slate-200 p-3.5 shadow-sm">
                    <p className="text-[11px] text-slate-500">Capture Lighting</p>
                    <p className="text-sm font-bold text-slate-900 mt-1 capitalize">
                      {(lightingInfo?.lighting_quality || "N/A").replace(/_/g, " ")}
                    </p>
                    <p className="text-[11px] text-slate-500">
                      Luma: {lightingInfo?.mean_brightness ?? "-"} · Sharp: {lightingInfo?.sharpness_score ?? "-"}
                    </p>
                  </div>

                  <div className="bg-white rounded-xl border border-slate-200 p-3.5 shadow-sm">
                    <p className="text-[11px] text-slate-500">Processing Time</p>
                    <p className="text-xl font-bold text-slate-900">
                      {selected.processing_time_ms ?? 0} ms
                    </p>
                    <p className="text-[11px] text-slate-500 truncate">{selected.model_used}</p>
                  </div>

                  <div className="bg-white rounded-xl border border-slate-200 p-3.5 shadow-sm">
                    <p className="text-[11px] text-slate-500">Visual Weight</p>
                    <p className="text-sm font-semibold text-amber-800 mt-1">
                      Disabled (Pending Cal.)
                    </p>
                    <p className="text-[11px] text-slate-500">Not claimed without scale-truth</p>
                  </div>
                </div>

                {/* Original vs Annotated Media Side-by-Side */}
                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm space-y-2">
                    <div className="flex items-center justify-between">
                      <h4 className="text-xs font-semibold text-slate-900">Original Uploaded Media</h4>
                      <span className="text-[11px] text-slate-500">{selected.media_type.toUpperCase()}</span>
                    </div>
                    <div className="rounded-lg overflow-hidden bg-slate-950 aspect-video flex items-center justify-center">
                      {origBlobUrl ? (
                        selected.media_type === "image" ? (
                          <img
                            src={origBlobUrl}
                            alt="Original uploaded media"
                            className="max-h-72 w-full object-contain"
                          />
                        ) : (
                          <video src={origBlobUrl} controls className="max-h-72 w-full" />
                        )
                      ) : (
                        <span className="text-xs text-slate-400">Loading original media...</span>
                      )}
                    </div>
                  </div>

                  <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm space-y-2">
                    <div className="flex items-center justify-between">
                      <h4 className="text-xs font-semibold text-slate-900">
                        Detected Bounding Boxes &amp; Behaviour Overlay
                      </h4>
                      {annVideoUrl && (
                        <a
                          href={annVideoUrl}
                          download={`annotated_${selected.original_filename}.mp4`}
                          className="inline-flex items-center gap-1 text-[11px] font-medium text-emerald-800 hover:underline"
                        >
                          <Download className="w-3 h-3" /> Annotated MP4
                        </a>
                      )}
                    </div>
                    <div className="rounded-lg overflow-hidden bg-slate-950 aspect-video flex items-center justify-center">
                      {annBlobUrl ? (
                        <img
                          src={annBlobUrl}
                          alt="Annotated pig detections and behaviours"
                          className="max-h-72 w-full object-contain"
                        />
                      ) : (
                        <span className="text-xs text-slate-400">
                          {selected.status === "failed" ? "Analysis failed." : "Loading annotated output..."}
                        </span>
                      )}
                    </div>
                  </div>
                </div>

                {/* Human Welfare Flags & Warnings */}
                {(welfareFlags.length > 0 || (selected.warnings && selected.warnings.length > 0)) && (
                  <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm space-y-2">
                    <h4 className="text-xs font-semibold text-slate-900 flex items-center gap-1.5">
                      <AlertTriangle className="w-4 h-4 text-amber-600" />
                      Visual Observations, Welfare Flags &amp; Disclaimers
                    </h4>
                    <ul className="space-y-1 text-xs text-slate-700 list-disc pl-5">
                      {selected.warnings?.map((w, i) => (
                        <li key={i}>{w}</li>
                      ))}
                    </ul>
                  </div>
                )}

                {/* Behaviour Distribution Chart + Detection Table */}
                <div className="grid grid-cols-1 xl:grid-cols-2 gap-4">
                  <ChartCard
                    title="Recognized Observable Behaviours"
                    subtitle="Aggregated instances across detected pigs"
                  >
                    {behaviorChartData.length > 0 ? (
                      <div className="h-56">
                        <ResponsiveContainer width="100%" height="100%">
                          <BarChart data={behaviorChartData}>
                            <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                            <XAxis dataKey="behavior" tick={{ fontSize: 11 }} />
                            <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                            <Tooltip />
                            <Bar dataKey="count" name="Observations" fill="#166534" radius={[4, 4, 0, 0]} />
                          </BarChart>
                        </ResponsiveContainer>
                      </div>
                    ) : (
                      <EmptyState message="No pigs detected above confidence threshold." />
                    )}
                  </ChartCard>

                  <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
                    <h4 className="text-xs font-semibold text-slate-900 mb-2">
                      {selected.media_type === "image"
                        ? `Per-Pig Detection Breakdown (${detections.length})`
                        : `Video Timeline Samples (${selected.behaviour_summary?.timeline?.length || 0})`}
                    </h4>
                    {selected.media_type === "image" ? (
                      detections.length === 0 ? (
                        <EmptyState message="No pig detections in this image." />
                      ) : (
                        <div className="overflow-x-auto max-h-56">
                          <table className="min-w-full text-xs text-left">
                            <thead>
                              <tr className="border-b border-slate-200 text-slate-500">
                                <th className="py-1.5 pr-2">#</th>
                                <th className="py-1.5 pr-2">Det. Conf</th>
                                <th className="py-1.5 pr-2">Behaviour</th>
                                <th className="py-1.5">Beh. Conf</th>
                              </tr>
                            </thead>
                            <tbody className="divide-y divide-slate-100">
                              {detections.map((d, i) => (
                                <tr key={i}>
                                  <td className="py-1.5 pr-2 font-medium">Pig #{i + 1}</td>
                                  <td className="py-1.5 pr-2">{(d.detection_confidence * 100).toFixed(1)}%</td>
                                  <td className="py-1.5 pr-2">
                                    <StatusBadge label={d.behavior} variant="info" />
                                  </td>
                                  <td className="py-1.5">{(d.behavior_confidence * 100).toFixed(1)}%</td>
                                </tr>
                              ))}
                            </tbody>
                          </table>
                        </div>
                      )
                    ) : (
                      <div className="overflow-x-auto max-h-56">
                        <table className="min-w-full text-xs text-left">
                          <thead>
                            <tr className="border-b border-slate-200 text-slate-500">
                              <th className="py-1.5 pr-2">Time (s)</th>
                              <th className="py-1.5 pr-2">Pigs</th>
                              <th className="py-1.5">Observed Behaviours</th>
                            </tr>
                          </thead>
                          <tbody className="divide-y divide-slate-100">
                            {(selected.behaviour_summary?.timeline || []).map((t, i) => (
                              <tr key={i}>
                                <td className="py-1.5 pr-2 font-medium">{t.timestamp_sec}s</td>
                                <td className="py-1.5 pr-2">{t.pig_count}</td>
                                <td className="py-1.5 text-slate-600">
                                  {Object.entries(t.behaviors || {})
                                    .map(([k, v]) => `${k}: ${v}`)
                                    .join(", ") || "none"}
                                </td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    )}
                  </div>
                </div>
              </>
            )}
          </div>
        </div>
      </div>

      <ConfirmDialog
        open={Boolean(deleteTarget)}
        title="Delete Vision Analysis?"
        message={`This removes analysis #${deleteTarget?.id} ("${deleteTarget?.original_filename}") and its stored media files.`}
        confirmLabel="Delete"
        onConfirm={handleConfirmDelete}
        onCancel={() => setDeleteTarget(null)}
      />
    </AppLayout>
  );
}
