import { useEffect, useState } from "react";
import { Navigate, useLocation, useNavigate } from "react-router-dom";
import {
  AlertCircle,
  Eye,
  EyeOff,
  Loader2,
  Lock,
  ShieldCheck,
  Sprout,
  User,
} from "lucide-react";
import { checkBootstrapStatus, registerInitialAdmin } from "../api/authService";
import { extractApiError } from "../api/client";
import { useAuth } from "../context/AuthContext";

export default function LoginPage() {
  const { isAuthenticated, isLoading: authLoading, login } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const redirectTo = location.state?.from?.pathname || "/dashboard";

  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);

  // Initial administrator setup state (only shown if users table has 0 accounts)
  const [needsBootstrap, setNeedsBootstrap] = useState(false);
  const [setupMode, setSetupMode] = useState(false);
  const [email, setEmail] = useState("");
  const [fullName, setFullName] = useState("");

  const [submitting, setSubmitting] = useState(false);
  const [validationError, setValidationError] = useState("");
  const [apiError, setApiError] = useState("");

  useEffect(() => {
    let mounted = true;
    checkBootstrapStatus()
      .then((res) => {
        if (mounted && res.has_users === false) {
          setNeedsBootstrap(true);
        }
      })
      .catch(() => {
        // Ignore if backend is momentarily unreachable; login submit handles errors
      });
    return () => {
      mounted = false;
    };
  }, []);

  if (!authLoading && isAuthenticated) {
    return <Navigate to={redirectTo} replace />;
  }

  const handleSubmit = async (e) => {
    e.preventDefault();
    setValidationError("");
    setApiError("");

    const trimmedUser = username.trim();
    if (!trimmedUser) {
      setValidationError("Username or email is required.");
      return;
    }
    if (!password) {
      setValidationError("Password is required.");
      return;
    }

    if (setupMode) {
      if (trimmedUser.length < 3) {
        setValidationError("Username must be at least 3 characters.");
        return;
      }
      if (!email.includes("@")) {
        setValidationError("A valid administrator email address is required.");
        return;
      }
      if (fullName.trim().length < 2) {
        setValidationError("Full name is required.");
        return;
      }
      if (password.length < 8) {
        setValidationError("Password must be at least 8 characters.");
        return;
      }
    }

    setSubmitting(true);
    try {
      if (setupMode) {
        await registerInitialAdmin({
          username: trimmedUser,
          email: email.trim(),
          full_name: fullName.trim(),
          password,
        });
      }
      await login({ username: trimmedUser, password });
      navigate(redirectTo, { replace: true });
    } catch (err) {
      setApiError(extractApiError(err, "Authentication failed. Check your credentials."));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen bg-slate-50 flex flex-col justify-center py-8 px-4 sm:px-6 lg:px-8">
      <div className="sm:mx-auto sm:w-full sm:max-w-md">
        <div className="flex flex-col items-center text-center">
          <div className="w-12 h-12 rounded-xl bg-emerald-900 flex items-center justify-center shadow-sm">
            <Sprout className="w-6 h-6 text-emerald-100" />
          </div>
          <h1 className="mt-4 text-xl font-semibold text-slate-900">
            PigFarm AI – Smart Farm Management Portal
          </h1>
          <p className="mt-1 text-xs text-slate-500">
            Biosecurity Monitoring &amp; Reproductive Decision Support
          </p>
        </div>
      </div>

      <div className="mt-6 sm:mx-auto sm:w-full sm:max-w-md">
        <div className="bg-white py-7 px-5 sm:px-8 shadow-sm rounded-2xl border border-slate-200">
          <div className="mb-5">
            <h2 className="text-base font-semibold text-slate-900">
              {setupMode ? "Initial Administrator Setup" : "Sign in to your account"}
            </h2>
            <p className="text-xs text-slate-500 mt-0.5">
              {setupMode
                ? "Create the first portal administrator account (available only before any user exists)."
                : "Enter your farm portal username or email and password."}
            </p>
          </div>

          {(validationError || apiError) && (
            <div
              role="alert"
              className="mb-4 rounded-xl border border-rose-200 bg-rose-50 px-3.5 py-2.5 flex items-start gap-2.5 text-xs text-rose-800"
            >
              <AlertCircle className="w-4 h-4 text-rose-600 shrink-0 mt-0.5" />
              <span>{validationError || apiError}</span>
            </div>
          )}

          <form onSubmit={handleSubmit} noValidate className="space-y-4">
            <div>
              <label htmlFor="username" className="block text-xs font-medium text-slate-700 mb-1">
                {setupMode ? "Administrator Username" : "Username or Email"}
              </label>
              <div className="relative">
                <User className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
                <input
                  id="username"
                  name="username"
                  type="text"
                  autoComplete="username"
                  value={username}
                  onChange={(e) => setUsername(e.target.value)}
                  placeholder={setupMode ? "e.g. farm_admin" : "Enter username or email"}
                  className="w-full pl-9 pr-3 py-2 rounded-lg border border-slate-300 text-sm text-slate-900 placeholder:text-slate-400 focus:outline-none focus:ring-2 focus:ring-emerald-700/20 focus:border-emerald-700"
                />
              </div>
            </div>

            {setupMode && (
              <>
                <div>
                  <label htmlFor="email" className="block text-xs font-medium text-slate-700 mb-1">
                    Email Address
                  </label>
                  <input
                    id="email"
                    name="email"
                    type="email"
                    autoComplete="email"
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    placeholder="admin@skswinefarm.local"
                    className="w-full px-3 py-2 rounded-lg border border-slate-300 text-sm text-slate-900 placeholder:text-slate-400 focus:outline-none focus:ring-2 focus:ring-emerald-700/20 focus:border-emerald-700"
                  />
                </div>
                <div>
                  <label
                    htmlFor="fullName"
                    className="block text-xs font-medium text-slate-700 mb-1"
                  >
                    Full Name
                  </label>
                  <input
                    id="fullName"
                    name="fullName"
                    type="text"
                    value={fullName}
                    onChange={(e) => setFullName(e.target.value)}
                    placeholder="Farm Administrator"
                    className="w-full px-3 py-2 rounded-lg border border-slate-300 text-sm text-slate-900 placeholder:text-slate-400 focus:outline-none focus:ring-2 focus:ring-emerald-700/20 focus:border-emerald-700"
                  />
                </div>
              </>
            )}

            <div>
              <label htmlFor="password" className="block text-xs font-medium text-slate-700 mb-1">
                Password
              </label>
              <div className="relative">
                <Lock className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
                <input
                  id="password"
                  name="password"
                  type={showPassword ? "text" : "password"}
                  autoComplete={setupMode ? "new-password" : "current-password"}
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="Enter password"
                  className="w-full pl-9 pr-10 py-2 rounded-lg border border-slate-300 text-sm text-slate-900 placeholder:text-slate-400 focus:outline-none focus:ring-2 focus:ring-emerald-700/20 focus:border-emerald-700"
                />
                <button
                  type="button"
                  onClick={() => setShowPassword((prev) => !prev)}
                  className="absolute right-2.5 top-1/2 -translate-y-1/2 p-1 text-slate-400 hover:text-slate-700"
                  aria-label={showPassword ? "Hide password" : "Show password"}
                >
                  {showPassword ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                </button>
              </div>
            </div>

            <button
              type="submit"
              disabled={submitting}
              className="w-full flex items-center justify-center gap-2 py-2.5 px-4 rounded-lg bg-emerald-900 hover:bg-emerald-800 disabled:opacity-60 text-white text-sm font-medium transition-colors"
            >
              {submitting ? (
                <>
                  <Loader2 className="w-4 h-4 animate-spin" />
                  <span>{setupMode ? "Creating Admin & Signing In..." : "Signing In..."}</span>
                </>
              ) : (
                <span>{setupMode ? "Create Admin & Sign In" : "Sign In"}</span>
              )}
            </button>
          </form>

          {needsBootstrap && (
            <div className="mt-5 pt-4 border-t border-slate-200 flex items-center justify-between gap-2">
              <span className="text-[11px] text-slate-500">
                {setupMode ? "Already registered an account?" : "No user accounts created yet?"}
              </span>
              <button
                type="button"
                onClick={() => {
                  setSetupMode((prev) => !prev);
                  setValidationError("");
                  setApiError("");
                }}
                className="text-xs font-semibold text-emerald-800 hover:text-emerald-900"
              >
                {setupMode ? "Back to Sign In" : "Initial Admin Setup"}
              </button>
            </div>
          )}

          <div className="mt-5 pt-4 border-t border-slate-100 flex items-center gap-2 text-[11px] text-slate-500">
            <ShieldCheck className="w-4 h-4 text-emerald-700 shrink-0" />
            <span>Protected by JWT &amp; role-based access control on the backend.</span>
          </div>
        </div>
      </div>
    </div>
  );
}
