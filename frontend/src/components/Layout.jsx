import { Link, NavLink, Outlet } from "react-router-dom";
import { useAuth } from "../AuthContext";

export default function Layout() {
  const { user, logout } = useAuth();

  return (
    <div className="min-h-screen bg-gradient-to-b from-emerald-50 via-stone-50 to-amber-50 text-stone-900">
      <header className="border-b border-emerald-900/10 bg-white/70 backdrop-blur">
        <div className="mx-auto flex max-w-5xl items-center justify-between gap-4 px-4 py-4">
          <Link to="/" className="text-lg font-semibold tracking-tight text-emerald-900">
            Zakati
          </Link>
          <nav className="flex flex-wrap items-center gap-3 text-sm">
            {user ? (
              <>
                <NavLink className="hover:text-emerald-800" to="/profile">
                  Profil
                </NavLink>
                <button
                  type="button"
                  onClick={logout}
                  className="rounded-md bg-emerald-900 px-3 py-1.5 text-white"
                >
                  Déconnexion
                </button>
              </>
            ) : (
              <>
                <NavLink className="hover:text-emerald-800" to="/login">
                  Connexion
                </NavLink>
                <NavLink
                  className="rounded-md bg-emerald-900 px-3 py-1.5 text-white"
                  to="/register"
                >
                  Inscription
                </NavLink>
              </>
            )}
          </nav>
        </div>
      </header>
      <main className="mx-auto max-w-5xl px-4 py-10">
        <Outlet />
      </main>
    </div>
  );
}
