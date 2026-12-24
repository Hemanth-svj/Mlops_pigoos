import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  BarChart3,
  Building2,
  CalendarClock,
  CheckCircle2,
  Clock,
  CreditCard,
  Download,
  Eye,
  FileText,
  IndianRupee,
  Pencil,
  Plus,
  RotateCcw,
  Search,
  ShoppingCart,
  Trash2,
} from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { listBreeds } from "../api/breedService";
import { extractApiError } from "../api/client";
import { listLocations } from "../api/locationService";
import { listPigs } from "../api/pigService";
import {
  deletePurchase,
  downloadPurchaseInvoice,
  exportPurchasesCsv,
  getPurchaseAnalytics,
  getPurchaseSummary,
  listPurchaseCategories,
  listPurchases,
} from "../api/purchaseService";
import {
  deleteSupplier,
  getSupplierDetail,
  listSuppliers,
} from "../api/supplierService";
import ChartCard from "../components/common/ChartCard";
import ConfirmDialog from "../components/common/ConfirmDialog";
import DataTable from "../components/common/DataTable";
import EmptyState from "../components/common/EmptyState";
import ErrorMessage from "../components/common/ErrorMessage";
import LoadingSpinner from "../components/common/LoadingSpinner";
import Modal from "../components/common/Modal";
import StatCard from "../components/common/StatCard";
import StatusBadge from "../components/common/StatusBadge";
import ToastBanner from "../components/common/ToastBanner";
import AppLayout from "../components/layout/AppLayout";
import PaymentModal from "../components/purchases/PaymentModal";
import PurchaseFormModal from "../components/purchases/PurchaseFormModal";
import SupplierFormModal from "../components/purchases/SupplierFormModal";
import { useAuth } from "../context/AuthContext";
import {
  formatCurrency,
  formatDate,
  PAYMENT_STATUS_OPTIONS,
  SUPPLIER_TYPE_OPTIONS,
} from "../utils/formatters";

const CHART_COLORS = ["#14532d", "#166534", "#15803d", "#22c55e", "#0284c7", "#d97706"];

