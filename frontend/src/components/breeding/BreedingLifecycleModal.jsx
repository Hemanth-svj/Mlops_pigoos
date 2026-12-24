import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { CheckCircle2, Info, Loader2 } from "lucide-react";
import { transitionBreedingStage } from "../../api/breedingService";
import { extractApiError } from "../../api/client";
import { BREEDING_STAGE_LABELS, estimateFarrowingDate } from "../../utils/formatters";
import ErrorMessage from "../common/ErrorMessage";
import Modal from "../common/Modal";

const LIFECYCLE_STEPS = [
  { key: "heat", label: "Heat Detected" },
  { key: "mating", label: "Mated" },
  { key: "pregnancy", label: "Pregnancy Check / Pregnant" },
  { key: "farrowing", label: "Farrowing" },
  { key: "weaning", label: "Weaning" },
  { key: "next_breeding", label: "Ready for Next Breeding" },
];

export default function BreedingLifecycleModal({
  open,
  record,
  boars = [],
  userRole = "",
  onClose,
  onSuccess,
}) {
  const [targetStage, setTargetStage] = useState("");
  const [matingDate, setMatingDate] = useState("");
  const [matingType, setMatingType] = useState("natural");
  const [boarId, setBoarId] = useState("");
  const [pregCheckDate, setPregCheckDate] = useState("");
  const [pregOutcome, setPregOutcome] = useState("pregnant");
  const [expFarrowDate, setExpFarrowDate] = useState("");
  const [weaningDate, setWeaningDate] = useState("");
  const [nextBreedDate, setNextBreedDate] = useState("");
  const [remarks, setRemarks] = useState("");
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const isVetOnly = userRole === "veterinarian";

  useEffect(() => {
    if (!open || !record) return;
    setError("");
    const today = new Date().toISOString().split("T")[0];
    setMatingDate(record.mating_date || today);
    setMatingType(record.mating_type || "natural");
    setBoarId(record.boar_id != null ? String(record.boar_id) : "");
    setPregCheckDate(record.pregnancy_check_date || today);
    setPregOutcome(record.pregnancy_confirmed === false ? "not_pregnant" : "pregnant");
    setExpFarrowDate(
      record.expected_farrowing_date ||
        (record.mating_date ? estimateFarrowingDate(record.mating_date, 114) : "")
    );
    setWeaningDate(record.weaning_date || today);
    setNextBreedDate(record.next_recommended_breeding_date || "");
    setRemarks(record.remarks || "");

    if (record.lifecycle_stage === "heat") setTargetStage("mating");
    else if (record.lifecycle_stage === "mating") setTargetStage("pregnancy");
    else if (record.lifecycle_stage === "pregnancy") setTargetStage("farrowing");
    else if (record.lifecycle_stage === "farrowing") setTargetStage("weaning");
    else if (record.lifecycle_stage === "weaning") setTargetStage("next_breeding");
    else setTargetStage("");
  }, [open, record]);

  if (!record) return null;

  const isTerminal = ["next_breeding", "closed"].includes(record.lifecycle_stage);
  const canSubmit =
    !isTerminal &&
    Boolean(targetStage) &&
    (!isVetOnly || record.lifecycle_stage === "mating");

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");

    let resolvedStage = targetStage;
    const payload = { remarks: remarks.trim() || null };

    if (record.lifecycle_stage === "heat" && targetStage === "mating") {
      if (!matingDate) {
        setError("Mating Date is required to record mating.");
        return;
      }
      payload.target_stage = "mating";
      payload.mating_date = matingDate;
      payload.mating_type = matingType;
      payload.boar_id = boarId ? Number(boarId) : null;
      payload.expected_farrowing_date =
        expFarrowDate || estimateFarrowingDate(matingDate, 114);
    } else if (record.lifecycle_stage === "mating") {
      if (!pregCheckDate) {
        setError("Pregnancy check date is required.");
        return;
      }
      if (pregOutcome === "pregnant") {
        resolvedStage = "pregnancy";
        payload.target_stage = "pregnancy";
        payload.pregnancy_confirmed = true;
        payload.conception_success = true;
        payload.pregnancy_check_date = pregCheckDate;
        payload.expected_farrowing_date = expFarrowDate || null;
      } else {
        resolvedStage = "closed";
        payload.target_stage = "closed";
        payload.pregnancy_confirmed = false;
        payload.conception_success = false;
        payload.pregnancy_check_date = pregCheckDate;
      }
    } else if (targetStage === "farrowing") {
      payload.target_stage = "farrowing";
    } else if (targetStage === "weaning") {
      if (!weaningDate) {
        setError("Weaning Date is required.");
        return;
      }
      payload.target_stage = "weaning";
      payload.weaning_date = weaningDate;
    } else if (targetStage === "next_breeding") {
      payload.target_stage = "next_breeding";
      payload.next_recommended_breeding_date = nextBreedDate || null;
    } else {
      payload.target_stage = resolvedStage;
    }

    setSubmitting(true);
    try {
      const updated = await transitionBreedingStage(record.id, payload);
      onSuccess(updated);
    } catch (err) {
      setError(extractApiError(err, "Failed to update breeding stage."));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <Modal
      open={open}
      onClose={onClose}
      title={`Breeding Lifecycle · Record #${record.id}`}
      subtitle={`Current Stage: ${BREEDING_STAGE_LABELS[record.lifecycle_stage] || record.lifecycle_stage}`}
    >
      <div className="space-y-5">
        {/* Visual Lifecycle Stepper */}
        <div className="grid grid-cols-2 sm:grid-cols-3 gap-2">
          {LIFECYCLE_STEPS.map((step, idx) => {
            const currentIdx = LIFECYCLE_STEPS.findIndex((s) => s.key === record.lifecycle_stage);
            const done = currentIdx >= 0 && idx < currentIdx;
            const current = step.key === record.lifecycle_stage;
            return (
              <div
                key={step.key}
                className={`px-2.5 py-2 rounded-lg border text-[11px] font-medium flex items-center gap-1.5 ${
                  current
                    ? "bg-emerald-900 text-white border-emerald-900"
                    : done
                    ? "bg-emerald-50 text-emerald-800 border-emerald-200"
                    : "bg-slate-50 text-slate-500 border-slate-200"
                }`}
              >
                <CheckCircle2 className="w-3.5 h-3.5 shrink-0" />
                <span className="truncate">{step.label}</span>
              </div>
            );
          })}
        </div>

        {error && <ErrorMessage title="Transition Rejected" message={error} />}

        {isTerminal ? (
          <div className="rounded-xl bg-slate-50 border border-slate-200 p-4 text-xs text-slate-600">
            This breeding cycle is in terminal stage{" "}
            <strong>{BREEDING_STAGE_LABELS[record.lifecycle_stage]}</strong>. Historical records are
            preserved; start a new breeding record for the sow's next cycle.
          </div>
        ) : isVetOnly && record.lifecycle_stage !== "mating" ? (
          <div className="rounded-xl bg-amber-50 border border-amber-200 p-4 text-xs text-amber-900">
            Veterinarians may record pregnancy check results when a record is in stage{" "}
            <strong>Mated</strong>. Contact a Farm Manager or Admin for non-pregnancy stage updates.
          </div>
        ) : (
          <form onSubmit={handleSubmit} className="space-y-4">
            {record.lifecycle_stage === "heat" && (
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-medium text-slate-700 mb-1">
                    Mating Date *
                  </label>
                  <input
                    type="date"
                    value={matingDate}
                    onChange={(e) => {
                      setMatingDate(e.target.value);
                      setExpFarrowDate(estimateFarrowingDate(e.target.value, 114));
                    }}
                    className="w-full px-3 py-2 rounded-lg border border-slate-300 text-sm"
                  />
                </div>
                <div>
                  <label className="block text-xs font-medium text-slate-700 mb-1">Boar</label>
                  <select
                    value={boarId}
                    onChange={(e) => setBoarId(e.target.value)}
                    className="w-full px-3 py-2 rounded-lg border border-slate-300 text-sm bg-white"
                  >
                    <option value="">None / External AI</option>
                    {boars.map((b) => (
                      <option key={b.id} value={b.id}>
                        {b.pig_code} {b.name_or_tag ? `(${b.name_or_tag})` : ""}
                      </option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-medium text-slate-700 mb-1">
                    Mating Method
                  </label>
                  <select
                    value={matingType}
                    onChange={(e) => setMatingType(e.target.value)}
                    className="w-full px-3 py-2 rounded-lg border border-slate-300 text-sm bg-white"
                  >
                    <option value="natural">Natural Service</option>
                    <option value="artificial_insemination">Artificial Insemination</option>
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-medium text-slate-700 mb-1">
                    Estimated Farrowing Date (~114d baseline)
                  </label>
                  <input
                    type="date"
                    value={expFarrowDate}
                    onChange={(e) => setExpFarrowDate(e.target.value)}
                    className="w-full px-3 py-2 rounded-lg border border-slate-300 text-sm"
                  />
                </div>
              </div>
            )}

            {record.lifecycle_stage === "mating" && (
              <div className="space-y-3">
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                  <div>
                    <label className="block text-xs font-medium text-slate-700 mb-1">
                      Pregnancy Check Date *
                    </label>
                    <input
                      type="date"
                      value={pregCheckDate}
                      onChange={(e) => setPregCheckDate(e.target.value)}
                      className="w-full px-3 py-2 rounded-lg border border-slate-300 text-sm"
                    />
                  </div>
                  <div>
                    <label className="block text-xs font-medium text-slate-700 mb-1">
                      Pregnancy Check Result *
                    </label>
                    <select
                      value={pregOutcome}
                      onChange={(e) => setPregOutcome(e.target.value)}
                      className="w-full px-3 py-2 rounded-lg border border-slate-300 text-sm bg-white"
                    >
                      <option value="pregnant">Pregnant (Confirmed)</option>
                      <option value="not_pregnant">Not Pregnant (Close Cycle)</option>
                    </select>
                  </div>
                </div>
                {pregOutcome === "pregnant" && (
                  <div>
                    <label className="block text-xs font-medium text-slate-700 mb-1">
                      Estimated Farrowing Date (~114-day baseline; editable)
                    </label>
                    <input
                      type="date"
                      value={expFarrowDate}
                      onChange={(e) => setExpFarrowDate(e.target.value)}
                      className="w-full px-3 py-2 rounded-lg border border-slate-300 text-sm"
                    />
                    <p className="text-[11px] text-slate-500 mt-1 flex items-center gap-1">
                      <Info className="w-3.5 h-3.5 text-emerald-700" />
                      Standard calendar estimate only — not an AI prediction.
                    </p>
                  </div>
                )}
              </div>
            )}

            {record.lifecycle_stage === "pregnancy" && (
              <div className="rounded-xl bg-emerald-50 border border-emerald-200 p-4 text-xs text-emerald-950 space-y-2">
                <p className="font-semibold">Recommended: Record Farrowing Outcome</p>
                <p>
                  Recording a farrowing event in <strong>Farrowing Management</strong> automatically
                  creates the litter record and advances this breeding cycle cleanly.
                </p>
                <Link
                  to={`/farrowing?breeding_id=${record.id}&sow_id=${record.sow_id}`}
                  className="inline-flex items-center px-3 py-1.5 rounded-lg bg-emerald-900 text-white font-medium hover:bg-emerald-800"
                >
                  Open Farrowing Form for Cycle #{record.id}
                </Link>
              </div>
            )}

            {record.lifecycle_stage === "farrowing" && (
              <div>
                <label className="block text-xs font-medium text-slate-700 mb-1">
                  Weaning Date *
                </label>
                <input
                  type="date"
                  value={weaningDate}
                  onChange={(e) => setWeaningDate(e.target.value)}
                  className="w-full px-3 py-2 rounded-lg border border-slate-300 text-sm"
                />
              </div>
            )}

            {record.lifecycle_stage === "weaning" && (
              <div>
                <label className="block text-xs font-medium text-slate-700 mb-1">
                  Next Recommended Breeding Date (Optional)
                </label>
                <input
                  type="date"
                  value={nextBreedDate}
                  onChange={(e) => setNextBreedDate(e.target.value)}
                  className="w-full px-3 py-2 rounded-lg border border-slate-300 text-sm"
                />
              </div>
            )}

            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">
                Pregnancy / Transition Notes
              </label>
              <textarea
                rows={2}
                value={remarks}
                onChange={(e) => setRemarks(e.target.value)}
                className="w-full px-3 py-2 rounded-lg border border-slate-300 text-sm"
              />
            </div>

            {record.lifecycle_stage !== "pregnancy" && canSubmit && (
              <div className="flex justify-end gap-2.5 pt-2 border-t border-slate-100">
                <button
                  type="button"
                  onClick={onClose}
                  className="px-4 py-2 rounded-lg border border-slate-200 text-xs font-medium text-slate-700 hover:bg-slate-50"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={submitting}
                  className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-emerald-900 hover:bg-emerald-800 disabled:opacity-60 text-white text-xs font-medium"
                >
                  {submitting && <Loader2 className="w-3.5 h-3.5 animate-spin" />}
                  <span>Save Stage Update</span>
                </button>
              </div>
            )}
          </form>
        )}
      </div>
    </Modal>
  );
}
