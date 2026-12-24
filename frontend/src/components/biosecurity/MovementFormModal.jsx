import { useEffect, useState } from "react";
import { createAnimalMovement } from "../../api/biosecurityService";
import { extractApiError } from "../../api/client";
import Modal from "../common/Modal";

export default function MovementFormModal({
  open,
  pigs = [],
  locations = [],
  currentUserName = "",
  onClose,
  onSuccess,
}) {
  const [pigId, setPigId] = useState("");
  const [sourceLocationId, setSourceLocationId] = useState("");
  const [destLocationId, setDestLocationId] = useState("");
  const [reason, setReason] = useState("");
  const [approvedBy, setApprovedBy] = useState("");
  const [notes, setNotes] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!open) return;
    setError("");
    const firstPig = pigs[0];
    setPigId(firstPig ? String(firstPig.id) : "");
    setSourceLocationId(firstPig?.current_location_id ? String(firstPig.current_location_id) : "");
    setDestLocationId("");
    setReason("");
    setApprovedBy(currentUserName || "");
    setNotes("");
  }, [open, pigs, currentUserName]);

  const handlePigChange = (val) => {
    setPigId(val);
    const found = pigs.find((p) => String(p.id) === String(val));
    setSourceLocationId(found?.current_location_id ? String(found.current_location_id) : "");
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    if (!pigId) {
      setError("Please select a pig.");
      return;
    }
    if (!destLocationId) {
      setError("Please select a destination location.");
      return;
    }
    if (sourceLocationId && sourceLocationId === destLocationId) {
      setError("Source and destination locations cannot be the same.");
      return;
    }
    if (!reason.trim() || reason.trim().length < 2) {
      setError("Enter a reason for the movement.");
      return;
    }

    setSubmitting(true);
    try {
      await createAnimalMovement({
        pig_id: Number(pigId),
        source_location_id: sourceLocationId ? Number(sourceLocationId) : null,
        destination_location_id: Number(destLocationId),
        reason: reason.trim(),
        approved_by: approvedBy.trim() || null,
        recorded_by: currentUserName || null,
        notes: notes.trim() || null,
      });
      onSuccess();
    } catch (err) {
      setError(extractApiError(err, "Unable to record animal movement."));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <Modal
      open={open}
      title="Record Animal Movement"
      subtitle="Transactionally logs pen-to-pen movement history and updates the pig's current location."
      onClose={onClose}
      maxWidth="max-w-lg"
    >
      <form onSubmit={handleSubmit} className="space-y-4">
        <div>
          <label className="block text-xs font-medium text-slate-700 mb-1">Pig *</label>
          <select
            value={pigId}
            onChange={(e) => handlePigChange(e.target.value)}
            className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs bg-white"
            required
          >
            <option value="">Select pig...</option>
            {pigs.map((p) => (
              <option key={p.id} value={p.id}>
                {p.pig_code} {p.name_or_tag ? `(${p.name_or_tag})` : ""}
              </option>
            ))}
          </select>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">
              Source Location
            </label>
            <select
              value={sourceLocationId}
              onChange={(e) => setSourceLocationId(e.target.value)}
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs bg-white"
            >
              <option value="">Unassigned / Arrival</option>
              {locations.map((l) => (
                <option key={l.id} value={l.id}>
                  {l.name} ({l.location_code})
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">
              Destination Location *
            </label>
            <select
              value={destLocationId}
              onChange={(e) => setDestLocationId(e.target.value)}
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs bg-white"
              required
            >
              <option value="">Select destination...</option>
              {locations
                .filter((l) => l.status !== "inactive")
                .map((l) => (
                  <option key={l.id} value={l.id}>
                    {l.name} ({l.location_code})
                  </option>
                ))}
            </select>
          </div>
        </div>

        <div>
          <label className="block text-xs font-medium text-slate-700 mb-1">
            Reason for Movement *
          </label>
          <input
            type="text"
            value={reason}
            onChange={(e) => setReason(e.target.value)}
            placeholder="e.g. Moving gilt to farrowing crate / quarantine isolation"
            className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs"
            required
          />
        </div>

        <div>
          <label className="block text-xs font-medium text-slate-700 mb-1">Approved By</label>
          <input
            type="text"
            value={approvedBy}
            onChange={(e) => setApprovedBy(e.target.value)}
            className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs"
          />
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
            {submitting ? "Moving..." : "Record Movement"}
          </button>
        </div>
      </form>
    </Modal>
  );
}
