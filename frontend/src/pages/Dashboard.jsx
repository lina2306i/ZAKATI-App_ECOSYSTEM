import { CalendarClock, Coins, TrendingDown, TrendingUp, Wallet } from "lucide-react";
import { useEffect, useState } from "react";
import { api } from "../api";
import Alert from "../components/ui/Alert";
import Card from "../components/ui/Card";
import { useI18n } from "../i18n/I18nContext";

export default function Dashboard() {
  const { t, formatMoney } = useI18n();
  const [summary, setSummary] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    api
      .dashboardSummary()
      .then(setSummary)
      .catch((err) => setError(err.message || "Chargement impossible."));
  }, []);

  if (error) return <Alert variant="error">{error}</Alert>;
  if (!summary) return null;

  const cur = summary.currency || "TND";
  const kpis = [
    {
      label: t.dashboard.incomes,
      value: formatMoney(Number(summary.total_incomes), cur),
      icon: <TrendingUp className="h-4 w-4 text-active" strokeWidth={1.5} aria-hidden="true" />,
    },
    {
      label: t.dashboard.expenses,
      value: formatMoney(Number(summary.total_expenses), cur),
      icon: <TrendingDown className="h-4 w-4 text-warn" strokeWidth={1.5} aria-hidden="true" />,
    },
    {
      label: t.dashboard.debts,
      value: formatMoney(Number(summary.total_debts), cur),
      icon: <Wallet className="h-4 w-4 text-muted" strokeWidth={1.5} aria-hidden="true" />,
    },
    {
      label: t.dashboard.assets,
      value: formatMoney(Number(summary.total_assets_value), cur),
      icon: <Coins className="h-4 w-4 text-gold-text" strokeWidth={1.5} aria-hidden="true" />,
    },
  ];

  return (
    <div className="space-y-6">
      <Card className="border-s-4 border-s-gold">
        <h1 className="text-2xl font-semibold text-primary sm:text-3xl">{t.dashboard.title}</h1>
        <p className="mt-1 text-sm text-muted">{t.dashboard.subtitle}</p>
      </Card>

      {summary.nisab_alert === "approaching" ? (
        <Alert variant="warn">{t.dashboard.nisabApproaching}</Alert>
      ) : null}
      {summary.nisab_alert === "reached" ? (
        <Alert variant="success">{t.dashboard.nisabReached}</Alert>
      ) : null}

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {kpis.map((item) => (
          <Card key={item.label}>
            <div className="flex items-center justify-between text-xs text-muted">
              <span>{item.label}</span>
              {item.icon}
            </div>
            <p className="mt-2 font-mono text-xl font-semibold text-ink tabular-nums">
              {item.value}
            </p>
          </Card>
        ))}
      </div>

      <div className="grid gap-6 lg:grid-cols-12">
        <Card zellige className="lg:col-span-7">
          <div className="flex items-center justify-between text-sm">
            <span className="font-semibold text-primary">{t.dashboard.nisabProgress}</span>
            <span className="font-mono font-semibold text-gold-text tabular-nums">
              {summary.nisab_progress_pct}%
            </span>
          </div>
          <div className="mt-3 h-3 w-full overflow-hidden rounded-z border border-line bg-cream">
            <div
              className="h-full bg-gold transition-all duration-z"
              style={{ width: `${summary.nisab_progress_pct}%` }}
            />
          </div>
          <div className="mt-3 flex flex-wrap justify-between gap-2 text-xs text-muted">
            <span className="font-mono tabular-nums">
              {formatMoney(Number(summary.assiette_nette), cur)}
            </span>
            <span className="font-mono tabular-nums">
              Nisab : {formatMoney(Number(summary.nisab_cash), cur)}
            </span>
          </div>
        </Card>

        <Card className="bg-cream lg:col-span-5">
          <div className="flex items-center gap-2 text-sm font-semibold text-primary">
            <CalendarClock className="h-4 w-4 text-gold-text" strokeWidth={1.5} aria-hidden="true" />
            <span>{t.dashboard.monthlyTitle}</span>
          </div>
          <p className="mt-2 font-mono text-2xl font-semibold text-primary tabular-nums">
            {formatMoney(Number(summary.estimated_zakat_monthly), cur)}{" "}
            <span className="text-sm font-normal text-muted">{t.dashboard.monthlyPerMonth}</span>
          </p>
          <p className="mt-1 text-xs text-muted">
            {t.dashboard.annualRef}{" "}
            <span className="font-mono font-medium text-ink tabular-nums">
              {formatMoney(Number(summary.estimated_zakat_annual), cur)}
            </span>
          </p>
          <p className="mt-2 text-xs text-muted">{summary.monthly_note}</p>
        </Card>
      </div>

      <Alert variant="legal">
        <p className="text-xs">{summary.legal_disclaimer || t.brand.legal}</p>
      </Alert>
    </div>
  );
}
