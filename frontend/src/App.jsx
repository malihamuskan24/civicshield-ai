import { Navigate, Route, Routes, useLocation } from "react-router-dom";
import Navbar from "./components/common/Navbar.jsx";
import AdminLayout from "./components/admin/AdminLayout.jsx";
import ProtectedRoute from "./components/admin/ProtectedRoute.jsx";
import AdminDashboardPage from "./pages/admin/AdminDashboardPage.jsx";
import AdminDepartmentsPage from "./pages/admin/AdminDepartmentsPage.jsx";
import AdminIssuesPage from "./pages/admin/AdminIssuesPage.jsx";
import AdminLoginPage from "./pages/admin/AdminLoginPage.jsx";
import AdminDuplicatesPage from "./pages/admin/AdminDuplicatesPage.jsx";
import AdminProfilePage from "./pages/admin/AdminProfilePage.jsx";
import HomeMapPage from "./pages/public/HomeMapPage.jsx";
import ReportIssuePage from "./pages/public/ReportIssuePage.jsx";
import TrackIssuePage from "./pages/public/TrackIssuePage.jsx";

export default function App() {
  const location = useLocation();
  const isAdminRoute = location.pathname.startsWith("/admin");

  return (
    <div className="min-h-screen bg-slate-50">
      {!isAdminRoute && <Navbar />}
      <main>
        <Routes>
          <Route path="/" element={<HomeMapPage />} />
          <Route path="/report" element={<ReportIssuePage />} />
          <Route path="/track" element={<TrackIssuePage />} />
          <Route path="/track/:trackingCode" element={<TrackIssuePage />} />
          <Route path="/admin/login" element={<AdminLoginPage />} />
          <Route
            path="/admin"
            element={
              <ProtectedRoute>
                <AdminLayout />
              </ProtectedRoute>
            }
          >
            <Route index element={<AdminDashboardPage />} />
            <Route path="issues" element={<AdminIssuesPage />} />
            <Route path="departments" element={<AdminDepartmentsPage />} />
            <Route path="duplicates" element={<AdminDuplicatesPage />} />
            <Route path="profile" element={<AdminProfilePage />} />
            <Route path="*" element={<Navigate to="/admin" replace />} />
          </Route>
        </Routes>
      </main>
    </div>
  );
}
