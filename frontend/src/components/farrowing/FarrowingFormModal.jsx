import { useEffect, useState } from "react";
import { Loader2 } from "lucide-react";
import { listBreedingRecords } from "../../api/breedingService";
import { extractApiError } from "../../api/client";
import { createFarrowingRecord, updateFarrowingRecord } from "../../api/farrowingService";
import { useAuth } from "../../context/AuthContext";
import ErrorMessage from "../common/ErrorMessage";
import Modal from "../common/Modal";

const INITIAL_FORM = {
  sow_id: "",
  breeding_record_id: "",
  farrowing_pen_id: "",
  actual_farrowing_date: "",
  total_born: "",
  born_alive: "",
  stillborn: "0",
  mummified: "0",
  male_piglets: "",
  female_piglets: "",
  avg_birth_weight_kg: "",
  weaning_date: "",
  weaned_count: "",
  post_farrowing_sow_condition: "",
  assistance_required: false,
  notes: "",
};

export default function FarrowingFormModal({
  open,
  mode = "create",
  initialRecord = null,
  preselectedSowId = "",
  preselectedBreedingId = "",
  sows = [],
  locations = [],
  onClose,
  onSuccess,
}) {
  const { user } = useAuth();
  const [form, setForm] = useState(INITIAL_FORM);
  const [eligibleBreedings, setEligibleBreedings] = useState([]);
  const [fieldErrors, setFieldErrors] = useState({});
  const [submitError, setSubmitError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    if (!open) return;
    setFieldErrors({});
    setSubmitError("");
    if (mode === "edit" && initialRecord) {
      setForm({
        sow_id: String(initialRecord.sow_id),
        breeding_record_id: String(initialRecord.breeding_record_id),
        farrowing_pen_id:
          initialRecord.farrowing_pen_id != null ? String(initialRecord.farrowing_pen_id) : "",
        actual_farrowing_date: initialRecord.actual_farrowing_date || "",
        total_born: String(initialRecord.total_born ?? ""),
        born_alive: String(initialRecord.born_alive ?? ""),
        stillborn: String(initialRecord.stillborn ?? 0),
        mummified: String(initialRecord.mummified ?? 0),
        male_piglets:
          initialRecord.male_piglets != null ? String(initialRecord.male_piglets) : "",
        female_piglets:
          initialRecord.female_piglets != null ? String(initialRecord.female_piglets) : "",
        avg_birth_weight_kg:
          initialRecord.avg_birth_weight_kg != null
            ? String(initialRecord.avg_birth_weight_kg)
            : "",
        weaning_date: initialRecord.weaning_date || "",
        weaned_count:
          initialRecord.weaned_count != null ? String(initialRecord.weaned_count) : "",
        post_farrowing_sow_condition: initialRecord.post_farrowing_sow_condition || "",
        assistance_required: Boolean(initialRecord.assistance_required),
        notes: initialRecord.notes || "",
      });
    } else {
      const today = new Date().toISOString().split("T")[0];
      setForm({
        ...INITIAL_FORM,
        sow_id: preselectedSowId || (sows[0]?.id ? String(sows[0].id) : ""),
        breeding_record_id: preselectedBreedingId || "",
        actual_farrowing_date: today,
      });
    }
  }, [open, mode, initialRecord, preselectedSowId, preselectedBreedingId, sows]);

  useEffect(() => {
    if (!open || mode !== "create" || !form.sow_id) {
      setEligibleBreedings([]);
      return;
    }
    let mounted = true;
    listBreedingRecords({ sow_id: form.sow_id, has_farrowing: false, page_size: 50 })
      .then((res) => {
        if (!mounted) return;
        const eligible = (res.items || []).filter(
          (b) => !["heat", "closed"].includes(b.lifecycle_stage) && b.pregnancy_confirmed !== false
        );
        setEligibleBreedings(eligible);
        if (
          eligible.length > 0 &&
          !eligible.some((b) => String(b.id) === String(form.breeding_record_id))
        ) {
          setForm((prev) => ({ ...prev, breeding_record_id: String(eligible[0].id) }));
        } else if (eligible.length === 0) {
          setForm((prev) => ({ ...prev, breeding_record_id: "" }));
        }
      })
      .catch(() => {
        if (mounted) setEligibleBreedings([]);
      });
    return () => {
      mounted = false;
    };
  }, [open, mode, form.sow_id]);

  const validate = () => {
    const errors = {};
    const today = new Date().toISOString().split("T")[0];

    if (mode === "create") {
      if (!form.sow_id) errors.sow_id = "Please select a sow.";
      if (!form.breeding_record_id) {
        errors.breeding_record_id =
          "A mated/pregnant breeding record without an existing farrowing is required.";
      }
    }
    if (!form.actual_farrowing_date) {
      errors.actual_farrowing_date = "Actual Farrowing Date is required.";
    } else if (form.actual_farrowing_date > today) {
      errors.actual_farrowing_date = "Actual Farrowing Date cannot be in the future.";
    }

    const total = Number(form.total_born);
    const alive = Number(form.born_alive);
    const stillborn = Number(form.stillborn || 0);
    const mummified = Number(form.mummified || 0);

    if (form.total_born === "" || !Number.isInteger(total) || total < 0) {
      errors.total_born = "Total born must be a non-negative integer.";
    }
    if (form.born_alive === "" || !Number.isInteger(alive) || alive < 0) {
      errors.born_alive = "Live piglets must be a non-negative integer.";
    }
    if (!Number.isInteger(stillborn) || stillborn < 0) {
      errors.stillborn = "Stillborn count must be a non-negative integer.";
    }
    if (!Number.isInteger(mummified) || mummified < 0) {
      errors.mummified = "Mummified count must be a non-negative integer.";
    }
    if (
      !errors.total_born &&
      !errors.born_alive &&
      !errors.stillborn &&
      !errors.mummified &&
      alive + stillborn + mummified > total
    ) {
      errors.born_alive = "Live + Stillborn + Mummified cannot exceed Total Piglets Born.";
    }

    const male = form.male_piglets !== "" ? Number(form.male_piglets) : null;
    const female = form.female_piglets !== "" ? Number(form.female_piglets) : null;
    if (male !== null && (!Number.isInteger(male) || male < 0)) {
      errors.male_piglets = "Male piglets must be a non-negative integer.";
    }
    if (female !== null && (!Number.isInteger(female) || female < 0)) {
      errors.female_piglets = "Female piglets must be a non-negative integer.";
    }
    if ((male ?? 0) + (female ?? 0) > alive) {
      errors.female_piglets = "Male + Female piglets cannot exceed Live Piglets.";
    }

    if (form.weaning_date && form.actual_farrowing_date && form.weaning_date < form.actual_farrowing_date) {
      errors.weaning_date = "Weaning Date cannot be earlier than Farrowing Date.";
    }
    if (form.weaned_count !== "") {
      const w = Number(form.weaned_count);
      if (!Number.isInteger(w) || w < 0 || w > alive) {
        errors.weaned_count = "Weaned count must be between 0 and Live Piglets.";
      }
    }

    setFieldErrors(errors);
    return Object.keys(errors).length === 0;
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setSubmitError("");
    if (!validate()) return;

    const commonPayload = {
      farrowing_pen_id: form.farrowing_pen_id ? Number(form.farrowing_pen_id) : null,
      actual_farrowing_date: form.actual_farrowing_date,
      total_born: Number(form.total_born),
      born_alive: Number(form.born_alive),
      stillborn: Number(form.stillborn || 0),
      mummified: Number(form.mummified || 0),
      male_piglets: form.male_piglets !== "" ? Number(form.male_piglets) : null,
      female_piglets: form.female_piglets !== "" ? Number(form.female_piglets) : null,
      avg_birth_weight_kg:
        form.avg_birth_weight_kg !== "" ? Number(form.avg_birth_weight_kg) : null,
      weaning_date: form.weaning_date || null,
      weaned_count: form.weaned_count !== "" ? Number(form.weaned_count) : null,
      post_farrowing_sow_condition: form.post_farrowing_sow_condition.trim() || null,
      assistance_required: form.assistance_required,
      notes: form.notes.trim() || null,
    };

    setSubmitting(true);
    try {
      const saved =
        mode === "edit" && initialRecord
          ? await updateFarrowingRecord(initialRecord.id, commonPayload)
          : await createFarrowingRecord({
              ...commonPayload,
              sow_id: Number(form.sow_id),
              breeding_record_id: Number(form.breeding_record_id),
            });
      onSuccess(saved);
    } catch (err) {
      setSubmitError(extractApiError(err, "Failed to save farrowing record."));
    } finally {
      setSubmitting(false);
    }
  };

  const updateField = (name, value) => setForm((p) => ({ ...p, [name]: value }));

  return (
    <Modal
      open={open}
      onClose={onClose}
      title={mode === "edit" ? `Edit Farrowing Record #${initialRecord?.id}` : "Add Farrowing Record"}
      subtitle="Linked transactionally to the sow and breeding cycle; updates parity and breeding lifecycle."
    >
      <form onSubmit={handleSubmit} noValidate className="space-y-4">
        {submitError && <ErrorMessage title="Unable to save farrowing record" message={submitError} />}

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div>
            <label htmlFor="far_sow" className="block text-xs font-medium text-slate-700 mb-1">
              Sow *
            </label>
            <select
              id="far_sow"
              disabled={mode === "edit"}
              value={form.sow_id}
              onChange={(e) => updateField("sow_id", e.target.value)}
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-sm bg-white disabled:bg-slate-100"
            >
              <option value="">Select sow...</option>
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
            <label htmlFor="far_breeding" className="block text-xs font-medium text-slate-700 mb-1">
              Related Breeding Record *
            </label>
            {mode === "edit" ? (
              <input
                type="text"
                disabled
                value={`Breeding Record #${form.breeding_record_id}`}
                className="w-full px-3 py-2 rounded-lg border border-slate-200 bg-slate-100 text-sm"
              />
            ) : (
              <select
                id="far_breeding"
                value={form.breeding_record_id}
                onChange={(e) => updateField("breeding_record_id", e.target.value)}
                className="w-full px-3 py-2 rounded-lg border border-slate-300 text-sm bg-white"
              >
                <option value="">Select eligible breeding record...</option>
                {eligibleBreedings.map((b) => (
                  <option key={b.id} value={b.id}>
                    #{b.id} · Cycle {b.cycle_number} ({b.lifecycle_stage})
                  </option>
                ))}
              </select>
            )}
            {fieldErrors.breeding_record_id && (
              <p className="mt-1 text-[11px] text-rose-600">{fieldErrors.breeding_record_id}</p>
            )}
          </div>

          <div>
            <label htmlFor="far_date" className="block text-xs font-medium text-slate-700 mb-1">
              Actual Farrowing Date *
            </label>
            <input
              id="far_date"
              type="date"
              value={form.actual_farrowing_date}
              onChange={(e) => updateField("actual_farrowing_date", e.target.value)}
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-sm"
            />
            {fieldErrors.actual_farrowing_date && (
              <p className="mt-1 text-[11px] text-rose-600">{fieldErrors.actual_farrowing_date}</p>
            )}
          </div>

          <div>
            <label htmlFor="far_pen" className="block text-xs font-medium text-slate-700 mb-1">
              Farrowing Pen (Optional)
            </label>
            <select
              id="far_pen"
              value={form.farrowing_pen_id}
              onChange={(e) => updateField("farrowing_pen_id", e.target.value)}
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-sm bg-white"
            >
              <option value="">Unassigned</option>
              {locations.map((loc) => (
                <option key={loc.id} value={loc.id}>
                  {loc.name} ({loc.location_code})
                </option>
              ))}
            </select>
          </div>

          <div>
            <label htmlFor="far_total" className="block text-xs font-medium text-slate-700 mb-1">
              Total Piglets Born *
            </label>
            <input
              id="far_total"
              type="number"
              min="0"
              max="40"
              value={form.total_born}
              onChange={(e) => updateField("total_born", e.target.value)}
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-sm"
            />
            {fieldErrors.total_born && (
              <p className="mt-1 text-[11px] text-rose-600">{fieldErrors.total_born}</p>
            )}
          </div>

          <div>
            <label htmlFor="far_alive" className="block text-xs font-medium text-slate-700 mb-1">
              Live Piglets (Born Alive) *
            </label>
            <input
              id="far_alive"
              type="number"
              min="0"
              max="40"
              value={form.born_alive}
              onChange={(e) => updateField("born_alive", e.target.value)}
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-sm"
            />
            {fieldErrors.born_alive && (
              <p className="mt-1 text-[11px] text-rose-600">{fieldErrors.born_alive}</p>
            )}
          </div>

          <div>
            <label htmlFor="far_still" className="block text-xs font-medium text-slate-700 mb-1">
              Stillborn Piglets
            </label>
            <input
              id="far_still"
              type="number"
              min="0"
              max="40"
              value={form.stillborn}
              onChange={(e) => updateField("stillborn", e.target.value)}
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-sm"
            />
          </div>

          <div>
            <label htmlFor="far_mum" className="block text-xs font-medium text-slate-700 mb-1">
              Mummified Piglets
            </label>
            <input
              id="far_mum"
              type="number"
              min="0"
              max="40"
              value={form.mummified}
              onChange={(e) => updateField("mummified", e.target.value)}
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-sm"
            />
          </div>

          <div>
            <label htmlFor="far_male" className="block text-xs font-medium text-slate-700 mb-1">
              Male Piglets (Optional)
            </label>
            <input
              id="far_male"
              type="number"
              min="0"
              max="40"
              value={form.male_piglets}
              onChange={(e) => updateField("male_piglets", e.target.value)}
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-sm"
            />
            {fieldErrors.male_piglets && (
              <p className="mt-1 text-[11px] text-rose-600">{fieldErrors.male_piglets}</p>
            )}
          </div>

          <div>
            <label htmlFor="far_female" className="block text-xs font-medium text-slate-700 mb-1">
              Female Piglets (Optional)
            </label>
            <input
              id="far_female"
              type="number"
              min="0"
              max="40"
              value={form.female_piglets}
              onChange={(e) => updateField("female_piglets", e.target.value)}
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-sm"
            />
            {fieldErrors.female_piglets && (
              <p className="mt-1 text-[11px] text-rose-600">{fieldErrors.female_piglets}</p>
            )}
          </div>

          <div>
            <label htmlFor="far_bw" className="block text-xs font-medium text-slate-700 mb-1">
              Avg Birth Weight (kg, Optional)
            </label>
            <input
              id="far_bw"
              type="number"
              step="0.05"
              min="0.1"
              value={form.avg_birth_weight_kg}
              onChange={(e) => updateField("avg_birth_weight_kg", e.target.value)}
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-sm"
            />
          </div>

          <div>
            <label htmlFor="far_cond" className="block text-xs font-medium text-slate-700 mb-1">
              Post-Farrowing Sow Condition
            </label>
            <input
              id="far_cond"
              type="text"
              value={form.post_farrowing_sow_condition}
              onChange={(e) => updateField("post_farrowing_sow_condition", e.target.value)}
              placeholder="e.g. Healthy / Normal lactation"
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-sm"
            />
          </div>

          <div>
            <label htmlFor="far_wean_date" className="block text-xs font-medium text-slate-700 mb-1">
              Weaning Date (Optional)
            </label>
            <input
              id="far_wean_date"
              type="date"
              value={form.weaning_date}
              onChange={(e) => updateField("weaning_date", e.target.value)}
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-sm"
            />
            {fieldErrors.weaning_date && (
              <p className="mt-1 text-[11px] text-rose-600">{fieldErrors.weaning_date}</p>
            )}
          </div>

          <div>
            <label htmlFor="far_wean_cnt" className="block text-xs font-medium text-slate-700 mb-1">
              Weaned Count (Optional)
            </label>
            <input
              id="far_wean_cnt"
              type="number"
              min="0"
              max="40"
              value={form.weaned_count}
              onChange={(e) => updateField("weaned_count", e.target.value)}
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-sm"
            />
            {fieldErrors.weaned_count && (
              <p className="mt-1 text-[11px] text-rose-600">{fieldErrors.weaned_count}</p>
            )}
          </div>
        </div>

        <div className="flex flex-wrap items-center justify-between gap-3">
          <label className="inline-flex items-center gap-2 text-xs font-medium text-slate-700">
            <input
              type="checkbox"
              checked={form.assistance_required}
              onChange={(e) => updateField("assistance_required", e.target.checked)}
              className="rounded border-slate-300 text-emerald-800 focus:ring-emerald-700"
            />
            Manual farrowing assistance required
          </label>
          <span className="text-[11px] text-slate-500">
            Recorded by: <strong>{user?.full_name || user?.username}</strong>
          </span>
        </div>

        <div>
          <label htmlFor="far_notes" className="block text-xs font-medium text-slate-700 mb-1">
            Farrowing Notes
          </label>
          <textarea
            id="far_notes"
            rows={2}
            value={form.notes}
            onChange={(e) => updateField("notes", e.target.value)}
            placeholder="Delivery notes, colostrum intake, or piglet observations"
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
            <span>{mode === "edit" ? "Save Farrowing" : "Create Farrowing Record"}</span>
          </button>
        </div>
      </form>
    </Modal>
  );
}
