import { BrowserRouter, Routes, Route, Navigate } from "react-router-dom";
import { AuthProvider } from "./context/AuthContext";
import ProtectedRoute from "./components/layout/ProtectedRoute";
import PublicOnlyRoute from "./components/layout/PublicOnlyRoute";
import AdminLayout from "./components/layout/AdminLayout";

import Login from "./pages/auth/Login";
import ForgotPassword from "./pages/auth/ForgotPassword";
import ResetPassword from "./pages/auth/ResetPassword";
import Users from "./pages/admin/Users"
import AuditLogs from "./pages/admin/AuditLogs";
import AdminAccount from "./pages/admin/AdminAccount";
import Vehicles from "./pages/admin/Vehicles";
import Dashboard from "./pages/admin/Dashboard";
import DriverApplications from "./pages/admin/DriverApplications";
import VehicleRegistrations from "./pages/admin/VehicleRegistrations";
import LandingPage from "./pages/public/LandingPage";


function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Routes>
          <Route path="/" element={<LandingPage />} />
          <Route path="/login" element={<PublicOnlyRoute><Login /></PublicOnlyRoute>} />
          <Route path="/forgot-password" element={<PublicOnlyRoute><ForgotPassword /></PublicOnlyRoute>} />
          <Route path="/reset-password" element={<PublicOnlyRoute><ResetPassword /></PublicOnlyRoute>} />

          <Route
            element={
              <ProtectedRoute requiredRole="admin">
                <AdminLayout />
              </ProtectedRoute>
            }
          >
            <Route path="/dashboard" element={<Dashboard />} />
            <Route path="/users" element={<Users />} />
            <Route path="/driver-applications" element={<DriverApplications />} />
            <Route path="/vehicles" element={<Vehicles />} />
            <Route path="/vehicle-registrations" element={<VehicleRegistrations />} />
            <Route path="/audit-logs" element={<AuditLogs />} />
            <Route path="/account" element={<AdminAccount />} />
          </Route>
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  );
}

export default App;
