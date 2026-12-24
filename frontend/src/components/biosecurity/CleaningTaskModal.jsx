import { useEffect, useState } from "react";
import { createCleaningTask } from "../../api/biosecurityService";
import { extractApiError } from "../../api/client";
import { CLEANING_STATUS_OPTIONS } from "../../utils/formatters";
import Modal from "../common/Modal";

export default function CleaningTaskModal({
  open,
  locations = [],
  currentUserName = "",
  onClose,
  onSuccess,
}) {
  const [locationId, setLocationId] = useState("");
  const [activity, setActivity] = useState("");
  const [scheduledDate, setScheduledDate] = useState("");
  const [responsible, setResponsible] = useState("");
  const [status, setStatus] = useState("pending");
  const [disinfectant, setDisinfectant] = useState("");
  const [notes, setNotes] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!open) return;
    setError("");
    setLocationId(locations[0]?.id ? String(locations[0].id) : "");
    setActivity("");
    setScheduledDate(new Date().toISOString().split("T")[0]);
    setResponsible(currentUserName || "");
    setStatus("pending");
    setDisinfectant("");
    setNotes("");
  }, [open, locations, currentUserName]);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    if (!locationId) {
      setError("Select a farm location.");
      return;
    }
    if (!activity.trim() || activity.trim().length < 2) {
      setError("Enter the cleaning or disinfection activity.");
      return;
    }
    if (!scheduledDate) {
      setError("Scheduled date is required.");
      return;
    }

    setSubmitting(true);
    try {
      await createCleaningTask({
        location_id: Number(locationId),
        cleaning_activity: activity.trim(),
        scheduled_date: scheduledDate,
        responsible_person: responsible.trim() || null,
        status,
        disinfectant_name: disinfectant.trim() || null,
        notes: notes.trim() || null,
      });
      onSuccess();
    } catch (err) {
      setError(extractApiError(err, "Unable to schedule cleaning task."));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <Modal
      open={open}
      title="Schedule Cleaning & Disinfection Task"
      subtitle="Log routine sanitation schedules and record disinfectant used without automated chemical recommendations."
      onClose={onClose}
      maxWidth="max-w-lg"
    >
      <form onSubmit={handleSubmit} className="space-y-4">
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">
              Farm Location *
            </label>
            <select
              value={locationId}
              onChange={(e) => setLocationId(e.target.value)}
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs bg-white"
              required
            >
              <option value="">Select location...</option>
              {locations.map((l) => (
                <option key={l.id} value={l.id}>
                  {l.name} ({l.location_code})
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">
              Scheduled Date *
            </label>
            <input
              type="date"
              value={scheduledDate}
              onChange={(e) => setScheduledDate(e.target.value)}
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs"
              required
            />
          </div>

          <div className="sm:col-span-2">
            <label className="block text-xs font-medium text-slate-700 mb-1">
              Cleaning Activity *
            </label>
            <input
              type="text"
              value={activity}
              onChange={(e) => setActivity(e.target.value)}
              placeholder="e.g. Pen pressure wash & footbath refill"
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs"
              required
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">
              Responsible Person
            </label>
            <input
              type="text"
              value={responsible}
              onChange={(e) => setResponsible(e.target.value)}
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs"
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">
              Status
            </label>
            <select
              value={status}
              onChange={(e) => setStatus(e.target.value)}
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs bg-white"
            >
              {CLEANING_STATUS_OPTIONS.filter((s) => s.value !== "overdue").map((s) => (
                <option key={s.value} value={s.value}>
                  {s.label}
                </option>
              ))}
            </select>
          </div>

          <div className="sm:col-span-2">
            <label className="block text-xs font-medium text-slate-700 mb-1">
              Disinfectant Name (If Recorded)
            </label>
            <input
              type="text"
              value={disinfectant}
              onChange={(e) => setDisinfectant(e.target.value)}
              placeholder="Entered per farm sanitation protocol"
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
            {submitting ? "Saving..." : "Schedule Task"}
          </button>
        </div>
      </form>
    </Modal>
  );
}
