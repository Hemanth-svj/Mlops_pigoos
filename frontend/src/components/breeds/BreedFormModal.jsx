import { useEffect, useState } from "react";
import { Loader2 } from "lucide-react";
import { createBreed, updateBreed } from "../../api/breedService";
import { extractApiError } from "../../api/client";
import ErrorMessage from "../common/ErrorMessage";
import Modal from "../common/Modal";

const INITIAL_FORM = {
  breed_code: "",
  breed_name: "",
  origin_region: "",
  avg_gestation_days: "114",
  avg_litter_size: "",
  target_weaning_days: "28",
  data_origin: "farm_verified",
  is_active: true,
  notes: "",
};

export default function BreedFormModal({
  open,
  mode = "create",
  initialBreed = null,
  onClose,
  onSuccess,
}) {
  const [form, setForm] = useState(INITIAL_FORM);
  const [fieldErrors, setFieldErrors] = useState({});
  const [submitError, setSubmitError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    if (!open) return;
    setFieldErrors({});
    setSubmitError("");
    if (mode === "edit" && initialBreed) {
      setForm({
        breed_code: initialBreed.breed_code || "",
        breed_name: initialBreed.breed_name || "",
        origin_region: initialBreed.origin_region || "",
        avg_gestation_days: String(initialBreed.avg_gestation_days ?? 114),
        avg_litter_size:
          initialBreed.avg_litter_size != null ? String(initialBreed.avg_litter_size) : "",
        target_weaning_days:
          initialBreed.target_weaning_days != null ? String(initialBreed.target_weaning_days) : "28",
        data_origin: initialBreed.data_origin || "farm_verified",
        is_active: initialBreed.is_active !== false,
        notes: initialBreed.notes || "",
      });
    } else {
      setForm(INITIAL_FORM);
    }
  }, [open, mode, initialBreed]);

  const validate = () => {
    const errors = {};
    if (!form.breed_code.trim() || form.breed_code.trim().length < 2) {
      errors.breed_code = "Breed Code must be at least 2 characters.";
    }
    if (!form.breed_name.trim() || form.breed_name.trim().length < 2) {
      errors.breed_name = "Breed Name must be at least 2 characters.";
    }
    const gest = Number(form.avg_gestation_days);
    if (Number.isNaN(gest) || gest <= 0 || gest > 200) {
      errors.avg_gestation_days = "Gestation days must be between 1 and 200.";
    }
    if (form.avg_litter_size !== "") {
      const lit = Number(form.avg_litter_size);
      if (Number.isNaN(lit) || lit < 0 || lit > 40) {
        errors.avg_litter_size = "Average litter size must be between 0 and 40.";
      }
    }
    setFieldErrors(errors);
    return Object.keys(errors).length === 0;
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setSubmitError("");
    if (!validate()) return;

    const payload = {
      breed_code: form.breed_code.trim(),
      breed_name: form.breed_name.trim(),
      species: "pig",
      data_origin: form.data_origin,
      origin_region: form.origin_region.trim() || null,
      avg_gestation_days: Number(form.avg_gestation_days),
      avg_litter_size: form.avg_litter_size !== "" ? Number(form.avg_litter_size) : null,
      target_weaning_days: form.target_weaning_days ? Number(form.target_weaning_days) : null,
      is_active: form.is_active,
      notes: form.notes.trim() || null,
    };

    setSubmitting(true);
    try {
      const saved =
        mode === "edit" && initialBreed
          ? await updateBreed(initialBreed.id, payload)
          : await createBreed(payload);
      onSuccess(saved);
    } catch (err) {
      setSubmitError(extractApiError(err, "Failed to save breed."));
    } finally {
      setSubmitting(false);
    }
  };

  const updateField = (name, value) => {
    setForm((prev) => ({ ...prev, [name]: value }));
  };

  return (
    <Modal
      open={open}
      onClose={onClose}
      title={mode === "edit" ? `Edit Breed · ${initialBreed?.breed_code}` : "Add New Breed"}
      subtitle="Configure verified SK Swine Farm breeds or add new breed entries."
    >
      <form onSubmit={handleSubmit} noValidate className="space-y-4">
        {submitError && <ErrorMessage title="Unable to save breed" message={submitError} />}

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div>
            <label htmlFor="breed_code" className="block text-xs font-medium text-slate-700 mb-1">
              Breed Code / ID *
            </label>
            <input
              id="breed_code"
              type="text"
              value={form.breed_code}
              onChange={(e) => updateField("breed_code", e.target.value)}
              placeholder="e.g. SK-BREED-01"
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-sm"
            />
            {fieldErrors.breed_code && (
              <p className="mt-1 text-[11px] text-rose-600">{fieldErrors.breed_code}</p>
            )}
          </div>

          <div>
            <label htmlFor="breed_name" className="block text-xs font-medium text-slate-700 mb-1">
              Breed Name *
            </label>
            <input
              id="breed_name"
              type="text"
              value={form.breed_name}
              onChange={(e) => updateField("breed_name", e.target.value)}
              placeholder="Enter verified breed name"
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-sm"
            />
            {fieldErrors.breed_name && (
              <p className="mt-1 text-[11px] text-rose-600">{fieldErrors.breed_name}</p>
            )}
          </div>

          <div>
            <label htmlFor="origin_region" className="block text-xs font-medium text-slate-700 mb-1">
              Origin / Characteristics (Optional)
            </label>
            <input
              id="origin_region"
              type="text"
              value={form.origin_region}
              onChange={(e) => updateField("origin_region", e.target.value)}
              placeholder="Origin region or key traits"
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-sm"
            />
          </div>

          <div>
            <label htmlFor="data_origin" className="block text-xs font-medium text-slate-700 mb-1">
              Catalog Verification Status
            </label>
            <select
              id="data_origin"
              value={form.data_origin}
              onChange={(e) => updateField("data_origin", e.target.value)}
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-sm bg-white"
            >
              <option value="farm_verified">Farm Verified</option>
              <option value="configurable_placeholder">Configurable Placeholder</option>
            </select>
          </div>

          <div>
            <label
              htmlFor="avg_gestation_days"
              className="block text-xs font-medium text-slate-700 mb-1"
            >
              Avg Gestation Days *
            </label>
            <input
              id="avg_gestation_days"
              type="number"
              min="1"
              max="200"
              value={form.avg_gestation_days}
              onChange={(e) => updateField("avg_gestation_days", e.target.value)}
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-sm"
            />
            {fieldErrors.avg_gestation_days && (
              <p className="mt-1 text-[11px] text-rose-600">{fieldErrors.avg_gestation_days}</p>
            )}
          </div>

          <div>
            <label
              htmlFor="target_weaning_days"
              className="block text-xs font-medium text-slate-700 mb-1"
            >
              Target Weaning Days
            </label>
            <input
              id="target_weaning_days"
              type="number"
              min="1"
              max="120"
              value={form.target_weaning_days}
              onChange={(e) => updateField("target_weaning_days", e.target.value)}
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-sm"
            />
          </div>
        </div>

        <label className="inline-flex items-center gap-2 text-xs font-medium text-slate-700">
          <input
            type="checkbox"
            checked={form.is_active}
            onChange={(e) => updateField("is_active", e.target.checked)}
            className="rounded border-slate-300 text-emerald-800 focus:ring-emerald-700"
          />
          Active Breed
        </label>

        <div>
          <label htmlFor="breed_notes" className="block text-xs font-medium text-slate-700 mb-1">
            Description &amp; Notes (Optional)
          </label>
          <textarea
            id="breed_notes"
            rows={3}
            value={form.notes}
            onChange={(e) => updateField("notes", e.target.value)}
            placeholder="Breed description, physical characteristics, or farm notes"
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
            <span>{mode === "edit" ? "Save Breed" : "Create Breed"}</span>
          </button>
        </div>
      </form>
    </Modal>
  );
}
