import { useCallback, useEffect, useState } from "react";
import { extractApiError } from "../../api/client";
import { addPurchasePayment, getPurchasePayments } from "../../api/purchaseService";
import { formatCurrency, formatDate, PAYMENT_METHOD_OPTIONS } from "../../utils/formatters";
import DataTable from "../common/DataTable";
import LoadingSpinner from "../common/LoadingSpinner";
import Modal from "../common/Modal";
import StatusBadge from "../common/StatusBadge";

export default function PaymentModal({
  open,
  purchase,
  canRecordPayments = false,
  onClose,
  onPaymentRecorded,
}) {
  const [ledger, setLedger] = useState(null);
  const [loading, setLoading] = useState(false);
  const [paymentDate, setPaymentDate] = useState("");
  const [amountPaid, setAmountPaid] = useState("");
  const [paymentMethod, setPaymentMethod] = useState("bank_transfer");
  const [txRef, setTxRef] = useState("");
  const [notes, setNotes] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");

  const loadLedger = useCallback(async () => {
    if (!purchase?.id) return;
    setLoading(true);
    setError("");
    try {
      const data = await getPurchasePayments(purchase.id);
      setLedger(data);
      setAmountPaid(data.remaining_balance > 0 ? String(data.remaining_balance) : "");
    } catch (err) {
      setError(extractApiError(err, "Failed to load payment ledger."));
    } finally {
      setLoading(false);
    }
  }, [purchase]);

  useEffect(() => {
    if (!open || !purchase) return;
    setPaymentDate(new Date().toISOString().split("T")[0]);
    setPaymentMethod(purchase.payment_method || "bank_transfer");
    setTxRef("");
    setNotes("");
    loadLedger();
  }, [open, purchase, loadLedger]);

  if (!purchase) return null;

  const handleRecordPayment = async (e) => {
    e.preventDefault();
    setError("");

    const amt = Number(amountPaid);
    if (Number.isNaN(amt) || amt <= 0) {
      setError("Payment amount must be greater than 0.");
      return;
    }
    const remaining = Number(ledger?.remaining_balance ?? 0);
    if (amt > remaining + 0.01) {
      setError(`Payment (${formatCurrency(amt)}) cannot exceed remaining balance (${formatCurrency(remaining)}).`);
      return;
    }
    const todayStr = new Date().toISOString().split("T")[0];
    if (!paymentDate || paymentDate > todayStr) {
      setError("Payment date is required and cannot be in the future.");
      return;
    }

    setSubmitting(true);
    try {
      const updated = await addPurchasePayment(purchase.id, {
        payment_date: paymentDate,
        amount_paid: amt,
        payment_method: paymentMethod,
        transaction_reference: txRef.trim() || null,
        notes: notes.trim() || null,
      });
      setLedger(updated);
      setTxRef("");
      setNotes("");
      setAmountPaid(updated.remaining_balance > 0 ? String(updated.remaining_balance) : "");
      onPaymentRecorded();
    } catch (err) {
      setError(extractApiError(err, "Unable to record payment."));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <Modal
      open={open}
      title={`Payments & Balance · ${purchase.purchase_code}`}
      subtitle={`${purchase.item_name} · Purchased ${formatDate(purchase.purchase_date)}`}
      onClose={onClose}
      maxWidth="max-w-2xl"
    >
      {loading && !ledger ? (
        <div className="py-8">
          <LoadingSpinner label="Loading payment history..." />
        </div>
      ) : (
        <div className="space-y-4">
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 rounded-xl border border-slate-200 bg-slate-50 p-3 text-xs">
            <div>
              <p className="text-slate-500">Final Amount</p>
              <p className="font-semibold text-slate-900 mt-0.5">
                {formatCurrency(ledger?.final_amount ?? purchase.final_amount)}
              </p>
            </div>
            <div>
              <p className="text-slate-500">Amount Paid</p>
              <p className="font-semibold text-emerald-800 mt-0.5">
                {formatCurrency(ledger?.amount_paid ?? purchase.amount_paid)}
              </p>
            </div>
            <div>
              <p className="text-slate-500">Remaining Balance</p>
              <p className="font-semibold text-rose-700 mt-0.5">
                {formatCurrency(ledger?.remaining_balance ?? purchase.remaining_balance)}
              </p>
            </div>
            <div>
              <p className="text-slate-500">Status</p>
              <div className="mt-0.5">
                <StatusBadge
                  label={ledger?.payment_status ?? purchase.payment_status}
                  variant={ledger?.payment_status ?? purchase.payment_status}
                />
              </div>
            </div>
          </div>

          {canRecordPayments && (ledger?.remaining_balance ?? 0) > 0.005 && (
            <form
              onSubmit={handleRecordPayment}
              className="rounded-xl border border-emerald-200 bg-emerald-50/40 p-4 space-y-3"
            >
              <p className="text-xs font-semibold text-emerald-950">Add Payment Installment</p>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div>
                  <label className="block text-[11px] font-medium text-slate-700 mb-1">
                    Payment Date *
                  </label>
                  <input
                    type="date"
                    value={paymentDate}
                    onChange={(e) => setPaymentDate(e.target.value)}
                    className="w-full px-3 py-1.5 rounded-lg border border-slate-300 bg-white text-xs"
                    required
                  />
                </div>
                <div>
                  <label className="block text-[11px] font-medium text-slate-700 mb-1">
                    Amount Paid (₹) *
                  </label>
                  <input
                    type="number"
                    step="0.01"
                    min="0.01"
                    value={amountPaid}
                    onChange={(e) => setAmountPaid(e.target.value)}
                    className="w-full px-3 py-1.5 rounded-lg border border-slate-300 bg-white text-xs"
                    required
                  />
                </div>
                <div>
                  <label className="block text-[11px] font-medium text-slate-700 mb-1">
                    Payment Method
                  </label>
                  <select
                    value={paymentMethod}
                    onChange={(e) => setPaymentMethod(e.target.value)}
                    className="w-full px-3 py-1.5 rounded-lg border border-slate-300 bg-white text-xs"
                  >
                    {PAYMENT_METHOD_OPTIONS.map((m) => (
                      <option key={m.value} value={m.value}>
                        {m.label}
                      </option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="block text-[11px] font-medium text-slate-700 mb-1">
                    Transaction Reference
                  </label>
                  <input
                    type="text"
                    value={txRef}
                    onChange={(e) => setTxRef(e.target.value)}
                    placeholder="UTR / Cheque / Receipt ID"
                    className="w-full px-3 py-1.5 rounded-lg border border-slate-300 bg-white text-xs"
                  />
                </div>
              </div>
              <div>
                <input
                  type="text"
                  value={notes}
                  onChange={(e) => setNotes(e.target.value)}
                  placeholder="Optional payment note"
                  className="w-full px-3 py-1.5 rounded-lg border border-slate-300 bg-white text-xs"
                />
              </div>
              <div className="flex justify-end">
                <button
                  type="submit"
                  disabled={submitting}
                  className="px-4 py-1.5 rounded-lg bg-emerald-900 hover:bg-emerald-800 disabled:opacity-60 text-white text-xs font-medium"
                >
                  {submitting ? "Recording..." : "Record Payment"}
                </button>
              </div>
            </form>
          )}

          {error && (
            <div className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700">
              {error}
            </div>
          )}

          <div>
            <h4 className="text-xs font-semibold text-slate-800 mb-2">Payment History</h4>
            <DataTable
              columns={[
                { key: "payment_date", header: "Payment Date", render: (r) => formatDate(r.payment_date) },
                { key: "amount_paid", header: "Amount Paid", render: (r) => formatCurrency(r.amount_paid) },
                {
                  key: "payment_method",
                  header: "Method",
                  render: (r) => <span className="capitalize">{String(r.payment_method).replaceAll("_", " ")}</span>,
                },
                { key: "transaction_reference", header: "Reference", render: (r) => r.transaction_reference || "—" },
                { key: "notes", header: "Notes", render: (r) => r.notes || "—" },
              ]}
              rows={ledger?.payments || []}
              emptyTitle="No payment installments logged yet."
            />
          </div>
        </div>
      )}
    </Modal>
  );
}
