import { useEffect, useState } from "react";
import { extractApiError } from "../../api/client";
import { createLocation, updateLocation } from "../../api/locationService";
import {
  BIOSECURITY_LEVEL_OPTIONS,
  LOCATION_STATUS_OPTIONS,
  LOCATION_ZONE_OPTIONS,
} from "../../utils/formatters";
import Modal from "../common/Modal";

export default function LocationFormModal({
  open,
  mode = "create",
  initialLocation = null,
  onClose,
  onSuccess,
}) {
  const [farmId, setFarmId] = useState("SK-SWINE-01");
  const [locationCode, setLocationCode] = useState("");
  const [name, setName] = useState("");
  const [zoneType, setZoneType] = useState("pig_housing");
  const [bioLevel, setBioLevel] = useState("controlled");
  const [capacity, setCapacity] = useState("");
  const [status, setStatus] = useState("active");
  const [description, setDescription] = useState("");
  const [notes, setNotes] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!open) return;
    setError("");
    if (mode === "edit" && initialLocation) {
      setFarmId(initialLocation.farm_id || "SK-SWINE-01");
      setLocationCode(initialLocation.location_code || "");
      setName(initialLocation.name || "");
      setZoneType(initialLocation.zone_type || "pig_housing");
      setBioLevel(initialLocation.biosecurity_level || "controlled");
      setCapacity(initialLocation.capacity != null ? String(initialLocation.capacity) : "");
      setStatus(initialLocation.status || "active");
      setDescription(initialLocation.description || "");
      setNotes(initialLocation.notes || "");
    } else {
      setFarmId("SK-SWINE-01");
      setLocationCode("");
      setName("");
      setZoneType("pig_housing");
      setBioLevel("controlled");
      setCapacity("");
      setStatus("active");
      setDescription("");
      setNotes("");
    }
  }, [open, mode, initialLocation]);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    if (!locationCode.trim() || locationCode.trim().length < 2) {
      setError("Location ID must be at least 2 characters.");
      return;
    }
    if (!name.trim() || name.trim().length < 2) {
      setError("Location name must be at least 2 characters.");
      return;
    }
    if (capacity !== "") {
      const cap = Number(capacity);
      if (!Number.isInteger(cap) || cap < 0 || cap > 5000) {
        setError("Capacity must be a whole number between 0 and 5000.");
        return;
      }
    }

    const basePayload = {
      farm_id: farmId.trim() || "SK-SWINE-01",
      name: name.trim(),
      zone_type: zoneType,
      biosecurity_level: bioLevel,
      capacity: capacity !== "" ? Number(capacity) : null,
      status,
      description: description.trim() || null,
      notes: notes.trim() || null,
    };

    setSubmitting(true);
    try {
      if (mode === "edit" && initialLocation) {
        await updateLocation(initialLocation.id, basePayload);
      } else {
        await createLocation({
          ...basePayload,
          location_code: locationCode.trim(),
        });
      }
      onSuccess();
    } catch (err) {
      setError(extractApiError(err, "Unable to save farm location."));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <Modal
      open={open}
      title={
        mode === "edit" && initialLocation
          ? `Edit Location · ${initialLocation.location_code}`
          : "Add Farm Location / Biosecurity Zone"
      }
      subtitle="Configure barns, pens, isolation rooms, feed stores, or entry gates."
      onClose={onClose}
      maxWidth="max-w-2xl"
    >
      <form onSubmit={handleSubmit} className="space-y-4">
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">Farm ID *</label>
            <input
              type="text"
              value={farmId}
              onChange={(e) => setFarmId(e.target.value)}
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs"
              required
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">
              Location ID *
            </label>
            <input
              type="text"
              value={locationCode}
              onChange={(e) => setLocationCode(e.target.value)}
              disabled={mode === "edit"}
              placeholder="e.g. BARN-A-01"
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs disabled:bg-slate-100"
              required
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">
              Location Name *
            </label>
            <input
              type="text"
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="e.g. Grower Barn A"
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs"
              required
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">
              Location Type *
            </label>
            <select
              value={zoneType}
              onChange={(e) => setZoneType(e.target.value)}
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs bg-white"
            >
              {LOCATION_ZONE_OPTIONS.map((z) => (
                <option key={z.value} value={z.value}>
                  {z.label}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">
              Biosecurity Level
            </label>
            <select
              value={bioLevel}
              onChange={(e) => setBioLevel(e.target.value)}
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs bg-white"
            >
              {BIOSECURITY_LEVEL_OPTIONS.map((b) => (
                <option key={b.value} value={b.value}>
                  {b.label}
                </option>
              ))}
            </select>
          </div>

          <div className="grid grid-cols-2 gap-2">
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">
                Capacity
              </label>
              <input
                type="number"
                min="0"
                max="5000"
                value={capacity}
                onChange={(e) => setCapacity(e.target.value)}
                placeholder="Head count"
                className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">
                Current Status
              </label>
              <select
                value={status}
                onChange={(e) => setStatus(e.target.value)}
                className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs bg-white"
              >
                {LOCATION_STATUS_OPTIONS.map((s) => (
                  <option key={s.value} value={s.value}>
                    {s.label}
                  </option>
                ))}
              </select>
            </div>
          </div>
        </div>

        <div>
          <label className="block text-xs font-medium text-slate-700 mb-1">Description</label>
          <input
            type="text"
            value={description}
            onChange={(e) => setDescription(e.target.value)}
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
            {submitting
              ? "Saving..."
              : mode === "edit"
              ? "Save Location"
              : "Create Location"}
          </button>
        </div>
      </form>
    </Modal>
  );
}
