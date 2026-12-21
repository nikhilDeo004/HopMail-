import { Navigate, Outlet, useLocation } from "react-router-dom";

import { homeFor, useAuth } from "@/context/AuthContext";
import { Spinner } from "@/components/ui/ui";


export default function ProtectedRoute({
  roles,
  needActive = false,
}) {
  const { user, loading } = useAuth();
  const location = useLocation();

  if (loading) {
    return (
      <div className="grid h-screen place-items-center">
        <Spinner />
      </div>
    );
  }

  if (!user) {
    return (
      <Navigate
        to="/signin"
        state={{ from: location.pathname }}
        replace
      />
    );
  }

  if (roles && !roles.includes(user.role)) {
    return <Navigate to={homeFor(user)} replace />;
  }

  if (
    needActive &&
    user.role !== "Admin" &&
    user.client_status !== "Active"
  ) {
    return <Navigate to={homeFor(user)} replace />;
  }

  return <Outlet />;
}