import { Link, NavLink } from "react-router-dom";
import { ShieldAlert } from "lucide-react";

const linkClass = ({ isActive }) =>
  `px-3 py-1.5 rounded-lg text-sm font-medium transition ${
    isActive
      ? "bg-blue-600 text-white"
      : "text-slate-600 hover:text-slate-900 hover:bg-slate-100"
  }`;

export default function Navbar() {
  return (
    <header className="sticky top-0 z-30 border-b border-slate-200 bg-white/95 backdrop-blur">
      <div className="mx-auto flex max-w-7xl items-center justify-between px-4 py-3">
        <Link to="/" className="flex items-center gap-2 font-bold text-slate-900">
          <ShieldAlert className="h-6 w-6 text-blue-600" />
          <span>CivicShield AI</span>
        </Link>

        <nav className="flex items-center gap-2">
          <NavLink to="/" end className={linkClass}>
            Public Map
          </NavLink>
          <NavLink to="/report" className={linkClass}>
            Report Issue
          </NavLink>
          <NavLink to="/track" className={linkClass}>
            Track Status
          </NavLink>
          <NavLink to="/admin" className={linkClass}>
            Admin Portal
          </NavLink>
        </nav>
      </div>
    </header>
  );
}
