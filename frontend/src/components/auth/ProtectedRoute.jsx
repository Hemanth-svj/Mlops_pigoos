import { Navigate, useLocation } from "react-router-dom";
import { useAuth } from "../../context/AuthContext";
import AccessDeniedPage from "../../pages/AccessDeniedPage";
import LoadingSpinner from "../common/LoadingSpinner";

export default function ProtectedRoute({ allowedRoles, children }) {
  const { isAuthenticated, isLoading, hasRole } = useAuth();
  const location = useLocation();

  if (isLoading) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-slate-50">
        <LoadingSpinner label="Verifying authentication session..." />
      </div>
    );
  }

  if (!isAuthenticated) {
    return <Navigate to="/login" replace state={{ from: location }} />;
  }

  if (allowedRoles && !hasRole(allowedRoles)) {
    return <AccessDeniedPage requiredRoles={allowedRoles} />;
  }

  return children;
}
