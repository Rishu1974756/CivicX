import React from "react";
import { Navigate, useLocation } from "react-router-dom";
import { BRAND_CONFIG } from "../config/branding";
import { useAuth } from "../context/AuthContext";

export const ProtectedRoute: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const { user, loading } = useAuth();
  const location = useLocation();

  if (loading) {
    return (
      <div className="flex min-h-[50vh] items-center justify-center text-sm font-medium text-slate-500">
        Verifying your {BRAND_CONFIG.name} citizen session...
      </div>
    );
  }

  if (!user) {
    return <Navigate to="/login" state={{ from: location }} replace />;
  }

  return <>{children}</>;
};
