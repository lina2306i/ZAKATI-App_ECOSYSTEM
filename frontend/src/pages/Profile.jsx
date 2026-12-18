import {
  ChevronDown,
  ChevronUp,
  Edit3,
  FileCheck2,
  Shield,
  Sparkles,
  Trash2,
} from "lucide-react";
import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api } from "../api";
import { useAuth } from "../AuthContext";
import Alert from "../components/ui/Alert";
import Badge from "../components/ui/Badge";
import Button from "../components/ui/Button";
import Card from "../components/ui/Card";
import { Input, Select } from "../components/ui/Input";
import { useI18n } from "../i18n/I18nContext";
import {
  AUTHORITIES_BY_COUNTRY,
  CURRENCIES_BY_COUNTRY,
  REGIONS_BY_COUNTRY,
} from "../i18n/translations";

export default function Profile() {
  const { user, reload, logout } = useAuth();
  const { lang, t } = useI18n();
  const navigate = useNavigate();

  const [isEditing, setIsEditing] = useState(false);
  const [gdprOpen, setGdprOpen] = useState(false);
  const [confirmDelete, setConfirmDelete] = useState(false);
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

  const syncFromUser = (u) => {
    setForm({
      nom: u.nom || "",
      pays_residence: u.pays_residence || "TN",
      region_etat: u.region_etat || "",
      devise_preferee: u.devise_preferee || "TND",
      ecole_autorite: u.ecole_autorite || AUTHORITIES_BY_COUNTRY.TN[0].value,
    });
  };

  useEffect(() => {
    if (user) {
      syncFromUser(user);
    }
  }, [user]);

  useEffect(() => {
    api.countries().then(setCountries).catch(() => setCountries([]));
  }, []);

  const update = (key) => (event) => {
    setForm((prev) => ({ ...prev, [key]: event.target.value }));
  };

  const onCancelEdit = () => {
    if (user) syncFromUser(user);
    setIsEditing(false);
    setError("");
  };

  const onSubmit = async (event) => {
    event.preventDefault();
    setLoading(true);
    setError("");
    setMessage("");
    try {
      await api.updateProfile(form);
      await reload();
      setMessage(t.profile.savedMsg);
      setIsEditing(false);
    } catch (err) {
      setError(err.message || "Mise à jour impossible.");
    } finally {
      setLoading(false);
    }
  };

  const onDelete = async () => {
    setLoading(true);
    setError("");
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

  const countryOptions = countries.length
    ? countries
    : [{ code: "TN", name_fr: "Tunisie", name_en: "Tunisia" }];
  const regionOptions = REGIONS_BY_COUNTRY[form.pays_residence] || REGIONS_BY_COUNTRY.TN;
  const currencyOptions = CURRENCIES_BY_COUNTRY[form.pays_residence] || CURRENCIES_BY_COUNTRY.TN;
  const authorityOptions = AUTHORITIES_BY_COUNTRY[form.pays_residence] || AUTHORITIES_BY_COUNTRY.TN;

  const consentDateFormatted = user.date_consentement
    ? new Date(user.date_consentement).toLocaleDateString(
        lang === "en" ? "en-GB" : "fr-TN",
        { year: "numeric", month: "short", day: "numeric" }
      )
    : "—";

  return (
    <div className="space-y-6">
      <Card className="border-s-4 border-s-gold">
        <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
          <div className="space-y-1.5">
            <div className="flex flex-wrap items-center gap-2">
              <h1 className="text-2xl font-semibold text-primary sm:text-3xl">
                {user.nom}
              </h1>
              <Badge variant="gold">
                {t.profile.roleLabel} : {user.role}
              </Badge>
            </div>
            <p className="text-sm text-muted">
              {user.email} · {user.pays_residence || "TN"} ·{" "}
              <span className="font-mono tabular-nums">{user.devise_preferee || "TND"}</span>
              {user.ecole_autorite ? ` · ${user.ecole_autorite}` : ""}
            </p>
          </div>

          {!isEditing ? (
            <Button variant="secondary" onClick={() => setIsEditing(true)}>
              <Edit3 className="h-4 w-4" strokeWidth={1.5} aria-hidden="true" />
              <span>{t.profile.editBtn}</span>
            </Button>
          ) : null}
        </div>
      </Card>

      <div className="grid gap-6 lg:grid-cols-12">
        <div className="space-y-6 lg:col-span-8">
          <Card zellige>
            <div className="mb-4 space-y-1 border-b border-line pb-4">
              <h2 className="text-lg font-semibold text-primary">
                {t.profile.identityCardTitle}
              </h2>
              <p className="text-xs text-muted">{t.profile.identityCardDesc}</p>
            </div>

            {message ? (
              <Alert variant="success" className="mb-4">
                {message}
              </Alert>
            ) : null}
            {error ? (
              <Alert variant="error" className="mb-4">
                {error}
              </Alert>
            ) : null}

            <form onSubmit={onSubmit} className="space-y-4">
              <Input
                label={t.auth.name}
                name="nom"
                required
                disabled={!isEditing}
                value={form.nom}
                onChange={update("nom")}
                className={!isEditing ? "bg-cream text-muted" : ""}
              />

              <div className="grid gap-4 sm:grid-cols-2">
                <Select
                  label={t.auth.country}
                  name="pays_residence"
                  disabled={!isEditing}
                  value={form.pays_residence}
                  onChange={update("pays_residence")}
                  className={!isEditing ? "bg-cream text-muted" : ""}
                >
                  {countryOptions.map((c) => (
                    <option key={c.code} value={c.code}>
                      {lang === "en" ? c.name_en || c.name_fr : c.name_fr} ({c.code})
                    </option>
                  ))}
                </Select>

                <Select
                  label={t.auth.region}
                  name="region_etat"
                  disabled={!isEditing}
                  value={form.region_etat}
                  onChange={update("region_etat")}
                  className={!isEditing ? "bg-cream text-muted" : ""}
                >
                  <option value="">{t.profile.selectRegionPlaceholder}</option>
                  {regionOptions.map((region) => (
                    <option key={region} value={region}>
                      {region}
                    </option>
                  ))}
                </Select>
              </div>

              <div className="grid gap-4 sm:grid-cols-2">
                <Select
                  label={t.auth.currency}
                  name="devise_preferee"
                  disabled={!isEditing}
                  value={form.devise_preferee}
                  onChange={update("devise_preferee")}
                  className={!isEditing ? "bg-cream text-muted" : ""}
                >
                  {currencyOptions.map((cur) => (
                    <option key={cur.code} value={cur.code}>
                      {lang === "ar" ? cur.label_ar : lang === "en" ? cur.label_en : cur.label_fr}
                    </option>
                  ))}
                </Select>

                <Select
                  label={t.auth.authority}
                  name="ecole_autorite"
                  disabled={!isEditing}
                  value={form.ecole_autorite}
                  onChange={update("ecole_autorite")}
                  className={!isEditing ? "bg-cream text-muted" : ""}
                >
                  {authorityOptions.map((auth) => (
                    <option key={auth.value} value={auth.value}>
                      {lang === "ar"
                        ? auth.label_ar
                        : lang === "en"
                          ? auth.label_en
                          : auth.label_fr}
                    </option>
                  ))}
                </Select>
              </div>

              {isEditing ? (
                <div className="flex flex-wrap gap-3 pt-2">
                  <Button type="submit" disabled={loading}>
                    {loading ? t.profile.savingBtn : t.profile.saveBtn}
                  </Button>
                  <Button variant="secondary" onClick={onCancelEdit} disabled={loading}>
                    {t.profile.cancelEdit}
                  </Button>
                </div>
              ) : null}
            </form>
          </Card>

          <Card>
            <button
              type="button"
              onClick={() => setGdprOpen((prev) => !prev)}
              aria-expanded={gdprOpen}
              className="flex min-h-[44px] w-full items-center justify-between gap-3 text-start"
            >
              <span className="flex items-center gap-2 text-base font-semibold text-primary">
                <Shield className="h-4 w-4 text-gold-text" strokeWidth={1.5} aria-hidden="true" />
                <span>{t.profile.gdprTitle}</span>
              </span>
              {gdprOpen ? (
                <ChevronUp className="h-4 w-4 text-muted" strokeWidth={1.5} aria-hidden="true" />
              ) : (
                <ChevronDown className="h-4 w-4 text-muted" strokeWidth={1.5} aria-hidden="true" />
              )}
            </button>

            {gdprOpen ? (
              <div className="mt-4 space-y-3 border-t border-line pt-4 text-sm">
                <p className="text-muted">{t.profile.gdprDesc}</p>
                <dl className="grid gap-3 rounded-z border border-line bg-cream p-3 sm:grid-cols-2">
                  <div>
                    <dt className="text-xs text-muted">{t.profile.consentLabel}</dt>
                    <dd className="mt-1">
                      <Badge
                        variant="active"
                        icon={<FileCheck2 className="h-3.5 w-3.5" strokeWidth={1.5} aria-hidden="true" />}
                      >
                        {t.profile.consentActive}
                      </Badge>
                    </dd>
                  </div>
                  <div>
                    <dt className="text-xs text-muted">{t.profile.consentDate}</dt>
                    <dd className="mt-1 font-mono text-xs text-ink tabular-nums">
                      {consentDateFormatted}
                    </dd>
                  </div>
                </dl>
                <p className="text-xs text-muted">{t.profile.auditScope}</p>
              </div>
            ) : null}

            <div className="mt-6 border-t border-line pt-5 space-y-3">
              <h3 className="text-sm font-semibold text-danger">{t.profile.dangerTitle}</h3>
              <p className="text-xs text-muted">{t.profile.dangerDesc}</p>
              {!confirmDelete ? (
                <Button
                  variant="danger"
                  onClick={() => setConfirmDelete(true)}
                  disabled={loading}
                >
                  <Trash2 className="h-4 w-4" strokeWidth={1.5} aria-hidden="true" />
                  <span>{t.profile.deleteBtn}</span>
                </Button>
              ) : (
                <Alert variant="error" title={t.profile.deleteConfirm}>
                  <div className="mt-2 flex flex-wrap gap-2">
                    <Button variant="danger" onClick={onDelete} disabled={loading}>
                      {t.profile.deleteBtn}
                    </Button>
                    <Button
                      variant="secondary"
                      onClick={() => setConfirmDelete(false)}
                      disabled={loading}
                    >
                      {t.profile.cancelEdit}
                    </Button>
                  </div>
                </Alert>
              )}
            </div>
          </Card>
        </div>

        <aside className="lg:col-span-4">
          <Card className="bg-cream">
            <div className="space-y-3">
              <div className="flex items-center gap-2 text-sm font-semibold text-primary">
                <Sparkles className="h-4 w-4 text-gold-text" strokeWidth={1.5} aria-hidden="true" />
                <span>{t.profile.sprint2Title}</span>
              </div>
              <p className="text-xs leading-relaxed text-muted">{t.profile.sprint2Desc}</p>
              <ul className="space-y-2 border-t border-line pt-3 text-xs text-ink">
                {t.profile.sprint2Items.map((item) => (
                  <li key={item} className="flex items-start gap-2">
                    <span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-gold" />
                    <span>{item}</span>
                  </li>
                ))}
              </ul>
              <div className="pt-2">
                <Link
                  to="/finances"
                  className="inline-flex min-h-[44px] w-full items-center justify-center rounded-z bg-primary px-4 py-2 text-sm font-medium text-surface transition-colors duration-z hover:bg-primary-hover"
                >
                  {t.nav.finances}
                </Link>
              </div>
            </div>
          </Card>
        </aside>
      </div>
    </div>
  );
}
