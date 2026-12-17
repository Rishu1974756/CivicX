import React, { Suspense, lazy, useEffect } from "react";
import { Loader2 } from "lucide-react";
import { Navigate, Route, Routes, useLocation } from "react-router-dom";
import { AppErrorBoundary } from "./components/AppErrorBoundary";
import { CitizenLayout } from "./components/layout";
import { ProtectedRoute } from "./components/ProtectedRoute";
import { formatPageTitle } from "./config/branding";
import { AuthProvider } from "./context/AuthContext";
import { CitizenShellProvider } from "./context/CitizenShellContext";
import { AuthPage } from "./pages/AuthPage";
import { ComplaintDetailPage } from "./pages/ComplaintDetailPage";
import { DashboardPage } from "./pages/DashboardPage";
import { ForgotPasswordPage } from "./pages/ForgotPasswordPage";
import { GoogleCallbackPage } from "./pages/GoogleCallbackPage";
import { HomePage } from "./pages/HomePage";
import { MyComplaintsPage } from "./pages/MyComplaintsPage";
import { ProfilePage } from "./pages/ProfilePage";
import { ReportIssuePage } from "./pages/ReportIssuePage";

// Secondary pages lazy-loaded into separate route chunks
const SupportedServicesPage = lazy(() => import("./pages/SupportedServicesPage"));
const HelpSupportPage = lazy(() => import("./pages/HelpSupportPage"));
const NotificationsPage = lazy(() => import("./pages/NotificationsPage"));

const ROUTE_TITLES: Record<string, string | undefined> = {
  "/": undefined,
  "/login": "Sign In",
  "/register": "Create Account",
  "/forgot-password": "Forgot Password",
  "/auth/google/callback": "Google Sign-In",
  "/dashboard": "Overview",
  "/report": "Report Civic Issue",
  "/complaints": "My Complaints",
  "/services": "Supported Services",
  "/notifications": "Notifications",
  "/help": "Help & Support",
  "/profile": "Profile & Settings",
};

const RouteFallback: React.FC = () => (
  <div className="flex min-h-[40vh] items-center justify-center gap-2 text-sm font-medium text-[#64748B]">
    <Loader2 className="h-4 w-4 animate-spin text-[#2563EB]" aria-hidden="true" />
    <span>Loading workspace...</span>
  </div>
);

const ProtectedShellRoute: React.FC<{ children: React.ReactNode }> = ({ children }) => (
  <ProtectedRoute>
    <CitizenLayout>
      <Suspense fallback={<RouteFallback />}>{children}</Suspense>
    </CitizenLayout>
  </ProtectedRoute>
);

export const AppRoutes: React.FC = () => {
  const location = useLocation();

  useEffect(() => {
    const pageTitle = location.pathname.startsWith("/complaints/")
      ? "Complaint Tracking"
      : ROUTE_TITLES[location.pathname];
    document.title = formatPageTitle(pageTitle);
  }, [location.pathname]);

  return (
    <Routes>
      <Route path="/" element={<HomePage />} />
      <Route path="/login" element={<AuthPage mode="login" />} />
      <Route path="/register" element={<AuthPage mode="register" />} />
      <Route path="/forgot-password" element={<ForgotPasswordPage />} />
      <Route path="/auth/google/callback" element={<GoogleCallbackPage />} />

      <Route
        path="/dashboard"
        element={
          <ProtectedShellRoute>
            <DashboardPage />
          </ProtectedShellRoute>
        }
      />
      <Route
        path="/report"
        element={
          <ProtectedShellRoute>
            <ReportIssuePage />
          </ProtectedShellRoute>
        }
      />
      <Route
        path="/complaints"
        element={
          <ProtectedShellRoute>
            <MyComplaintsPage />
          </ProtectedShellRoute>
        }
      />
      <Route
        path="/complaints/:internalId"
        element={
          <ProtectedShellRoute>
            <ComplaintDetailPage />
          </ProtectedShellRoute>
        }
      />
      <Route
        path="/services"
        element={
          <ProtectedShellRoute>
            <SupportedServicesPage />
          </ProtectedShellRoute>
        }
      />
      <Route
        path="/notifications"
        element={
          <ProtectedShellRoute>
            <NotificationsPage />
          </ProtectedShellRoute>
        }
      />
      <Route
        path="/help"
        element={
          <ProtectedShellRoute>
            <HelpSupportPage />
          </ProtectedShellRoute>
        }
      />
      <Route
        path="/profile"
        element={
          <ProtectedShellRoute>
            <ProfilePage />
          </ProtectedShellRoute>
        }
      />

      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
};

export const App: React.FC = () => (
  <AppErrorBoundary>
    <AuthProvider>
      <CitizenShellProvider>
        <AppRoutes />
      </CitizenShellProvider>
    </AuthProvider>
  </AppErrorBoundary>
);

export default App;
