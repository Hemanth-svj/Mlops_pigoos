import { useEffect, useState } from "react";
import { extractApiError } from "../../api/client";
import { createSupplier, updateSupplier } from "../../api/supplierService";
import { SUPPLIER_TYPE_OPTIONS } from "../../utils/formatters";
import Modal from "../common/Modal";

const PHONE_RE = /^[+\d\s().-]{7,25}$/;
const EMAIL_RE = /^[^@\s]+@[^@\s]+\.[^@\s]+$/;

export default function SupplierFormModal({
  open,
  mode = "create",
  initialSupplier = null,
  onClose,
  onSuccess,
}) {
  const [supplierCode, setSupplierCode] = useState("");
  const [supplierName, setSupplierName] = useState("");
  const [supplierType, setSupplierType] = useState("general");
  const [contactPerson, setContactPerson] = useState("");
  const [phone, setPhone] = useState("");
  const [email, setEmail] = useState("");
  const [address, setAddress] = useState("");
  const [gstNumber, setGstNumber] = useState("");
  const [notes, setNotes] = useState("");
  const [isActive, setIsActive] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!open) return;
    setError("");
    if (mode === "edit" && initialSupplier) {
      setSupplierCode(initialSupplier.supplier_code || "");
      setSupplierName(initialSupplier.supplier_name || "");
      setSupplierType(initialSupplier.supplier_type || "general");
      setContactPerson(initialSupplier.contact_person || "");
      setPhone(initialSupplier.phone || "");
      setEmail(initialSupplier.email || "");
      setAddress(initialSupplier.address || "");
      setGstNumber(initialSupplier.gst_number || "");
      setNotes(initialSupplier.notes || "");
      setIsActive(initialSupplier.is_active !== false);
    } else {
      setSupplierCode("");
      setSupplierName("");
      setSupplierType("general");
      setContactPerson("");
      setPhone("");
      setEmail("");
      setAddress("");
      setGstNumber("");
      setNotes("");
      setIsActive(true);
    }
  }, [open, mode, initialSupplier]);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");

    if (!supplierName.trim() || supplierName.trim().length < 2) {
      setError("Supplier name must be at least 2 characters.");
      return;
    }
    if (phone.trim() && !PHONE_RE.test(phone.trim())) {
      setError("Enter a valid phone number (7 to 25 digits/symbols).");
      return;
    }
    if (email.trim() && !EMAIL_RE.test(email.trim())) {
      setError("Enter a valid email address.");
      return;
    }

    const basePayload = {
      supplier_name: supplierName.trim(),
      supplier_type: supplierType,
      contact_person: contactPerson.trim() || null,
      phone: phone.trim() || null,
      email: email.trim() || null,
      address: address.trim() || null,
      gst_number: gstNumber.trim() || null,
      notes: notes.trim() || null,
      is_active: isActive,
    };

    setSubmitting(true);
    try {
      if (mode === "edit" && initialSupplier) {
        await updateSupplier(initialSupplier.id, basePayload);
      } else {
        await createSupplier({
          ...basePayload,
          supplier_code: supplierCode.trim() || null,
        });
      }
      onSuccess();
    } catch (err) {
      setError(extractApiError(err, "Unable to save supplier record."));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <Modal
      open={open}
      title={
        mode === "edit" && initialSupplier
          ? `Edit Supplier · ${initialSupplier.supplier_code}`
          : "Add Farm Supplier"
      }
      subtitle="Register verified vendors for feed, veterinary medicine, vaccines, livestock, or equipment."
      onClose={onClose}
      maxWidth="max-w-2xl"
    >
      <form onSubmit={handleSubmit} className="space-y-4">
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">
              Supplier Name *
            </label>
            <input
              type="text"
              value={supplierName}
              onChange={(e) => setSupplierName(e.target.value)}
              placeholder="Registered supplier business name"
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs"
              required
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">
              Supplier Code {mode === "create" ? "(Auto if blank)" : ""}
            </label>
            <input
              type="text"
              value={supplierCode}
              onChange={(e) => setSupplierCode(e.target.value)}
              disabled={mode === "edit"}
              placeholder="e.g. SUP-FEED-01"
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs disabled:bg-slate-100"
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">
              Supplier Type *
            </label>
            <select
              value={supplierType}
              onChange={(e) => setSupplierType(e.target.value)}
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs bg-white"
            >
              {SUPPLIER_TYPE_OPTIONS.map((t) => (
                <option key={t.value} value={t.value}>
                  {t.label}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">
              Contact Person
            </label>
            <input
              type="text"
              value={contactPerson}
              onChange={(e) => setContactPerson(e.target.value)}
              placeholder="Account manager / contact name"
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs"
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">
              Phone Number
            </label>
            <input
              type="text"
              value={phone}
              onChange={(e) => setPhone(e.target.value)}
              placeholder="+91 9876543210"
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs"
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">
              Email Address
            </label>
            <input
              type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="orders@supplier.example"
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs"
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">
              GST Number (Optional)
            </label>
            <input
              type="text"
              value={gstNumber}
              onChange={(e) => setGstNumber(e.target.value)}
              placeholder="Tax / GST registration ID"
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs"
            />
          </div>

          <div className="flex items-center pt-5">
            <label className="inline-flex items-center gap-2 text-xs font-medium text-slate-700">
              <input
                type="checkbox"
                checked={isActive}
                onChange={(e) => setIsActive(e.target.checked)}
              />
              Supplier Active
            </label>
          </div>
        </div>

        <div>
          <label className="block text-xs font-medium text-slate-700 mb-1">Address</label>
          <textarea
            rows={2}
            value={address}
            onChange={(e) => setAddress(e.target.value)}
            placeholder="Warehouse / billing address"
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
              ? "Save Supplier Changes"
              : "Create Supplier"}
          </button>
        </div>
      </form>
    </Modal>
  );
}
