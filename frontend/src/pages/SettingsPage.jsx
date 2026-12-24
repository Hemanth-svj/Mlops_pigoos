import { useCallback, useEffect, useState } from "react";
import {
  Activity,
  Bot,
  BrainCircuit,
  Camera,
  CheckCircle2,
  Database,
  History,
  RefreshCw,
  ShieldCheck,
  UserPlus,
  Users,
} from "lucide-react";
import {
  createUserAccount,
  fetchAuditLogs,
  fetchSystemDiagnostics,
  listUsers,
  updateUserRole,
  updateUserStatus,
} from "../api/authService";
import { fetchChatbotStatus } from "../api/chatbotService";
import { extractApiError } from "../api/client";
import { fetchPredictionsOverview } from "../api/predictionsService";
import { fetchVisionStatus } from "../api/visionService";
import ConfirmDialog from "../components/common/ConfirmDialog";
import ErrorMessage from "../components/common/ErrorMessage";
import LoadingSpinner from "../components/common/LoadingSpinner";
import Modal from "../components/common/Modal";
import StatusBadge from "../components/common/StatusBadge";
import ToastBanner from "../components/common/ToastBanner";
import AppLayout from "../components/layout/AppLayout";
import { ROLE_LABELS } from "../config/navigation";
import { useAuth } from "../context/AuthContext";

const ROLE_OPTIONS = [
  { value: "admin", label: "Administrator" },
  { value: "farm_manager", label: "Farm Manager" },
  { value: "veterinarian", label: "Veterinarian" },
  { value: "staff", label: "Farm Staff" },
];

