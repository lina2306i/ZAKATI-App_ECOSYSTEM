import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useAuth } from "../AuthContext";

export default function Register() {
  const { register } = useAuth();
  const navigate = useNavigate();
  const [form, setForm] = useState({
    nom: "",
    email: "",
    password: "",
    consentement_rgpd: false,
    pays_residence: "TN",
    devise_preferee: "TND",
  });
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  const update = (key) => (event) => {
    const value = event.target.type === "checkbox" ? event.target.checked : event.target.value;
    setForm((prev) => ({ ...prev, [key]: value }));
  };

  const onSubmit = async (event) => {
    event.preventDefault();
    setLoading(true);
    setError("");
    try {
      await register(form);
      navigate("/profile");
    } catch (err) {
      setError(err.message || "Inscription impossible.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <section className="mx-auto max-w-md space-y-6">
      <h1 className="text-3xl font-semibold text-emerald-950">Inscription</h1>
      <form onSubmit={onSubmit} className="space-y-4 rounded-xl bg-white/80 p-6 shadow-sm">
        <label className="block space-y-1 text-sm">
          <span>Nom</span>
          <input
            required
            minLength={2}
            value={form.nom}
            onChange={update("nom")}
            className="w-full rounded-md border border-stone-300 px-3 py-2"
          />
        </label>
        <label className="block space-y-1 text-sm">
          <span>E-mail</span>
          <input
            type="email"
            required
            value={form.email}
            onChange={update("email")}
            className="w-full rounded-md border border-stone-300 px-3 py-2"
          />
        </label>
        <label className="block space-y-1 text-sm">
          <span>Mot de passe (8+ car., lettre + chiffre)</span>
          <input
            type="password"
            required
            minLength={8}
            value={form.password}
            onChange={update("password")}
            className="w-full rounded-md border border-stone-300 px-3 py-2"
          />
        </label>
        <label className="block space-y-1 text-sm">
          <span>Pays</span>
          <select
            value={form.pays_residence}
            onChange={update("pays_residence")}
            className="w-full rounded-md border border-stone-300 px-3 py-2"
          >
            <option value="TN">Tunisie (TN)</option>
          </select>
        </label>
        <label className="flex items-start gap-2 text-sm">
          <input
            type="checkbox"
            checked={form.consentement_rgpd}
            onChange={update("consentement_rgpd")}
            className="mt-1"
            required
          />
          <span>
            J&apos;accepte le traitement de mes données financières pour le calcul de la Zakat
            (consentement RGPD obligatoire).
          </span>
        </label>
        {error ? <p className="text-sm text-red-700">{error}</p> : null}
        <button
          type="submit"
          disabled={loading}
          className="w-full rounded-md bg-emerald-900 px-4 py-2 text-white disabled:opacity-60"
        >
          {loading ? "Création…" : "Créer mon compte"}
        </button>
      </form>
      <p className="text-sm text-stone-600">
        Déjà inscrit ? <Link to="/login">Se connecter</Link>
      </p>
    </section>
  );
}
