export default function App() {
  return (
    <main className="min-h-screen bg-stone-50 text-stone-900">
      <div className="mx-auto flex max-w-3xl flex-col gap-6 px-6 py-16">
        <p className="text-sm uppercase tracking-[0.2em] text-emerald-800">Zakati</p>
        <h1 className="text-4xl font-semibold tracking-tight">
          Plateforme intelligente de calcul de la Zakat
        </h1>
        <p className="text-lg text-stone-600">
          Sprint 0 — squelette frontend prêt. L&apos;authentification et le calculateur
          arrivent au Sprint 1.
        </p>
        <a
          className="w-fit rounded-md bg-emerald-800 px-4 py-2 text-sm font-medium text-white"
          href="http://localhost:8000/docs"
          target="_blank"
          rel="noreferrer"
        >
          Ouvrir la documentation API
        </a>
      </div>
    </main>
  );
}
