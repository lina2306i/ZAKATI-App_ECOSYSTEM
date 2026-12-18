import { Link } from "react-router-dom";
import { useAuth } from "../AuthContext";

export default function Home() {
  const { user } = useAuth();

  return (
    <section className="max-w-2xl space-y-6">
      <p className="text-sm uppercase tracking-[0.25em] text-emerald-800">زَكَاتِي · Zakati</p>
      <h1 className="text-4xl font-semibold tracking-tight text-emerald-950 sm:text-5xl">
        Calcul éthique et transparent de la Zakat
      </h1>
      <p className="text-lg text-stone-600">
        Créez un compte sécurisé, choisissez la Tunisie, et préparez votre déclaration
        multi-actifs. Sprint 1 : authentification et profil.
      </p>
      <div className="flex flex-wrap gap-3">
        {user ? (
          <Link
            to="/profile"
            className="rounded-md bg-emerald-900 px-4 py-2 text-sm font-medium text-white"
          >
            Mon profil
          </Link>
        ) : (
          <>
            <Link
              to="/register"
              className="rounded-md bg-emerald-900 px-4 py-2 text-sm font-medium text-white"
            >
              Créer un compte
            </Link>
            <Link
              to="/login"
              className="rounded-md border border-emerald-900/20 px-4 py-2 text-sm font-medium"
            >
              Se connecter
            </Link>
          </>
        )}
      </div>
    </section>
  );
}
