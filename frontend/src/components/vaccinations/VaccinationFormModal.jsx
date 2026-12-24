import { useEffect, useState } from "react";
import { Info } from "lucide-react";
import { extractApiError } from "../../api/client";
import { createVaccination, updateVaccination } from "../../api/vaccinationService";
import {
  ADMINISTRATION_METHOD_OPTIONS,
  VACCINE_STATUS_OPTIONS,
} from "../../utils/formatters";
import Modal from "../common/Modal";

export default function VaccinationFormModal({
  open,
  mode = "create",
  initialRecord = null,
  pigs = [],
  locations = [],
  currentUserName = "",
  onClose,
  onSuccess,
}) {
  const [pigId, setPigId] = useState("");
  const [locationId, setLocationId] = useState("");
  const [vaccineName, setVaccineName] = useState("");
  const [vaccineType, setVaccineType] = useState("");
  const [diseaseTarget, setDiseaseTarget] = useState("");
  const [doseNumber, setDoseNumber] = useState("1");
  const [dosageMl, setDosageMl] = useState("");
  const [administrationMethod, setAdministrationMethod] = useState("");
  const [batchNumber, setBatchNumber] = useState("");
  const [scheduledDate, setScheduledDate] = useState("");
  const [administeredDate, setAdministeredDate] = useState("");
  const [nextDueDate, setNextDueDate] = useState("");
  const [intervalDays, setIntervalDays] = useState("");
  const [status, setStatus] = useState("scheduled");
  const [administeredBy, setAdministeredBy] = useState("");
  const [notes, setNotes] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!open) return;
    setError("");
    if (mode === "edit" && initialRecord) {
      setPigId(String(initialRecord.pig_id || ""));
      setLocationId(initialRecord.location_id ? String(initialRecord.location_id) : "");
      setVaccineName(initialRecord.vaccine_name || "");
      setVaccineType(initialRecord.vaccine_type || "");
      setDiseaseTarget(initialRecord.disease_target || "");
      setDoseNumber(String(initialRecord.dose_number || 1));
      setDosageMl(initialRecord.dosage_ml != null ? String(initialRecord.dosage_ml) : "");
      setAdministrationMethod(initialRecord.administration_method || "");
      setBatchNumber(initialRecord.batch_number || "");
      setScheduledDate(initialRecord.scheduled_date || "");
      setAdministeredDate(initialRecord.administered_date || "");
      setNextDueDate(initialRecord.next_due_date || "");
      setIntervalDays("");
      setStatus(initialRecord.status || "scheduled");
      setAdministeredBy(initialRecord.administered_by || "");
      setNotes(initialRecord.notes || "");
    } else {
      const today = new Date().toISOString().split("T")[0];
      setPigId(pigs[0]?.id ? String(pigs[0].id) : "");
      setLocationId("");
      setVaccineName("");
      setVaccineType("");
      setDiseaseTarget("");
      setDoseNumber("1");
      setDosageMl("");
      setAdministrationMethod("");
      setBatchNumber("");
      setScheduledDate(today);
      setAdministeredDate("");
      setNextDueDate("");
      setIntervalDays("");
      setStatus("scheduled");
      setAdministeredBy(currentUserName || "");
      setNotes("");
    }
  }, [open, mode, initialRecord, pigs, currentUserName]);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");

    if (!pigId) {
      setError("Please select a pig.");
      return;
    }
    if (!vaccineName.trim() || vaccineName.trim().length < 2) {
      setError("Enter a valid vaccine name (minimum 2 characters).");
      return;
    }
    const doseNum = Number(doseNumber);
    if (!Number.isInteger(doseNum) || doseNum < 1 || doseNum > 20) {
      setError("Dose number must be an integer between 1 and 20.");
      return;
    }
    if (dosageMl !== "") {
      const d = Number(dosageMl);
      if (Number.isNaN(d) || d <= 0 || d > 500) {
        setError("Dosage (mL) must be a positive number greater than 0 and up to 500.");
        return;
      }
    }
    if (status === "completed" && !administeredDate) {
      setError("Vaccination / Administered Date is required when status is Completed.");
      return;
    }
    if (status === "scheduled" && !scheduledDate && !administeredDate) {
      setError("Provide a Scheduled Date for scheduled vaccinations.");
      return;
    }
    const todayStr = new Date().toISOString().split("T")[0];
    if (administeredDate && administeredDate > todayStr) {
      setError("Administered date cannot be in the future.");
      return;
    }
    if (nextDueDate && administeredDate && nextDueDate < administeredDate) {
      setError("Next due date cannot be earlier than administered date.");
      return;
    }
    if (nextDueDate && !administeredDate && scheduledDate && nextDueDate < scheduledDate) {
      setError("Next due date cannot be earlier than scheduled date.");
      return;
    }
    if (intervalDays !== "") {
      const days = Number(intervalDays);
      if (!Number.isInteger(days) || days <= 0 || days > 1095) {
        setError("Interval days must be between 1 and 1095.");
        return;
      }
    }

    const basePayload = {
      location_id: locationId ? Number(locationId) : null,
      vaccine_name: vaccineName.trim(),
      vaccine_type: vaccineType.trim() || null,
      disease_target: diseaseTarget.trim() || null,
      dose_number: doseNum,
      dosage_ml: dosageMl !== "" ? Number(dosageMl) : null,
      administration_method: administrationMethod.trim() || null,
      batch_number: batchNumber.trim() || null,
      scheduled_date: scheduledDate || null,
      administered_date: administeredDate || null,
      next_due_date: nextDueDate || null,
      status,
      administered_by: administeredBy.trim() || null,
      notes: notes.trim() || null,
    };

    setSubmitting(true);
    try {
      if (mode === "edit" && initialRecord) {
        await updateVaccination(initialRecord.id, basePayload);
      } else {
        await createVaccination({
          ...basePayload,
          pig_id: Number(pigId),
          interval_days: !nextDueDate && intervalDays !== "" ? Number(intervalDays) : null,
        });
      }
      onSuccess();
    } catch (err) {
      setError(extractApiError(err, "Unable to save vaccination record."));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <Modal
      open={open}
      title={
        mode === "edit" && initialRecord
          ? `Edit Vaccination Record #${initialRecord.id}`
          : "Add Vaccination Record"
      }
      subtitle="Log immunization dates, batch details, and personnel-entered follow-up schedules."
      onClose={onClose}
      maxWidth="max-w-3xl"
    >
      <form onSubmit={handleSubmit} className="space-y-4">
        <div className="rounded-lg bg-slate-50 border border-slate-200 px-3 py-2 text-[11px] text-slate-600 flex items-start gap-2">
          <Info className="w-4 h-4 text-emerald-700 shrink-0 mt-0.5" />
          <span>
            Record vaccine names, dosages, and next-due schedules entered or approved by qualified
            farm personnel or veterinarians. The system does not prescribe vaccine schedules automatically.
          </span>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">
              Pig Selection *
            </label>
            <select
              value={pigId}
              onChange={(e) => setPigId(e.target.value)}
              disabled={mode === "edit"}
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs bg-white disabled:bg-slate-100"
              required
            >
              <option value="">Select pig...</option>
              {pigs.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.pig_code} {p.name_or_tag ? `(${p.name_or_tag})` : ""} — {p.pig_category}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">
              Status *
            </label>
            <select
              value={status}
              onChange={(e) => setStatus(e.target.value)}
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs bg-white"
            >
              {VACCINE_STATUS_OPTIONS.map((opt) => (
                <option key={opt.value} value={opt.value}>
                  {opt.label}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">
              Vaccine Name *
            </label>
            <input
              type="text"
              value={vaccineName}
              onChange={(e) => setVaccineName(e.target.value)}
              placeholder="Entered per farm/vet protocol"
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs"
              required
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">
              Vaccine Type
            </label>
            <input
              type="text"
              value={vaccineType}
              onChange={(e) => setVaccineType(e.target.value)}
              placeholder="e.g. Inactivated, Live Attenuated"
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs"
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">
              Disease Target
            </label>
            <input
              type="text"
              value={diseaseTarget}
              onChange={(e) => setDiseaseTarget(e.target.value)}
              placeholder="Optional target condition"
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs"
            />
          </div>

          <div className="grid grid-cols-2 gap-2">
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">
                Dose #
              </label>
              <input
                type="number"
                min="1"
                max="20"
                value={doseNumber}
                onChange={(e) => setDoseNumber(e.target.value)}
                className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">
                Dosage (mL)
              </label>
              <input
                type="number"
                step="0.1"
                min="0.1"
                value={dosageMl}
                onChange={(e) => setDosageMl(e.target.value)}
                placeholder="e.g. 2.0"
                className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs"
              />
            </div>
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">
              Administration Method
            </label>
            <select
              value={administrationMethod}
              onChange={(e) => setAdministrationMethod(e.target.value)}
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs bg-white"
            >
              <option value="">Select method (optional)</option>
              {ADMINISTRATION_METHOD_OPTIONS.map((m) => (
                <option key={m} value={m}>
                  {m}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">
              Batch Number (Optional)
            </label>
            <input
              type="text"
              value={batchNumber}
              onChange={(e) => setBatchNumber(e.target.value)}
              placeholder="e.g. LOT-2026-04"
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs"
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">
              Scheduled Date
            </label>
            <input
              type="date"
              value={scheduledDate}
              onChange={(e) => setScheduledDate(e.target.value)}
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs"
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">
              Vaccination / Administered Date {status === "completed" ? "*" : ""}
            </label>
            <input
              type="date"
              value={administeredDate}
              onChange={(e) => setAdministeredDate(e.target.value)}
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs"
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">
              Next Due Date
            </label>
            <input
              type="date"
              value={nextDueDate}
              onChange={(e) => setNextDueDate(e.target.value)}
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs"
            />
          </div>

          {mode === "create" && (
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">
                Or Interval Days (Optional)
              </label>
              <input
                type="number"
                min="1"
                max="1095"
                value={intervalDays}
                onChange={(e) => setIntervalDays(e.target.value)}
                placeholder="Computes next due if date blank"
                className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs"
              />
            </div>
          )}

          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">
              Administered By
            </label>
            <input
              type="text"
              value={administeredBy}
              onChange={(e) => setAdministeredBy(e.target.value)}
              placeholder="Personnel / Veterinarian name"
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs"
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">
              Location / Pen (Optional)
            </label>
            <select
              value={locationId}
              onChange={(e) => setLocationId(e.target.value)}
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs bg-white"
            >
              <option value="">Unassigned</option>
              {locations.map((loc) => (
                <option key={loc.id} value={loc.id}>
                  {loc.name} ({loc.location_code})
                </option>
              ))}
            </select>
          </div>
        </div>

        <div>
          <label className="block text-xs font-medium text-slate-700 mb-1">Notes</label>
          <textarea
            rows={2}
            value={notes}
            onChange={(e) => setNotes(e.target.value)}
            placeholder="Administration remarks or schedule approval notes..."
            className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs"
          />
        </div>

        {error && (
          <div className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700">
            {error}
          </div>
        )}

        <div className="flex justify-end gap-2 pt-2 border-t border-slate-100">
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
            className="px-4 py-2 rounded-lg bg-emerald-900 hover:bg-emerald-800 disabled:opacity-60 text-white text-xs font-medium"
          >
            {submitting
              ? "Saving..."
              : mode === "edit"
              ? "Save Changes"
              : "Save Vaccination Record"}
          </button>
        </div>
      </form>
    </Modal>
  );
}
