import { useEffect, useState } from "react";
import { Info, Loader2 } from "lucide-react";
import { createBreedingRecord, updateBreedingRecord } from "../../api/breedingService";
import { extractApiError } from "../../api/client";
import { useAuth } from "../../context/AuthContext";
import { estimateFarrowingDate } from "../../utils/formatters";
import ErrorMessage from "../common/ErrorMessage";
import Modal from "../common/Modal";

const INITIAL_FORM = {
  sow_id: "",
  boar_id: "",
  lifecycle_stage: "heat",
  heat_detected_date: "",
  mating_date: "",
  mating_type: "natural",
  sire_reference: "",
  expected_farrowing_date: "",
  remarks: "",
};

export default function BreedingFormModal({
  open,
  mode = "create",
  initialRecord = null,
  sows = [],
  boars = [],
  breeds = [],
  onClose,
  onSuccess,
}) {
  const { user } = useAuth();
  const [form, setForm] = useState(INITIAL_FORM);
  const [fieldErrors, setFieldErrors] = useState({});
  const [submitError, setSubmitError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const selectedSow = sows.find((s) => String(s.id) === String(form.sow_id));
  const sowBreed = breeds.find((b) => b.id === selectedSow?.breed_id);
  const gestationDays = sowBreed?.avg_gestation_days || 114;

  useEffect(() => {
    if (!open) return;
    setFieldErrors({});
    setSubmitError("");
    if (mode === "edit" && initialRecord) {
      setForm({
        sow_id: String(initialRecord.sow_id),
        boar_id: initialRecord.boar_id != null ? String(initialRecord.boar_id) : "",
        lifecycle_stage: initialRecord.lifecycle_stage || "heat",
        heat_detected_date: initialRecord.heat_detected_date || "",
        mating_date: initialRecord.mating_date || "",
        mating_type: initialRecord.mating_type || "natural",
        sire_reference: initialRecord.sire_reference || "",
        expected_farrowing_date: initialRecord.expected_farrowing_date || "",
        remarks: initialRecord.remarks || "",
      });
    } else {
      setForm({
        ...INITIAL_FORM,
        sow_id: sows[0]?.id ? String(sows[0].id) : "",
        heat_detected_date: new Date().toISOString().split("T")[0],
      });
    }
  }, [open, mode, initialRecord, sows]);

  const handleMatingDateChange = (val) => {
    setForm((prev) => ({
      ...prev,
      mating_date: val,
      expected_farrowing_date: val ? estimateFarrowingDate(val, gestationDays) : "",
    }));
  };

  const validate = () => {
    const errors = {};
    if (mode === "create" && !form.sow_id) {
      errors.sow_id = "Please select a female pig (sow/gilt).";
    }
    if (form.lifecycle_stage === "mating" && !form.mating_date) {
      errors.mating_date = "Mating Date is required when starting at stage 'Mated'.";
    }
    if (form.heat_detected_date && form.mating_date && form.mating_date < form.heat_detected_date) {
      errors.mating_date = "Mating Date cannot be earlier than Heat Detection Date.";
    }
    if (
      form.mating_date &&
      form.expected_farrowing_date &&
      form.expected_farrowing_date < form.mating_date
    ) {
      errors.expected_farrowing_date = "Expected Farrowing Date cannot be earlier than Mating Date.";
    }
    setFieldErrors(errors);
    return Object.keys(errors).length === 0;
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setSubmitError("");
    if (!validate()) return;

    setSubmitting(true);
    try {
      let saved;
      if (mode === "edit" && initialRecord) {
        saved = await updateBreedingRecord(initialRecord.id, {
          boar_id: form.boar_id ? Number(form.boar_id) : null,
          heat_detected_date: form.heat_detected_date || null,
          mating_date: form.mating_date || null,
          mating_type: form.mating_type,
          sire_reference: form.sire_reference.trim() || null,
          expected_farrowing_date: form.expected_farrowing_date || null,
          remarks: form.remarks.trim() || null,
        });
      } else {
        saved = await createBreedingRecord({
          sow_id: Number(form.sow_id),
          boar_id: form.boar_id ? Number(form.boar_id) : null,
          lifecycle_stage: form.lifecycle_stage,
          heat_detected_date: form.heat_detected_date || null,
          mating_date: form.mating_date || null,
          mating_type: form.mating_type,
          sire_reference: form.sire_reference.trim() || null,
          expected_farrowing_date: form.expected_farrowing_date || null,
          remarks: form.remarks.trim() || null,
        });
      }
      onSuccess(saved);
    } catch (err) {
      setSubmitError(extractApiError(err, "Failed to save breeding record."));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <Modal
      open={open}
      onClose={onClose}
      title={mode === "edit" ? `Edit Breeding Record #${initialRecord?.id}` : "New Breeding Record"}
      subtitle="Select verified female (sow) and male (boar) pigs. Mating does not auto-confirm pregnancy."
    >
      <form onSubmit={handleSubmit} noValidate className="space-y-4">
        {submitError && <ErrorMessage title="Unable to save breeding record" message={submitError} />}

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div>
            <label htmlFor="br_sow_id" className="block text-xs font-medium text-slate-700 mb-1">
              Female Pig / Sow *
            </label>
            <select
              id="br_sow_id"
              disabled={mode === "edit"}
              value={form.sow_id}
              onChange={(e) => setForm((p) => ({ ...p, sow_id: e.target.value }))}
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-sm bg-white disabled:bg-slate-100"
            >
              <option value="">Select female pig...</option>
              {sows.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.pig_code} {s.name_or_tag ? `(${s.name_or_tag})` : ""}
                </option>
              ))}
            </select>
            {fieldErrors.sow_id && (
              <p className="mt-1 text-[11px] text-rose-600">{fieldErrors.sow_id}</p>
            )}
          </div>

          <div>
            <label htmlFor="br_boar_id" className="block text-xs font-medium text-slate-700 mb-1">
              Male Pig / Boar
            </label>
            <select
              id="br_boar_id"
              value={form.boar_id}
              onChange={(e) => setForm((p) => ({ ...p, boar_id: e.target.value }))}
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-sm bg-white"
            >
              <option value="">None / External AI Straw</option>
              {boars.map((b) => (
                <option key={b.id} value={b.id}>
                  {b.pig_code} {b.name_or_tag ? `(${b.name_or_tag})` : ""}
                </option>
              ))}
            </select>
          </div>

          {mode === "create" && (
            <div>
              <label htmlFor="br_stage" className="block text-xs font-medium text-slate-700 mb-1">
                Initial Breeding Stage
              </label>
              <select
                id="br_stage"
                value={form.lifecycle_stage}
                onChange={(e) => setForm((p) => ({ ...p, lifecycle_stage: e.target.value }))}
                className="w-full px-3 py-2 rounded-lg border border-slate-300 text-sm bg-white"
              >
                <option value="heat">Heat Detected</option>
                <option value="mating">Mated (Pregnancy Check Pending)</option>
              </select>
            </div>
          )}

          <div>
            <label htmlFor="br_mating_type" className="block text-xs font-medium text-slate-700 mb-1">
              Mating Method
            </label>
            <select
              id="br_mating_type"
              value={form.mating_type}
              onChange={(e) => setForm((p) => ({ ...p, mating_type: e.target.value }))}
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-sm bg-white"
            >
              <option value="natural">Natural Service</option>
              <option value="artificial_insemination">Artificial Insemination</option>
            </select>
          </div>

          <div>
            <label htmlFor="br_heat_date" className="block text-xs font-medium text-slate-700 mb-1">
              Heat Detection Date
            </label>
            <input
              id="br_heat_date"
              type="date"
              value={form.heat_detected_date}
              onChange={(e) => setForm((p) => ({ ...p, heat_detected_date: e.target.value }))}
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-sm"
            />
          </div>

          <div>
            <label htmlFor="br_mating_date" className="block text-xs font-medium text-slate-700 mb-1">
              Mating Date
            </label>
            <input
              id="br_mating_date"
              type="date"
              value={form.mating_date}
              onChange={(e) => handleMatingDateChange(e.target.value)}
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-sm"
            />
            {fieldErrors.mating_date && (
              <p className="mt-1 text-[11px] text-rose-600">{fieldErrors.mating_date}</p>
            )}
          </div>

          <div>
            <label htmlFor="br_exp_farrow" className="block text-xs font-medium text-slate-700 mb-1">
              Estimated Farrowing Date (Baseline)
            </label>
            <input
              id="br_exp_farrow"
              type="date"
              value={form.expected_farrowing_date}
              onChange={(e) =>
                setForm((p) => ({ ...p, expected_farrowing_date: e.target.value }))
              }
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-sm"
            />
            {fieldErrors.expected_farrowing_date && (
              <p className="mt-1 text-[11px] text-rose-600">
                {fieldErrors.expected_farrowing_date}
              </p>
            )}
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">Recorded By</label>
            <input
              type="text"
              disabled
              value={user?.full_name || user?.username || ""}
              className="w-full px-3 py-2 rounded-lg border border-slate-200 bg-slate-50 text-sm text-slate-600"
            />
          </div>
        </div>

        <div className="rounded-lg bg-slate-50 border border-slate-200 px-3 py-2 text-[11px] text-slate-600 flex items-start gap-2">
          <Info className="w-4 h-4 text-emerald-700 shrink-0 mt-0.5" />
          <span>
            Estimated farrowing date uses the standard ~{gestationDays}-day pig gestation calendar
            baseline (not an AI prediction). You can adjust it manually if farm records differ.
          </span>
        </div>

        <div>
          <label htmlFor="br_remarks" className="block text-xs font-medium text-slate-700 mb-1">
            Breeding Notes
          </label>
          <textarea
            id="br_remarks"
            rows={2}
            value={form.remarks}
            onChange={(e) => setForm((p) => ({ ...p, remarks: e.target.value }))}
            placeholder="Heat signs, mating observations, or AI straw batch details"
            className="w-full px-3 py-2 rounded-lg border border-slate-300 text-sm"
          />
        </div>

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
            <span>{mode === "edit" ? "Save Changes" : "Create Breeding Record"}</span>
          </button>
        </div>
      </form>
    </Modal>
  );
}
