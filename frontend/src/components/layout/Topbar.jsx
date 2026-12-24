import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { Bell, LogOut, Menu, Search, UserCircle2 } from "lucide-react";
import { NAVIGATION_ITEMS, ROLE_LABELS } from "../../config/navigation";
import { useAuth } from "../../context/AuthContext";
import ConfirmDialog from "../common/ConfirmDialog";
import StatusBadge from "../common/StatusBadge";
import NotificationPanel from "./NotificationPanel";

export default function Topbar({ pageTitle, alerts = [], onOpenMobileSidebar }) {
  const { user, hasRole, logout } = useAuth();
  const navigate = useNavigate();
  const [searchQuery, setSearchQuery] = useState("");
  const [notifOpen, setNotifOpen] = useState(false);
  const [logoutConfirmOpen, setLogoutConfirmOpen] = useState(false);

  const handleGlobalSearch = (e) => {
    e.preventDefault();
    const q = searchQuery.trim();
    if (!q) return;
    const ql = q.toLowerCase();
    const matchedNav = NAVIGATION_ITEMS.find(
      (item) =>
        hasRole(item.roles) &&
        (item.label.toLowerCase().includes(ql) || item.id.toLowerCase().includes(ql))
    );
    if (matchedNav && !/^pig[-_\s]?\d/i.test(ql)) {
      navigate(matchedNav.path);
    } else {
      navigate(`/pigs?search=${encodeURIComponent(q)}`);
    }
    setSearchQuery("");
  };

  const criticalOrWarningCount = alerts.filter(
    (a) => a.level === "critical" || a.level === "warning"
  ).length;

  const handleConfirmLogout = async () => {
    setLogoutConfirmOpen(false);
    await logout();
  };

  return (
    <header className="relative h-16 bg-white border-b border-slate-200 px-4 sm:px-6 flex items-center justify-between gap-3 shrink-0">
      {/* Left: Mobile Drawer Button + App/Page Title */}
      <div className="flex items-center gap-3 min-w-0">
        <button
          type="button"
          onClick={onOpenMobileSidebar}
          className="lg:hidden p-2 rounded-lg border border-slate-200 text-slate-600 hover:bg-slate-50"
          aria-label="Open navigation menu"
        >
          <Menu className="w-5 h-5" />
        </button>

        <div className="min-w-0">
          <div className="flex items-center gap-2">
            <span className="hidden sm:inline text-xs font-semibold text-emerald-800">
              PigFarm AI
            </span>
            <span className="hidden sm:inline text-slate-300">/</span>
            <h1 className="text-sm sm:text-base font-semibold text-slate-900 truncate">
              {pageTitle}
            </h1>
          </div>
          <p className="hidden md:block text-[11px] text-slate-500 truncate">
            PigFarm AI – Smart Farm Management Portal
          </p>
        </div>
      </div>

      {/* Center: Quick Global Pig ID & Module Navigation Search */}
      <form onSubmit={handleGlobalSearch} className="hidden xl:flex items-center w-72">
        <div className="relative w-full">
          <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
          <input
            type="text"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            aria-label="Search Pig ID or jump to module"
            placeholder="Search Pig ID or jump to module..."
            className="w-full pl-9 pr-3 py-1.5 rounded-lg border border-slate-200 bg-white text-xs text-slate-800 placeholder:text-slate-400 focus:outline-none focus:ring-2 focus:ring-emerald-700/20 focus:border-emerald-700"
          />
        </div>
      </form>

      {/* Right: Notifications, User Profile & Role, Logout */}
      <div className="flex items-center gap-2 sm:gap-3 shrink-0">
        <button
          type="button"
          onClick={() => setNotifOpen((prev) => !prev)}
          className="relative p-2 rounded-lg border border-slate-200 text-slate-600 hover:bg-slate-50"
          aria-label="Toggle notifications"
        >
          <Bell className="w-4 h-4" />
          {criticalOrWarningCount > 0 && (
            <span className="absolute -top-1 -right-1 min-w-[18px] h-[18px] px-1 rounded-full bg-rose-600 text-white text-[10px] font-semibold flex items-center justify-center">
              {criticalOrWarningCount}
            </span>
          )}
        </button>

        {user && (
          <div className="flex items-center gap-2 pl-2 border-l border-slate-200">
            <UserCircle2 className="w-6 h-6 text-emerald-800 hidden sm:block shrink-0" />
            <div className="hidden sm:block text-right leading-tight">
              <p className="text-xs font-semibold text-slate-900 max-w-[140px] truncate">
                {user.full_name}
              </p>
              <p className="text-[11px] text-slate-500">@{user.username}</p>
            </div>
            <StatusBadge label={ROLE_LABELS[user.role] || user.role} variant="success" />
          </div>
        )}

        <button
          type="button"
          onClick={() => setLogoutConfirmOpen(true)}
          className="inline-flex items-center gap-1.5 px-2.5 sm:px-3 py-1.5 rounded-lg border border-slate-200 bg-white text-xs font-medium text-slate-700 hover:bg-slate-50"
          aria-label="Logout"
        >
          <LogOut className="w-3.5 h-3.5 text-slate-600" />
          <span className="hidden sm:inline">Logout</span>
        </button>
      </div>

      <NotificationPanel
        open={notifOpen}
        alerts={alerts}
        onClose={() => setNotifOpen(false)}
      />

      <ConfirmDialog
        open={logoutConfirmOpen}
        title="Sign Out"
        message="Are you sure you want to sign out of PigFarm AI?"
        confirmLabel="Sign Out"
        onConfirm={handleConfirmLogout}
        onCancel={() => setLogoutConfirmOpen(false)}
      />
    </header>
  );
}