export default function PurchaseManagementPage() {
  const { user, hasRole } = useAuth();
  const canManage = hasRole(["admin", "farm_manager"]);
  const canViewFinanceReports = hasRole(["admin", "farm_manager", "veterinarian"]);

  const [activeTab, setActiveTab] = useState("purchases"); // purchases | suppliers | reports

  const [summary, setSummary] = useState(null);
  const [purchaseTable, setPurchaseTable] = useState({ items: [], total: 0, page: 1, page_size: 10 });
  const [suppliersList, setSuppliersList] = useState({ items: [], total: 0 });
  const [allSuppliers, setAllSuppliers] = useState([]);
  const [categories, setCategories] = useState([]);
  const [pigs, setPigs] = useState([]);
  const [breeds, setBreeds] = useState([]);
  const [locations, setLocations] = useState([]);
  const [analytics, setAnalytics] = useState(null);

  // Purchase filters
  const [search, setSearch] = useState("");
  const [catFilter, setCatFilter] = useState("");
  const [supFilter, setSupFilter] = useState("");
  const [payFilter, setPayFilter] = useState("");
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");
  const [sortBy, setSortBy] = useState("purchase_date");
  const [sortOrder, setSortOrder] = useState("desc");
  const [page, setPage] = useState(1);

  // Supplier filters
  const [supSearch, setSupSearch] = useState("");
  const [supTypeFilter, setSupTypeFilter] = useState("");
  const [supActiveFilter, setSupActiveFilter] = useState("");

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [toast, setToast] = useState("");

  // Modals
  const [purchaseModalOpen, setPurchaseModalOpen] = useState(false);
  const [purchaseMode, setPurchaseMode] = useState("create");
  const [editingPurchase, setEditingPurchase] = useState(null);
  const [viewingPurchase, setViewingPurchase] = useState(null);
  const [paymentPurchase, setPaymentPurchase] = useState(null);
  const [deletePurchaseTarget, setDeletePurchaseTarget] = useState(null);

  const [supplierModalOpen, setSupplierModalOpen] = useState(false);
  const [supplierMode, setSupplierMode] = useState("create");
  const [editingSupplier, setEditingSupplier] = useState(null);
  const [supplierDetail, setSupplierDetail] = useState(null);
  const [deleteSupplierTarget, setDeleteSupplierTarget] = useState(null);
  const [archiveSupplierTarget, setArchiveSupplierTarget] = useState(null);

  const loadReferences = useCallback(async () => {
    try {
      const requests = [
        listPurchaseCategories(),
        listPigs({ is_active: true, page_size: 100 }),
        listBreeds({ include_inactive: true }),
        listLocations(),
      ];
      if (canViewFinanceReports) {
        requests.push(listSuppliers({ page_size: 100 }));
      }
      const [catRes, pigRes, breedRes, locRes, supRes] = await Promise.all(requests);
      setCategories(catRes || []);
      setPigs(pigRes?.items || []);
      setBreeds(breedRes || []);
      setLocations(locRes || []);
      if (supRes) {
        setAllSuppliers(supRes.items || []);
      }
    } catch {
      // Main loader reports access/network issues
    }
  }, [canViewFinanceReports]);

  const loadPurchasesData = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const reqs = [
        getPurchaseSummary(),
        listPurchases({
          search: search.trim() || undefined,
          category: catFilter || undefined,
          supplier_id: supFilter || undefined,
          payment_status: payFilter || undefined,
          date_from: dateFrom || undefined,
          date_to: dateTo || undefined,
          sort_by: sortBy,
          sort_order: sortOrder,
          page,
          page_size: 10,
        }),
      ];
      if (canViewFinanceReports) {
        reqs.push(
          getPurchaseAnalytics({
            date_from: dateFrom || undefined,
            date_to: dateTo || undefined,
            category: catFilter || undefined,
            supplier_id: supFilter || undefined,
          })
        );
      }
      const [sumRes, listRes, anaRes] = await Promise.all(reqs);
      setSummary(sumRes);
      setPurchaseTable(listRes);
      if (anaRes) setAnalytics(anaRes);
    } catch (err) {
      setError(extractApiError(err, "Failed to load purchase records."));
    } finally {
      setLoading(false);
    }
  }, [search, catFilter, supFilter, payFilter, dateFrom, dateTo, sortBy, sortOrder, page, canViewFinanceReports]);

  const loadSuppliersList = useCallback(async () => {
    if (!canViewFinanceReports) return;
    try {
      const data = await listSuppliers({
        search: supSearch.trim() || undefined,
        supplier_type: supTypeFilter || undefined,
        is_active: supActiveFilter === "" ? undefined : supActiveFilter === "true",
        page_size: 100,
      });
      setSuppliersList(data);
    } catch (err) {
      setError(extractApiError(err, "Failed to load suppliers."));
    }
  }, [canViewFinanceReports, supSearch, supTypeFilter, supActiveFilter]);

  useEffect(() => {
    loadReferences();
  }, [loadReferences]);

  useEffect(() => {
    loadPurchasesData();
  }, [loadPurchasesData]);

  useEffect(() => {
    loadSuppliersList();
  }, [loadSuppliersList]);

  const handleClearFilters = () => {
    setSearch("");
    setCatFilter("");
    setSupFilter("");
    setPayFilter("");
    setDateFrom("");
    setDateTo("");
    setSortBy("purchase_date");
    setSortOrder("desc");
    setPage(1);
  };

  const handleExportCsv = async () => {
    try {
      await exportPurchasesCsv({
        search: search.trim() || undefined,
        category: catFilter || undefined,
        supplier_id: supFilter || undefined,
        payment_status: payFilter || undefined,
        date_from: dateFrom || undefined,
        date_to: dateTo || undefined,
      });
      setToast("Purchase records exported to CSV.");
    } catch (err) {
      setError(extractApiError(err, "CSV export failed."));
    }
  };

  const handleDeletePurchase = async () => {
    if (!deletePurchaseTarget) return;
    try {
      await deletePurchase(deletePurchaseTarget.id);
      setToast(`Purchase '${deletePurchaseTarget.purchase_code}' deleted.`);
      setDeletePurchaseTarget(null);
      loadPurchasesData();
    } catch (err) {
      setError(extractApiError(err, "Unable to delete purchase."));
      setDeletePurchaseTarget(null);
    }
  };

  const handleOpenSupplierDetail = async (sup) => {
    try {
      const detail = await getSupplierDetail(sup.id);
      setSupplierDetail(detail);
    } catch (err) {
      setError(extractApiError(err, "Unable to load supplier purchase history."));
    }
  };

  const handleDeleteSupplier = async () => {
    if (!deleteSupplierTarget) return;
    const target = deleteSupplierTarget;
    setDeleteSupplierTarget(null);
    try {
      await deleteSupplier(target.id, false);
      setToast(`Supplier '${target.supplier_name}' deleted.`);
      loadSuppliersList();
      loadReferences();
    } catch (err) {
      if (err?.response?.status === 409) {
        setArchiveSupplierTarget(target);
      } else {
        setError(extractApiError(err, "Failed to delete supplier."));
      }
    }
  };

  const handleArchiveSupplier = async () => {
    if (!archiveSupplierTarget) return;
    const target = archiveSupplierTarget;
    setArchiveSupplierTarget(null);
    try {
      await deleteSupplier(target.id, true);
      setToast(`Supplier '${target.supplier_name}' marked inactive.`);
      loadSuppliersList();
      loadReferences();
    } catch (err) {
      setError(extractApiError(err, "Failed to mark supplier inactive."));
    }
  };

  const purchaseColumns = [
    {
      key: "purchase_code",
      header: "Purchase ID",
      render: (r) => <span className="font-semibold text-slate-900">{r.purchase_code}</span>,
    },
    { key: "purchase_date", header: "Date", render: (r) => formatDate(r.purchase_date) },
    { key: "supplier_name", header: "Supplier", render: (r) => r.supplier_name || "—" },
    {
      key: "category",
      header: "Category",
      render: (r) => (
        <span className="capitalize">{String(r.category).replaceAll("_", " ")}</span>
      ),
    },
    {
      key: "item_name",
      header: "Item",
      render: (r) => (
        <div>
          <p className="font-medium text-slate-900">{r.item_name}</p>
          {r.pig_code && (
            <Link to={`/pigs/${r.pig_id}`} className="text-[11px] text-emerald-800 hover:underline">
              Linked Pig: {r.pig_code}
            </Link>
          )}
        </div>
      ),
    },
    {
      key: "quantity",
      header: "Qty / Receipt",
      render: (r) => (
        <div>
          <p>
            {r.quantity} {r.unit}
          </p>
          <StatusBadge label={r.receipt_status} variant={r.receipt_status} />
        </div>
      ),
    },
    {
      key: "final_amount",
      header: "Total / Balance",
      render: (r) => (
        <div>
          <p className="font-semibold text-slate-900">{formatCurrency(r.final_amount)}</p>
          {r.remaining_balance > 0 && (
            <p className="text-[11px] text-rose-700">Bal: {formatCurrency(r.remaining_balance)}</p>
          )}
        </div>
      ),
    },
    {
      key: "payment_status",
      header: "Payment",
      render: (r) => <StatusBadge label={r.payment_status} variant={r.payment_status} />,
    },
    {
      key: "batch_or_invoice_no",
      header: "Invoice",
      render: (r) => (
        <div className="flex items-center gap-1">
          <span>{r.batch_or_invoice_no || "—"}</span>
          {r.has_invoice_attachment && <FileText className="w-3.5 h-3.5 text-emerald-700" />}
        </div>
      ),
    },
    {
      key: "actions",
      header: "Actions",
      render: (r) => (
        <div className="flex items-center gap-1.5">
          <button
            type="button"
            onClick={() => setViewingPurchase(r)}
            className="inline-flex items-center gap-1 px-2 py-1 rounded border border-slate-200 text-[11px] font-medium text-slate-700 hover:bg-slate-50"
          >
            <Eye className="w-3 h-3" />
            View
          </button>
          {canViewFinanceReports && (
            <button
              type="button"
              onClick={() => setPaymentPurchase(r)}
              className="inline-flex items-center gap-1 px-2 py-1 rounded border border-emerald-200 bg-emerald-50 text-[11px] font-medium text-emerald-800 hover:bg-emerald-100"
            >
              <CreditCard className="w-3 h-3" />
              Pay
            </button>
          )}
          {canManage && (
            <button
              type="button"
              onClick={() => {
                setPurchaseMode("edit");
                setEditingPurchase(r);
                setPurchaseModalOpen(true);
              }}
              className="inline-flex items-center gap-1 px-2 py-1 rounded border border-slate-200 text-[11px] font-medium text-slate-700 hover:bg-slate-50"
            >
              <Pencil className="w-3 h-3" />
              Edit
            </button>
          )}
          {canManage && (
            <button
              type="button"
              onClick={() => setDeletePurchaseTarget(r)}
              className="inline-flex items-center gap-1 px-2 py-1 rounded border border-rose-200 text-[11px] font-medium text-rose-700 hover:bg-rose-50"
            >
              <Trash2 className="w-3 h-3" />
              Delete
            </button>
          )}
        </div>
      ),
    },
  ];

  const supplierColumns = [
    {
      key: "supplier_code",
      header: "Supplier ID",
      render: (s) => <span className="font-semibold text-slate-900">{s.supplier_code}</span>,
    },
    { key: "supplier_name", header: "Supplier Name" },
    {
      key: "supplier_type",
      header: "Type",
      render: (s) => <span className="capitalize">{s.supplier_type}</span>,
    },
    {
      key: "contact",
      header: "Contact / Phone / Email",
      render: (s) => (
        <div className="text-xs">
          <p className="font-medium text-slate-800">{s.contact_person || "—"}</p>
          <p className="text-[11px] text-slate-500">
            {[s.phone, s.email].filter(Boolean).join(" · ") || "—"}
          </p>
        </div>
      ),
    },
    { key: "gst_number", header: "GST No.", render: (s) => s.gst_number || "—" },
    {
      key: "spend",
      header: "Purchases / Spend",
      render: (s) => (
        <span>
          {s.purchase_count} ({formatCurrency(s.total_spend)})
        </span>
      ),
    },
    {
      key: "is_active",
      header: "Status",
      render: (s) => (
        <StatusBadge
          label={s.is_active ? "active" : "inactive"}
          variant={s.is_active ? "active" : "inactive"}
        />
      ),
    },
    {
      key: "actions",
      header: "Actions",
      render: (s) => (
        <div className="flex items-center gap-1.5">
          <button
            type="button"
            onClick={() => handleOpenSupplierDetail(s)}
            className="inline-flex items-center gap-1 px-2 py-1 rounded border border-slate-200 text-[11px] font-medium text-slate-700 hover:bg-slate-50"
          >
            <Eye className="w-3 h-3" />
            History
          </button>
          {canManage && (
            <>
              <button
                type="button"
                onClick={() => {
                  setSupplierMode("edit");
                  setEditingSupplier(s);
                  setSupplierModalOpen(true);
                }}
                className="inline-flex items-center gap-1 px-2 py-1 rounded border border-slate-200 text-[11px] font-medium text-slate-700 hover:bg-slate-50"
              >
                <Pencil className="w-3 h-3" />
                Edit
              </button>
              <button
                type="button"
                onClick={() => setDeleteSupplierTarget(s)}
                className="inline-flex items-center gap-1 px-2 py-1 rounded border border-rose-200 text-[11px] font-medium text-rose-700 hover:bg-rose-50"
              >
                <Trash2 className="w-3 h-3" />
                Delete
              </button>
            </>
          )}
        </div>
      ),
    },
  ];

  const totalPages = Math.max(
    1,
    Math.ceil((purchaseTable.total || 0) / (purchaseTable.page_size || 10))
  );

  return (
    <AppLayout pageTitle="Purchase Management">
      <div className="space-y-5">
        {/* Page Header */}
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div>
            <h2 className="text-lg font-semibold text-slate-900">
              Farm Procurement, Suppliers &amp; Payment Tracking
            </h2>
            <p className="text-xs text-slate-500">
              Manage feed, veterinary supplies, livestock purchases, installment payments, and vendor ledgers.
            </p>
          </div>
          {canManage && (
            <div className="flex flex-wrap items-center gap-2">
              <button
                type="button"
                onClick={handleExportCsv}
                className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg border border-slate-200 bg-white hover:bg-slate-50 text-slate-700 text-xs font-medium"
              >
                <Download className="w-3.5 h-3.5" />
                Export CSV
              </button>
              <button
                type="button"
                onClick={() => {
                  setSupplierMode("create");
                  setEditingSupplier(null);
                  setSupplierModalOpen(true);
                }}
                className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg border border-emerald-800 bg-white hover:bg-emerald-50 text-emerald-900 text-xs font-medium"
              >
                <Building2 className="w-4 h-4" />
                Add Supplier
              </button>
              <button
                type="button"
                onClick={() => {
                  setPurchaseMode("create");
                  setEditingPurchase(null);
                  setPurchaseModalOpen(true);
                }}
                className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-emerald-900 hover:bg-emerald-800 text-white text-xs font-medium"
              >
                <Plus className="w-4 h-4" />
                Add Purchase
              </button>
            </div>
          )}
        </div>

        <ToastBanner message={toast} onDismiss={() => setToast("")} />
        {error && <ErrorMessage message={error} onRetry={loadPurchasesData} />}

        {/* Tab Bar */}
        <div className="flex flex-wrap gap-2 border-b border-slate-200 pb-2">
          <button
            type="button"
            onClick={() => setActiveTab("purchases")}
            className={`inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-lg text-xs font-medium ${
              activeTab === "purchases"
                ? "bg-emerald-900 text-white"
                : "bg-white border border-slate-200 text-slate-700 hover:bg-slate-50"
            }`}
          >
            <ShoppingCart className="w-3.5 h-3.5" />
            Overview &amp; Purchases ({summary?.total_records ?? 0})
          </button>
          {canViewFinanceReports && (
            <>
              <button
                type="button"
                onClick={() => setActiveTab("suppliers")}
                className={`inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-lg text-xs font-medium ${
                  activeTab === "suppliers"
                    ? "bg-emerald-900 text-white"
                    : "bg-white border border-slate-200 text-slate-700 hover:bg-slate-50"
                }`}
              >
                <Building2 className="w-3.5 h-3.5" />
                Suppliers ({suppliersList.total ?? allSuppliers.length})
              </button>
              <button
                type="button"
                onClick={() => setActiveTab("reports")}
                className={`inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-lg text-xs font-medium ${
                  activeTab === "reports"
                    ? "bg-emerald-900 text-white"
                    : "bg-white border border-slate-200 text-slate-700 hover:bg-slate-50"
                }`}
              >
                <BarChart3 className="w-3.5 h-3.5" />
                Reports &amp; Analytics
              </button>
            </>
          )}
        </div>

        {/* TAB 1: OVERVIEW & PURCHASES */}
        {activeTab === "purchases" && (
          <div className="space-y-5">
            {/* KPI Cards */}
            <section className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
              <StatCard
                title="Total Purchase Records"
                value={summary?.total_records ?? 0}
                icon={ShoppingCart}
              />
              <StatCard
                title="Total Expenditure"
                value={formatCurrency(summary?.total_spend ?? 0)}
                icon={IndianRupee}
              />
              <StatCard
                title="Purchases This Month"
                value={summary?.this_month_count ?? 0}
                subtitle={`Spend: ${formatCurrency(summary?.this_month_spend ?? 0)}`}
                icon={CalendarClock}
              />
              <StatCard
                title="Pending Payments"
                value={summary?.pending_count ?? 0}
                subtitle={`Due: ${formatCurrency(summary?.pending_amount ?? 0)}`}
                icon={Clock}
                tone={(summary?.pending_count ?? 0) > 0 ? "warning" : "neutral"}
              />
              <StatCard
                title="Fully Paid Purchases"
                value={summary?.paid_count ?? 0}
                subtitle={`Settled: ${formatCurrency(summary?.paid_amount ?? 0)}`}
                icon={CheckCircle2}
              />
              <StatCard
                title="Partially Paid"
                value={summary?.partially_paid_count ?? 0}
                subtitle={`Remaining: ${formatCurrency(summary?.partially_paid_amount ?? 0)}`}
                icon={CreditCard}
                tone={(summary?.partially_paid_count ?? 0) > 0 ? "warning" : "neutral"}
              />
            </section>

            {/* Category Breakdown & Recent Purchases */}
            <section className="grid grid-cols-1 lg:grid-cols-2 gap-4">
              <ChartCard
                title="Expenditure by Category"
                subtitle="Cumulative farm spend from recorded purchases"
              >
                {(summary?.by_category || []).length > 0 ? (
                  <ResponsiveContainer width="100%" height={220}>
                    <BarChart
                      data={summary.by_category}
                      margin={{ top: 10, right: 16, left: 0, bottom: 5 }}
                    >
                      <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                      <XAxis dataKey="category" tick={{ fontSize: 11 }} />
                      <YAxis tick={{ fontSize: 11 }} />
                      <Tooltip formatter={(val) => formatCurrency(val)} />
                      <Bar dataKey="total_spend" name="Spend" fill="#166534" radius={[6, 6, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                ) : (
                  <EmptyState
                    title="No purchase records yet."
                    description="Record your first farm purchase to view category expenditure."
                  />
                )}
              </ChartCard>

              <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm space-y-2.5">
                <h3 className="text-sm font-semibold text-slate-900">Recent Purchases</h3>
                {(summary?.recent_purchases || []).length === 0 ? (
                  <EmptyState
                    title="No recent purchases."
                    description="Latest procurement entries and invoices will appear here."
                  />
                ) : (
                  <div className="space-y-2 max-h-56 overflow-y-auto">
                    {summary.recent_purchases.map((p) => (
                      <div
                        key={p.id}
                        className="rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-xs flex items-center justify-between gap-2"
                      >
                        <div className="min-w-0">
                          <p className="font-semibold text-slate-900 truncate">
                            {p.purchase_code} · {p.item_name}
                          </p>
                          <p className="text-[11px] text-slate-600 truncate">
                            {formatDate(p.purchase_date)} · {p.supplier_name || "No supplier"} ·{" "}
                            {formatCurrency(p.final_amount)}
                          </p>
                        </div>
                        <StatusBadge label={p.payment_status} variant={p.payment_status} />
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </section>

            {/* Filter Toolbar */}
            <section className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm space-y-3">
              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-7 gap-3">
                <div className="relative lg:col-span-2">
                  <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
                  <input
                    type="text"
                    value={search}
                    onChange={(e) => {
                      setSearch(e.target.value);
                      setPage(1);
                    }}
                    placeholder="Search Purchase ID, item, supplier, or invoice..."
                    className="w-full pl-9 pr-3 py-2 rounded-lg border border-slate-300 text-xs"
                  />
                </div>

                <select
                  value={catFilter}
                  onChange={(e) => {
                    setCatFilter(e.target.value);
                    setPage(1);
                  }}
                  className="px-3 py-2 rounded-lg border border-slate-300 text-xs bg-white"
                >
                  <option value="">All Categories</option>
                  {categories.map((c) => (
                    <option key={c.code} value={c.code}>
                      {c.label}
                    </option>
                  ))}
                </select>

                <select
                  value={supFilter}
                  onChange={(e) => {
                    setSupFilter(e.target.value);
                    setPage(1);
                  }}
                  className="px-3 py-2 rounded-lg border border-slate-300 text-xs bg-white"
                >
                  <option value="">All Suppliers</option>
                  {allSuppliers.map((s) => (
                    <option key={s.id} value={s.id}>
                      {s.supplier_name}
                    </option>
                  ))}
                </select>

                <select
                  value={payFilter}
                  onChange={(e) => {
                    setPayFilter(e.target.value);
                    setPage(1);
                  }}
                  className="px-3 py-2 rounded-lg border border-slate-300 text-xs bg-white"
                >
                  <option value="">All Payment Statuses</option>
                  {PAYMENT_STATUS_OPTIONS.map((p) => (
                    <option key={p.value} value={p.value}>
                      {p.label}
                    </option>
                  ))}
                </select>

                <input
                  type="date"
                  aria-label="Date From"
                  value={dateFrom}
                  onChange={(e) => {
                    setDateFrom(e.target.value);
                    setPage(1);
                  }}
                  className="px-2.5 py-2 rounded-lg border border-slate-300 text-xs"
                />

                <div className="flex items-center gap-2">
                  <select
                    value={`${sortBy}:${sortOrder}`}
                    onChange={(e) => {
                      const [sb, so] = e.target.value.split(":");
                      setSortBy(sb);
                      setSortOrder(so);
                      setPage(1);
                    }}
                    className="flex-1 px-2 py-2 rounded-lg border border-slate-300 text-xs bg-white"
                  >
                    <option value="purchase_date:desc">Latest Date</option>
                    <option value="purchase_date:asc">Oldest Date</option>
                    <option value="final_amount:desc">Highest Amount</option>
                    <option value="final_amount:asc">Lowest Amount</option>
                  </select>
                  <button
                    type="button"
                    onClick={handleClearFilters}
                    className="inline-flex items-center gap-1 px-2.5 py-2 rounded-lg border border-slate-200 text-xs font-medium text-slate-700 hover:bg-slate-50"
                  >
                    <RotateCcw className="w-3.5 h-3.5" />
                    Clear
                  </button>
                </div>
              </div>
            </section>

            {/* Purchase History Table */}
            <section className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm space-y-4">
              {loading ? (
                <div className="py-10">
                  <LoadingSpinner label="Loading purchase records..." size="lg" />
                </div>
              ) : (
                <>
                  <DataTable
                    columns={purchaseColumns}
                    rows={purchaseTable.items || []}
                    emptyTitle="No purchase records found."
                    emptyDescription="Add a farm purchase or livestock acquisition record to get started."
                  />

                  <div className="flex items-center justify-between text-xs text-slate-600 pt-2 border-t border-slate-100">
                    <span>
                      Total: <strong>{purchaseTable.total}</strong> record(s) · Page {purchaseTable.page} of{" "}
                      {totalPages}
                    </span>
                    <div className="flex items-center gap-2">
                      <button
                        type="button"
                        disabled={page <= 1}
                        onClick={() => setPage((p) => Math.max(1, p - 1))}
                        className="px-3 py-1 rounded border border-slate-200 disabled:opacity-50 hover:bg-slate-50"
                      >
                        Previous
                      </button>
                      <button
                        type="button"
                        disabled={page >= totalPages}
                        onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
                        className="px-3 py-1 rounded border border-slate-200 disabled:opacity-50 hover:bg-slate-50"
                      >
                        Next
                      </button>
                    </div>
                  </div>
                </>
              )}
            </section>
          </div>
        )}

        {/* TAB 2: SUPPLIERS */}
        {activeTab === "suppliers" && canViewFinanceReports && (
          <div className="space-y-4">
            <section className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
              <div className="grid grid-cols-1 sm:grid-cols-4 gap-3">
                <div className="relative sm:col-span-2">
                  <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
                  <input
                    type="text"
                    value={supSearch}
                    onChange={(e) => setSupSearch(e.target.value)}
                    placeholder="Search supplier name, code, contact, phone, or GST..."
                    className="w-full pl-9 pr-3 py-2 rounded-lg border border-slate-300 text-xs"
                  />
                </div>
                <select
                  value={supTypeFilter}
                  onChange={(e) => setSupTypeFilter(e.target.value)}
                  className="px-3 py-2 rounded-lg border border-slate-300 text-xs bg-white"
                >
                  <option value="">All Supplier Types</option>
                  {SUPPLIER_TYPE_OPTIONS.map((t) => (
                    <option key={t.value} value={t.value}>
                      {t.label}
                    </option>
                  ))}
                </select>
                <select
                  value={supActiveFilter}
                  onChange={(e) => setSupActiveFilter(e.target.value)}
                  className="px-3 py-2 rounded-lg border border-slate-300 text-xs bg-white"
                >
                  <option value="">All Statuses</option>
                  <option value="true">Active Only</option>
                  <option value="false">Inactive Only</option>
                </select>
              </div>
            </section>

            <section className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
              <DataTable
                columns={supplierColumns}
                rows={suppliersList.items || []}
                emptyTitle="No suppliers registered yet."
                emptyDescription="Add verified suppliers to track procurement spend and vendor purchase history."
              />
            </section>
          </div>
        )}

        {/* TAB 3: REPORTS & ANALYTICS */}
        {activeTab === "reports" && canViewFinanceReports && (
          <div className="space-y-5">
            <section className="grid grid-cols-1 lg:grid-cols-2 gap-5">
              <ChartCard
                title="Monthly Purchase Expenditure"
                subtitle="Aggregated spend per calendar month"
              >
                {analytics?.monthly_expenditure?.length > 0 ? (
                  <ResponsiveContainer width="100%" height={240}>
                    <BarChart
                      data={analytics.monthly_expenditure}
                      margin={{ top: 10, right: 16, left: 0, bottom: 5 }}
                    >
                      <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                      <XAxis dataKey="month" tick={{ fontSize: 11 }} />
                      <YAxis tick={{ fontSize: 11 }} />
                      <Tooltip formatter={(val) => formatCurrency(val)} />
                      <Bar dataKey="total_spend" name="Spend" fill="#14532d" radius={[6, 6, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                ) : (
                  <EmptyState title="No monthly data available." description="Create purchases to view monthly trends." />
                )}
              </ChartCard>

              <ChartCard
                title="Expenditure by Supplier"
                subtitle="Total spend across registered vendors"
              >
                {analytics?.by_supplier?.length > 0 ? (
                  <ResponsiveContainer width="100%" height={240}>
                    <BarChart
                      data={analytics.by_supplier}
                      margin={{ top: 10, right: 16, left: 0, bottom: 5 }}
                    >
                      <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                      <XAxis dataKey="supplier_name" tick={{ fontSize: 11 }} />
                      <YAxis tick={{ fontSize: 11 }} />
                      <Tooltip formatter={(val) => formatCurrency(val)} />
                      <Bar dataKey="total_spend" name="Vendor Spend" fill="#15803d" radius={[6, 6, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                ) : (
                  <EmptyState title="No supplier expenditure data." description="Link suppliers to purchases to inspect vendor totals." />
                )}
              </ChartCard>

              <ChartCard
                title="Expenditure Share by Category"
                subtitle="Category proportion of total procurement spend"
              >
                {analytics?.by_category?.length > 0 ? (
                  <ResponsiveContainer width="100%" height={240}>
                    <PieChart>
                      <Pie
                        data={analytics.by_category}
                        dataKey="total_spend"
                        nameKey="category"
                        cx="50%"
                        cy="50%"
                        innerRadius={50}
                        outerRadius={82}
                        paddingAngle={2}
                      >
                        {analytics.by_category.map((entry, idx) => (
                          <Cell key={entry.category} fill={CHART_COLORS[idx % CHART_COLORS.length]} />
                        ))}
                      </Pie>
                      <Tooltip formatter={(val) => formatCurrency(val)} />
                      <Legend wrapperStyle={{ fontSize: "11px" }} />
                    </PieChart>
                  </ResponsiveContainer>
                ) : (
                  <EmptyState title="No category share data." description="Add purchases to see category distribution." />
                )}
              </ChartCard>

              <ChartCard
                title="Paid vs Outstanding Payment Breakdown"
                subtitle="Settled totals and unpaid balances by status"
              >
                {analytics?.payment_breakdown?.length > 0 ? (
                  <ResponsiveContainer width="100%" height={240}>
                    <BarChart
                      data={analytics.payment_breakdown}
                      margin={{ top: 10, right: 16, left: 0, bottom: 5 }}
                    >
                      <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                      <XAxis dataKey="status" tick={{ fontSize: 11 }} />
                      <YAxis tick={{ fontSize: 11 }} />
                      <Tooltip formatter={(val) => formatCurrency(val)} />
                      <Legend wrapperStyle={{ fontSize: "11px" }} />
                      <Bar dataKey="total_amount" name="Total Amount" fill="#166534" radius={[4, 4, 0, 0]} />
                      <Bar dataKey="outstanding_amount" name="Outstanding" fill="#dc2626" radius={[4, 4, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                ) : (
                  <EmptyState title="No payment data available." description="Payment status totals appear here." />
                )}
              </ChartCard>
            </section>
          </div>
        )}
      </div>

      {/* Purchase Form Modal */}
      <PurchaseFormModal
        open={purchaseModalOpen}
        mode={purchaseMode}
        initialPurchase={editingPurchase}
        suppliers={allSuppliers}
        categories={categories}
        pigs={pigs}
        breeds={breeds}
        locations={locations}
        currentUserName={user?.full_name || ""}
        onClose={() => setPurchaseModalOpen(false)}
        onSuccess={() => {
          setPurchaseModalOpen(false);
          setToast(purchaseMode === "edit" ? "Purchase record updated." : "Purchase record saved.");
          loadPurchasesData();
          loadSuppliersList();
          loadReferences();
        }}
      />

      {/* Supplier Form Modal */}
      <SupplierFormModal
        open={supplierModalOpen}
        mode={supplierMode}
        initialSupplier={editingSupplier}
        onClose={() => setSupplierModalOpen(false)}
        onSuccess={() => {
          setSupplierModalOpen(false);
          setToast(supplierMode === "edit" ? "Supplier updated." : "Supplier registered.");
          loadSuppliersList();
          loadReferences();
        }}
      />

      {/* Payment Ledger Modal */}
      <PaymentModal
        open={Boolean(paymentPurchase)}
        purchase={paymentPurchase}
        canRecordPayments={canManage}
        onClose={() => setPaymentPurchase(null)}
        onPaymentRecorded={() => {
          setToast("Payment installment recorded and balance updated.");
          loadPurchasesData();
          loadSuppliersList();
        }}
      />

      {/* View Purchase Details Modal */}
      <Modal
        open={Boolean(viewingPurchase)}
        title={viewingPurchase ? `Purchase · ${viewingPurchase.purchase_code}` : "Purchase Details"}
        subtitle={
          viewingPurchase
            ? `${viewingPurchase.item_name} · ${formatDate(viewingPurchase.purchase_date)}`
            : ""
        }
        onClose={() => setViewingPurchase(null)}
        maxWidth="max-w-2xl"
      >
        {viewingPurchase && (
          <div className="space-y-4 text-xs">
            <div className="grid grid-cols-2 sm:grid-cols-3 gap-3">
              <div>
                <p className="text-slate-500">Supplier</p>
                <p className="font-semibold text-slate-900">
                  {viewingPurchase.supplier_name || "—"}
                </p>
              </div>
              <div>
                <p className="text-slate-500">Category</p>
                <p className="font-semibold text-slate-900 capitalize">
                  {viewingPurchase.category.replaceAll("_", " ")}
                </p>
              </div>
              <div>
                <p className="text-slate-500">Invoice Number</p>
                <p className="font-semibold text-slate-900">
                  {viewingPurchase.batch_or_invoice_no || "—"}
                </p>
              </div>
              <div>
                <p className="text-slate-500">Quantity &amp; Unit Price</p>
                <p className="font-semibold text-slate-900">
                  {viewingPurchase.quantity} {viewingPurchase.unit} ×{" "}
                  {formatCurrency(viewingPurchase.unit_cost)}
                </p>
              </div>
              <div>
                <p className="text-slate-500">Subtotal / Tax / Discount</p>
                <p className="font-semibold text-slate-900">
                  {formatCurrency(viewingPurchase.total_cost)} +{" "}
                  {formatCurrency(viewingPurchase.tax_amount)} −{" "}
                  {formatCurrency(viewingPurchase.discount_amount)}
                </p>
              </div>
              <div>
                <p className="text-slate-500">Final Amount</p>
                <p className="font-semibold text-emerald-900">
                  {formatCurrency(viewingPurchase.final_amount)}
                </p>
              </div>
              <div>
                <p className="text-slate-500">Paid / Remaining Balance</p>
                <p className="font-semibold text-slate-900">
                  {formatCurrency(viewingPurchase.amount_paid)} /{" "}
                  {formatCurrency(viewingPurchase.remaining_balance)}
                </p>
              </div>
              <div>
                <p className="text-slate-500">Receipt Status</p>
                <StatusBadge
                  label={viewingPurchase.receipt_status}
                  variant={viewingPurchase.receipt_status}
                />
              </div>
              <div>
                <p className="text-slate-500">Received Qty / By</p>
                <p className="font-semibold text-slate-900">
                  {viewingPurchase.received_quantity != null
                    ? `${viewingPurchase.received_quantity} ${viewingPurchase.unit}`
                    : "Pending"}
                  {viewingPurchase.received_by ? ` (${viewingPurchase.received_by})` : ""}
                </p>
              </div>
            </div>

            {viewingPurchase.pig_id && (
              <div className="rounded-lg border border-emerald-200 bg-emerald-50/50 p-3">
                Linked Livestock Pig:{" "}
                <Link
                  to={`/pigs/${viewingPurchase.pig_id}`}
                  className="font-semibold text-emerald-800 hover:underline"
                >
                  {viewingPurchase.pig_code || `Pig #${viewingPurchase.pig_id}`}
                </Link>
              </div>
            )}

            {viewingPurchase.has_invoice_attachment && (
              <div className="flex items-center justify-between rounded-lg border border-slate-200 bg-slate-50 p-3">
                <span>
                  Invoice Attachment: <strong>{viewingPurchase.invoice_file_name}</strong>
                </span>
                <button
                  type="button"
                  onClick={() =>
                    downloadPurchaseInvoice(
                      viewingPurchase.id,
                      viewingPurchase.invoice_file_name || "invoice"
                    )
                  }
                  className="inline-flex items-center gap-1 px-3 py-1 rounded bg-white border border-slate-200 text-xs font-medium text-emerald-800 hover:bg-emerald-50"
                >
                  <Download className="w-3.5 h-3.5" />
                  Download
                </button>
              </div>
            )}

            {viewingPurchase.notes && (
              <div>
                <p className="text-slate-500 mb-1">Notes</p>
                <p className="text-slate-800 whitespace-pre-wrap">{viewingPurchase.notes}</p>
              </div>
            )}
          </div>
        )}
      </Modal>

      {/* Supplier History Modal */}
      <Modal
        open={Boolean(supplierDetail)}
        title={
          supplierDetail
            ? `${supplierDetail.supplier.supplier_name} (${supplierDetail.supplier.supplier_code})`
            : "Supplier Details"
        }
        subtitle={
          supplierDetail
            ? `${supplierDetail.supplier.supplier_type} · Total Spend: ${formatCurrency(
                supplierDetail.supplier.total_spend
              )}`
            : ""
        }
        onClose={() => setSupplierDetail(null)}
        maxWidth="max-w-3xl"
      >
        {supplierDetail && (
          <div className="space-y-4 text-xs">
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 rounded-lg bg-slate-50 border border-slate-200 p-3">
              <div>
                <p className="text-slate-500">Contact</p>
                <p className="font-semibold text-slate-900">
                  {supplierDetail.supplier.contact_person || "—"}
                </p>
              </div>
              <div>
                <p className="text-slate-500">Phone</p>
                <p className="font-semibold text-slate-900">{supplierDetail.supplier.phone || "—"}</p>
              </div>
              <div>
                <p className="text-slate-500">Email</p>
                <p className="font-semibold text-slate-900">{supplierDetail.supplier.email || "—"}</p>
              </div>
              <div>
                <p className="text-slate-500">GST Number</p>
                <p className="font-semibold text-slate-900">
                  {supplierDetail.supplier.gst_number || "—"}
                </p>
              </div>
            </div>

            <DataTable
              columns={[
                { key: "purchase_code", header: "Purchase ID" },
                { key: "purchase_date", header: "Date", render: (r) => formatDate(r.purchase_date) },
                { key: "item_name", header: "Item" },
                { key: "final_amount", header: "Amount", render: (r) => formatCurrency(r.final_amount) },
                {
                  key: "payment_status",
                  header: "Payment",
                  render: (r) => <StatusBadge label={r.payment_status} variant={r.payment_status} />,
                },
              ]}
              rows={supplierDetail.purchases || []}
              emptyTitle="No purchases linked to this supplier yet."
            />
          </div>
        )}
      </Modal>

      <ConfirmDialog
        open={Boolean(deletePurchaseTarget)}
        title="Delete Purchase Record"
        message={`Delete purchase '${deletePurchaseTarget?.purchase_code}'? Records with recorded payments cannot be deleted.`}
        confirmLabel="Delete"
        variant="danger"
        onConfirm={handleDeletePurchase}
        onCancel={() => setDeletePurchaseTarget(null)}
      />

      <ConfirmDialog
        open={Boolean(deleteSupplierTarget)}
        title="Delete Supplier"
        message={`Delete supplier '${deleteSupplierTarget?.supplier_name}'? Linked vendors will prompt to deactivate instead.`}
        confirmLabel="Delete"
        variant="danger"
        onConfirm={handleDeleteSupplier}
        onCancel={() => setDeleteSupplierTarget(null)}
      />

      <ConfirmDialog
        open={Boolean(archiveSupplierTarget)}
        title="Linked Purchases Exist — Mark Inactive?"
        message={`Supplier '${archiveSupplierTarget?.supplier_name}' has linked purchase history. Mark inactive instead to preserve audit integrity?`}
        confirmLabel="Mark Inactive"
        onConfirm={handleArchiveSupplier}
        onCancel={() => setArchiveSupplierTarget(null)}
      />
    </AppLayout>
  );
}
