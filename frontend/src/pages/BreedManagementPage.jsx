import { useCallback, useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { Eye, Pencil, Plus, Search, Trash2 } from "lucide-react";
import { deleteBreed, getBreedPerformance, listBreeds } from "../api/breedService";
import { extractApiError } from "../api/client";
import BreedFormModal from "../components/breeds/BreedFormModal";
import ConfirmDialog from "../components/common/ConfirmDialog";
import DataTable from "../components/common/DataTable";
import ErrorMessage from "../components/common/ErrorMessage";
import LoadingSpinner from "../components/common/LoadingSpinner";
import StatusBadge from "../components/common/StatusBadge";
import ToastBanner from "../components/common/ToastBanner";
import AppLayout from "../components/layout/AppLayout";
import { useAuth } from "../context/AuthContext";

export default function BreedManagementPage() {
  const { hasRole } = useAuth();
  const canManageBreeds = hasRole(["admin", "farm_manager"]);

  const [breeds, setBreeds] = useState([]);
  const [perfRows, setPerfRows] = useState([]);
  const [search, setSearch] = useState("");
  const [includeInactive, setIncludeInactive] = useState(true);

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [toast, setToast] = useState("");

  const [modalOpen, setModalOpen] = useState(false);
  const [modalMode, setModalMode] = useState("create");
  const [editingBreed, setEditingBreed] = useState(null);
  const [deleteTarget, setDeleteTarget] = useState(null);

  const loadBreeds = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [breedList, perfList] = await Promise.all([
        listBreeds({
          search: search.trim() || undefined,
          include_inactive: includeInactive,
        }),
        getBreedPerformance(),
      ]);
      setBreeds(breedList);
      setPerfRows(perfList);
    } catch (err) {
      setError(extractApiError(err, "Failed to load breeds from backend."));
    } finally {
      setLoading(false);
    }
  }, [search, includeInactive]);

  useEffect(() => {
    loadBreeds();
  }, [loadBreeds]);

  const perfMap = useMemo(
    () => Object.fromEntries(perfRows.map((p) => [p.breed_id, p])),
    [perfRows]
  );

  const handleConfirmDelete = async () => {
    if (!deleteTarget) return;
    const target = deleteTarget;
    setDeleteTarget(null);
    setError("");
    try {
      const res = await deleteBreed(target.id);
      setToast(res.message || `Breed '${target.breed_code}' deleted.`);
      loadBreeds();
    } catch (err) {
      setError(
        extractApiError(
          err,
          "Cannot delete this breed because it is referenced by existing pigs or breeding records."
        )
      );
    }
  };

  const columns = [
    {
      key: "breed_code",
      header: "Breed ID / Code",
      render: (row) => (
        <Link
          to={`/breeds/${row.id}`}
          className="font-semibold text-emerald-800 hover:text-emerald-950 hover:underline"
        >
          {row.breed_code}
        </Link>
      ),
    },
    { key: "breed_name", header: "Breed Name" },
    {
      key: "notes",
      header: "Description / Notes",
      render: (row) => (
        <span className="max-w-xs truncate block" title={row.notes || ""}>
          {row.notes || "—"}
        </span>
      ),
    },
    {
      key: "total_pigs",
      header: "Registered Pigs",
      render: (row) => perfMap[row.id]?.total_pigs ?? 0,
    },
    {
      key: "data_origin",
      header: "Catalog Origin",
      render: (row) => (
        <StatusBadge
          label={row.data_origin === "configurable_placeholder" ? "Placeholder Slot" : "Verified"}
          variant={row.data_origin === "configurable_placeholder" ? "warning" : "success"}
        />
      ),
    },
    {
      key: "is_active",
      header: "Status",
      render: (row) => (
        <StatusBadge
          label={row.is_active ? "Active" : "Inactive"}
          variant={row.is_active ? "healthy" : "neutral"}
        />
      ),
    },
    {
      key: "actions",
      header: "Actions",
      render: (row) => (
        <div className="flex items-center gap-1.5">
          <Link
            to={`/breeds/${row.id}`}
            className="p-1.5 rounded-md border border-slate-200 text-slate-600 hover:bg-slate-100"
            title="View breed details"
            aria-label={`View ${row.breed_code}`}
          >
            <Eye className="w-3.5 h-3.5" />
          </Link>
          {canManageBreeds && (
            <>
              <button
                type="button"
                onClick={() => {
                  setModalMode("edit");
                  setEditingBreed(row);
                  setModalOpen(true);
                }}
                className="p-1.5 rounded-md border border-slate-200 text-slate-600 hover:bg-slate-100"
                title="Edit breed"
                aria-label={`Edit ${row.breed_code}`}
              >
                <Pencil className="w-3.5 h-3.5" />
              </button>
              <button
                type="button"
                onClick={() => setDeleteTarget(row)}
                className="p-1.5 rounded-md border border-rose-200 text-rose-600 hover:bg-rose-50"
                title="Delete breed"
                aria-label={`Delete ${row.breed_code}`}
              >
                <Trash2 className="w-3.5 h-3.5" />
              </button>
            </>
          )}
        </div>
      ),
    },
  ];

  return (
    <AppLayout pageTitle="Breed Management">
      <div className="space-y-5">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div>
            <h2 className="text-lg font-semibold text-slate-900">Configurable Breed Catalog</h2>
            <p className="text-xs text-slate-500">
              Manage SK Swine Farm breeds, gestation/weaning baselines, and per-breed herd counts.
            </p>
          </div>
          {canManageBreeds && (
            <button
              type="button"
              onClick={() => {
                setModalMode("create");
                setEditingBreed(null);
                setModalOpen(true);
              }}
              className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-emerald-900 hover:bg-emerald-800 text-white text-xs font-medium self-start sm:self-auto"
            >
              <Plus className="w-4 h-4" />
              Add Breed
            </button>
          )}
        </div>

        <ToastBanner message={toast} onDismiss={() => setToast("")} />
        {error && <ErrorMessage title="Breed Management Notice" message={error} onRetry={loadBreeds} />}

        <section className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div className="relative flex-1 max-w-md">
            <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search breed code or name..."
              aria-label="Search breeds"
              className="w-full pl-9 pr-3 py-2 rounded-lg border border-slate-300 text-xs"
            />
          </div>

          <label className="inline-flex items-center gap-2 text-xs text-slate-700">
            <input
              type="checkbox"
              checked={includeInactive}
              onChange={(e) => setIncludeInactive(e.target.checked)}
              className="rounded border-slate-300 text-emerald-800 focus:ring-emerald-700"
            />
            Include inactive breeds
          </label>
        </section>

        <section className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
          {loading ? (
            <div className="p-8">
              <LoadingSpinner label="Loading breed catalog..." />
            </div>
          ) : (
            <DataTable
              columns={columns}
              rows={breeds}
              emptyTitle="No breeds found."
              emptyDescription="Add a breed entry to begin organizing your herd."
            />
          )}
        </section>
      </div>

      <BreedFormModal
        open={modalOpen}
        mode={modalMode}
        initialBreed={editingBreed}
        onClose={() => setModalOpen(false)}
        onSuccess={(saved) => {
          setModalOpen(false);
          setToast(
            modalMode === "edit"
              ? `Updated breed '${saved.breed_name}'.`
              : `Created breed '${saved.breed_name}'.`
          );
          loadBreeds();
        }}
      />

      <ConfirmDialog
        open={Boolean(deleteTarget)}
        title="Delete Breed"
        message={`Are you sure you want to delete '${deleteTarget?.breed_name}' (${deleteTarget?.breed_code})? Deletion is automatically blocked if pigs or breeding records reference this breed.`}
        confirmLabel="Delete Breed"
        variant="danger"
        onConfirm={handleConfirmDelete}
        onCancel={() => setDeleteTarget(null)}
      />
    </AppLayout>
  );
}
