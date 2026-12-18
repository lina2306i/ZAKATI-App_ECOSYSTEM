import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../api";
import { useAuth } from "../AuthContext";

export default function Profile() {
  const { user, reload, logout } = useAuth();
  const navigate = useNavigate();
  const [form, setForm] = useState({
    nom: "",
    pays_residence: "TN",
    region_etat: "",
    devise_preferee: "TND",
    ecole_autorite: "",
  });
  const [countries, setCountries] = useState([]);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (user) {
      setForm({
        nom: user.nom || "",
        pays_residence: user.pays_residence || "TN",
        region_etat: user.region_etat || "",
        devise_preferee: user.devise_preferee || "TND",
        ecole_autorite: user.ecole_autorite || "",
      });
    }
  }, [user]);

  useEffect(() => {
    api.countries().then(setCountries).catch(() => setCountries([]));
  }, []);

  const update = (key) => (event) => {
    setForm((prev) => ({ ...prev, [key]: event.target.value }));
  };

  const onSubmit = async (event) => {
    event.preventDefault();
    setLoading(true);
    setError("");
    setMessage("");
    try {
      await api.updateProfile(form);
      await reload();
      setMessage("Profil mis à jour.");
    } catch (err) {
      setError(err.message || "Mise à jour impossible.");
    } finally {
      setLoading(false);
    }
  };

  const onDelete = async () => {
    if (!window.confirm("Supprimer définitivement votre compte et vos données ?")) return;
    setLoading(true);
    try {
      await api.deleteAccount();
      logout();
      navigate("/");
    } catch (err) {
      setError(err.message || "Suppression impossible.");
      setLoading(false);
    }
  };

  if (!user) return null;

  return (
    <section className="mx-auto max-w-lg space-y-6">
      <div>
        <h1 className="text-3xl font-semibold text-emerald-950">Profil</h1>
        <p className="text-sm text-stone-600">{user.email} · rôle {user.role}</p>
      </div>
      <form onSubmit={onSubmit} className="space-y-4 rounded-xl bg-white/80 p-6 shadow-sm">
        <label className="block space-y-1 text-sm">
          <span>Nom</span>
          <input
            required
            value={form.nom}
            onChange={update("nom")}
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
            {(countries.length ? countries : [{ code: "TN", name_fr: "Tunisie" }]).map((c) => (
              <option key={c.code} value={c.code}>
                {c.name_fr} ({c.code})
              </option>
            ))}
          </select>
        </label>
        <label className="block space-y-1 text-sm">
          <span>Région / État</span>
          <input
            value={form.region_etat}
            onChange={update("region_etat")}
            className="w-full rounded-md border border-stone-300 px-3 py-2"
          />
        </label>
        <label className="block space-y-1 text-sm">
          <span>Devise</span>
          <input
            value={form.devise_preferee}
            onChange={update("devise_preferee")}
            className="w-full rounded-md border border-stone-300 px-3 py-2"
          />
        </label>
        <label className="block space-y-1 text-sm">
          <span>École / autorité de référence</span>
          <input
            value={form.ecole_autorite}
            onChange={update("ecole_autorite")}
            placeholder="ex. Diwan de l'Ifta — Tunisie"
            className="w-full rounded-md border border-stone-300 px-3 py-2"
          />
        </label>
        {message ? <p className="text-sm text-emerald-800">{message}</p> : null}
        {error ? <p className="text-sm text-red-700">{error}</p> : null}
        <button
          type="submit"
          disabled={loading}
          className="w-full rounded-md bg-emerald-900 px-4 py-2 text-white disabled:opacity-60"
        >
          {loading ? "Enregistrement…" : "Enregistrer"}
        </button>
      </form>
      <button
        type="button"
        onClick={onDelete}
        className="text-sm text-red-700 underline"
        disabled={loading}
      >
        Supprimer mon compte et mes données
      </button>
    </section>
  );
}
