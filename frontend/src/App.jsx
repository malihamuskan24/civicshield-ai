import { Route, Routes } from "react-router-dom";
import Navbar from "./components/common/Navbar.jsx";
import HomeMapPage from "./pages/public/HomeMapPage.jsx";
import ReportIssuePage from "./pages/public/ReportIssuePage.jsx";
import TrackIssuePage from "./pages/public/TrackIssuePage.jsx";

function PlaceholderPage({ title, description }) {
  return (
    <div className="mx-auto max-w-3xl px-4 py-12">
      <div className="rounded-xl border border-dashed border-slate-300 bg-white p-8 text-center">
        <h1 className="text-xl font-bold text-slate-900">{title}</h1>
        <p className="mt-2 text-sm text-slate-600">{description}</p>
      </div>
    </div>
  );
}

export default function App() {
  return (
    <div className="min-h-screen bg-slate-50">
      <Navbar />
      <main>
        <Routes>
          <Route path="/" element={<HomeMapPage />} />
          <Route path="/report" element={<ReportIssuePage />} />
          <Route path="/track" element={<TrackIssuePage />} />
          <Route path="/track/:trackingCode" element={<TrackIssuePage />} />
          <Route
            path="/admin/*"
            element={
              <PlaceholderPage
                title="Admin Portal"
                description="Admin authentication, AI inspection, duplicate review, and status management will be built in upcoming milestones."
              />
            }
          />
        </Routes>
      </main>
    </div>
  );
}
