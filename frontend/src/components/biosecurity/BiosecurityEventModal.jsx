import { useEffect, useState } from "react";
import { createBiosecurityEvent, updateBiosecurityEvent } from "../../api/biosecurityService";
import { extractApiError } from "../../api/client";
import {
  BIOSECURITY_CATEGORY_OPTIONS,
  BIOSECURITY_SEVERITY_OPTIONS,
  RESOLUTION_STATUS_OPTIONS,
} from "../../utils/formatters";
import Modal from "../common/Modal";

export default function BiosecurityEventModal({
  open,
  mode = "create",
  initialEvent = null,
  locations = [],
  pigs = [],
  currentUserName = "",
  onClose,
  onSuccess,
}) {
  const [category, setCategory] = useState("hygiene_violation");
  const [severity, setSeverity] = useState("medium");
  const [locationId, setLocationId] = useState("");
  const [pigId, setPigId] = useState("");
  const [description, setDescription] = useState("");
  const [immediateAction, setImmediateAction] = useState("");
  const [reportedBy, setReportedBy] = useState("");
  const [assignedTo, setAssignedTo] = useState("");
  const [resolutionStatus, setResolutionStatus] = useState("open");
  const [followUpNotes, setFollowUpNotes] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!open) return;
    setError("");
    if (mode === "edit" && initialEvent) {
      setCategory(initialEvent.event_category || "other");
      setSeverity(initialEvent.severity || "medium");
      setLocationId(initialEvent.location_id ? String(initialEvent.location_id) : "");
      setPigId(initialEvent.pig_id ? String(initialEvent.pig_id) : "");
      setDescription(initialEvent.description || "");
      setImmediateAction(initialEvent.corrective_action || "");
      setReportedBy(initialEvent.reported_by || "");
      setAssignedTo(initialEvent.assigned_to || "");
      setResolutionStatus(initialEvent.resolution_status || "open");
      setFollowUpNotes(initialEvent.follow_up_notes || "");
    } else {
      setCategory("hygiene_violation");
      setSeverity("medium");
      setLocationId("");
      setPigId("");
      setDescription("");
      setImmediateAction("");
      setReportedBy(currentUserName || "");
      setAssignedTo("");
      setResolutionStatus("open");
      setFollowUpNotes("");
    }
  }, [open, mode, initialEvent, currentUserName]);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    if (!description.trim() || description.trim().length < 3) {
      setError("Provide a clear event description (minimum 3 characters).");
      return;
    }

    const payload = {
      event_category: category,
      severity,
      location_id: locationId ? Number(locationId) : null,
      pig_id: pigId ? Number(pigId) : null,
      description: description.trim(),
      corrective_action: immediateAction.trim() || null,
      reported_by: reportedBy.trim() || null,
      assigned_to: assignedTo.trim() || null,
      resolution_status: resolutionStatus,
      resolved: resolutionStatus === "resolved" || resolutionStatus === "closed",
      follow_up_notes: followUpNotes.trim() || null,
    };

    setSubmitting(true);
    try {
      if (mode === "edit" && initialEvent) {
        await updateBiosecurityEvent(initialEvent.id, payload);
      } else {
        await createBiosecurityEvent(payload);
      }
      onSuccess();
    } catch (err) {
      setError(extractApiError(err, "Unable to save biosecurity event."));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <Modal
      open={open}
      title={
        mode === "edit" && initialEvent
          ? `Edit Biosecurity Event #${initialEvent.id}`
          : "Log Biosecurity Event / Incident"
      }
      subtitle="Record incidents, assign responsibility, and track corrective actions without automated diagnosis."
      onClose={onClose}
      maxWidth="max-w-2xl"
    >
      <form onSubmit={handleSubmit} className="space-y-4">
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">
              Event Category *
            </label>
            <select
              value={category}
              onChange={(e) => setCategory(e.target.value)}
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs bg-white"
            >
              {BIOSECURITY_CATEGORY_OPTIONS.map((c) => (
                <option key={c.value} value={c.value}>
                  {c.label}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">
              Severity *
            </label>
            <select
              value={severity}
              onChange={(e) => setSeverity(e.target.value)}
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs bg-white"
            >
              {BIOSECURITY_SEVERITY_OPTIONS.map((s) => (
                <option key={s.value} value={s.value}>
                  {s.label}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">Location</label>
            <select
              value={locationId}
              onChange={(e) => setLocationId(e.target.value)}
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs bg-white"
            >
              <option value="">Farm-wide / Unspecified</option>
              {locations.map((l) => (
                <option key={l.id} value={l.id}>
                  {l.name} ({l.location_code})
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">
              Related Pig (Optional)
            </label>
            <select
              value={pigId}
              onChange={(e) => setPigId(e.target.value)}
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs bg-white"
            >
              <option value="">None</option>
              {pigs.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.pig_code} {p.name_or_tag ? `(${p.name_or_tag})` : ""}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">Reported By</label>
            <input
              type="text"
              value={reportedBy}
              onChange={(e) => setReportedBy(e.target.value)}
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs"
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">
              Assigned Person
            </label>
            <input
              type="text"
              value={assignedTo}
              onChange={(e) => setAssignedTo(e.target.value)}
              placeholder="Staff / Manager responsible"
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs"
            />
          </div>

          {mode === "edit" && (
            <div className="sm:col-span-2">
              <label className="block text-xs font-medium text-slate-700 mb-1">
                Resolution Status
              </label>
              <select
                value={resolutionStatus}
                onChange={(e) => setResolutionStatus(e.target.value)}
                className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs bg-white"
              >
                {RESOLUTION_STATUS_OPTIONS.map((r) => (
                  <option key={r.value} value={r.value}>
                    {r.label}
                  </option>
                ))}
              </select>
            </div>
          )}
        </div>

        <div>
          <label className="block text-xs font-medium text-slate-700 mb-1">
            Incident / Event Description *
          </label>
          <textarea
            rows={2}
            value={description}
            onChange={(e) => setDescription(e.target.value)}
            placeholder="Describe what was observed..."
            className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs"
            required
          />
        </div>

        <div>
          <label className="block text-xs font-medium text-slate-700 mb-1">
            Immediate Action Taken
          </label>
          <textarea
            rows={2}
            value={immediateAction}
            onChange={(e) => setImmediateAction(e.target.value)}
            className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs"
          />
        </div>

        <div>
          <label className="block text-xs font-medium text-slate-700 mb-1">
            Follow-up Notes
          </label>
          <textarea
            rows={2}
            value={followUpNotes}
            onChange={(e) => setFollowUpNotes(e.target.value)}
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
            {submitting ? "Saving..." : mode === "edit" ? "Update Event" : "Log Event"}
          </button>
        </div>
      </form>
    </Modal>
  );
}
