import { useEffect, useState } from "react";
import { startQuarantine } from "../../api/biosecurityService";
import { extractApiError } from "../../api/client";
import Modal from "../common/Modal";

export default function QuarantineStartModal({
  open,
  pigs = [],
  locations = [],
  currentUserName = "",
  onClose,
  onSuccess,
}) {
  const [pigId, setPigId] = useState("");
  const [locationId, setLocationId] = useState("");
  const [startDate, setStartDate] = useState("");
  const [reason, setReason] = useState("");
  const [responsible, setResponsible] = useState("");
  const [observations, setObservations] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!open) return;
    setError("");
    const eligible = pigs.filter((p) => p.health_status !== "quarantined");
    setPigId(eligible[0]?.id ? String(eligible[0].id) : "");
    const qLoc = locations.find((l) => l.zone_type === "quarantine");
    setLocationId(qLoc ? String(qLoc.id) : "");
    setStartDate(new Date().toISOString().split("T")[0]);
    setReason("");
    setResponsible(currentUserName || "");
    setObservations("");
  }, [open, pigs, locations, currentUserName]);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    if (!pigId) {
      setError("Select a pig to place in quarantine.");
      return;
    }
    if (!reason.trim() || reason.trim().length < 3) {
      setError("Enter a clear quarantine reason (minimum 3 characters).");
      return;
    }
    const todayStr = new Date().toISOString().split("T")[0];
    if (startDate && startDate > todayStr) {
      setError("Start date cannot be in the future.");
      return;
    }

    setSubmitting(true);
    try {
      await startQuarantine({
        pig_id: Number(pigId),
        location_id: locationId ? Number(locationId) : null,
        start_date: startDate || undefined,
        reason: reason.trim(),
        responsible_person: responsible.trim() || null,
        observations: observations.trim() || null,
      });
      onSuccess();
    } catch (err) {
      setError(extractApiError(err, "Unable to initiate quarantine."));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <Modal
      open={open}
      title="Initiate Quarantine Isolation"
      subtitle="Authorized quarantine workflow integrated with Pig Management and Health records."
      onClose={onClose}
      maxWidth="max-w-lg"
    >
      <form onSubmit={handleSubmit} className="space-y-4">
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">Pig *</label>
            <select
              value={pigId}
              onChange={(e) => setPigId(e.target.value)}
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs bg-white"
              required
            >
              <option value="">Select pig...</option>
              {pigs.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.pig_code} {p.name_or_tag ? `(${p.name_or_tag})` : ""} [{p.health_status}]
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">
              Isolation Location
            </label>
            <select
              value={locationId}
              onChange={(e) => setLocationId(e.target.value)}
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs bg-white"
            >
              <option value="">Keep current location</option>
              {locations.map((l) => (
                <option key={l.id} value={l.id}>
                  {l.name} ({l.location_code})
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">Start Date *</label>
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
              Responsible Person
            </label>
            <input
              type="text"
              value={responsible}
              onChange={(e) => setResponsible(e.target.value)}
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs"
            />
          </div>
        </div>

        <div>
          <label className="block text-xs font-medium text-slate-700 mb-1">
            Quarantine Reason *
          </label>
          <input
            type="text"
            value={reason}
            onChange={(e) => setReason(e.target.value)}
            placeholder="e.g. New arrival isolation protocol / respiratory observation"
            className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs"
            required
          />
        </div>

        <div>
          <label className="block text-xs font-medium text-slate-700 mb-1">
            Initial Observations
          </label>
          <textarea
            rows={2}
            value={observations}
            onChange={(e) => setObservations(e.target.value)}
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
            className="px-4 py-2 rounded-lg bg-rose-700 hover:bg-rose-800 disabled:opacity-60 text-white text-xs font-medium"
          >
            {submitting ? "Starting..." : "Start Quarantine"}
          </button>
        </div>
      </form>
    </Modal>
  );
}
