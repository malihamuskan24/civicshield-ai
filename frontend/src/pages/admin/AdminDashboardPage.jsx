import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { ShieldAlert, Users } from "lucide-react";
import { adminStats } from "../../api/adminApi.js";

const statCards = [
  {
    label: "Total Issues",
    valueKey: "total_issues",
    icon: ShieldAlert,
    color: "bg-blue-50 text-blue-600 border-blue-200",
  },
  {
    label: "Pending Duplicates",
    valueKey: "pending_duplicates",
    icon: Users,
    color: "bg-amber-50 text-amber-600 border-amber-200",
  },
];

export default function AdminDashboardPage() {
  const [stats, setStats] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    adminStats()
      .then((data) => {
        setStats(data);
      })
      .catch((err) => {
        setError(err.message || "Unable to load dashboard statistics.");
      })
      .finally(() => {
        setLoading(false);
      });
  }, []);

  const statusColor = {
    open: "bg-red-100 text-red-700",
    in_progress: "bg-amber-100 text-amber-800",
    resolved: "bg-emerald-100 text-emerald-700",
    duplicate: "bg-slate-100 text-slate-700",
    rejected: "bg-slate-100 text-slate-500",
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Admin Dashboard</h1>
        <p className="text-sm text-slate-600">
          Overview of civic issues, department assignments, and duplicate reviews.
        </p>
      </div>

      {error && (
        <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
          {error}
        </div>
      )}

      {loading ? (
        <div className="rounded-xl border border-slate-200 bg-white p-6 text-sm text-slate-600">
          Loading statistics...
        </div>
      ) : stats ? (
        <>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {statCards.map((card) => (
              <div
                key={card.label}
                className={`rounded-xl border p-4 ${card.color}`}
              >
                <div className="flex items-center justify-between">
                  <div>
                    <p className="text-xs font-medium text-slate-500 uppercase tracking-wide">
                      {card.label}
                    </p>
                    <p className="mt-1 text-2xl font-bold text-slate-900">
                      {stats[card.valueKey]}
                    </p>
                  </div>
                  <card.icon className="h-6 w-6" />
                </div>
              </div>
            ))}
          </div>

          <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
            <section className="rounded-xl border border-slate-200 bg-white p-6">
              <div className="flex items-center justify-between mb-4">
                <h2 className="text-sm font-semibold text-slate-900">Issues by Status</h2>
                <Link
                  to="/admin/issues"
                  className="text-xs font-medium text-blue-600 hover:text-blue-700"
                >
                  View all →
                </Link>
              </div>
              <div className="space-y-3">
                {Object.entries(stats.issues_by_status).map(([status, count]) => (
                  <div
                    key={status}
                    className="flex items-center justify-between py-2 border-b border-slate-50 last:border-0"
                  >
                    <span className="text-xs text-slate-600 capitalize">
                      {status.replace(/_/g, " ")}
                    </span>
                    <span className={`font-mono text-xs font-semibold ${statusColor[status] || "text-blue-600"}`}>
                      {count}
                    </span>
                  </div>
                ))}
                {Object.keys(stats.issues_by_status).length === 0 && (
                  <p className="text-xs text-slate-400 text-center py-4">No data</p>
                )}
              </div>
            </section>

            <section className="rounded-xl border border-slate-200 bg-white p-6">
              <div className="flex items-center justify-between mb-4">
                <h2 className="text-sm font-semibold text-slate-900">Issues by Category</h2>
                <Link
                  to="/admin/issues"
                  className="text-xs font-medium text-blue-600 hover:text-blue-700"
                >
                  View all →
                </Link>
              </div>
              <div className="space-y-3">
                {Object.entries(stats.issues_by_category).map(([category, count]) => (
                  <div
                    key={category}
                    className="flex items-center justify-between py-2 border-b border-slate-50 last:border-0"
                  >
                    <span className="text-xs text-slate-600">{category}</span>
                    <span className="font-mono text-xs font-semibold text-slate-900">
                      {count}
                    </span>
                  </div>
                ))}
                {Object.keys(stats.issues_by_category).length === 0 && (
                  <p className="text-xs text-slate-400 text-center py-4">No data</p>
                )}
              </div>
            </section>

            <section className="rounded-xl border border-slate-200 bg-white p-6">
              <div className="flex items-center justify-between mb-4">
                <h2 className="text-sm font-semibold text-slate-900">Issues by Severity</h2>
                <Link
                  to="/admin/issues"
                  className="text-xs font-medium text-blue-600 hover:text-blue-700"
                >
                  View all →
                </Link>
              </div>
              <div className="space-y-3">
                {Object.entries(stats.issues_by_severity).map(([severity, count]) => (
                  <div
                    key={severity}
                    className="flex items-center justify-between py-2 border-b border-slate-50 last:border-0"
                  >
                    <span className="text-xs text-slate-600 capitalize">{severity}</span>
                    <span className="font-mono text-xs font-semibold text-slate-900">
                      {count}
                    </span>
                  </div>
                ))}
                {Object.keys(stats.issues_by_severity).length === 0 && (
                  <p className="text-xs text-slate-400 text-center py-4">No data</p>
                )}
              </div>
            </section>
          </div>

          <section className="rounded-xl border border-slate-200 bg-white p-6">
            <div className="flex items-center justify-between mb-4">
              <h2 className="text-sm font-semibold text-slate-900">Pending Duplicate Reviews</h2>
              <Link
                to="/admin/duplicates"
                className="text-xs font-medium text-blue-600 hover:text-blue-700"
              >
                Review duplicates →
              </Link>
            </div>
            <div className="text-center py-8">
              <Users className="mx-auto h-12 w-12 text-slate-300" />
              <p className="mt-2 text-sm text-slate-600">
                {stats.pending_duplicates} duplicate candidate(s) pending review
              </p>
              {stats.pending_duplicates > 0 && (
                <Link
                  to="/admin/duplicates"
                  className="mt-3 inline-flex items-center gap-2 text-xs font-medium text-blue-600 hover:text-blue-700"
                >
                  Start reviewing <span aria-hidden="true">→</span>
                </Link>
              )}
            </div>
          </section>
        </>
      ) : null}
    </div>
  );
}