export default function SettingsPage() {
  const { user: currentUser } = useAuth();
  const [users, setUsers] = useState([]);
  const [audits, setAudits] = useState([]);
  const [diagnostics, setDiagnostics] = useState({
    apiHealth: null,
    dbHealth: null,
    chatbot: null,
    mlOverview: null,
    vision: null,
  });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [toast, setToast] = useState("");

  // Create user modal state
  const [createOpen, setCreateOpen] = useState(false);
  const [form, setForm] = useState({
    username: "",
    email: "",
    full_name: "",
    password: "",
    role: "staff",
  });
  const [saving, setSaving] = useState(false);
  const [formError, setFormError] = useState("");
  const [statusConfirmTarget, setStatusConfirmTarget] = useState(null);

  const loadAll = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [userRows, auditPage, sysDiag, chatSt, mlOv, visSt] = await Promise.all([
        listUsers(),
        fetchAuditLogs({ page: 1, page_size: 15 }),
        fetchSystemDiagnostics(),
        fetchChatbotStatus().catch(() => null),
        fetchPredictionsOverview().catch(() => null),
        fetchVisionStatus().catch(() => null),
      ]);
      setUsers(userRows);
      setAudits(auditPage?.items || []);
      setDiagnostics({
        apiHealth: sysDiag.apiHealth,
        dbHealth: sysDiag.dbHealth,
        chatbot: chatSt,
        mlOverview: mlOv,
        vision: visSt,
      });
    } catch (err) {
      setError(extractApiError(err, "Failed to load administration settings."));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  const handleCreateUser = async (e) => {
    e.preventDefault();
    setFormError("");
    setSaving(true);
    try {
      await createUserAccount({
        username: form.username.trim(),
        email: form.email.trim(),
        full_name: form.full_name.trim(),
        password: form.password,
        role: form.role,
      });
      setCreateOpen(false);
      setForm({ username: "", email: "", full_name: "", password: "", role: "staff" });
      setToast(`Created user account "@${form.username.trim()}" (${ROLE_LABELS[form.role] || form.role}).`);
      await loadAll();
    } catch (err) {
      setFormError(extractApiError(err, "Could not create user account."));
    } finally {
      setSaving(false);
    }
  };

  const handleRoleChange = async (userId, newRole) => {
    setError("");
    try {
      const updated = await updateUserRole(userId, newRole);
      setUsers((prev) => prev.map((u) => (u.id === userId ? updated : u)));
      setToast(`Updated role for "@${updated.username}" to ${ROLE_LABELS[newRole] || newRole}.`);
    } catch (err) {
      setError(extractApiError(err, "Failed to update user role."));
    }
  };

  const handleConfirmToggleStatus = async () => {
    if (!statusConfirmTarget) return;
    const target = statusConfirmTarget;
    setStatusConfirmTarget(null);
    setError("");
    try {
      const updated = await updateUserStatus(target.id, !target.is_active);
      setUsers((prev) => prev.map((u) => (u.id === target.id ? updated : u)));
      setToast(
        `${updated.is_active ? "Activated" : "Deactivated"} user "@${updated.username}".`
      );
    } catch (err) {
      setError(extractApiError(err, "Failed to change user status."));
    }
  };

  const trainedMlCount = (diagnostics.mlOverview?.models || []).filter(
    (m) => m.status === "trained"
  ).length;

  return (
    <AppLayout pageTitle="Settings & Administration">
      <div className="space-y-6">
        <ToastBanner message={toast} onClose={() => setToast("")} />

        {/* Header */}
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div>
            <h2 className="text-lg font-semibold text-slate-900">
              System Settings, Users &amp; RBAC Administration
            </h2>
            <p className="text-xs text-slate-500">
              Manage farm portal user roles, account activation, database diagnostics, and AI subsystem health.
            </p>
          </div>
          <div className="flex flex-wrap gap-2 self-start sm:self-auto">
            <button
              type="button"
              onClick={() => {
                setFormError("");
                setCreateOpen(true);
              }}
              className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-emerald-800 text-white text-xs font-medium hover:bg-emerald-900"
            >
              <UserPlus className="w-3.5 h-3.5" />
              Add User Account
            </button>
            <button
              type="button"
              onClick={loadAll}
              disabled={loading}
              className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg border border-slate-200 bg-white text-xs font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-60"
            >
              <RefreshCw className={`w-3.5 h-3.5 ${loading ? "animate-spin" : ""}`} />
              Refresh
            </button>
          </div>
        </div>

        {error && <ErrorMessage message={error} onRetry={loadAll} />}

        {loading && users.length === 0 ? (
          <div className="bg-white rounded-xl border border-slate-200 p-10">
            <LoadingSpinner label="Loading system administration panel..." size="lg" />
          </div>
        ) : (
          <>
            {/* Live Subsystem Health Cards */}
            <section className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
              <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm space-y-1.5">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-semibold text-slate-700 flex items-center gap-1.5">
                    <Database className="w-4 h-4 text-emerald-800" /> Database
                  </span>
                  <StatusBadge
                    label={diagnostics.dbHealth?.status === "ok" ? "Connected" : "Check"}
                    variant={diagnostics.dbHealth?.status === "ok" ? "success" : "warning"}
                  />
                </div>
                <p className="text-xs text-slate-600">
                  Dialect: <strong>{diagnostics.dbHealth?.dialect || "sqlite"}</strong> · Tables:{" "}
                  <strong>{diagnostics.dbHealth?.table_count ?? 18}</strong>
                </p>
              </div>

              <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm space-y-1.5">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-semibold text-slate-700 flex items-center gap-1.5">
                    <Bot className="w-4 h-4 text-emerald-800" /> AI Chatbot
                  </span>
                  <StatusBadge
                    label={diagnostics.chatbot?.active_provider || "Offline"}
                    variant="success"
                  />
                </div>
                <p className="text-xs text-slate-600">
                  {diagnostics.chatbot?.knowledge_documents_count ?? 0} verified guides ·{" "}
                  {diagnostics.chatbot?.knowledge_chunks_count ?? 0} RAG chunks
                </p>
              </div>

              <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm space-y-1.5">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-semibold text-slate-700 flex items-center gap-1.5">
                    <BrainCircuit className="w-4 h-4 text-emerald-800" /> ML Models
                  </span>
                  <StatusBadge
                    label={`${trainedMlCount} Active`}
                    variant={trainedMlCount > 0 ? "success" : "warning"}
                  />
                </div>
                <p className="text-xs text-slate-600">
                  HotPig XGBoost active; reproductive models gated by real DB counts.
                </p>
              </div>

              <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm space-y-1.5">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-semibold text-slate-700 flex items-center gap-1.5">
                    <Camera className="w-4 h-4 text-emerald-800" /> Computer Vision
                  </span>
                  <StatusBadge
                    label={
                      diagnostics.vision?.detector_loaded && diagnostics.vision?.behavior_loaded
                        ? "Weights Loaded"
                        : "Pending"
                    }
                    variant={
                      diagnostics.vision?.detector_loaded && diagnostics.vision?.behavior_loaded
                        ? "success"
                        : "danger"
                    }
                  />
                </div>
                <p className="text-xs text-slate-600 truncate">
                  {diagnostics.vision?.active_detector_model || "N/A"} +{" "}
                  {diagnostics.vision?.active_behavior_model || "N/A"}
                </p>
              </div>
            </section>

            {/* User Management Table */}
            <section className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm space-y-3">
              <div className="flex items-center justify-between">
                <h3 className="text-sm font-semibold text-slate-900 flex items-center gap-2">
                  <Users className="w-4 h-4 text-emerald-800" />
                  Registered Users &amp; RBAC Policies ({users.length})
                </h3>
              </div>

              <div className="overflow-x-auto">
                <table className="min-w-full text-xs text-left border-collapse">
                  <thead>
                    <tr className="border-b border-slate-200 text-slate-500">
                      <th className="py-2 pr-3">User</th>
                      <th className="py-2 pr-3">Email</th>
                      <th className="py-2 pr-3">Role</th>
                      <th className="py-2 pr-3">Status</th>
                      <th className="py-2">Actions</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {users.map((u) => {
                      const isSelf = u.id === currentUser?.id;
                      return (
                        <tr key={u.id}>
                          <td className="py-2.5 pr-3">
                            <p className="font-semibold text-slate-900">
                              {u.full_name}{" "}
                              {isSelf && (
                                <span className="text-[10px] text-emerald-700 font-medium">(You)</span>
                              )}
                            </p>
                            <p className="text-[11px] text-slate-500">@{u.username}</p>
                          </td>
                          <td className="py-2.5 pr-3 text-slate-600">{u.email}</td>
                          <td className="py-2.5 pr-3">
                            <select
                              aria-label={`Role for ${u.username}`}
                              value={u.role}
                              disabled={isSelf}
                              onChange={(e) => handleRoleChange(u.id, e.target.value)}
                              className="rounded-lg border border-slate-300 px-2.5 py-1 text-xs text-slate-900 disabled:bg-slate-100 disabled:text-slate-500"
                            >
                              {ROLE_OPTIONS.map((r) => (
                                <option key={r.value} value={r.value}>
                                  {r.label}
                                </option>
                              ))}
                            </select>
                          </td>
                          <td className="py-2.5 pr-3">
                            <StatusBadge
                              label={u.is_active ? "Active" : "Deactivated"}
                              variant={u.is_active ? "success" : "danger"}
                            />
                          </td>
                          <td className="py-2.5">
                            <button
                              type="button"
                              disabled={isSelf}
                              onClick={() => setStatusConfirmTarget(u)}
                              className="px-2.5 py-1 rounded-lg border border-slate-200 text-xs font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-40"
                            >
                              {u.is_active ? "Deactivate" : "Activate"}
                            </button>
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            </section>

            {/* Recent System Audit Trail */}
            <section className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm space-y-3">
              <h3 className="text-sm font-semibold text-slate-900 flex items-center gap-2">
                <History className="w-4 h-4 text-emerald-800" />
                Recent Security &amp; Operational Audit Trail
              </h3>
              {audits.length === 0 ? (
                <p className="text-xs text-slate-500">No audit entries logged yet.</p>
              ) : (
                <div className="overflow-x-auto">
                  <table className="min-w-full text-xs text-left border-collapse">
                    <thead>
                      <tr className="border-b border-slate-200 text-slate-500">
                        <th className="py-2 pr-3">Action</th>
                        <th className="py-2 pr-3">Entity</th>
                        <th className="py-2 pr-3">Record ID</th>
                        <th className="py-2 pr-3">Details</th>
                        <th className="py-2">Timestamp</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {audits.map((a) => (
                        <tr key={a.id}>
                          <td className="py-2 pr-3">
                            <StatusBadge label={a.action} variant="info" />
                          </td>
                          <td className="py-2 pr-3 text-slate-700">{a.entity_type}</td>
                          <td className="py-2 pr-3 text-slate-600">{a.entity_id || "-"}</td>
                          <td className="py-2 pr-3 font-mono text-[11px] text-slate-600 max-w-xs truncate">
                            {a.details ? JSON.stringify(a.details) : "-"}
                          </td>
                          <td className="py-2 text-slate-500">
                            {new Date(a.created_at).toLocaleString()}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </section>
          </>
        )}
      </div>

      {/* Add User Modal */}
      <Modal
        open={createOpen}
        title="Register New Portal User"
        onClose={() => setCreateOpen(false)}
      >
        <form onSubmit={handleCreateUser} className="space-y-3">
          {formError && <ErrorMessage message={formError} />}
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">Full Name</label>
            <input
              type="text"
              required
              minLength={2}
              value={form.full_name}
              onChange={(e) => setForm((p) => ({ ...p, full_name: e.target.value }))}
              placeholder="e.g. Dr. Ramesh Vet"
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs"
            />
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Username</label>
              <input
                type="text"
                required
                minLength={3}
                value={form.username}
                onChange={(e) => setForm((p) => ({ ...p, username: e.target.value }))}
                placeholder="ramesh_vet"
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Role</label>
              <select
                value={form.role}
                onChange={(e) => setForm((p) => ({ ...p, role: e.target.value }))}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs"
              >
                {ROLE_OPTIONS.map((r) => (
                  <option key={r.value} value={r.value}>
                    {r.label}
                  </option>
                ))}
              </select>
            </div>
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">Email Address</label>
            <input
              type="email"
              required
              value={form.email}
              onChange={(e) => setForm((p) => ({ ...p, email: e.target.value }))}
              placeholder="vet@skswinefarm.local"
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">
              Initial Password (min 8 characters)
            </label>
            <input
              type="password"
              required
              minLength={8}
              value={form.password}
              onChange={(e) => setForm((p) => ({ ...p, password: e.target.value }))}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs"
            />
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <button
              type="button"
              onClick={() => setCreateOpen(false)}
              className="px-3.5 py-2 rounded-lg border border-slate-200 text-xs font-medium text-slate-700"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={saving}
              className="px-4 py-2 rounded-lg bg-emerald-800 text-white text-xs font-medium hover:bg-emerald-900 disabled:opacity-50"
            >
              {saving ? "Creating..." : "Create Account"}
            </button>
          </div>
        </form>
      </Modal>

      <ConfirmDialog
        open={Boolean(statusConfirmTarget)}
        title={statusConfirmTarget?.is_active ? "Deactivate User?" : "Activate User?"}
        message={`Are you sure you want to ${
          statusConfirmTarget?.is_active ? "deactivate" : "activate"
        } account "@${statusConfirmTarget?.username}"?`}
        confirmLabel={statusConfirmTarget?.is_active ? "Deactivate" : "Activate"}
        onConfirm={handleConfirmToggleStatus}
        onCancel={() => setStatusConfirmTarget(null)}
      />
    </AppLayout>
  );
}
