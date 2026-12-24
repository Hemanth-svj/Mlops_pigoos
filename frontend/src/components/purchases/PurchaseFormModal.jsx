import { useEffect, useMemo, useState } from "react";
import { Info } from "lucide-react";
import { extractApiError } from "../../api/client";
import {
  createPurchase,
  updatePurchase,
  uploadPurchaseInvoice,
} from "../../api/purchaseService";
import {
  formatCurrency,
  PAYMENT_METHOD_OPTIONS,
  PAYMENT_STATUS_OPTIONS,
  PIG_CATEGORY_OPTIONS,
  PURCHASE_UNIT_OPTIONS,
  RECEIPT_STATUS_OPTIONS,
} from "../../utils/formatters";
import Modal from "../common/Modal";

export default function PurchaseFormModal({
  open,
  mode = "create",
  initialPurchase = null,
  suppliers = [],
  categories = [],
  pigs = [],
  breeds = [],
  locations = [],
  currentUserName = "",
  onClose,
  onSuccess,
}) {
  const [purchaseDate, setPurchaseDate] = useState("");
  const [supplierId, setSupplierId] = useState("");
  const [supplierName, setSupplierName] = useState("");
  const [category, setCategory] = useState("feed");
  const [useCustomCategory, setUseCustomCategory] = useState(false);
  const [customCategory, setCustomCategory] = useState("");
  const [itemName, setItemName] = useState("");
  const [description, setDescription] = useState("");
  const [quantity, setQuantity] = useState("");
  const [unit, setUnit] = useState("kg");
  const [unitCost, setUnitCost] = useState("");
  const [taxAmount, setTaxAmount] = useState("0");
  const [discountAmount, setDiscountAmount] = useState("0");

  const [paymentStatus, setPaymentStatus] = useState("pending");
  const [paymentMethod, setPaymentMethod] = useState("bank_transfer");
  const [initialAmountPaid, setInitialAmountPaid] = useState("");
  const [initialPaymentDate, setInitialPaymentDate] = useState("");
  const [paymentDueDate, setPaymentDueDate] = useState("");
  const [paymentRef, setPaymentRef] = useState("");

  const [invoiceNo, setInvoiceNo] = useState("");
  const [invoiceFile, setInvoiceFile] = useState(null);
  const [expiryDate, setExpiryDate] = useState("");
  const [receiptStatus, setReceiptStatus] = useState("pending");
  const [receivedQuantity, setReceivedQuantity] = useState("");
  const [receivedBy, setReceivedBy] = useState("");
  const [notes, setNotes] = useState("");

  // Livestock purchase integration (when category === "livestock")
  const [livestockLinkMode, setLivestockLinkMode] = useState("none"); // none | existing | new
  const [linkedPigId, setLinkedPigId] = useState("");
  const [newPigCode, setNewPigCode] = useState("");
  const [newPigName, setNewPigName] = useState("");
  const [newPigBreedId, setNewPigBreedId] = useState("");
  const [newPigGender, setNewPigGender] = useState("female");
  const [newPigCategory, setNewPigCategory] = useState("gilt");
  const [newPigDob, setNewPigDob] = useState("");
  const [newPigWeight, setNewPigWeight] = useState("");
  const [newPigLocationId, setNewPigLocationId] = useState("");

  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!open) return;
    setError("");
    setInvoiceFile(null);
    setUseCustomCategory(false);
    setCustomCategory("");

    if (mode === "edit" && initialPurchase) {
      setPurchaseDate(initialPurchase.purchase_date || "");
      setSupplierId(initialPurchase.supplier_id ? String(initialPurchase.supplier_id) : "");
      setSupplierName(initialPurchase.supplier_name || "");
      setCategory(initialPurchase.category || "feed");
      setItemName(initialPurchase.item_name || "");
      setDescription(initialPurchase.description || "");
      setQuantity(String(initialPurchase.quantity ?? ""));
      setUnit(initialPurchase.unit || "kg");
      setUnitCost(String(initialPurchase.unit_cost ?? ""));
      setTaxAmount(String(initialPurchase.tax_amount ?? 0));
      setDiscountAmount(String(initialPurchase.discount_amount ?? 0));
      setPaymentStatus(initialPurchase.payment_status || "pending");
      setPaymentMethod(initialPurchase.payment_method || "bank_transfer");
      setPaymentDueDate(initialPurchase.payment_due_date || "");
      setInvoiceNo(initialPurchase.batch_or_invoice_no || "");
      setExpiryDate(initialPurchase.expiry_date || "");
      setReceiptStatus(initialPurchase.receipt_status || "pending");
      setReceivedQuantity(
        initialPurchase.received_quantity != null ? String(initialPurchase.received_quantity) : ""
      );
      setReceivedBy(initialPurchase.received_by || "");
      setNotes(initialPurchase.notes || "");
      setLivestockLinkMode(initialPurchase.pig_id ? "existing" : "none");
      setLinkedPigId(initialPurchase.pig_id ? String(initialPurchase.pig_id) : "");
    } else {
      const today = new Date().toISOString().split("T")[0];
      setPurchaseDate(today);
      setSupplierId("");
      setSupplierName("");
      setCategory("feed");
      setItemName("");
      setDescription("");
      setQuantity("");
      setUnit("kg");
      setUnitCost("");
      setTaxAmount("0");
      setDiscountAmount("0");
      setPaymentStatus("pending");
      setPaymentMethod("bank_transfer");
      setInitialAmountPaid("");
      setInitialPaymentDate(today);
      setPaymentDueDate("");
      setPaymentRef("");
      setInvoiceNo("");
      setExpiryDate("");
      setReceiptStatus("pending");
      setReceivedQuantity("");
      setReceivedBy(currentUserName || "");
      setNotes("");
      setLivestockLinkMode("none");
      setLinkedPigId("");
      setNewPigCode("");
      setNewPigName("");
      setNewPigBreedId(breeds[0]?.id ? String(breeds[0].id) : "");
      setNewPigGender("female");
      setNewPigCategory("gilt");
      setNewPigDob("");
      setNewPigWeight("");
      setNewPigLocationId("");
    }
  }, [open, mode, initialPurchase, breeds, currentUserName]);

  const effectiveCategory = useCustomCategory
    ? customCategory.trim().toLowerCase().replace(/[\s-]+/g, "_")
    : category;

  const isLivestock = effectiveCategory === "livestock" || effectiveCategory === "pig_livestock";

  const previewTotals = useMemo(() => {
    const q = Number(quantity || 0);
    const u = Number(unitCost || 0);
    const t = Number(taxAmount || 0);
    const d = Number(discountAmount || 0);
    const subtotal = Math.round(q * u * 100) / 100;
    const finalAmt = Math.round((subtotal + t - d) * 100) / 100;
    return { subtotal, finalAmt };
  }, [quantity, unitCost, taxAmount, discountAmount]);

  const handleSupplierSelect = (val) => {
    setSupplierId(val);
    const match = suppliers.find((s) => String(s.id) === String(val));
    if (match) {
      setSupplierName(match.supplier_name);
    }
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");

    const todayStr = new Date().toISOString().split("T")[0];
    if (!purchaseDate) {
      setError("Purchase date is required.");
      return;
    }
    if (purchaseDate > todayStr) {
      setError("Purchase date cannot be in the future.");
      return;
    }
    if (!effectiveCategory || effectiveCategory.length < 2) {
      setError("Please select or enter a valid category.");
      return;
    }
    if (!itemName.trim() || itemName.trim().length < 2) {
      setError("Enter a valid item or product name.");
      return;
    }

    const q = Number(quantity);
    const u = Number(unitCost);
    const t = Number(taxAmount || 0);
    const d = Number(discountAmount || 0);
    if (Number.isNaN(q) || q <= 0) {
      setError("Quantity must be greater than 0.");
      return;
    }
    if (Number.isNaN(u) || u < 0) {
      setError("Unit price cannot be negative.");
      return;
    }
    if (Number.isNaN(t) || t < 0 || Number.isNaN(d) || d < 0) {
      setError("Tax and discount cannot be negative.");
      return;
    }
    if (previewTotals.finalAmt < 0) {
      setError("Discount cannot exceed subtotal + tax (final amount cannot be negative).");
      return;
    }
    if (expiryDate && expiryDate < purchaseDate) {
      setError("Expiry date cannot be earlier than purchase date.");
      return;
    }
    if (receivedQuantity !== "") {
      const rq = Number(receivedQuantity);
      if (Number.isNaN(rq) || rq < 0 || rq > q) {
        setError("Received quantity must be between 0 and the ordered quantity.");
        return;
      }
    }

    if (mode === "create" && isLivestock && livestockLinkMode === "existing" && !linkedPigId) {
      setError("Select an existing pig to link, or switch livestock linkage to None / Register New Pig.");
      return;
    }
    if (mode === "create" && isLivestock && livestockLinkMode === "new") {
      if (!newPigCode.trim() || newPigCode.trim().length < 2) {
        setError("Enter a unique Pig ID for the newly purchased pig.");
        return;
      }
      if (!newPigBreedId) {
        setError("Select a breed for the newly purchased pig.");
        return;
      }
      if (newPigDob && newPigDob > todayStr) {
        setError("Pig date of birth cannot be in the future.");
        return;
      }
      if (newPigWeight !== "" && (Number.isNaN(Number(newPigWeight)) || Number(newPigWeight) <= 0)) {
        setError("Pig weight must be a positive number.");
        return;
      }
    }

    if (mode === "create" && paymentStatus === "partially_paid") {
      const initPaid = Number(initialAmountPaid || 0);
      if (initPaid <= 0 || initPaid >= previewTotals.finalAmt) {
        setError("For partially paid purchases, enter an initial payment between 0 and final amount.");
        return;
      }
    }

    const basePayload = {
      purchase_date: purchaseDate,
      supplier_id: supplierId ? Number(supplierId) : null,
      supplier_name: supplierName.trim() || null,
      category: effectiveCategory,
      item_name: itemName.trim(),
      description: description.trim() || null,
      quantity: q,
      unit: unit.trim() || "kg",
      unit_cost: u,
      total_cost: previewTotals.subtotal,
      tax_amount: t,
      discount_amount: d,
      final_amount: previewTotals.finalAmt,
      payment_method: paymentMethod || null,
      payment_due_date: paymentDueDate || null,
      batch_or_invoice_no: invoiceNo.trim() || null,
      expiry_date: expiryDate || null,
      receipt_status: receiptStatus,
      received_quantity:
        receivedQuantity !== ""
          ? Number(receivedQuantity)
          : receiptStatus === "received"
          ? q
          : null,
      received_by: receivedBy.trim() || null,
      notes: notes.trim() || null,
    };

    if (mode === "create") {
      basePayload.payment_status = paymentStatus;
      if (paymentStatus === "paid") {
        basePayload.initial_amount_paid = previewTotals.finalAmt;
        basePayload.initial_payment_date = initialPaymentDate || purchaseDate;
        basePayload.payment_transaction_ref = paymentRef.trim() || null;
      } else if (paymentStatus === "partially_paid") {
        basePayload.initial_amount_paid = Number(initialAmountPaid);
        basePayload.initial_payment_date = initialPaymentDate || purchaseDate;
        basePayload.payment_transaction_ref = paymentRef.trim() || null;
      }
      if (isLivestock && livestockLinkMode === "existing") {
        basePayload.pig_id = Number(linkedPigId);
      } else if (isLivestock && livestockLinkMode === "new") {
        basePayload.new_pig = {
          pig_code: newPigCode.trim(),
          name_or_tag: newPigName.trim() || null,
          breed_id: Number(newPigBreedId),
          gender: newPigGender,
          pig_category: newPigCategory,
          date_of_birth: newPigDob || null,
          current_weight_kg: newPigWeight !== "" ? Number(newPigWeight) : null,
          current_location_id: newPigLocationId ? Number(newPigLocationId) : null,
        };
      }
    } else if (isLivestock && linkedPigId) {
      basePayload.pig_id = Number(linkedPigId);
    }

    setSubmitting(true);
    try {
      const saved =
        mode === "edit" && initialPurchase
          ? await updatePurchase(initialPurchase.id, basePayload)
          : await createPurchase(basePayload);

      if (invoiceFile) {
        await uploadPurchaseInvoice(saved.id, invoiceFile);
      }
      onSuccess();
    } catch (err) {
      setError(extractApiError(err, "Unable to save purchase record."));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <Modal
      open={open}
      title={
        mode === "edit" && initialPurchase
          ? `Edit Purchase · ${initialPurchase.purchase_code}`
          : "Record Farm Purchase"
      }
      subtitle="Totals are verified server-side. Livestock purchases can atomically register or link individual pigs."
      onClose={onClose}
      maxWidth="max-w-4xl"
    >
      <form onSubmit={handleSubmit} className="space-y-4">
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">
              Purchase Date *
            </label>
            <input
              type="date"
              value={purchaseDate}
              onChange={(e) => setPurchaseDate(e.target.value)}
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs"
              required
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">
              Registered Supplier
            </label>
            <select
              value={supplierId}
              onChange={(e) => handleSupplierSelect(e.target.value)}
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs bg-white"
            >
              <option value="">Select supplier (optional)</option>
              {suppliers
                .filter((s) => s.is_active !== false || String(s.id) === String(supplierId))
                .map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.supplier_name} ({s.supplier_code})
                  </option>
                ))}
            </select>
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">
              Or Supplier Name Text
            </label>
            <input
              type="text"
              value={supplierName}
              onChange={(e) => setSupplierName(e.target.value)}
              placeholder="Auto-filled or manual entry"
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs"
            />
          </div>

          <div>
            <div className="flex items-center justify-between mb-1">
              <label className="text-xs font-medium text-slate-700">Purchase Category *</label>
              <button
                type="button"
                onClick={() => setUseCustomCategory((v) => !v)}
                className="text-[11px] font-medium text-emerald-800 hover:underline"
              >
                {useCustomCategory ? "Use standard list" : "+ Custom category"}
              </button>
            </div>
            {useCustomCategory ? (
              <input
                type="text"
                value={customCategory}
                onChange={(e) => setCustomCategory(e.target.value)}
                placeholder="e.g. bedding_supplies"
                className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs"
              />
            ) : (
              <select
                value={category}
                onChange={(e) => setCategory(e.target.value)}
                className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs bg-white"
              >
                {categories.map((c) => (
                  <option key={c.code} value={c.code}>
                    {c.label}
                  </option>
                ))}
              </select>
            )}
          </div>

          <div className="sm:col-span-2">
            <label className="block text-xs font-medium text-slate-700 mb-1">
              Item / Product Name *
            </label>
            <input
              type="text"
              value={itemName}
              onChange={(e) => setItemName(e.target.value)}
              placeholder="e.g. Grower Pig Feed 50kg Bags, Virkon-S, or Breeding Gilt"
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs"
              required
            />
          </div>

          <div className="sm:col-span-3">
            <label className="block text-xs font-medium text-slate-700 mb-1">
              Description
            </label>
            <input
              type="text"
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="Grade, specification, or batch description"
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs"
            />
          </div>
        </div>

        {/* Quantity, Price & Server-Verified Totals */}
        <div className="rounded-xl border border-slate-200 bg-slate-50/70 p-4 space-y-3">
          <div className="grid grid-cols-2 sm:grid-cols-5 gap-3">
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Quantity *</label>
              <input
                type="number"
                step="0.01"
                min="0.01"
                value={quantity}
                onChange={(e) => setQuantity(e.target.value)}
                className="w-full px-3 py-2 rounded-lg border border-slate-300 bg-white text-xs"
                required
              />
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Unit *</label>
              <select
                value={unit}
                onChange={(e) => setUnit(e.target.value)}
                className="w-full px-3 py-2 rounded-lg border border-slate-300 bg-white text-xs"
              >
                {PURCHASE_UNIT_OPTIONS.map((u) => (
                  <option key={u} value={u}>
                    {u}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">
                Unit Price (₹) *
              </label>
              <input
                type="number"
                step="0.01"
                min="0"
                value={unitCost}
                onChange={(e) => setUnitCost(e.target.value)}
                className="w-full px-3 py-2 rounded-lg border border-slate-300 bg-white text-xs"
                required
              />
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Tax (₹)</label>
              <input
                type="number"
                step="0.01"
                min="0"
                value={taxAmount}
                onChange={(e) => setTaxAmount(e.target.value)}
                className="w-full px-3 py-2 rounded-lg border border-slate-300 bg-white text-xs"
              />
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Discount (₹)</label>
              <input
                type="number"
                step="0.01"
                min="0"
                value={discountAmount}
                onChange={(e) => setDiscountAmount(e.target.value)}
                className="w-full px-3 py-2 rounded-lg border border-slate-300 bg-white text-xs"
              />
            </div>
          </div>

          <div className="flex flex-wrap items-center justify-between gap-3 pt-2 border-t border-slate-200 text-xs">
            <span className="text-slate-600">
              Subtotal (Qty × Price):{" "}
              <strong className="text-slate-900">{formatCurrency(previewTotals.subtotal)}</strong>
            </span>
            <span className="text-emerald-900 font-semibold">
              Final Amount (Subtotal + Tax − Discount): {formatCurrency(previewTotals.finalAmt)}
            </span>
          </div>
        </div>

        {/* Livestock Pig Purchase Integration */}
        {isLivestock && (
          <div className="rounded-xl border border-emerald-200 bg-emerald-50/40 p-4 space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <p className="text-xs font-semibold text-emerald-950">
                Livestock Pig Registration / Linkage
              </p>
              <div className="flex items-center gap-3 text-xs">
                <label className="inline-flex items-center gap-1.5">
                  <input
                    type="radio"
                    name="livestockMode"
                    checked={livestockLinkMode === "none"}
                    onChange={() => setLivestockLinkMode("none")}
                  />
                  No Individual Link
                </label>
                <label className="inline-flex items-center gap-1.5">
                  <input
                    type="radio"
                    name="livestockMode"
                    checked={livestockLinkMode === "existing"}
                    onChange={() => setLivestockLinkMode("existing")}
                  />
                  Link Existing Pig
                </label>
                {mode === "create" && (
                  <label className="inline-flex items-center gap-1.5">
                    <input
                      type="radio"
                      name="livestockMode"
                      checked={livestockLinkMode === "new"}
                      onChange={() => setLivestockLinkMode("new")}
                    />
                    Register New Purchased Pig
                  </label>
                )}
              </div>
            </div>

            {livestockLinkMode === "existing" && (
              <select
                value={linkedPigId}
                onChange={(e) => setLinkedPigId(e.target.value)}
                className="w-full px-3 py-2 rounded-lg border border-emerald-300 bg-white text-xs"
              >
                <option value="">Select pig to link...</option>
                {pigs.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.pig_code} {p.name_or_tag ? `(${p.name_or_tag})` : ""} — {p.gender},{" "}
                    {p.pig_category}
                  </option>
                ))}
              </select>
            )}

            {mode === "create" && livestockLinkMode === "new" && (
              <div className="grid grid-cols-1 sm:grid-cols-4 gap-3 pt-1">
                <div>
                  <label className="block text-[11px] font-medium text-slate-700 mb-1">
                    New Pig ID *
                  </label>
                  <input
                    type="text"
                    value={newPigCode}
                    onChange={(e) => setNewPigCode(e.target.value)}
                    placeholder="e.g. SK-PUR-01"
                    className="w-full px-2.5 py-1.5 rounded-lg border border-slate-300 bg-white text-xs"
                  />
                </div>
                <div>
                  <label className="block text-[11px] font-medium text-slate-700 mb-1">
                    Name / Tag
                  </label>
                  <input
                    type="text"
                    value={newPigName}
                    onChange={(e) => setNewPigName(e.target.value)}
                    className="w-full px-2.5 py-1.5 rounded-lg border border-slate-300 bg-white text-xs"
                  />
                </div>
                <div>
                  <label className="block text-[11px] font-medium text-slate-700 mb-1">
                    Breed *
                  </label>
                  <select
                    value={newPigBreedId}
                    onChange={(e) => setNewPigBreedId(e.target.value)}
                    className="w-full px-2.5 py-1.5 rounded-lg border border-slate-300 bg-white text-xs"
                  >
                    <option value="">Select breed...</option>
                    {breeds.map((b) => (
                      <option key={b.id} value={b.id}>
                        {b.breed_name}
                      </option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="block text-[11px] font-medium text-slate-700 mb-1">
                    Gender *
                  </label>
                  <select
                    value={newPigGender}
                    onChange={(e) => setNewPigGender(e.target.value)}
                    className="w-full px-2.5 py-1.5 rounded-lg border border-slate-300 bg-white text-xs"
                  >
                    <option value="female">Female</option>
                    <option value="male">Male</option>
                  </select>
                </div>
                <div>
                  <label className="block text-[11px] font-medium text-slate-700 mb-1">
                    Pig Category
                  </label>
                  <select
                    value={newPigCategory}
                    onChange={(e) => setNewPigCategory(e.target.value)}
                    className="w-full px-2.5 py-1.5 rounded-lg border border-slate-300 bg-white text-xs"
                  >
                    {PIG_CATEGORY_OPTIONS.map((c) => (
                      <option key={c.value} value={c.value}>
                        {c.label}
                      </option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="block text-[11px] font-medium text-slate-700 mb-1">
                    Date of Birth
                  </label>
                  <input
                    type="date"
                    value={newPigDob}
                    onChange={(e) => setNewPigDob(e.target.value)}
                    className="w-full px-2.5 py-1.5 rounded-lg border border-slate-300 bg-white text-xs"
                  />
                </div>
                <div>
                  <label className="block text-[11px] font-medium text-slate-700 mb-1">
                    Weight (kg)
                  </label>
                  <input
                    type="number"
                    step="0.1"
                    min="0.1"
                    value={newPigWeight}
                    onChange={(e) => setNewPigWeight(e.target.value)}
                    className="w-full px-2.5 py-1.5 rounded-lg border border-slate-300 bg-white text-xs"
                  />
                </div>
                <div>
                  <label className="block text-[11px] font-medium text-slate-700 mb-1">
                    Pen / Location
                  </label>
                  <select
                    value={newPigLocationId}
                    onChange={(e) => setNewPigLocationId(e.target.value)}
                    className="w-full px-2.5 py-1.5 rounded-lg border border-slate-300 bg-white text-xs"
                  >
                    <option value="">Unassigned</option>
                    {locations.map((l) => (
                      <option key={l.id} value={l.id}>
                        {l.name}
                      </option>
                    ))}
                  </select>
                </div>
              </div>
            )}
          </div>
        )}

        {/* Payment, Receipt Foundation & Invoice Section */}
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
          {mode === "create" && (
            <>
              <div>
                <label className="block text-xs font-medium text-slate-700 mb-1">
                  Payment Status
                </label>
                <select
                  value={paymentStatus}
                  onChange={(e) => setPaymentStatus(e.target.value)}
                  className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs bg-white"
                >
                  {PAYMENT_STATUS_OPTIONS.map((p) => (
                    <option key={p.value} value={p.value}>
                      {p.label}
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label className="block text-xs font-medium text-slate-700 mb-1">
                  Payment Method
                </label>
                <select
                  value={paymentMethod}
                  onChange={(e) => setPaymentMethod(e.target.value)}
                  className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs bg-white"
                >
                  {PAYMENT_METHOD_OPTIONS.map((m) => (
                    <option key={m.value} value={m.value}>
                      {m.label}
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label className="block text-xs font-medium text-slate-700 mb-1">
                  Payment Due Date
                </label>
                <input
                  type="date"
                  value={paymentDueDate}
                  onChange={(e) => setPaymentDueDate(e.target.value)}
                  className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs"
                />
              </div>

              {(paymentStatus === "paid" || paymentStatus === "partially_paid") && (
                <>
                  {paymentStatus === "partially_paid" && (
                    <div>
                      <label className="block text-xs font-medium text-slate-700 mb-1">
                        Initial Amount Paid (₹) *
                      </label>
                      <input
                        type="number"
                        step="0.01"
                        min="0.01"
                        value={initialAmountPaid}
                        onChange={(e) => setInitialAmountPaid(e.target.value)}
                        className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs"
                      />
                    </div>
                  )}
                  <div>
                    <label className="block text-xs font-medium text-slate-700 mb-1">
                      Payment Date
                    </label>
                    <input
                      type="date"
                      value={initialPaymentDate}
                      onChange={(e) => setInitialPaymentDate(e.target.value)}
                      className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs"
                    />
                  </div>
                  <div>
                    <label className="block text-xs font-medium text-slate-700 mb-1">
                      Transaction Reference
                    </label>
                    <input
                      type="text"
                      value={paymentRef}
                      onChange={(e) => setPaymentRef(e.target.value)}
                      placeholder="UTR / Cheque / Receipt ref"
                      className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs"
                    />
                  </div>
                </>
              )}
            </>
          )}

          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">
              Invoice / Batch Number
            </label>
            <input
              type="text"
              value={invoiceNo}
              onChange={(e) => setInvoiceNo(e.target.value)}
              placeholder="e.g. INV-2026-104"
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs"
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">
              Receipt Status (Inventory Foundation)
            </label>
            <select
              value={receiptStatus}
              onChange={(e) => setReceiptStatus(e.target.value)}
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs bg-white"
            >
              {RECEIPT_STATUS_OPTIONS.map((r) => (
                <option key={r.value} value={r.value}>
                  {r.label}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">
              Received Quantity ({unit})
            </label>
            <input
              type="number"
              step="0.01"
              min="0"
              value={receivedQuantity}
              onChange={(e) => setReceivedQuantity(e.target.value)}
              placeholder="Leave blank if pending delivery"
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs"
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">
              Received By
            </label>
            <input
              type="text"
              value={receivedBy}
              onChange={(e) => setReceivedBy(e.target.value)}
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs"
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">
              Expiry Date (Optional)
            </label>
            <input
              type="date"
              value={expiryDate}
              onChange={(e) => setExpiryDate(e.target.value)}
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs"
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">
              Invoice Attachment (PDF/Image, max 10MB)
            </label>
            <input
              type="file"
              accept=".pdf,.png,.jpg,.jpeg,.webp"
              onChange={(e) => setInvoiceFile(e.target.files?.[0] || null)}
              className="w-full text-[11px] text-slate-600 file:mr-2 file:py-1.5 file:px-2.5 file:rounded-lg file:border file:border-slate-200 file:bg-white file:text-xs"
            />
          </div>
        </div>

        <div className="rounded-lg bg-slate-50 border border-slate-200 px-3 py-2 text-[11px] text-slate-600 flex items-center gap-2">
          <Info className="w-4 h-4 text-emerald-700 shrink-0" />
          <span>
            Inventory Foundation: Receipt status and received quantity record incoming deliveries; full
            multi-warehouse stock consumption movements will build on this foundation later.
          </span>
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
              ? "Save Purchase Changes"
              : "Save Purchase Record"}
          </button>
        </div>
      </form>
    </Modal>
  );
}
