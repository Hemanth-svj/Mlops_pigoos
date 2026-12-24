import { useEffect, useState } from "react";
import { registerVisitor } from "../../api/biosecurityService";
import { extractApiError } from "../../api/client";
import Modal from "../common/Modal";

const PHONE_RE = /^[+\d\s().-]{7,25}$/;

export default function VisitorFormModal({
  open,
  locations = [],
  currentUserName = "",
  onClose,
  onSuccess,
}) {
  const [visitorName, setVisitorName] = useState("");
  const [organization, setOrganization] = useState("");
  const [contactNumber, setContactNumber] = useState("");
  const [purpose, setPurpose] = useState("");
  const [visitDate, setVisitDate] = useState("");
  const [destinationId, setDestinationId] = useState("");
  const [accompanying, setAccompanying] = useState("0");
  const [declaration, setDeclaration] = useState(true);
  const [ppeUsed, setPpeUsed] = useState("Sanitized boots & coveralls");
  const [approvedBy, setApprovedBy] = useState("");
  const [notes, setNotes] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!open) return;
    setError("");
    setVisitorName("");
    setOrganization("");
    setContactNumber("");
    setPurpose("");
    setVisitDate(new Date().toISOString().split("T")[0]);
    setDestinationId("");
    setAccompanying("0");
    setDeclaration(true);
    setPpeUsed("Sanitized boots & coveralls");
    setApprovedBy(currentUserName || "");
    setNotes("");
  }, [open, currentUserName]);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    if (!visitorName.trim() || visitorName.trim().length < 2) {
      setError("Visitor name is required.");
      return;
    }
    if (!purpose.trim() || purpose.trim().length < 2) {
      setError("Purpose of visit is required.");
      return;
    }
    if (contactNumber.trim() && !PHONE_RE.test(contactNumber.trim())) {
      setError("Enter a valid contact number (7 to 25 digits/symbols).");
      return;
    }
    const todayStr = new Date().toISOString().split("T")[0];
    if (visitDate && visitDate > todayStr) {
      setError("Visit date cannot be in the future.");
      return;
    }
    const acc = Number(accompanying || 0);
    if (!Number.isInteger(acc) || acc < 0 || acc > 100) {
      setError("People accompanying must be a non-negative integer.");
      return;
    }

    setSubmitting(true);
    try {
      await registerVisitor({
        visitor_name: visitorName.trim(),
        organization: organization.trim() || null,
        contact_number: contactNumber.trim() || null,
        purpose_of_visit: purpose.trim(),
        visit_date: visitDate || undefined,
        destination_location_id: destinationId ? Number(destinationId) : null,
        people_accompanying: acc,
        biosecurity_declaration: declaration,
        protective_equipment_used: ppeUsed.trim() || null,
        approved_by: approvedBy.trim() || null,
        notes: notes.trim() || null,
      });
      onSuccess();
    } catch (err) {
      setError(extractApiError(err, "Unable to register visitor entry."));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <Modal
      open={open}
      title="Register Visitor Entry"
      subtitle="Log farm visitor entry, PPE compliance, destination zone, and biosecurity declaration."
      onClose={onClose}
      maxWidth="max-w-2xl"
    >
      <form onSubmit={handleSubmit} className="space-y-4">
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">
              Visitor Name *
            </label>
            <input
              type="text"
              value={visitorName}
              onChange={(e) => setVisitorName(e.target.value)}
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs"
              required
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">
              Organization / Company
            </label>
            <input
              type="text"
              value={organization}
              onChange={(e) => setOrganization(e.target.value)}
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs"
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">
              Contact Number
            </label>
            <input
              type="text"
              value={contactNumber}
              onChange={(e) => setContactNumber(e.target.value)}
              placeholder="+91 9876543210"
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs"
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">
              Visit Date *
            </label>
            <input
              type="date"
              value={visitDate}
              onChange={(e) => setVisitDate(e.target.value)}
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs"
              required
            />
          </div>

          <div className="sm:col-span-2">
            <label className="block text-xs font-medium text-slate-700 mb-1">
              Purpose of Visit *
            </label>
            <input
              type="text"
              value={purpose}
              onChange={(e) => setPurpose(e.target.value)}
              placeholder="e.g. Feed delivery inspection, veterinary visit, equipment repair"
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs"
              required
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">
              Destination Location
            </label>
            <select
              value={destinationId}
              onChange={(e) => setDestinationId(e.target.value)}
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs bg-white"
            >
              <option value="">Main Gate / General Farm</option>
              {locations.map((l) => (
                <option key={l.id} value={l.id}>
                  {l.name} ({l.location_code})
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">
              People Accompanying
            </label>
            <input
              type="number"
              min="0"
              max="100"
              value={accompanying}
              onChange={(e) => setAccompanying(e.target.value)}
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs"
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">
              Protective Equipment Used
            </label>
            <input
              type="text"
              value={ppeUsed}
              onChange={(e) => setPpeUsed(e.target.value)}
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs"
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">
              Approved By
            </label>
            <input
              type="text"
              value={approvedBy}
              onChange={(e) => setApprovedBy(e.target.value)}
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs"
            />
          </div>
        </div>

        <label className="inline-flex items-center gap-2 text-xs font-medium text-slate-700">
          <input
            type="checkbox"
            checked={declaration}
            onChange={(e) => setDeclaration(e.target.checked)}
          />
          Biosecurity Declaration Signed (No recent contact with infected farms)
        </label>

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
            {submitting ? "Registering..." : "Register Entry"}
          </button>
        </div>
      </form>
    </Modal>
  );
}
