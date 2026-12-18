import { Check, Lock } from "lucide-react";
import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api } from "../api";
import { useAuth } from "../AuthContext";
import AuthSplitShell from "../components/AuthSplitShell";
import Alert from "../components/ui/Alert";
import Button from "../components/ui/Button";
import { Input } from "../components/ui/Input";
import { useI18n } from "../i18n/I18nContext";
import { CURRENCIES_BY_COUNTRY } from "../i18n/translations";

export default function Register() {
  const { register } = useAuth();
  const { lang, t } = useI18n();
  const navigate = useNavigate();
  const [countries, setCountries] = useState([]);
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

  useEffect(() => {
    api.countries().then(setCountries).catch(() => setCountries([]));
  }, []);

  const countryOptions = countries.length
    ? countries
    : [{ code: "TN", name_fr: "Tunisie", name_en: "Tunisia", currency: "TND" }];
  const currencyOptions = CURRENCIES_BY_COUNTRY[form.pays_residence] || CURRENCIES_BY_COUNTRY.TN;

  const update = (key) => (event) => {
    const value = event.target.type === "checkbox" ? event.target.checked : event.target.value;
    setForm((prev) => ({ ...prev, [key]: value }));
  };

  const pwChecks = [
    { ok: form.password.length >= 8, label: t.auth.pwRuleLength },
    { ok: /[A-Za-z]/.test(form.password), label: t.auth.pwRuleLetter },
    { ok: /\d/.test(form.password), label: t.auth.pwRuleNumber },
  ];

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
    <AuthSplitShell title={t.auth.registerTitle} subtitle={t.auth.registerSubtitle}>
      <form onSubmit={onSubmit} className="space-y-4">
        <Input
          label={t.auth.name}
          name="nom"
          type="text"
          autoComplete="name"
          required
          minLength={2}
          value={form.nom}
          onChange={update("nom")}
        />
        <Input
          label={t.auth.email}
          name="email"
          type="email"
          autoComplete="email"
          required
          value={form.email}
          onChange={update("email")}
        />

        <div className="space-y-2">
          <Input
            label={t.auth.password}
            name="password"
            type="password"
            autoComplete="new-password"
            hint={t.auth.passwordHint}
            required
            minLength={8}
            value={form.password}
            onChange={update("password")}
          />
          <ul className="flex flex-wrap gap-3 text-xs" aria-label={t.auth.passwordHint}>
            {pwChecks.map((rule) => (
              <li
                key={rule.label}
                className={`inline-flex items-center gap-1 ${
                  rule.ok ? "font-medium text-active" : "text-muted"
                }`}
              >
                <Check className="h-3.5 w-3.5" strokeWidth={1.5} aria-hidden="true" />
                <span>{rule.label}</span>
              </li>
            ))}
          </ul>
        </div>

        <fieldset className="space-y-2 text-start">
          <legend className="text-sm font-medium text-ink">{t.auth.country}</legend>
          <div className="grid gap-2 sm:grid-cols-2">
            {countryOptions.map((c) => {
              const checked = form.pays_residence === c.code;
              const label = lang === "en" ? c.name_en || c.name_fr : c.name_fr;
              return (
                <label
                  key={c.code}
                  className={`flex min-h-[44px] cursor-pointer items-center gap-2.5 rounded-z border px-3 py-2 text-sm transition-colors duration-z ${
                    checked ? "border-primary bg-cream font-medium text-primary" : "border-line bg-surface text-ink"
                  }`}
                >
                  <input
                    type="radio"
                    name="pays_residence"
                    value={c.code}
                    checked={checked}
                    onChange={update("pays_residence")}
                    className="h-4 w-4 accent-primary"
                  />
                  <span>
                    {label} ({c.code})
                  </span>
                </label>
              );
            })}
          </div>
          <p className="text-xs text-muted">{t.auth.countryLocked}</p>
        </fieldset>

        <fieldset className="space-y-2 text-start">
          <legend className="text-sm font-medium text-ink">{t.auth.currency}</legend>
          <div className="grid gap-2">
            {currencyOptions.map((cur) => {
              const checked = form.devise_preferee === cur.code;
              const curLabel =
                lang === "ar" ? cur.label_ar : lang === "en" ? cur.label_en : cur.label_fr;
              return (
                <label
                  key={cur.code}
                  className={`flex min-h-[44px] cursor-pointer items-center gap-2.5 rounded-z border px-3 py-2 text-sm transition-colors duration-z ${
                    checked ? "border-primary bg-cream font-medium text-primary" : "border-line bg-surface text-ink"
                  }`}
                >
                  <input
                    type="radio"
                    name="devise_preferee"
                    value={cur.code}
                    checked={checked}
                    onChange={update("devise_preferee")}
                    className="h-4 w-4 accent-primary"
                  />
                  <span>{curLabel}</span>
                </label>
              );
            })}
          </div>
        </fieldset>

        <label className="flex min-h-[44px] cursor-pointer items-start gap-2.5 rounded-z border border-line bg-cream p-3 text-start text-sm">
          <input
            type="checkbox"
            checked={form.consentement_rgpd}
            onChange={update("consentement_rgpd")}
            className="mt-1 h-4 w-4 shrink-0 accent-primary"
            required
          />
          <span className="text-ink">{t.auth.gdprConsent}</span>
        </label>

        <Alert variant="info">
          <p className="flex items-center gap-1.5 text-xs">
            <Lock className="h-3.5 w-3.5 shrink-0 text-primary" strokeWidth={1.5} aria-hidden="true" />
            <span>{t.auth.privacyNote}</span>
          </p>
        </Alert>

        {error ? <Alert variant="error">{error}</Alert> : null}

        <Button type="submit" disabled={loading} className="w-full">
          {loading ? t.auth.submittingRegister : t.auth.submitRegister}
        </Button>
      </form>
      <p className="mt-6 text-center text-sm text-muted">
        {t.auth.hasAccount}{" "}
        <Link to="/login" className="font-medium text-primary underline underline-offset-4">
          {t.auth.goLogin}
        </Link>
      </p>
    </AuthSplitShell>
  );
}
