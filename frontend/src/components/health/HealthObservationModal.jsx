import { useEffect, useState } from "react";
import { Info } from "lucide-react";
import { extractApiError } from "../../api/client";
import { createHealthRecord, updateHealthRecord } from "../../api/healthService";
import {
  HEALTH_OUTCOME_OPTIONS,
  HEALTH_STATUS_OPTIONS,
  SEVERITY_OPTIONS,
} from "../../utils/formatters";
import Modal from "../common/Modal";

export default function HealthObservationModal({
  open,
  mode = "create",
  initialRecord = null,
  pigs = [],
  locations = [],
  userRole = "staff",
  currentUserName = "",
  onClose,
  onSuccess,
}) {
  const isClinicalPro = userRole === "admin" || userRole === "veterinarian";
  const isStaffOnly = userRole === "staff";

  const [pigId, setPigId] = useState("");
  const [locationId, setLocationId] = useState("");
  const [recordDate, setRecordDate] = useState("");
  const [eventType, setEventType] = useState("clinical_observation");
  const [healthStatusRecorded, setHealthStatusRecorded] = useState("under_observation");
  const [severity, setSeverity] = useState("");
  const [symptoms, setSymptoms] = useState("");
  const [suspectedCondition, setSuspectedCondition] = useState("");
  const [diagnosis, setDiagnosis] = useState("");
  const [bodyTemp, setBodyTemp] = useState("");
  const [observedWeight, setObservedWeight] = useState("");
  const [outcomeStatus, setOutcomeStatus] = useState("ongoing");
  const [quarantineApplied, setQuarantineApplied] = useState(false);
  const [quarantineReason, setQuarantineReason] = useState("");
  const [veterinarianName, setVeterinarianName] = useState("");
  const [recordedBy, setRecordedBy] = useState("");
  const [notes, setNotes] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!open) return;
    setError("");
    if (mode === "edit" && initialRecord) {
      setPigId(String(initialRecord.pig_id || ""));
      setLocationId(initialRecord.location_id ? String(initialRecord.location_id) : "");
      setRecordDate(initialRecord.record_date || "");
      setEventType(initialRecord.event_type || "clinical_observation");
      setHealthStatusRecorded(initialRecord.health_status_recorded || "");
      setSeverity(initialRecord.severity || "");
      setSymptoms(initialRecord.symptoms || "");
      setSuspectedCondition(initialRecord.suspected_condition || "");
      setDiagnosis(initialRecord.diagnosis || "");
      setBodyTemp(
        initialRecord.body_temperature_c != null ? String(initialRecord.body_temperature_c) : ""
      );
      setObservedWeight(
        initialRecord.observed_weight_kg != null ? String(initialRecord.observed_weight_kg) : ""
      );
      setOutcomeStatus(initialRecord.outcome_status || "ongoing");
      setQuarantineApplied(
        initialRecord.event_type === "quarantine" || initialRecord.outcome_status === "isolated"
      );
      setQuarantineReason(initialRecord.quarantine_reason || "");
      setVeterinarianName(initialRecord.veterinarian_name || "");
      setRecordedBy(initialRecord.recorded_by || currentUserName || "");
      setNotes(initialRecord.notes || "");
    } else {
      const today = new Date().toISOString().split("T")[0];
      setPigId(pigs[0]?.id ? String(pigs[0].id) : "");
      setLocationId("");
      setRecordDate(today);
      setEventType("clinical_observation");
      setHealthStatusRecorded("under_observation");
      setSeverity("");
      setSymptoms("");
      setSuspectedCondition("");
      setDiagnosis("");
      setBodyTemp("");
      setObservedWeight("");
      setOutcomeStatus("ongoing");
      setQuarantineApplied(false);
      setQuarantineReason("");
      setVeterinarianName(userRole === "veterinarian" ? currentUserName : "");
      setRecordedBy(currentUserName || "");
      setNotes("");
    }
  }, [open, mode, initialRecord, pigs, userRole, currentUserName]);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    if (!pigId) {
      setError("Please select a pig.");
      return;
    }
    if (!recordDate) {
      setError("Observation date is required.");
      return;
    }
    const todayStr = new Date().toISOString().split("T")[0];
    if (recordDate > todayStr) {
      setError("Observation date cannot be in the future.");
      return;
    }
    if (bodyTemp !== "") {
      const temp = Number(bodyTemp);
      if (Number.isNaN(temp) || temp < 30 || temp > 45) {
        setError("Manually measured body temperature must be between 30.0°C and 45.0°C.");
        return;
      }
    }
    if (observedWeight !== "") {
      const w = Number(observedWeight);
      if (Number.isNaN(w) || w <= 0 || w > 1000) {
        setError("Observed weight must be a positive number up to 1000 kg.");
        return;
      }
    }

    const basePayload = {
      location_id: locationId ? Number(locationId) : null,
      record_date: recordDate,
      event_type: eventType,
      health_status_recorded: healthStatusRecorded || null,
      severity: severity || null,
      symptoms: symptoms.trim() || null,
      suspected_condition: suspectedCondition.trim() || null,
      body_temperature_c: bodyTemp !== "" ? Number(bodyTemp) : null,
      observed_weight_kg: observedWeight !== "" ? Number(observedWeight) : null,
      outcome_status: outcomeStatus,
      quarantine_applied: !isStaffOnly && (quarantineApplied || eventType === "quarantine"),
      quarantine_reason: !isStaffOnly ? quarantineReason.trim() || null : null,
      recorded_by: recordedBy.trim() || null,
      notes: notes.trim() || null,
    };

    if (isClinicalPro) {
      basePayload.diagnosis = diagnosis.trim() || null;
      basePayload.veterinarian_name = veterinarianName.trim() || null;
    }

    setSubmitting(true);
    try {
      if (mode === "edit" && initialRecord) {
        await updateHealthRecord(initialRecord.id, basePayload);
      } else {
        await createHealthRecord({
          ...basePayload,
          pig_id: Number(pigId),
        });
      }
      onSuccess();
    } catch (err) {
      setError(extractApiError(err, "Unable to save health observation record."));
    } finally {
      setSubmitting(false);
    }
  };

  const allowedEventTypes = isStaffOnly
    ? [
        { value: "clinical_observation", label: "Clinical Observation" },
        { value: "weight_check", label: "Weight Check" },
      ]
    : [
        { value: "clinical_observation", label: "Clinical Observation" },
        { value: "quarantine", label: "Quarantine Placement" },
        { value: "weight_check", label: "Weight Check" },
        { value: "mortality", label: "Mortality" },
      ];

  const availableStatuses = HEALTH_STATUS_OPTIONS.filter((o) => o.value !== "sold");

  return (
    <Modal
      open={open}
      title={
        mode === "edit" && initialRecord
          ? `Edit Health Record #${initialRecord.id}`
          : "Add Health Observation / Quarantine Record"
      }
      subtitle="Distinguishes farm personnel observations from authorized veterinary diagnoses."
      onClose={onClose}
      maxWidth="max-w-3xl"
    >
      <form onSubmit={handleSubmit} className="space-y-4">
        <div className="rounded-lg bg-slate-50 border border-slate-200 px-3 py-2 text-[11px] text-slate-600 flex items-start gap-2">
          <Info className="w-4 h-4 text-emerald-700 shrink-0 mt-0.5" />
          <span>
            Record observed symptoms and suspected conditions cleanly. Clinical diagnoses and quarantine
            decisions require an authorized veterinarian or administrator; the system never diagnoses automatically.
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
                  {p.pig_code} {p.name_or_tag ? `(${p.name_or_tag})` : ""} — [{p.health_status}]
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">
              Observation Date *
            </label>
            <input
              type="date"
              value={recordDate}
              onChange={(e) => setRecordDate(e.target.value)}
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs"
              required
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">
              Record Type
            </label>
            <select
              value={eventType}
              onChange={(e) => {
                const val = e.target.value;
                setEventType(val);
                if (val === "quarantine") {
                  setQuarantineApplied(true);
                  setHealthStatusRecorded("quarantined");
                  setOutcomeStatus("isolated");
                }
              }}
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs bg-white"
            >
              {allowedEventTypes.map((t) => (
                <option key={t.value} value={t.value}>
                  {t.label}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">
              Health Status
            </label>
            <select
              value={healthStatusRecorded}
              onChange={(e) => setHealthStatusRecorded(e.target.value)}
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs bg-white"
            >
              <option value="">Keep current pig status</option>
              {availableStatuses.map((s) => (
                <option key={s.value} value={s.value}>
                  {s.label}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">
              Severity (Optional)
            </label>
            <select
              value={severity}
              onChange={(e) => setSeverity(e.target.value)}
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs bg-white"
            >
              <option value="">Not specified</option>
              {SEVERITY_OPTIONS.map((s) => (
                <option key={s.value} value={s.value}>
                  {s.label}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">
              Case Outcome Status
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

          <div className="sm:col-span-2">
            <label className="block text-xs font-medium text-slate-700 mb-1">
              Symptoms / Farm Observations
            </label>
            <textarea
              rows={2}
              value={symptoms}
              onChange={(e) => setSymptoms(e.target.value)}
              placeholder="Observed appetite, coughing, lameness, lethargy, feed intake..."
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs"
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">
              Suspected Condition (Farmer Observation)
            </label>
            <input
              type="text"
              value={suspectedCondition}
              onChange={(e) => setSuspectedCondition(e.target.value)}
              placeholder="Preliminary observation only"
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs"
            />
          </div>

          {isClinicalPro ? (
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">
                Veterinary Diagnosis (Authorized Professional)
              </label>
              <input
                type="text"
                value={diagnosis}
                onChange={(e) => setDiagnosis(e.target.value)}
                placeholder="Confirmed clinical diagnosis"
                className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs"
              />
            </div>
          ) : (
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">
                Veterinary Diagnosis
              </label>
              <input
                type="text"
                disabled
                value="Restricted to Veterinarian / Admin"
                className="w-full px-3 py-2 rounded-lg border border-slate-200 bg-slate-100 text-xs text-slate-500"
              />
            </div>
          )}

          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">
              Manual Body Temperature (°C)
            </label>
            <input
              type="number"
              step="0.1"
              min="30"
              max="45"
              value={bodyTemp}
              onChange={(e) => setBodyTemp(e.target.value)}
              placeholder="Thermometer reading (30–45°C)"
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs"
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">
              Observed Weight (kg)
            </label>
            <input
              type="number"
              step="0.1"
              min="0.1"
              value={observedWeight}
              onChange={(e) => setObservedWeight(e.target.value)}
              placeholder="Scale weight (optional)"
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs"
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">
              Recorded By
            </label>
            <input
              type="text"
              value={recordedBy}
              onChange={(e) => setRecordedBy(e.target.value)}
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs"
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">
              Pen / Location (Optional)
            </label>
            <select
              value={locationId}
              onChange={(e) => setLocationId(e.target.value)}
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs bg-white"
            >
              <option value="">Keep current location</option>
              {locations.map((loc) => (
                <option key={loc.id} value={loc.id}>
                  {loc.name} ({loc.location_code})
                </option>
              ))}
            </select>
          </div>
        </div>

        {!isStaffOnly && (
          <div className="rounded-lg border border-rose-200 bg-rose-50/50 p-3 space-y-2">
            <label className="flex items-center gap-2 text-xs font-medium text-rose-900">
              <input
                type="checkbox"
                checked={quarantineApplied}
                onChange={(e) => {
                  const checked = e.target.checked;
                  setQuarantineApplied(checked);
                  if (checked) {
                    setHealthStatusRecorded("quarantined");
                    setOutcomeStatus("isolated");
                  }
                }}
              />
              Place Pig Under Quarantine Isolation
            </label>
            {quarantineApplied && (
              <input
                type="text"
                value={quarantineReason}
                onChange={(e) => setQuarantineReason(e.target.value)}
                placeholder="Quarantine reason / isolation instructions..."
                className="w-full px-3 py-1.5 rounded-lg border border-rose-200 bg-white text-xs"
              />
            )}
          </div>
        )}

        {isClinicalPro && (
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">
              Reviewing Veterinarian Name
            </label>
            <input
              type="text"
              value={veterinarianName}
              onChange={(e) => setVeterinarianName(e.target.value)}
              placeholder="Dr. ..."
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs"
            />
          </div>
        )}

        <div>
          <label className="block text-xs font-medium text-slate-700 mb-1">
            Additional Notes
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
            {submitting ? "Saving..." : mode === "edit" ? "Update Record" : "Save Health Record"}
          </button>
        </div>
      </form>
    </Modal>
  );
}
