import { useEffect, useMemo, useState } from "react";
import { Info } from "lucide-react";
import { extractApiError } from "../../api/client";
import { createHealthRecord, updateHealthRecord } from "../../api/healthService";
import { HEALTH_OUTCOME_OPTIONS } from "../../utils/formatters";
import Modal from "../common/Modal";

export default function TreatmentFormModal({
  open,
  mode = "create",
  initialRecord = null,
  preselectedPigId = "",
  preselectedHealthRecordId = "",
  pigs = [],
  observationRecords = [],
  currentUserName = "",
  onClose,
  onSuccess,
}) {
  const [pigId, setPigId] = useState("");
  const [relatedHealthId, setRelatedHealthId] = useState("");
  const [medicationName, setMedicationName] = useState("");
  const [treatmentGiven, setTreatmentGiven] = useState("");
  const [dosage, setDosage] = useState("");
  const [withdrawalDays, setWithdrawalDays] = useState("0");
  const [startDate, setStartDate] = useState("");
  const [endDate, setEndDate] = useState("");
  const [outcomeStatus, setOutcomeStatus] = useState("ongoing");
  const [diagnosis, setDiagnosis] = useState("");
  const [prescribedBy, setPrescribedBy] = useState("");
  const [administeredBy, setAdministeredBy] = useState("");
  const [notes, setNotes] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!open) return;
    setError("");
    if (mode === "edit" && initialRecord) {
      setPigId(String(initialRecord.pig_id || ""));
      setRelatedHealthId(
        initialRecord.related_health_record_id ? String(initialRecord.related_health_record_id) : ""
      );
      setMedicationName(initialRecord.medication_name || "");
      setTreatmentGiven(initialRecord.treatment_given || "");
      setDosage(initialRecord.dosage || "");
      setWithdrawalDays(String(initialRecord.withdrawal_days ?? 0));
      setStartDate(initialRecord.record_date || "");
      setEndDate(initialRecord.treatment_end_date || "");
      setOutcomeStatus(initialRecord.outcome_status || "ongoing");
      setDiagnosis(initialRecord.diagnosis || "");
      setPrescribedBy(initialRecord.veterinarian_name || "");
      setAdministeredBy(initialRecord.administered_by || "");
      setNotes(initialRecord.notes || "");
    } else {
      const today = new Date().toISOString().split("T")[0];
      setPigId(preselectedPigId ? String(preselectedPigId) : pigs[0]?.id ? String(pigs[0].id) : "");
      setRelatedHealthId(preselectedHealthRecordId ? String(preselectedHealthRecordId) : "");
      setMedicationName("");
      setTreatmentGiven("");
      setDosage("");
      setWithdrawalDays("0");
      setStartDate(today);
      setEndDate("");
      setOutcomeStatus("ongoing");
      setDiagnosis("");
      setPrescribedBy(currentUserName || "");
      setAdministeredBy(currentUserName || "");
      setNotes("");
    }
  }, [open, mode, initialRecord, preselectedPigId, preselectedHealthRecordId, pigs, currentUserName]);

  const pigObservations = useMemo(
    () =>
      observationRecords.filter(
        (rec) => String(rec.pig_id) === String(pigId) && rec.id !== initialRecord?.id
      ),
    [observationRecords, pigId, initialRecord]
  );

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");

    if (!pigId) {
      setError("Please select a pig.");
      return;
    }
    if (!medicationName.trim() && !treatmentGiven.trim()) {
      setError("Enter a treatment or medication name prescribed by an authorized professional.");
      return;
    }
    if (!startDate) {
      setError("Treatment start date is required.");
      return;
    }
    const todayStr = new Date().toISOString().split("T")[0];
    if (startDate > todayStr) {
      setError("Start date cannot be in the future.");
      return;
    }
    if (endDate && endDate < startDate) {
      setError("Treatment end date cannot be earlier than start date.");
      return;
    }
    const wDays = Number(withdrawalDays || 0);
    if (!Number.isInteger(wDays) || wDays < 0 || wDays > 365) {
      setError("Withdrawal period must be a whole number between 0 and 365 days.");
      return;
    }

    const payload = {
      related_health_record_id: relatedHealthId ? Number(relatedHealthId) : null,
      record_date: startDate,
      event_type: "treatment",
      medication_name: medicationName.trim() || null,
      treatment_given: treatmentGiven.trim() || null,
      dosage: dosage.trim() || null,
      withdrawal_days: wDays,
      treatment_end_date: endDate || null,
      outcome_status: outcomeStatus,
      health_status_recorded:
        outcomeStatus === "recovered"
          ? "healthy"
          : outcomeStatus === "isolated"
          ? "quarantined"
          : outcomeStatus === "deceased"
          ? "deceased"
          : "under_treatment",
      diagnosis: diagnosis.trim() || null,
      veterinarian_name: prescribedBy.trim() || null,
      administered_by: administeredBy.trim() || null,
      notes: notes.trim() || null,
    };

    setSubmitting(true);
    try {
      if (mode === "edit" && initialRecord) {
        await updateHealthRecord(initialRecord.id, payload);
      } else {
        await createHealthRecord({
          ...payload,
          pig_id: Number(pigId),
        });
      }
      onSuccess();
    } catch (err) {
      setError(extractApiError(err, "Unable to save treatment record."));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <Modal
      open={open}
      title={
        mode === "edit" && initialRecord
          ? `Edit Treatment Record #${initialRecord.id}`
          : "Record Prescribed Treatment"
      }
      subtitle="Authorized veterinary treatment log linked to pig and clinical observation history."
      onClose={onClose}
      maxWidth="max-w-3xl"
    >
      <form onSubmit={handleSubmit} className="space-y-4">
        <div className="rounded-lg bg-slate-50 border border-slate-200 px-3 py-2 text-[11px] text-slate-600 flex items-start gap-2">
          <Info className="w-4 h-4 text-emerald-700 shrink-0 mt-0.5" />
          <span>
            Record only medications and dosages prescribed by an authorized veterinarian. This portal does
            not recommend treatments or generate automated prescriptions.
          </span>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">
              Pig Selection *
            </label>
            <select
              value={pigId}
              onChange={(e) => {
                setPigId(e.target.value);
                setRelatedHealthId("");
              }}
              disabled={mode === "edit"}
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs bg-white disabled:bg-slate-100"
              required
            >
              <option value="">Select pig...</option>
              {pigs.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.pig_code} {p.name_or_tag ? `(${p.name_or_tag})` : ""} — [{p.health_status}]
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">
              Related Health Observation (Optional)
            </label>
            <select
              value={relatedHealthId}
              onChange={(e) => setRelatedHealthId(e.target.value)}
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs bg-white"
            >
              <option value="">None / Standalone treatment</option>
              {pigObservations.map((obs) => (
                <option key={obs.id} value={obs.id}>
                  #{obs.id} ({obs.record_date}) — {obs.symptoms || obs.suspected_condition || obs.event_type}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">
              Treatment / Medication Name *
            </label>
            <input
              type="text"
              value={medicationName}
              onChange={(e) => setMedicationName(e.target.value)}
              placeholder="Prescribed medication name"
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs"
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">
              Dosage (Veterinary Prescribed)
            </label>
            <input
              type="text"
              value={dosage}
              onChange={(e) => setDosage(e.target.value)}
              placeholder="Entered as prescribed"
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs"
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">
              Treatment Procedure / Protocol
            </label>
            <input
              type="text"
              value={treatmentGiven}
              onChange={(e) => setTreatmentGiven(e.target.value)}
              placeholder="Supportive care or procedure summary"
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs"
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">
              Veterinary Diagnosis
            </label>
            <input
              type="text"
              value={diagnosis}
              onChange={(e) => setDiagnosis(e.target.value)}
              placeholder="Clinical diagnosis (if confirmed)"
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs"
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">
              Start Date *
            </label>
            <input
              type="date"
              value={startDate}
              onChange={(e) => setStartDate(e.target.value)}
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs"
              required
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">
              End Date (Optional)
            </label>
            <input
              type="date"
              value={endDate}
              onChange={(e) => setEndDate(e.target.value)}
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs"
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">
              Treatment Status *
            </label>
            <select
              value={outcomeStatus}
              onChange={(e) => setOutcomeStatus(e.target.value)}
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs bg-white"
            >
              {HEALTH_OUTCOME_OPTIONS.map((o) => (
                <option key={o.value} value={o.value}>
                  {o.label}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">
              Withdrawal Period (Days)
            </label>
            <input
              type="number"
              min="0"
              max="365"
              value={withdrawalDays}
              onChange={(e) => setWithdrawalDays(e.target.value)}
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs"
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">
              Prescribed By (Veterinarian)
            </label>
            <input
              type="text"
              value={prescribedBy}
              onChange={(e) => setPrescribedBy(e.target.value)}
              placeholder="Veterinarian name"
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs"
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
              placeholder="Staff / Vet who administered dose"
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs"
            />
          </div>
        </div>

        <div>
          <label className="block text-xs font-medium text-slate-700 mb-1">
            Treatment Notes
          </label>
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
            {submitting ? "Saving..." : mode === "edit" ? "Update Treatment" : "Save Treatment Record"}
          </button>
        </div>
      </form>
    </Modal>
  );
}
