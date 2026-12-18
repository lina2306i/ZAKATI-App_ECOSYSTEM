import { ArrowRight, BookOpen } from "lucide-react";
import { Link } from "react-router-dom";
import { useAuth } from "../AuthContext";
import Card from "../components/ui/Card";
import Logo from "../components/ui/Logo";
import { useI18n } from "../i18n/I18nContext";

export default function Home() {
  const { user } = useAuth();
  const { t } = useI18n();

  return (
    <div className="space-y-8">
      <Card zellige className="p-8 sm:p-10">
        <div className="max-w-3xl space-y-6">
          <Logo variant="primary" />

          <div className="rounded-z border border-gold bg-cream p-4">
            <p lang="ar" dir="rtl" className="text-lg font-semibold text-primary">
              {t.home.verseArabic}
            </p>
            <p className="mt-1 text-sm text-ink">{t.home.verseTranslation}</p>
            <p className="mt-1 flex items-center gap-1.5 text-xs text-gold-text">
              <BookOpen className="h-3.5 w-3.5" strokeWidth={1.5} aria-hidden="true" />
              <span>{t.home.verseRef}</span>
            </p>
          </div>

          <div className="space-y-3">
            <h1 className="text-3xl font-semibold tracking-tight text-primary sm:text-4xl">
              {t.home.title}
            </h1>
            <p className="text-base text-muted">{t.home.subtitle}</p>
          </div>

          <div className="flex flex-wrap gap-3">
            {user ? (
              <Link
                to="/profile"
                className="inline-flex min-h-[44px] items-center gap-2 rounded-z bg-primary px-5 py-2.5 text-sm font-medium text-surface transition-colors duration-z hover:bg-primary-hover"
              >
                <span>{t.home.ctaProfile}</span>
                <ArrowRight className="h-4 w-4 rtl:rotate-180" strokeWidth={1.5} aria-hidden="true" />
              </Link>
            ) : (
              <>
                <Link
                  to="/register"
                  className="inline-flex min-h-[44px] items-center gap-2 rounded-z bg-primary px-5 py-2.5 text-sm font-medium text-surface transition-colors duration-z hover:bg-primary-hover"
                >
                  <span>{t.home.ctaRegister}</span>
                  <ArrowRight className="h-4 w-4 rtl:rotate-180" strokeWidth={1.5} aria-hidden="true" />
                </Link>
                <Link
                  to="/login"
                  className="inline-flex min-h-[44px] items-center rounded-z border border-primary bg-surface px-5 py-2.5 text-sm font-medium text-primary transition-colors duration-z hover:bg-cream"
                >
                  {t.home.ctaLogin}
                </Link>
              </>
            )}
          </div>
        </div>
      </Card>
    </div>
  );
}
