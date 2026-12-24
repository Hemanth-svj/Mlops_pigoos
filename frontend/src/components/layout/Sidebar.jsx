import { ChevronLeft, ChevronRight, Sprout, X } from "lucide-react";
import { NavLink } from "react-router-dom";
import { NAVIGATION_ITEMS } from "../../config/navigation";
import { useAuth } from "../../context/AuthContext";

export default function Sidebar({
  collapsed,
  onToggleCollapse,
  mobileOpen,
  onCloseMobile,
}) {
  const { hasRole } = useAuth();
  const visibleItems = NAVIGATION_ITEMS.filter((item) => hasRole(item.roles));

  return (
    <>
      {mobileOpen && (
        <div
          className="fixed inset-0 z-30 bg-slate-900/50 lg:hidden"
          onClick={onCloseMobile}
        />
      )}

      <aside
        className={`fixed inset-y-0 left-0 z-40 flex flex-col bg-emerald-950 text-emerald-50 border-r border-emerald-900 transition-all duration-200 lg:static ${
          collapsed ? "lg:w-20" : "lg:w-68 w-72"
        } ${mobileOpen ? "translate-x-0 w-72" : "-translate-x-full lg:translate-x-0"}`}
      >
        {/* Brand Header */}
        <div className="h-16 px-4 flex items-center justify-between border-b border-emerald-900/80 shrink-0">
          <div className="flex items-center gap-2.5 min-w-0">
            <div className="w-9 h-9 rounded-lg bg-emerald-700 flex items-center justify-center shrink-0">
              <Sprout className="w-5 h-5 text-white" />
            </div>
            {!collapsed && (
              <div className="min-w-0">
                <p className="text-sm font-semibold text-white truncate">PigFarm AI</p>
                <p className="text-[11px] text-emerald-300/80 truncate">Smart Farm Portal</p>
              </div>
            )}
          </div>

          <button
            type="button"
            onClick={onCloseMobile}
            className="lg:hidden p-1.5 rounded-md text-emerald-300 hover:text-white hover:bg-emerald-900"
            aria-label="Close navigation drawer"
          >
            <X className="w-5 h-5" />
          </button>

          <button
            type="button"
            onClick={onToggleCollapse}
            className="hidden lg:inline-flex p-1.5 rounded-md text-emerald-300 hover:text-white hover:bg-emerald-900"
            aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
            title={collapsed ? "Expand sidebar" : "Collapse sidebar"}
          >
            {collapsed ? (
              <ChevronRight className="w-4 h-4" />
            ) : (
              <ChevronLeft className="w-4 h-4" />
            )}
          </button>
        </div>

        {/* Navigation Links */}
        <nav aria-label="Primary navigation" className="flex-1 overflow-y-auto px-2.5 py-3 space-y-1">
          {visibleItems.map((item) => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.id}
                to={item.path}
                onClick={onCloseMobile}
                title={collapsed ? item.label : undefined}
                className={({ isActive }) =>
                  `flex items-center justify-between gap-2.5 px-3 py-2 rounded-lg text-xs font-medium transition-colors ${
                    isActive
                      ? "bg-emerald-700 text-white shadow-sm"
                      : "text-emerald-100/80 hover:bg-emerald-900/70 hover:text-white"
                  }`
                }
              >
                <span className="flex items-center gap-2.5 min-w-0">
                  <Icon className="w-4 h-4 shrink-0" />
                  {!collapsed && <span className="truncate">{item.label}</span>}
                </span>
                {!collapsed && item.stage !== "Active" && (
                  <span className="text-[10px] px-1.5 py-0.5 rounded bg-emerald-900/90 text-emerald-200/80 shrink-0">
                    {item.stage}
                  </span>
                )}
              </NavLink>
            );
          })}
        </nav>

        {!collapsed && (
          <div className="p-3.5 border-t border-emerald-900/80 text-[11px] text-emerald-200/70 leading-relaxed">
            Decision-support portal only. Does not replace veterinary diagnosis.
          </div>
        )}
      </aside>
    </>
  );
}
