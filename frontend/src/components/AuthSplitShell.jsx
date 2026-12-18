import { AlertTriangle, BookOpen, ShieldCheck } from "lucide-react";
import { PILOT_DATA } from "../i18n/translations";
import { useI18n } from "../i18n/I18nContext";
import Alert from "./ui/Alert";
import Badge from "./ui/Badge";
import Card from "./ui/Card";
import Logo from "./ui/Logo";

export default function AuthSplitShell({ title, subtitle, children }) {
  const { t, formatTnd } = useI18n();

  return (
    <div className="grid gap-8 lg:grid-cols-12 lg:items-stretch">
      <aside className="z-grid-bg relative flex flex-col justify-between overflow-hidden rounded-z border border-line p-6 sm:p-8 lg:col-span-5">
        <div
          aria-hidden="true"
          className="z-zellige-corner pointer-events-none absolute -bottom-4 -end-4 h-40 w-40"
        />

        <div className="relative z-10 space-y-6">
          <div className="space-y-2">
            <p className="text-xs font-medium uppercase tracking-wider text-gold-text">
              {t.auth.pilotEyebrow}
            </p>
            <p className="text-lg font-semibold text-primary">{t.brand.signature}</p>
          </div>

          <div className="rounded-z border border-line bg-surface p-4 space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-line pb-3">
              <span className="flex items-center gap-2 text-sm font-semibold text-ink">
                <ShieldCheck className="h-4 w-4 text-gold-text" strokeWidth={1.5} aria-hidden="true" />
                <span>{t.auth.pilotTitle}</span>
              </span>
              <Badge
                variant="warn"
                icon={<AlertTriangle className="h-3.5 w-3.5" strokeWidth={1.5} aria-hidden="true" />}
              >
                {t.auth.pilotRuleStatus}
              </Badge>
            </div>

            <dl className="grid grid-cols-2 gap-3 text-sm">
              <div>
                <dt className="text-xs text-muted">{t.auth.pilotNisabLabel}</dt>
                <dd className="mt-0.5 font-mono font-medium text-ink tabular-nums">
                  {formatTnd(PILOT_DATA.nisabTnd1448)}
                </dd>
              </div>
              <div>
                <dt className="text-xs text-muted">{t.auth.pilotCurrencyLabel}</dt>
                <dd className="mt-0.5 font-mono font-medium text-ink tabular-nums">
                  {PILOT_DATA.currency} · {PILOT_DATA.countryCode}
                </dd>
              </div>
            </dl>

            <p className="flex items-start gap-2 text-xs text-muted">
              <BookOpen className="mt-0.5 h-3.5 w-3.5 shrink-0 text-gold-text" strokeWidth={1.5} aria-hidden="true" />
              <span>
                {PILOT_DATA.sourceLabel} — {t.auth.pilotRuleNote}
              </span>
            </p>
          </div>
        </div>

        <div className="relative z-10 mt-6">
          <Alert variant="legal">
            <p className="text-xs">{t.brand.legal}</p>
          </Alert>
        </div>
      </aside>

      <section className="lg:col-span-7">
        <Card className="mx-auto max-w-xl p-6 sm:p-8">
          <div className="mb-6 flex flex-col items-center space-y-2 text-center">
            <Logo variant="primary" />
            <h1 className="text-2xl font-semibold text-primary sm:text-3xl">{title}</h1>
            {subtitle ? <p className="text-sm text-muted">{subtitle}</p> : null}
          </div>
          {children}
        </Card>
      </section>
    </div>
  );
}
