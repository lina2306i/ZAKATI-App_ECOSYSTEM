import { Map } from "lucide-react";
import { Link } from "react-router-dom";
import Card from "../components/ui/Card";
import { useI18n } from "../i18n/I18nContext";

export default function Sitemap() {
  const { t } = useI18n();
  const links = [
    { to: "/", label: t.vitrine.navItems.home },
    { to: "/#product", label: t.vitrine.navItems.product },
    { to: "/#features", label: t.vitrine.navItems.features },
    { to: "/#about-zakat", label: t.vitrine.navItems.aboutZakat },
    { to: "/#about-zakati", label: t.vitrine.navItems.aboutZakati },
    { to: "/#faq", label: t.vitrine.navItems.faq },
    { to: "/#community", label: t.vitrine.navItems.community },
    { to: "/#download", label: t.vitrine.navItems.download },
    { to: "/#contact", label: t.vitrine.navItems.contact },
    { to: "/dashboard", label: t.vitrine.navItems.webApp },
    { to: "/login", label: t.vitrine.navItems.login },
    { to: "/register", label: t.vitrine.navItems.logup },
    { to: "/privacy", label: t.vitrine.footer.privacy },
    { to: "/terms", label: t.vitrine.footer.terms },
  ];

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <Card zellige>
        <div className="space-y-4 text-start">
          <div className="flex items-center gap-2 text-primary">
            <Map className="h-5 w-5 text-gold-text" strokeWidth={1.5} aria-hidden="true" />
            <h1 className="text-2xl font-semibold">{t.vitrine.legalPages.sitemapTitle}</h1>
          </div>
          <ul className="grid gap-2 sm:grid-cols-2">
            {links.map((item) => (
              <li key={item.to}>
                <Link
                  to={item.to}
                  className="inline-flex min-h-[44px] w-full items-center rounded-z border border-line bg-cream px-4 py-2 text-sm font-medium text-primary hover:bg-surface"
                >
                  {item.label}
                </Link>
              </li>
            ))}
          </ul>
        </div>
      </Card>
    </div>
  );
}
