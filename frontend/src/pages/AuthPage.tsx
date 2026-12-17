import { Link, Navigate, useLocation } from "react-router-dom";
import { AuthLayout, LoginForm, RegisterForm } from "../components/auth";
import { useAuth } from "../context/AuthContext";

interface AuthPageProps {
  mode: "login" | "register";
}

interface LocationState {
  from?: { pathname?: string };
}

/**
 * Citizen authentication page rendering either Login or Registration inside the shared sky-glass AuthLayout.
 */
export function AuthPage({ mode }: AuthPageProps) {
  const { user, loading } = useAuth();
  const location = useLocation();
  const redirectPath = (location.state as LocationState | null)?.from?.pathname || "/report";

  if (!loading && user) {
    return <Navigate to={redirectPath} replace />;
  }

  const isLogin = mode === "login";

  return (
    <AuthLayout
      title={isLogin ? "Welcome Back" : "Create Your Account"}
      subtitle={
        isLogin
          ? "Sign in to continue reporting and tracking civic issues."
          : "Join us to report public issues and make your community better."
      }
      footer={
        isLogin ? (
          <p className="text-center text-sm text-slate-600">
            Don&apos;t have an account?{" "}
            <Link
              to="/register"
              state={location.state}
              className="font-semibold text-[#2563EB] hover:text-[#1D4ED8] hover:underline focus:outline-none focus:ring-2 focus:ring-[#2563EB]/30 rounded"
            >
              Create Account
            </Link>
          </p>
        ) : (
          <p className="text-center text-sm text-slate-600">
            Already have an account?{" "}
            <Link
              to="/login"
              state={location.state}
              className="font-semibold text-[#2563EB] hover:text-[#1D4ED8] hover:underline focus:outline-none focus:ring-2 focus:ring-[#2563EB]/30 rounded"
            >
              Sign In
            </Link>
          </p>
        )
      }
    >
      {isLogin ? <LoginForm /> : <RegisterForm />}
    </AuthLayout>
  );
}
