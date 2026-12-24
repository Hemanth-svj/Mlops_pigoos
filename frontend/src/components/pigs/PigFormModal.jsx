import { useEffect, useState } from "react";
import { Loader2 } from "lucide-react";
import { extractApiError } from "../../api/client";
import { createPig, updatePig } from "../../api/pigService";
import {
  ACQUISITION_SOURCE_OPTIONS,
  HEALTH_STATUS_OPTIONS,
  PIG_CATEGORY_OPTIONS,
  REPRODUCTIVE_STATUS_OPTIONS,
} from "../../utils/formatters";
import ErrorMessage from "../common/ErrorMessage";
import Modal from "../common/Modal";

const INITIAL_FORM = {
  pig_code: "",
  name_or_tag: "",
  breed_id: "",
  gender: "female",
  pig_category: "grower",
  date_of_birth: "",
  current_weight_kg: "",
  health_status: "healthy",
  reproductive_status: "open",
  current_location_id: "",
  acquisition_source: "born_on_farm",
  acquisition_date: "",
  is_active: true,
  notes: "",
};

export default function PigFormModal({
  open,
  mode = "create",
  initialPig = null,
  breeds = [],
  locations = [],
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
    if (mode === "edit" && initialPig) {
      setForm({
        pig_code: initialPig.pig_code || "",
        name_or_tag: initialPig.name_or_tag || "",
        breed_id: String(initialPig.breed_id || ""),
        gender: initialPig.gender || "female",
        pig_category: initialPig.pig_category || "grower",
        date_of_birth: initialPig.date_of_birth || "",
        current_weight_kg:
          initialPig.current_weight_kg != null ? String(initialPig.current_weight_kg) : "",
        health_status: initialPig.health_status || "healthy",
        reproductive_status: initialPig.reproductive_status || "open",
        current_location_id:
          initialPig.current_location_id != null ? String(initialPig.current_location_id) : "",
        acquisition_source: initialPig.acquisition_source || "born_on_farm",
        acquisition_date: initialPig.acquisition_date || "",
        is_active: initialPig.is_active !== false,
        notes: initialPig.notes || "",
      });
    } else {
      setForm({
        ...INITIAL_FORM,
        breed_id: breeds[0]?.id ? String(breeds[0].id) : "",
      });
    }
  }, [open, mode, initialPig, breeds]);

  const validate = () => {
    const errors = {};
    const todayStr = new Date().toISOString().split("T")[0];

    if (mode === "create") {
      if (!form.pig_code.trim() || form.pig_code.trim().length < 2) {
        errors.pig_code = "Pig ID / Tag Number must be at least 2 characters.";
      }
    }
    if (!form.breed_id) {
      errors.breed_id = "Please select a breed.";
    }
    if (!form.gender) {
      errors.gender = "Please select gender.";
    }
    if (form.date_of_birth && form.date_of_birth > todayStr) {
      errors.date_of_birth = "Date of birth cannot be in the future.";
    }
    if (form.acquisition_date && form.acquisition_date > todayStr) {
      errors.acquisition_date = "Acquisition date cannot be in the future.";
    }
    if (
      form.date_of_birth &&
      form.acquisition_date &&
      form.acquisition_date < form.date_of_birth
    ) {
      errors.acquisition_date = "Acquisition date cannot be earlier than date of birth.";
    }
    if (form.current_weight_kg !== "") {
      const weightNum = Number(form.current_weight_kg);
      if (Number.isNaN(weightNum) || weightNum <= 0 || weightNum > 1000) {
        errors.current_weight_kg = "Weight must be a positive number up to 1000 kg.";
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
      name_or_tag: form.name_or_tag.trim() || null,
      breed_id: Number(form.breed_id),
      gender: form.gender,
      pig_category: form.pig_category,
      date_of_birth: form.date_of_birth || null,
      current_weight_kg: form.current_weight_kg !== "" ? Number(form.current_weight_kg) : null,
      health_status: form.health_status,
      reproductive_status: form.reproductive_status,
      current_location_id: form.current_location_id ? Number(form.current_location_id) : null,
      acquisition_source: form.acquisition_source,
      acquisition_date: form.acquisition_date || null,
      notes: form.notes.trim() || null,
    };

    setSubmitting(true);
    try {
      let saved;
      if (mode === "edit" && initialPig) {
        payload.is_active = form.is_active;
        saved = await updatePig(initialPig.id, payload);
      } else {
        payload.pig_code = form.pig_code.trim();
        saved = await createPig(payload);
      }
      onSuccess(saved);
    } catch (err) {
      setSubmitError(extractApiError(err, "Failed to save pig record."));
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
      title={mode === "edit" ? `Edit Pig · ${initialPig?.pig_code}` : "Register New Pig"}
      subtitle="All fields are validated and saved directly to the centralized SQLAlchemy database."
    >
      <form onSubmit={handleSubmit} noValidate className="space-y-4">
        {submitError && <ErrorMessage title="Unable to save pig" message={submitError} />}

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div>
            <label htmlFor="pig_code" className="block text-xs font-medium text-slate-700 mb-1">
              Pig ID / Tag Number *
            </label>
            <input
              id="pig_code"
              type="text"
              disabled={mode === "edit"}
              value={form.pig_code}
              onChange={(e) => updateField("pig_code", e.target.value)}
              placeholder="e.g. SK-SOW-001"
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-sm disabled:bg-slate-100 disabled:text-slate-500"
            />
            {fieldErrors.pig_code && (
              <p className="mt-1 text-[11px] text-rose-600">{fieldErrors.pig_code}</p>
            )}
          </div>

          <div>
            <label htmlFor="name_or_tag" className="block text-xs font-medium text-slate-700 mb-1">
              Pig Name / Ear Tag (Optional)
            </label>
            <input
              id="name_or_tag"
              type="text"
              value={form.name_or_tag}
              onChange={(e) => updateField("name_or_tag", e.target.value)}
              placeholder="Optional name or tag"
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-sm"
            />
          </div>

          <div>
            <label htmlFor="breed_id" className="block text-xs font-medium text-slate-700 mb-1">
              Breed *
            </label>
            <select
              id="breed_id"
              value={form.breed_id}
              onChange={(e) => updateField("breed_id", e.target.value)}
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-sm bg-white"
            >
              <option value="">Select breed...</option>
              {breeds.map((b) => (
                <option key={b.id} value={b.id}>
                  {b.breed_name} ({b.breed_code})
                </option>
              ))}
            </select>
            {fieldErrors.breed_id && (
              <p className="mt-1 text-[11px] text-rose-600">{fieldErrors.breed_id}</p>
            )}
          </div>

          <div>
            <label htmlFor="gender" className="block text-xs font-medium text-slate-700 mb-1">
              Gender *
            </label>
            <select
              id="gender"
              value={form.gender}
              onChange={(e) => updateField("gender", e.target.value)}
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-sm bg-white"
            >
              <option value="female">Female</option>
              <option value="male">Male</option>
            </select>
          </div>

          <div>
            <label htmlFor="pig_category" className="block text-xs font-medium text-slate-700 mb-1">
              Category
            </label>
            <select
              id="pig_category"
              value={form.pig_category}
              onChange={(e) => updateField("pig_category", e.target.value)}
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-sm bg-white"
            >
              {PIG_CATEGORY_OPTIONS.map((opt) => (
                <option key={opt.value} value={opt.value}>
                  {opt.label}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label htmlFor="date_of_birth" className="block text-xs font-medium text-slate-700 mb-1">
              Date of Birth
            </label>
            <input
              id="date_of_birth"
              type="date"
              value={form.date_of_birth}
              onChange={(e) => updateField("date_of_birth", e.target.value)}
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-sm"
            />
            {fieldErrors.date_of_birth && (
              <p className="mt-1 text-[11px] text-rose-600">{fieldErrors.date_of_birth}</p>
            )}
          </div>

          <div>
            <label
              htmlFor="current_weight_kg"
              className="block text-xs font-medium text-slate-700 mb-1"
            >
              {mode === "edit" ? "Current Weight (kg)" : "Initial Weight (kg)"}
            </label>
            <input
              id="current_weight_kg"
              type="number"
              step="0.1"
              min="0.1"
              value={form.current_weight_kg}
              onChange={(e) => updateField("current_weight_kg", e.target.value)}
              placeholder="e.g. 42.5"
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-sm"
            />
            {fieldErrors.current_weight_kg && (
              <p className="mt-1 text-[11px] text-rose-600">{fieldErrors.current_weight_kg}</p>
            )}
          </div>

          <div>
            <label htmlFor="health_status" className="block text-xs font-medium text-slate-700 mb-1">
              Health Status
            </label>
            <select
              id="health_status"
              value={form.health_status}
              onChange={(e) => updateField("health_status", e.target.value)}
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-sm bg-white"
            >
              {HEALTH_STATUS_OPTIONS.map((opt) => (
                <option key={opt.value} value={opt.value}>
                  {opt.label}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label
              htmlFor="current_location_id"
              className="block text-xs font-medium text-slate-700 mb-1"
            >
              Location / Pen
            </label>
            <select
              id="current_location_id"
              value={form.current_location_id}
              onChange={(e) => updateField("current_location_id", e.target.value)}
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
            <label
              htmlFor="reproductive_status"
              className="block text-xs font-medium text-slate-700 mb-1"
            >
              Reproductive Status
            </label>
            <select
              id="reproductive_status"
              value={form.reproductive_status}
              onChange={(e) => updateField("reproductive_status", e.target.value)}
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-sm bg-white"
            >
              {REPRODUCTIVE_STATUS_OPTIONS.map((opt) => (
                <option key={opt.value} value={opt.value}>
                  {opt.label}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label
              htmlFor="acquisition_source"
              className="block text-xs font-medium text-slate-700 mb-1"
            >
              Source / Purchase Type
            </label>
            <select
              id="acquisition_source"
              value={form.acquisition_source}
              onChange={(e) => updateField("acquisition_source", e.target.value)}
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-sm bg-white"
            >
              {ACQUISITION_SOURCE_OPTIONS.map((opt) => (
                <option key={opt.value} value={opt.value}>
                  {opt.label}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label
              htmlFor="acquisition_date"
              className="block text-xs font-medium text-slate-700 mb-1"
            >
              Acquisition / Entry Date
            </label>
            <input
              id="acquisition_date"
              type="date"
              value={form.acquisition_date}
              onChange={(e) => updateField("acquisition_date", e.target.value)}
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-sm"
            />
            {fieldErrors.acquisition_date && (
              <p className="mt-1 text-[11px] text-rose-600">{fieldErrors.acquisition_date}</p>
            )}
          </div>
        </div>

        {mode === "edit" && (
          <label className="inline-flex items-center gap-2 text-xs font-medium text-slate-700">
            <input
              type="checkbox"
              checked={form.is_active}
              onChange={(e) => updateField("is_active", e.target.checked)}
              className="rounded border-slate-300 text-emerald-800 focus:ring-emerald-700"
            />
            Active in herd registry (uncheck to mark Inactive / Archived)
          </label>
        )}

        <div>
          <label htmlFor="notes" className="block text-xs font-medium text-slate-700 mb-1">
            Notes / Purchase Reference (Optional)
          </label>
          <textarea
            id="notes"
            rows={2}
            value={form.notes}
            onChange={(e) => updateField("notes", e.target.value)}
            placeholder="Additional notes, vendor/purchase ref, or distinguishing marks"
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
            <span>{mode === "edit" ? "Save Changes" : "Register Pig"}</span>
          </button>
        </div>
      </form>
    </Modal>
  );
}
