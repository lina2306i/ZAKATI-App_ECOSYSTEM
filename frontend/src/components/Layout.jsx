import { Cookie, Globe, LogOut, Menu, X } from "lucide-react";
import { useState } from "react";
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

const COOKIE_STORAGE_KEY = "zakati_cookie_prefs";

function loadCookiePrefs() {
  try {
    const raw = localStorage.getItem(COOKIE_STORAGE_KEY);
    return raw ? JSON.parse(raw) : null;
  } catch {
    return null;
  }
}

export default function Layout() {
  const { user, logout } = useAuth();
  const { lang, setLang, t } = useI18n();
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [cookiePrefs, setCookiePrefs] = useState(() => loadCookiePrefs());
  const [cookieModalOpen, setCookieModalOpen] = useState(false);
  const [analyticsEnabled, setAnalyticsEnabled] = useState(
    () => Boolean(loadCookiePrefs()?.analytics),
  );

  const saveCookies = (analytics) => {
    const next = { essential: true, analytics: Boolean(analytics), savedAt: new Date().toISOString() };
    try {
      localStorage.setItem(COOKIE_STORAGE_KEY, JSON.stringify(next));
    } catch {
      /* ignore storage errors */
    }
    setCookiePrefs(next);
    setAnalyticsEnabled(Boolean(analytics));
    setCookieModalOpen(false);
  };

  const navLinkClass = ({ isActive }) =>
    `inline-flex min-h-[44px] items-center rounded-z px-2.5 text-sm font-medium transition-colors duration-z ${
      isActive ? "bg-cream text-primary underline underline-offset-4" : "text-ink hover:text-primary"
    }`;

  const vitrineLinkClass =
    "inline-flex min-h-[44px] items-center rounded-z px-2.5 text-sm font-medium text-ink transition-colors duration-z hover:text-primary";

  const vitrineLinks = [
    { to: "/", label: t.vitrine.navItems.home },
    { to: "/#product", label: t.vitrine.navItems.product },
    { to: "/#features", label: t.vitrine.navItems.features },
    { to: "/#about-zakat", label: t.vitrine.navItems.aboutZakat },
    { to: "/#about-zakati", label: t.vitrine.navItems.aboutZakati },
    { to: "/#community", label: t.vitrine.navItems.community },
    { to: "/#faq", label: t.vitrine.navItems.faq },
    { to: "/#contact", label: t.vitrine.navItems.contact },
    { to: "/dashboard", label: t.vitrine.navItems.webApp },
    { to: "/#download", label: t.vitrine.navItems.download },
  ];

  return (
    <div className="flex min-h-screen flex-col bg-cream text-ink">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:start-4 focus:top-4 focus:z-50 focus:rounded-z focus:bg-primary focus:px-4 focus:py-2 focus:text-sm focus:font-medium focus:text-surface"
      >
        {t.vitrine.skipToContent}
      </a>

      <header className="border-b border-line bg-surface">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-3 px-4 py-3 sm:px-6">
          <Link to="/" className="rounded-z" aria-label="Zakati">
            <Logo variant="compact" />
          </Link>

          <div className="flex items-center gap-2">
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
                    lang === item.code ? "bg-primary text-surface" : "text-muted hover:text-ink"
                  }`}
                >
                  {item.label}
                </button>
              ))}
            </div>

            {!user ? (
              <button
                type="button"
                onClick={() => setMobileMenuOpen((prev) => !prev)}
                aria-expanded={mobileMenuOpen}
                aria-label={t.vitrine.menuToggle}
                className="inline-flex min-h-[44px] min-w-[44px] items-center justify-center rounded-z border border-line bg-cream text-primary lg:hidden"
              >
                {mobileMenuOpen ? (
                  <X className="h-5 w-5" strokeWidth={1.5} aria-hidden="true" />
                ) : (
                  <Menu className="h-5 w-5" strokeWidth={1.5} aria-hidden="true" />
                )}
              </button>
            ) : null}
          </div>

          <nav
            className={`${
              !user && !mobileMenuOpen ? "hidden lg:flex" : "flex"
            } w-full flex-wrap items-center gap-1.5 lg:w-auto`}
            aria-label="Navigation"
          >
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
                {vitrineLinks.map((item) => (
                  <a
                    key={item.to}
                    href={item.to}
                    onClick={() => setMobileMenuOpen(false)}
                    className={vitrineLinkClass}
                  >
                    {item.label}
                  </a>
                ))}
                <NavLink
                  className={navLinkClass}
                  to="/login"
                  onClick={() => setMobileMenuOpen(false)}
                >
                  {t.vitrine.navItems.login}
                </NavLink>
                <NavLink
                  className="inline-flex min-h-[44px] items-center rounded-z bg-primary px-4 text-sm font-medium text-surface transition-colors duration-z hover:bg-primary-hover"
                  to="/register"
                  onClick={() => setMobileMenuOpen(false)}
                >
                  {t.vitrine.navItems.logup}
                </NavLink>
              </>
            )}
          </nav>
        </div>
      </header>

      <main id="main-content" className="mx-auto w-full max-w-6xl flex-1 px-4 py-8 sm:px-6 lg:py-10">
        <Outlet />
      </main>

      <footer className="border-t border-line bg-surface">
        <div className="mx-auto max-w-6xl space-y-6 px-4 py-8 sm:px-6">
          <div className="grid gap-6 text-start sm:grid-cols-2 lg:grid-cols-4">
            <div className="space-y-2">
              <h2 className="text-xs font-semibold uppercase tracking-wide text-primary">
                {t.vitrine.footer.colProduct}
              </h2>
              <ul className="space-y-1 text-xs text-muted">
                <li>
                  <Link className="inline-flex min-h-[36px] items-center hover:text-primary" to="/dashboard">
                    {t.vitrine.navItems.webApp}
                  </Link>
                </li>
                <li>
                  <a className="inline-flex min-h-[36px] items-center hover:text-primary" href="/#product">
                    {t.vitrine.navItems.product}
                  </a>
                </li>
                <li>
                  <a className="inline-flex min-h-[36px] items-center hover:text-primary" href="/#features">
                    {t.vitrine.navItems.features}
                  </a>
                </li>
                <li>
                  <a className="inline-flex min-h-[36px] items-center hover:text-primary" href="/#download">
                    {t.vitrine.navItems.download}
                  </a>
                </li>
              </ul>
            </div>

            <div className="space-y-2">
              <h2 className="text-xs font-semibold uppercase tracking-wide text-primary">
                {t.vitrine.footer.colRules}
              </h2>
              <ul className="space-y-1 text-xs text-muted">
                <li>
                  <a className="inline-flex min-h-[36px] items-center hover:text-primary" href="/#about-zakat">
                    {t.vitrine.navItems.aboutZakat}
                  </a>
                </li>
                <li>
                  <a className="inline-flex min-h-[36px] items-center hover:text-primary" href="/#about-zakati">
                    {t.vitrine.navItems.aboutZakati}
                  </a>
                </li>
                <li>
                  <Link className="inline-flex min-h-[36px] items-center hover:text-primary" to="/register">
                    {t.vitrine.pilotCardTitle}
                  </Link>
                </li>
              </ul>
            </div>

            <div className="space-y-2">
              <h2 className="text-xs font-semibold uppercase tracking-wide text-primary">
                {t.vitrine.footer.colResources}
              </h2>
              <ul className="space-y-1 text-xs text-muted">
                <li>
                  <a className="inline-flex min-h-[36px] items-center hover:text-primary" href="/#faq">
                    {t.vitrine.navItems.faq}
                  </a>
                </li>
                <li>
                  <a className="inline-flex min-h-[36px] items-center hover:text-primary" href="/#community">
                    {t.vitrine.navItems.community}
                  </a>
                </li>
                <li>
                  <a className="inline-flex min-h-[36px] items-center hover:text-primary" href="/#contact">
                    {t.vitrine.navItems.contact}
                  </a>
                </li>
                <li>
                  <Link className="inline-flex min-h-[36px] items-center hover:text-primary" to="/sitemap">
                    {t.vitrine.footer.sitemap}
                  </Link>
                </li>
              </ul>
            </div>

            <div className="space-y-2">
              <h2 className="text-xs font-semibold uppercase tracking-wide text-primary">
                {t.vitrine.footer.colLegal}
              </h2>
              <ul className="space-y-1 text-xs text-muted">
                <li>
                  <Link className="inline-flex min-h-[36px] items-center hover:text-primary" to="/privacy">
                    {t.vitrine.footer.privacy}
                  </Link>
                </li>
                <li>
                  <Link className="inline-flex min-h-[36px] items-center hover:text-primary" to="/terms">
                    {t.vitrine.footer.terms}
                  </Link>
                </li>
                <li>
                  <button
                    type="button"
                    onClick={() => setCookieModalOpen(true)}
                    className="inline-flex min-h-[36px] items-center gap-1.5 text-start hover:text-primary"
                  >
                    <Cookie className="h-3.5 w-3.5" strokeWidth={1.5} aria-hidden="true" />
                    <span>{t.vitrine.footer.cookies}</span>
                  </button>
                </li>
                <li className="pt-1 text-xs text-gold-text">{t.vitrine.footer.a11yNote}</li>
              </ul>
            </div>
          </div>

          <div className="flex flex-col gap-4 border-t border-line pt-5 lg:flex-row lg:items-center lg:justify-between">
            <div className="space-y-1 text-start">
              <p className="text-sm font-medium text-primary">{t.brand.signature}</p>
              <p className="text-xs text-muted">{t.brand.copyright}</p>
            </div>
            <Alert variant="legal" className="max-w-xl">
              <p className="text-xs">{t.brand.legal}</p>
            </Alert>
          </div>
        </div>
      </footer>

      {!cookiePrefs ? (
        <aside
          aria-label={t.vitrine.footer.cookies}
          className="fixed inset-x-0 bottom-0 z-40 border-t border-line bg-surface p-4"
        >
          <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-3">
            <p className="max-w-2xl text-xs text-ink">{t.vitrine.cookies.bannerText}</p>
            <div className="flex flex-wrap gap-2">
              <Button
                type="button"
                variant="secondary"
                onClick={() => setCookieModalOpen(true)}
                className="min-h-[44px]"
              >
                {t.vitrine.cookies.customize}
              </Button>
              <Button
                type="button"
                variant="secondary"
                onClick={() => saveCookies(false)}
                className="min-h-[44px]"
              >
                {t.vitrine.cookies.essentialOnly}
              </Button>
              <Button
                type="button"
                onClick={() => saveCookies(true)}
                className="min-h-[44px]"
              >
                {t.vitrine.cookies.acceptAll}
              </Button>
            </div>
          </div>
        </aside>
      ) : null}

      {cookieModalOpen ? (
        <div
          role="dialog"
          aria-modal="true"
          aria-labelledby="cookie-modal-title"
          className="fixed inset-0 z-50 flex items-center justify-center bg-ink/50 p-4"
        >
          <div className="w-full max-w-md space-y-4 rounded-z border border-line bg-surface p-6 text-start">
            <h2 id="cookie-modal-title" className="text-lg font-semibold text-primary">
              {t.vitrine.cookies.modalTitle}
            </h2>
            <label className="flex min-h-[44px] items-start gap-2 rounded-z border border-line bg-cream p-3 text-xs text-ink">
              <input type="checkbox" checked disabled className="mt-0.5 h-4 w-4 accent-primary" />
              <span>{t.vitrine.cookies.essentialLabel}</span>
            </label>
            <label className="flex min-h-[44px] cursor-pointer items-start gap-2 rounded-z border border-line bg-cream p-3 text-xs text-ink">
              <input
                type="checkbox"
                checked={analyticsEnabled}
                onChange={(e) => setAnalyticsEnabled(e.target.checked)}
                className="mt-0.5 h-4 w-4 accent-primary"
              />
              <span>{t.vitrine.cookies.analyticsLabel}</span>
            </label>
            <div className="flex justify-end gap-2 pt-2">
              <Button
                type="button"
                variant="secondary"
                onClick={() => setCookieModalOpen(false)}
                className="min-h-[44px]"
              >
                {t.mcp.cancelBtn}
              </Button>
              <Button
                type="button"
                onClick={() => saveCookies(analyticsEnabled)}
                className="min-h-[44px]"
              >
                {t.vitrine.cookies.savePrefs}
              </Button>
            </div>
          </div>
        </div>
      ) : null}
    </div>
  );
}
