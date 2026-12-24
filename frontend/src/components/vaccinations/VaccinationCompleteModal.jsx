import { useEffect, useState } from "react";
import { extractApiError } from "../../api/client";
import { completeVaccination } from "../../api/vaccinationService";
import { ADMINISTRATION_METHOD_OPTIONS } from "../../utils/formatters";
import Modal from "../common/Modal";

export default function VaccinationCompleteModal({
  open,
  record,
  currentUserName = "",
  onClose,
  onSuccess,
}) {
  const [administeredDate, setAdministeredDate] = useState("");
  const [administeredBy, setAdministeredBy] = useState("");
  const [administrationMethod, setAdministrationMethod] = useState("");
  const [batchNumber, setBatchNumber] = useState("");
  const [dosageMl, setDosageMl] = useState("");
  const [nextDueDate, setNextDueDate] = useState("");
  const [notes, setNotes] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!open || !record) return;
    const today = new Date().toISOString().split("T")[0];
    setError("");
    setAdministeredDate(today);
    setAdministeredBy(record.administered_by || currentUserName || "");
    setAdministrationMethod(record.administration_method || "");
    setBatchNumber(record.batch_number || "");
    setDosageMl(record.dosage_ml != null ? String(record.dosage_ml) : "");
    setNextDueDate(record.next_due_date || "");
    setNotes(record.notes || "");
  }, [open, record, currentUserName]);

  if (!record) return null;

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    const todayStr = new Date().toISOString().split("T")[0];
    if (!administeredDate) {
      setError("Administered date is required.");
      return;
    }
    if (administeredDate > todayStr) {
      setError("Administered date cannot be in the future.");
      return;
    }
    if (nextDueDate && nextDueDate < administeredDate) {
      setError("Next due date cannot be earlier than administered date.");
      return;
    }
    if (dosageMl !== "") {
      const d = Number(dosageMl);
      if (Number.isNaN(d) || d <= 0 || d > 500) {
        setError("Dosage (mL) must be positive and up to 500.");
        return;
      }
    }

    setSubmitting(true);
    try {
      await completeVaccination(record.id, {
        administered_date: administeredDate,
        administered_by: administeredBy.trim() || null,
        administration_method: administrationMethod.trim() || null,
        batch_number: batchNumber.trim() || null,
        dosage_ml: dosageMl !== "" ? Number(dosageMl) : null,
        next_due_date: nextDueDate || null,
        notes: notes.trim() || null,
      });
      onSuccess();
    } catch (err) {
      setError(extractApiError(err, "Failed to mark vaccination completed."));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <Modal
      open={open}
      title={`Complete Vaccination #${record.id}`}
      subtitle={`${record.pig_code || `Pig #${record.pig_id}`} · ${record.vaccine_name}`}
      onClose={onClose}
      maxWidth="max-w-lg"
    >
      <form onSubmit={handleSubmit} className="space-y-4">
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">
              Administered Date *
            </label>
            <input
              type="date"
              value={administeredDate}
              onChange={(e) => setAdministeredDate(e.target.value)}
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs"
              required
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">
              Administered By
            </label>
            <input
              type="text"
              value={administeredBy}
              onChange={(e) => setAdministeredBy(e.target.value)}
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs"
            />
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
              <option value="">Select method</option>
              {ADMINISTRATION_METHOD_OPTIONS.map((m) => (
                <option key={m} value={m}>
                  {m}
                </option>
              ))}
            </select>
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
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">
              Batch Number
            </label>
            <input
              type="text"
              value={batchNumber}
              onChange={(e) => setBatchNumber(e.target.value)}
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">
              Next Due Date (Optional)
            </label>
            <input
              type="date"
              value={nextDueDate}
              onChange={(e) => setNextDueDate(e.target.value)}
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs"
            />
          </div>
        </div>

        <div>
          <label className="block text-xs font-medium text-slate-700 mb-1">Notes</label>
          <textarea
            rows={2}
            value={notes}
            onChange={(e) => setNotes(e.target.value)}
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
            {submitting ? "Completing..." : "Mark Completed"}
          </button>
        </div>
      </form>
    </Modal>
  );
}
