import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import ProtectedRoute from "./components/auth/ProtectedRoute";
import { ALL_ROLES, NAVIGATION_ITEMS } from "./config/navigation";
import { AuthProvider } from "./context/AuthContext";
import AIPredictionsPage from "./pages/AIPredictionsPage";
import BiosecurityManagementPage from "./pages/BiosecurityManagementPage";
import BreedDetailPage from "./pages/BreedDetailPage";
import BreedManagementPage from "./pages/BreedManagementPage";
import BreedingManagementPage from "./pages/BreedingManagementPage";
import ChatbotPage from "./pages/ChatbotPage";
import DashboardPage from "./pages/DashboardPage";
import FarrowingDetailPage from "./pages/FarrowingDetailPage";
import FarrowingManagementPage from "./pages/FarrowingManagementPage";
import HealthManagementPage from "./pages/HealthManagementPage";
import LoginPage from "./pages/LoginPage";
import ModulePlaceholderPage from "./pages/ModulePlaceholderPage";
import PigDetailPage from "./pages/PigDetailPage";
import PigManagementPage from "./pages/PigManagementPage";
import PurchaseManagementPage from "./pages/PurchaseManagementPage";
import ReportsAnalyticsPage from "./pages/ReportsAnalyticsPage";
import SettingsPage from "./pages/SettingsPage";
import VaccinationManagementPage from "./pages/VaccinationManagementPage";
import VisionAnalysisPage from "./pages/VisionAnalysisPage";

export default function App() {
  const placeholderModules = NAVIGATION_ITEMS.filter(
    (item) =>
      ![
        "dashboard",
        "pigs",
        "breeds",
        "breeding",
        "farrowing",
        "vaccinations",
        "health",
        "purchases",
        "biosecurity",
        "ai-predictions",
        "vision",
        "chatbot",
        "reports",
        "settings",
      ].includes(item.id)
  );

  return (
    <AuthProvider>
      <BrowserRouter>
        <Routes>
          <Route path="/login" element={<LoginPage />} />

          <Route
            path="/dashboard"
            element={
              <ProtectedRoute>
                <DashboardPage />
              </ProtectedRoute>
            }
          />

          <Route
            path="/pigs"
            element={
              <ProtectedRoute allowedRoles={ALL_ROLES}>
                <PigManagementPage />
              </ProtectedRoute>
            }
          />
          <Route
            path="/pigs/:pigId"
            element={
              <ProtectedRoute allowedRoles={ALL_ROLES}>
                <PigDetailPage />
              </ProtectedRoute>
            }
          />

          <Route
            path="/breeds"
            element={
              <ProtectedRoute allowedRoles={ALL_ROLES}>
                <BreedManagementPage />
              </ProtectedRoute>
            }
          />
          <Route
            path="/breeds/:breedId"
            element={
              <ProtectedRoute allowedRoles={ALL_ROLES}>
                <BreedDetailPage />
              </ProtectedRoute>
            }
          />

          <Route
            path="/breeding"
            element={
              <ProtectedRoute allowedRoles={ALL_ROLES}>
                <BreedingManagementPage />
              </ProtectedRoute>
            }
          />

          <Route
            path="/farrowing"
            element={
              <ProtectedRoute allowedRoles={ALL_ROLES}>
                <FarrowingManagementPage />
              </ProtectedRoute>
            }
          />
          <Route
            path="/farrowing/:farrowingId"
            element={
              <ProtectedRoute allowedRoles={ALL_ROLES}>
                <FarrowingDetailPage />
              </ProtectedRoute>
            }
          />

          <Route
            path="/vaccinations"
            element={
              <ProtectedRoute allowedRoles={ALL_ROLES}>
                <VaccinationManagementPage />
              </ProtectedRoute>
            }
          />

          <Route
            path="/health"
            element={
              <ProtectedRoute allowedRoles={ALL_ROLES}>
                <HealthManagementPage />
              </ProtectedRoute>
            }
          />

          <Route
            path="/purchases"
            element={
              <ProtectedRoute allowedRoles={ALL_ROLES}>
                <PurchaseManagementPage />
              </ProtectedRoute>
            }
          />

          <Route
            path="/biosecurity"
            element={
              <ProtectedRoute allowedRoles={ALL_ROLES}>
                <BiosecurityManagementPage />
              </ProtectedRoute>
            }
          />

          <Route
            path="/ai-predictions"
            element={
              <ProtectedRoute allowedRoles={["admin", "farm_manager", "veterinarian"]}>
                <AIPredictionsPage />
              </ProtectedRoute>
            }
          />

          <Route
            path="/vision"
            element={
              <ProtectedRoute allowedRoles={ALL_ROLES}>
                <VisionAnalysisPage />
              </ProtectedRoute>
            }
          />

          <Route
            path="/chatbot"
            element={
              <ProtectedRoute allowedRoles={ALL_ROLES}>
                <ChatbotPage />
              </ProtectedRoute>
            }
          />

          <Route
            path="/reports"
            element={
              <ProtectedRoute allowedRoles={ALL_ROLES}>
                <ReportsAnalyticsPage />
              </ProtectedRoute>
            }
          />

          <Route
            path="/settings"
            element={
              <ProtectedRoute allowedRoles={["admin"]}>
                <SettingsPage />
              </ProtectedRoute>
            }
          />

          {placeholderModules.map((mod) => (
            <Route
              key={mod.id}
              path={mod.path}
              element={
                <ProtectedRoute allowedRoles={mod.roles}>
                  <ModulePlaceholderPage moduleItem={mod} />
                </ProtectedRoute>
              }
            />
          ))}

          <Route path="/" element={<Navigate to="/dashboard" replace />} />
          <Route path="*" element={<Navigate to="/dashboard" replace />} />
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  );
}
