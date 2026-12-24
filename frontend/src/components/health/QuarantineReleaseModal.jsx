import { useEffect, useState } from "react";
import { extractApiError } from "../../api/client";
import { releaseQuarantine } from "../../api/healthService";
import Modal from "../common/Modal";

export default function QuarantineReleaseModal({ open, item, onClose, onSuccess }) {
  const [releaseDate, setReleaseDate] = useState("");
  const [newStatus, setNewStatus] = useState("healthy");
  const [notes, setNotes] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!open || !item) return;
    setError("");
    setReleaseDate(new Date().toISOString().split("T")[0]);
    setNewStatus("healthy");
    setNotes("");
  }, [open, item]);

  if (!item) return null;

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    const todayStr = new Date().toISOString().split("T")[0];
    if (!releaseDate) {
      setError("Release date is required.");
      return;
    }
    if (releaseDate > todayStr) {
      setError("Release date cannot be in the future.");
      return;
    }

    setSubmitting(true);
    try {
      await releaseQuarantine(item.pig_id, {
        release_date: releaseDate,
        new_health_status: newStatus,
        notes: notes.trim() || null,
      });
      onSuccess();
    } catch (err) {
      setError(extractApiError(err, "Unable to release pig from quarantine."));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <Modal
      open={open}
      title={`Release Quarantine · ${item.pig_code}`}
      subtitle="Explicit veterinary/admin clearance required before updating quarantine status."
      onClose={onClose}
      maxWidth="max-w-md"
    >
      <form onSubmit={handleSubmit} className="space-y-4">
        <div className="rounded-lg bg-slate-50 border border-slate-200 p-3 text-xs space-y-1">
          <p>
            <strong>Pig:</strong> {item.pig_code} {item.pig_name ? `(${item.pig_name})` : ""}
          </p>
          <p>
            <strong>Started:</strong> {item.quarantine_start_date || "—"}
          </p>
          <p>
            <strong>Reason:</strong> {item.quarantine_reason || "Clinical isolation"}
          </p>
        </div>

        <div>
          <label className="block text-xs font-medium text-slate-700 mb-1">
            Release Date *
          </label>
          <input
            type="date"
            value={releaseDate}
            onChange={(e) => setReleaseDate(e.target.value)}
            className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs"
            required
          />
        </div>

        <div>
          <label className="block text-xs font-medium text-slate-700 mb-1">
            Post-Quarantine Health Status *
          </label>
          <select
            value={newStatus}
            onChange={(e) => setNewStatus(e.target.value)}
            className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs bg-white"
          >
            <option value="healthy">Healthy (Cleared)</option>
            <option value="under_observation">Under Observation</option>
            <option value="under_treatment">Under Treatment</option>
          </select>
        </div>

        <div>
          <label className="block text-xs font-medium text-slate-700 mb-1">
            Clearance Notes
          </label>
          <textarea
            rows={2}
            value={notes}
            onChange={(e) => setNotes(e.target.value)}
            placeholder="Veterinary clearance remarks..."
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
            {submitting ? "Releasing..." : "Confirm Release"}
          </button>
        </div>
      </form>
    </Modal>
  );
}
