import { Link, NavLink } from "react-router-dom";
import { Menu, ShieldAlert, X } from "lucide-react";
import { useState } from "react";

const linkClass = ({ isActive }) =>
  `px-3 py-1.5 rounded-lg text-sm font-medium transition ${
    isActive
      ? "bg-blue-600 text-white"
      : "text-slate-600 hover:text-slate-900 hover:bg-slate-100"
  }`;

export default function Navbar() {
  const [menuOpen, setMenuOpen] = useState(false);
  const closeMenu = () => setMenuOpen(false);

  return (
    <header className="sticky top-0 z-30 border-b border-slate-200 bg-white/95 backdrop-blur">
      <div className="mx-auto flex max-w-7xl items-center justify-between px-4 py-3">
        <Link to="/" className="flex items-center gap-2 font-bold text-slate-900">
          <ShieldAlert className="h-6 w-6 text-blue-600" />
          <span>CivicShield AI</span>
        </Link>

        <button
          type="button"
          className="rounded-lg p-2 text-slate-700 hover:bg-slate-100 md:hidden"
          aria-label={menuOpen ? "Close navigation" : "Open navigation"}
          aria-expanded={menuOpen}
          onClick={() => setMenuOpen((open) => !open)}
        >
          {menuOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
        </button>

        <nav className="hidden items-center gap-2 md:flex">
          <NavLink to="/" end className={linkClass}>Public Map</NavLink>
          <NavLink to="/report" className={linkClass}>Report Issue</NavLink>
          <NavLink to="/track" className={linkClass}>Track Status</NavLink>
          <NavLink to="/admin" className={linkClass}>Admin Portal</NavLink>
        </nav>
      </div>

      {menuOpen && (
        <nav className="border-t border-slate-200 px-4 py-3 md:hidden">
          <div className="flex flex-col gap-2">
            <NavLink onClick={closeMenu} to="/" end className={linkClass}>Public Map</NavLink>
            <NavLink onClick={closeMenu} to="/report" className={linkClass}>Report Issue</NavLink>
            <NavLink onClick={closeMenu} to="/track" className={linkClass}>Track Status</NavLink>
            <NavLink onClick={closeMenu} to="/admin" className={linkClass}>Admin Portal</NavLink>
          </div>
        </nav>
      )}
    </header>
  );
}
