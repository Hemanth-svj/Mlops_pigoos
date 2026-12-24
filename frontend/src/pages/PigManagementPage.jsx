import { useCallback, useEffect, useMemo, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import {
  ArrowUpDown,
  Eye,
  Pencil,
  Plus,
  RotateCcw,
  Search,
  Trash2,
} from "lucide-react";
import { listBreeds } from "../api/breedService";
import { extractApiError } from "../api/client";
import { listLocations } from "../api/locationService";
import { deleteOrArchivePig, listPigs } from "../api/pigService";
import ConfirmDialog from "../components/common/ConfirmDialog";
import DataTable from "../components/common/DataTable";
import ErrorMessage from "../components/common/ErrorMessage";
import LoadingSpinner from "../components/common/LoadingSpinner";
import StatusBadge from "../components/common/StatusBadge";
import ToastBanner from "../components/common/ToastBanner";
import AppLayout from "../components/layout/AppLayout";
import PigFormModal from "../components/pigs/PigFormModal";
import { useAuth } from "../context/AuthContext";
import {
  HEALTH_STATUS_OPTIONS,
  calculateAgeLabel,
  formatDate,
} from "../utils/formatters";

const AGE_GROUPS = [
  { value: "", label: "All Ages", min: undefined, max: undefined },
  { value: "piglet", label: "0–2 Months", min: 0, max: 2 },
  { value: "grower", label: "3–6 Months", min: 3, max: 6 },
  { value: "finisher", label: "7–11 Months", min: 7, max: 11 },
  { value: "adult", label: "12+ Months", min: 12, max: undefined },
];

export default function PigManagementPage() {
  const { hasRole } = useAuth();
  const [searchParams] = useSearchParams();
  const canManagePigs = hasRole(["admin", "farm_manager"]);

  const [pigsData, setPigsData] = useState({ items: [], total: 0, page: 1, page_size: 10 });
  const [breeds, setBreeds] = useState([]);
  const [locations, setLocations] = useState([]);

  const [search, setSearch] = useState(() => searchParams.get("search") || "");

  useEffect(() => {
    const q = searchParams.get("search");
    if (q !== null) {
      setSearch(q);
      setPage(1);
    }
  }, [searchParams]);
  const [breedFilter, setBreedFilter] = useState("");
  const [genderFilter, setGenderFilter] = useState("");
  const [ageGroup, setAgeGroup] = useState("");
  const [healthFilter, setHealthFilter] = useState("");
  const [locationFilter, setLocationFilter] = useState("");
  const [activeFilter, setActiveFilter] = useState("true");
  const [sortBy, setSortBy] = useState("id");
  const [sortOrder, setSortOrder] = useState("desc");
  const [page, setPage] = useState(1);

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [toast, setToast] = useState("");

  const [modalOpen, setModalOpen] = useState(false);
  const [modalMode, setModalMode] = useState("create");
  const [editingPig, setEditingPig] = useState(null);

  const [deleteTarget, setDeleteTarget] = useState(null);
  const [archiveFallbackPig, setArchiveFallbackPig] = useState(null);

  const breedMap = useMemo(
    () => Object.fromEntries(breeds.map((b) => [b.id, b])),
    [breeds]
  );
  const locationMap = useMemo(
    () => Object.fromEntries(locations.map((l) => [l.id, l])),
    [locations]
  );

  const loadReferenceLists = useCallback(async () => {
    try {
      const [breedRows, locationRows] = await Promise.all([
        listBreeds({ include_inactive: true }),
        listLocations(),
      ]);
      setBreeds(breedRows);
      setLocations(locationRows);
    } catch {
      // Main pig loader handles connectivity error surfacing
    }
  }, []);

  const loadPigs = useCallback(async () => {
    setLoading(true);
    setError("");
    const ageConfig = AGE_GROUPS.find((a) => a.value === ageGroup);
    try {
      const res = await listPigs({
        search: search.trim() || undefined,
        breed_id: breedFilter || undefined,
        gender: genderFilter || undefined,
        health_status: healthFilter || undefined,
        location_id: locationFilter || undefined,
        is_active: activeFilter === "" ? undefined : activeFilter === "true",
        min_age_months: ageConfig?.min,
        max_age_months: ageConfig?.max,
        sort_by: sortBy,
        sort_order: sortOrder,
        page,
        page_size: 10,
      });
      setPigsData(res);
    } catch (err) {
      setError(extractApiError(err, "Failed to load pigs from backend."));
    } finally {
      setLoading(false);
    }
  }, [
    search,
    breedFilter,
    genderFilter,
    ageGroup,
    healthFilter,
    locationFilter,
    activeFilter,
    sortBy,
    sortOrder,
    page,
  ]);

  useEffect(() => {
    loadReferenceLists();
  }, [loadReferenceLists]);

  useEffect(() => {
    loadPigs();
  }, [loadPigs]);

  const handleResetFilters = () => {
    setSearch("");
    setBreedFilter("");
    setGenderFilter("");
    setAgeGroup("");
    setHealthFilter("");
    setLocationFilter("");
    setActiveFilter("true");
    setSortBy("id");
    setSortOrder("desc");
    setPage(1);
  };

  const handleConfirmDelete = async () => {
    if (!deleteTarget) return;
    const target = deleteTarget;
    setDeleteTarget(null);
    setError("");
    try {
      const res = await deleteOrArchivePig(target.id, { archive: false });
      setToast(res.message || `Pig ${target.pig_code} deleted.`);
      loadPigs();
    } catch (err) {
      if (err?.response?.status === 409) {
        setArchiveFallbackPig(target);
      } else {
        setError(extractApiError(err, "Unable to delete pig."));
      }
    }
  };

  const handleConfirmArchive = async () => {
    if (!archiveFallbackPig) return;
    const target = archiveFallbackPig;
    setArchiveFallbackPig(null);
    try {
      const res = await deleteOrArchivePig(target.id, { archive: true });
      setToast(res.message || `Pig ${target.pig_code} archived.`);
      loadPigs();
    } catch (err) {
      setError(extractApiError(err, "Unable to archive pig."));
    }
  };

  const totalPages = Math.max(1, Math.ceil((pigsData.total || 0) / (pigsData.page_size || 10)));

  const columns = [
    {
      key: "pig_code",
      header: "Pig ID",
      render: (row) => (
        <Link
          to={`/pigs/${row.id}`}
          className="font-semibold text-emerald-800 hover:text-emerald-950 hover:underline"
        >
          {row.pig_code}
        </Link>
      ),
    },
    { key: "name_or_tag", header: "Name / Tag", render: (row) => row.name_or_tag || "—" },
    {
      key: "breed_id",
      header: "Breed",
      render: (row) => breedMap[row.breed_id]?.breed_name || `Breed #${row.breed_id}`,
    },
    {
      key: "gender",
      header: "Gender",
      render: (row) => <span className="capitalize">{row.gender}</span>,
    },
    {
      key: "date_of_birth",
      header: "Date of Birth",
      render: (row) => formatDate(row.date_of_birth),
    },
    {
      key: "age",
      header: "Age",
      render: (row) => calculateAgeLabel(row.date_of_birth),
    },
    {
      key: "current_weight_kg",
      header: "Weight",
      render: (row) => (row.current_weight_kg != null ? `${row.current_weight_kg} kg` : "—"),
    },
    {
      key: "health_status",
      header: "Health Status",
      render: (row) => (
        <div className="flex items-center gap-1.5">
          <StatusBadge label={row.health_status} variant={row.health_status} />
          {!row.is_active && <StatusBadge label="Inactive" variant="neutral" />}
        </div>
      ),
    },
    {
      key: "current_location_id",
      header: "Location",
      render: (row) =>
        row.current_location_id
          ? locationMap[row.current_location_id]?.name || `Location #${row.current_location_id}`
          : "Unassigned",
    },
    {
      key: "created_at",
      header: "Registered",
      render: (row) => formatDate(row.created_at),
    },
    {
      key: "actions",
      header: "Actions",
      render: (row) => (
        <div className="flex items-center gap-1.5">
          <Link
            to={`/pigs/${row.id}`}
            className="p-1.5 rounded-md border border-slate-200 text-slate-600 hover:bg-slate-100"
            title="View pig details"
            aria-label={`View ${row.pig_code}`}
          >
            <Eye className="w-3.5 h-3.5" />
          </Link>
          {canManagePigs && (
            <>
              <button
                type="button"
                onClick={() => {
                  setModalMode("edit");
                  setEditingPig(row);
                  setModalOpen(true);
                }}
                className="p-1.5 rounded-md border border-slate-200 text-slate-600 hover:bg-slate-100"
                title="Edit pig"
                aria-label={`Edit ${row.pig_code}`}
              >
                <Pencil className="w-3.5 h-3.5" />
              </button>
              <button
                type="button"
                onClick={() => setDeleteTarget(row)}
                className="p-1.5 rounded-md border border-rose-200 text-rose-600 hover:bg-rose-50"
                title="Delete or archive pig"
                aria-label={`Delete ${row.pig_code}`}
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
    <AppLayout pageTitle="Pig Management">
      <div className="space-y-5">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div>
            <h2 className="text-lg font-semibold text-slate-900">Herd Registry &amp; Profiles</h2>
            <p className="text-xs text-slate-500">
              Search, filter, and manage individual pig profiles with unique Pig IDs and linked histories.
            </p>
          </div>
          {canManagePigs && (
            <button
              type="button"
              onClick={() => {
                setModalMode("create");
                setEditingPig(null);
                setModalOpen(true);
              }}
              className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-emerald-900 hover:bg-emerald-800 text-white text-xs font-medium self-start sm:self-auto"
            >
              <Plus className="w-4 h-4" />
              Add New Pig
            </button>
          )}
        </div>

        <ToastBanner message={toast} onDismiss={() => setToast("")} />
        {error && <ErrorMessage message={error} onRetry={loadPigs} />}

        {/* Search, Filter & Sort Controls */}
        <section className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm space-y-3">
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
            <div className="relative">
              <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
              <input
                type="text"
                value={search}
                onChange={(e) => {
                  setSearch(e.target.value);
                  setPage(1);
                }}
                placeholder="Search Pig ID or Tag..."
                aria-label="Search Pig ID or Tag"
                className="w-full pl-9 pr-3 py-2 rounded-lg border border-slate-300 text-xs"
              />
            </div>

            <select
              value={breedFilter}
              onChange={(e) => {
                setBreedFilter(e.target.value);
                setPage(1);
              }}
              aria-label="Filter by breed"
              className="px-3 py-2 rounded-lg border border-slate-300 text-xs bg-white"
            >
              <option value="">All Breeds</option>
              {breeds.map((b) => (
                <option key={b.id} value={b.id}>
                  {b.breed_name}
                </option>
              ))}
            </select>

            <select
              value={genderFilter}
              onChange={(e) => {
                setGenderFilter(e.target.value);
                setPage(1);
              }}
              aria-label="Filter by gender"
              className="px-3 py-2 rounded-lg border border-slate-300 text-xs bg-white"
            >
              <option value="">All Genders</option>
              <option value="female">Female</option>
              <option value="male">Male</option>
            </select>

            <select
              value={ageGroup}
              onChange={(e) => {
                setAgeGroup(e.target.value);
                setPage(1);
              }}
              aria-label="Filter by age"
              className="px-3 py-2 rounded-lg border border-slate-300 text-xs bg-white"
            >
              {AGE_GROUPS.map((g) => (
                <option key={g.value} value={g.value}>
                  {g.label}
                </option>
              ))}
            </select>

            <select
              value={healthFilter}
              onChange={(e) => {
                setHealthFilter(e.target.value);
                setPage(1);
              }}
              aria-label="Filter by health status"
              className="px-3 py-2 rounded-lg border border-slate-300 text-xs bg-white"
            >
              <option value="">All Health Statuses</option>
              {HEALTH_STATUS_OPTIONS.map((opt) => (
                <option key={opt.value} value={opt.value}>
                  {opt.label}
                </option>
              ))}
            </select>

            <select
              value={locationFilter}
              onChange={(e) => {
                setLocationFilter(e.target.value);
                setPage(1);
              }}
              aria-label="Filter by location"
              className="px-3 py-2 rounded-lg border border-slate-300 text-xs bg-white"
            >
              <option value="">All Locations</option>
              {locations.map((l) => (
                <option key={l.id} value={l.id}>
                  {l.name}
                </option>
              ))}
            </select>

            <select
              value={activeFilter}
              onChange={(e) => {
                setActiveFilter(e.target.value);
                setPage(1);
              }}
              aria-label="Filter by active status"
              className="px-3 py-2 rounded-lg border border-slate-300 text-xs bg-white"
            >
              <option value="true">Active Pigs Only</option>
              <option value="false">Inactive / Archived Only</option>
              <option value="">All (Active &amp; Archived)</option>
            </select>

            <div className="flex items-center gap-2">
              <div className="flex items-center gap-1 flex-1">
                <ArrowUpDown className="w-3.5 h-3.5 text-slate-400 shrink-0" />
                <select
                  value={`${sortBy}:${sortOrder}`}
                  onChange={(e) => {
                    const [col, ord] = e.target.value.split(":");
                    setSortBy(col);
                    setSortOrder(ord);
                    setPage(1);
                  }}
                  aria-label="Sort pigs"
                  className="w-full px-2.5 py-2 rounded-lg border border-slate-300 text-xs bg-white"
                >
                  <option value="id:desc">Newest Registered</option>
                  <option value="pig_code:asc">Pig ID (A–Z)</option>
                  <option value="pig_code:desc">Pig ID (Z–A)</option>
                  <option value="current_weight_kg:desc">Weight (High–Low)</option>
                  <option value="current_weight_kg:asc">Weight (Low–High)</option>
                  <option value="date_of_birth:desc">Age (Youngest)</option>
                  <option value="date_of_birth:asc">Age (Oldest)</option>
                </select>
              </div>
              <button
                type="button"
                onClick={handleResetFilters}
                className="inline-flex items-center gap-1 px-2.5 py-2 rounded-lg border border-slate-200 text-xs font-medium text-slate-600 hover:bg-slate-50 shrink-0"
                title="Clear filters"
              >
                <RotateCcw className="w-3.5 h-3.5" />
                Clear
              </button>
            </div>
          </div>
        </section>

        {/* Data Table */}
        <section className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
          {loading ? (
            <div className="p-8">
              <LoadingSpinner label="Loading pigs..." />
            </div>
          ) : (
            <DataTable
              columns={columns}
              rows={pigsData.items || []}
              emptyTitle="No pigs match your current search or filters."
              emptyDescription="Register a pig or clear your filters to view herd records."
            />
          )}

          {/* Pagination Footer */}
          <div className="px-4 py-3 border-t border-slate-200 bg-slate-50 flex items-center justify-between text-xs text-slate-600">
            <span>
              Total: <strong>{pigsData.total || 0}</strong> record(s) · Page {page} of {totalPages}
            </span>
            <div className="flex items-center gap-2">
              <button
                type="button"
                disabled={page <= 1}
                onClick={() => setPage((p) => Math.max(1, p - 1))}
                className="px-3 py-1 rounded-md border border-slate-200 bg-white disabled:opacity-50 hover:bg-slate-100"
              >
                Previous
              </button>
              <button
                type="button"
                disabled={page >= totalPages}
                onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
                className="px-3 py-1 rounded-md border border-slate-200 bg-white disabled:opacity-50 hover:bg-slate-100"
              >
                Next
              </button>
            </div>
          </div>
        </section>
      </div>

      <PigFormModal
        open={modalOpen}
        mode={modalMode}
        initialPig={editingPig}
        breeds={breeds}
        locations={locations}
        onClose={() => setModalOpen(false)}
        onSuccess={(saved) => {
          setModalOpen(false);
          setToast(
            modalMode === "edit"
              ? `Updated pig '${saved.pig_code}'.`
              : `Registered new pig '${saved.pig_code}'.`
          );
          loadPigs();
        }}
      />

      <ConfirmDialog
        open={Boolean(deleteTarget)}
        title="Delete Pig Record"
        message={`Are you sure you want to delete pig '${deleteTarget?.pig_code}'? If linked breeding, health, or vaccination history exists, hard deletion will be blocked.`}
        confirmLabel="Delete Pig"
        variant="danger"
        onConfirm={handleConfirmDelete}
        onCancel={() => setDeleteTarget(null)}
      />

      <ConfirmDialog
        open={Boolean(archiveFallbackPig)}
        title="Linked History Found — Archive Instead?"
        message={`Pig '${archiveFallbackPig?.pig_code}' has linked farm history and cannot be permanently deleted. Would you like to safely archive/deactivate this pig instead?`}
        confirmLabel="Archive Pig"
        onConfirm={handleConfirmArchive}
        onCancel={() => setArchiveFallbackPig(null)}
      />
    </AppLayout>
  );
}
