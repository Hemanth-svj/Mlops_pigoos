import { useCallback, useEffect, useState } from "react";
import { fetchDashboardSummary } from "../../api/dashboardService";
import Sidebar from "./Sidebar";
import Topbar from "./Topbar";

export default function AppLayout({ pageTitle, children }) {
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [alerts, setAlerts] = useState([]);

  const refreshAlerts = useCallback(async () => {
    try {
      const summary = await fetchDashboardSummary();
      setAlerts(summary.alerts || []);
    } catch {
      // Page-level views handle their own explicit error states
    }
  }, []);

  useEffect(() => {
    refreshAlerts();
  }, [refreshAlerts]);

  return (
    <div className="min-h-screen flex bg-slate-50 text-slate-900 overflow-x-hidden">
      <Sidebar
        collapsed={collapsed}
        onToggleCollapse={() => setCollapsed((prev) => !prev)}
        mobileOpen={mobileOpen}
        onCloseMobile={() => setMobileOpen(false)}
      />

      <div className="flex-1 flex flex-col min-w-0">
        <Topbar
          pageTitle={pageTitle}
          alerts={alerts}
          onOpenMobileSidebar={() => setMobileOpen(true)}
        />
        <main className="flex-1 p-4 sm:p-6 max-w-7xl w-full mx-auto">{children}</main>
      </div>
    </div>
  );
}
