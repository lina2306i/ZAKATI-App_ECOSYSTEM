import { Shield } from "lucide-react";
import { Link } from "react-router-dom";
import Card from "../components/ui/Card";
import { useI18n } from "../i18n/I18nContext";

export default function PrivacyPolicy() {
  const { t } = useI18n();
  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <Card zellige>
        <div className="space-y-4 text-start">
          <div className="flex items-center gap-2 text-primary">
            <Shield className="h-5 w-5 text-gold-text" strokeWidth={1.5} aria-hidden="true" />
            <h1 className="text-2xl font-semibold">{t.vitrine.legalPages.privacyTitle}</h1>
          </div>
          {t.vitrine.legalPages.privacySections.map((sec) => (
            <section key={sec.h} className="space-y-1 border-t border-line pt-4">
              <h2 className="text-base font-semibold text-primary">{sec.h}</h2>
              <p className="text-sm text-muted">{sec.p}</p>
            </section>
          ))}
          <div className="pt-2">
            <Link
              to="/"
              className="inline-flex min-h-[44px] items-center rounded-z border border-primary px-4 py-2 text-sm font-medium text-primary hover:bg-cream"
            >
              {t.vitrine.navItems.home}
            </Link>
          </div>
        </div>
      </Card>
    </div>
  );
}
