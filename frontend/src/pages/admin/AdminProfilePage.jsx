import { useNavigate } from "react-router-dom";
import { CircleUserRound, LogOut, ShieldCheck } from "lucide-react";
import { useAuth } from "../../context/AuthContext.jsx";

export default function AdminProfilePage() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();

  function handleLogout() {
    logout();
    navigate("/admin/login", { replace: true });
  }

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Admin Profile</h1>
        <p className="mt-1 text-sm text-slate-600">Administrator account details and session controls.</p>
      </div>

      <section className="overflow-hidden rounded-lg border border-slate-200 bg-white">
        <div className="flex items-center gap-4 border-b border-slate-200 p-5 sm:p-6">
          <div className="flex h-12 w-12 items-center justify-center rounded-full bg-blue-50 text-blue-700">
            <CircleUserRound className="h-7 w-7" />
          </div>
          <div className="min-w-0">
            <h2 className="truncate text-lg font-semibold text-slate-900">{user?.full_name || "Administrator"}</h2>
            <p className="truncate text-sm text-slate-600">{user?.email}</p>
          </div>
        </div>
        <dl className="grid gap-5 p-5 sm:grid-cols-2 sm:p-6">
          <div>
            <dt className="text-xs font-semibold uppercase text-slate-500">Full name</dt>
            <dd className="mt-1 text-sm text-slate-900">{user?.full_name || "Not provided"}</dd>
          </div>
          <div>
            <dt className="text-xs font-semibold uppercase text-slate-500">Email address</dt>
            <dd className="mt-1 break-all text-sm text-slate-900">{user?.email || "Not provided"}</dd>
          </div>
          <div>
            <dt className="text-xs font-semibold uppercase text-slate-500">Role</dt>
            <dd className="mt-1 flex items-center gap-2 text-sm capitalize text-slate-900">
              <ShieldCheck className="h-4 w-4 text-emerald-700" /> {user?.role || "Administrator"}
            </dd>
          </div>
          <div>
            <dt className="text-xs font-semibold uppercase text-slate-500">Account ID</dt>
            <dd className="mt-1 font-mono text-sm text-slate-900">{user?.id ?? "—"}</dd>
          </div>
        </dl>
      </section>

      <section className="flex flex-col gap-3 border-t border-slate-200 pt-5 sm:flex-row sm:items-center sm:justify-between">
        <p className="text-sm text-slate-600">Signing out ends this authenticated session on this device.</p>
        <button type="button" onClick={handleLogout} className="inline-flex items-center justify-center gap-2 self-start rounded-md border border-red-200 px-4 py-2 text-sm font-semibold text-red-700 hover:bg-red-50 sm:self-auto">
          <LogOut className="h-4 w-4" /> Sign out
        </button>
      </section>
    </div>
  );
}