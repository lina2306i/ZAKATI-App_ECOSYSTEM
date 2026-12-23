import { Globe, LogOut } from "lucide-react";
import { Link, NavLink, Outlet } from "react-router-dom";
import { useAuth } from "../AuthContext";
import { useI18n } from "../i18n/I18nContext";
import Alert from "./ui/Alert";
import Button from "./ui/Button";
import Logo from "./ui/Logo";

const LANGUAGES = [
  { code: "fr", label: "FR" },
  { code: "ar", label: "AR" },
  { code: "en", label: "EN" },
];

export default function Layout() {
  const { user, logout } = useAuth();
  const { lang, setLang, t } = useI18n();

  const navLinkClass = ({ isActive }) =>
    `inline-flex min-h-[44px] items-center rounded-z px-3 text-sm font-medium transition-colors duration-z ${
      isActive ? "bg-cream text-primary underline underline-offset-4" : "text-ink hover:text-primary"
    }`;

  return (
    <div className="flex min-h-screen flex-col bg-cream text-ink">
      <header className="border-b border-line bg-surface">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-4 px-4 py-3 sm:px-6">
          <Link to="/" className="rounded-z" aria-label="Zakati">
            <Logo variant="compact" />
          </Link>

          <div className="flex flex-wrap items-center gap-3">
            <div
              className="inline-flex items-center rounded-z border border-line bg-cream p-0.5"
              role="group"
              aria-label={t.nav.language}
            >
              <Globe className="ms-2 h-4 w-4 text-muted" strokeWidth={1.5} aria-hidden="true" />
              {LANGUAGES.map((item) => (
                <button
                  key={item.code}
                  type="button"
                  onClick={() => setLang(item.code)}
                  aria-pressed={lang === item.code}
                  className={`min-h-[36px] rounded-z px-2.5 text-xs font-medium transition-colors duration-z ${
                    lang === item.code
                      ? "bg-primary text-surface"
                      : "text-muted hover:text-ink"
                  }`}
                >
                  {item.label}
                </button>
              ))}
            </div>

            <nav className="flex flex-wrap items-center gap-2" aria-label="Navigation">
              {user ? (
                <>
                  <NavLink className={navLinkClass} to="/dashboard">
                    {t.nav.dashboard}
                  </NavLink>
                  <NavLink className={navLinkClass} to="/finances">
                    {t.nav.finances}
                  </NavLink>
                  <NavLink className={navLinkClass} to="/banking">
                    {t.nav.banking}
                  </NavLink>
                  <NavLink className={navLinkClass} to="/documents">
                    {t.nav.documents}
                  </NavLink>
                  <NavLink className={navLinkClass} to="/zakat">
                    {t.nav.zakat}
                  </NavLink>
                  <NavLink className={navLinkClass} to="/asnaf">
                    {t.nav.asnaf}
                  </NavLink>
                  <NavLink className={navLinkClass} to="/assistant">
                    {t.nav.assistant}
                  </NavLink>
                  <NavLink className={navLinkClass} to="/notifications">
                    {t.nav.notifications}
                  </NavLink>
                  {user.role === "admin" ? (
                    <NavLink className={navLinkClass} to="/admin">
                      {t.nav.admin}
                    </NavLink>
                  ) : null}
                  {user.role === "institution" ? (
                    <NavLink className={navLinkClass} to="/institution">
                      {t.nav.institution}
                    </NavLink>
                  ) : null}
                  <NavLink className={navLinkClass} to="/profile">
                    {t.nav.profile}
                  </NavLink>
                  <Button variant="secondary" onClick={logout}>
                    <LogOut className="h-4 w-4" strokeWidth={1.5} aria-hidden="true" />
                    <span>{t.nav.logout}</span>
                  </Button>
                </>
              ) : (
                <>
                  <NavLink className={navLinkClass} to="/login">
                    {t.nav.login}
                  </NavLink>
                  <NavLink
                    className="inline-flex min-h-[44px] items-center rounded-z bg-primary px-4 text-sm font-medium text-surface transition-colors duration-z hover:bg-primary-hover"
                    to="/register"
                  >
                    {t.nav.register}
                  </NavLink>
                </>
              )}
            </nav>
          </div>
        </div>
      </header>

      <main className="mx-auto w-full max-w-6xl flex-1 px-4 py-8 sm:px-6 lg:py-10">
        <Outlet />
      </main>

      <footer className="border-t border-line bg-surface">
        <div className="mx-auto max-w-6xl space-y-4 px-4 py-6 sm:px-6">
          <div className="flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
            <div className="space-y-1">
              <p className="text-sm font-medium text-primary">{t.brand.signature}</p>
              <p className="text-xs text-muted">{t.brand.copyright}</p>
            </div>
            <Alert variant="legal" className="max-w-xl">
              <p className="text-xs">{t.brand.legal}</p>
            </Alert>
          </div>
        </div>
      </footer>
    </div>
  );
}
