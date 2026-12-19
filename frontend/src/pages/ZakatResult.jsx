import { Calculator, CheckCircle2, Download, ExternalLink, History } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { api } from "../api";
import Alert from "../components/ui/Alert";
import Badge from "../components/ui/Badge";
import Button from "../components/ui/Button";
import Card from "../components/ui/Card";
import { Input } from "../components/ui/Input";
import { useI18n } from "../i18n/I18nContext";

export default function ZakatResult() {
  const { t, formatMoney } = useI18n();
  const [manualGoldPrice, setManualGoldPrice] = useState("");
  const [current, setCurrent] = useState(null);
  const [history, setHistory] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const loadHistory = useCallback(async () => {
    try {
      const list = await api.zakatHistory();
      setHistory(list);
      if (list.length > 0 && !current) {
        setCurrent(list[0]);
      }
    } catch (err) {
      setError(err.message || "Impossible de charger l'historique.");
    }
  }, [current]);

  useEffect(() => {
    loadHistory();
  }, [loadHistory]);

  const onCalculate = async (e) => {
    e.preventDefault();
    setLoading(true);
    setError("");
    try {
      const payload = manualGoldPrice
        ? { manual_gold_price_per_gram: manualGoldPrice }
        : {};
      const res = await api.calculateZakat(payload);
      setCurrent(res);
      const list = await api.zakatHistory();
      setHistory(list);
    } catch (err) {
      setError(err.message || "Calcul impossible.");
    } finally {
      setLoading(false);
    }
  };

  const details = current?.details_calcul || {};
  const currency = details.currency || "TND";

  return (
    <div className="space-y-6">
      <Card className="border-s-4 border-s-gold">
        <div className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
          <div className="space-y-1">
            <h1 className="text-2xl font-semibold text-primary sm:text-3xl">{t.zakat.title}</h1>
            <p className="text-sm text-muted">{t.zakat.subtitle}</p>
          </div>
          <form onSubmit={onCalculate} className="flex flex-wrap items-end gap-3">
            <div className="w-56">
              <Input
                label={t.zakat.manualGoldLabel}
                name="manual_gold_price"
                type="number"
                step="0.001"
                min="0.001"
                value={manualGoldPrice}
                onChange={(e) => setManualGoldPrice(e.target.value)}
              />
            </div>
            <Button type="submit" disabled={loading}>
              <Calculator className="h-4 w-4" strokeWidth={1.5} aria-hidden="true" />
              <span>{loading ? t.zakat.calculatingBtn : t.zakat.calculateBtn}</span>
            </Button>
          </form>
        </div>
      </Card>

      {error ? <Alert variant="error">{error}</Alert> : null}

      {current ? (
        <div className="grid gap-6 lg:grid-cols-12">
          <div className="space-y-6 lg:col-span-8">
            <Card zellige>
              <div className="flex flex-wrap items-center justify-between gap-3 border-b border-line pb-4">
                <h2 className="text-lg font-semibold text-primary">{t.zakat.resultTitle}</h2>
                <Badge
                  variant={details.is_eligible ? "active" : "neutral"}
                  icon={
                    details.is_eligible ? (
                      <CheckCircle2 className="h-3.5 w-3.5" strokeWidth={1.5} aria-hidden="true" />
                    ) : null
                  }
                >
                  {details.is_eligible ? t.zakat.eligible : t.zakat.notEligible}
                </Badge>
              </div>

              <div className="mt-5 rounded-z border border-gold bg-cream p-4">
                <p className="text-xs text-muted">{t.zakat.finalAmount}</p>
                <p className="mt-1 font-mono text-3xl font-semibold text-primary tabular-nums">
                  {formatMoney(Number(current.montant_zakat_total), currency)}
                </p>
              </div>

              <dl className="mt-5 grid gap-4 sm:grid-cols-3">
                <div>
                  <dt className="text-xs text-muted">{t.zakat.baseBrute}</dt>
                  <dd className="mt-0.5 font-mono text-sm font-medium text-ink tabular-nums">
                    {formatMoney(Number(current.assiette_brute), currency)}
                  </dd>
                </div>
                <div>
                  <dt className="text-xs text-muted">{t.zakat.deductions}</dt>
                  <dd className="mt-0.5 font-mono text-sm font-medium text-ink tabular-nums">
                    {formatMoney(Number(current.deductions_totales), currency)}
                  </dd>
                </div>
                <div>
                  <dt className="text-xs text-muted">{t.zakat.baseNette}</dt>
                  <dd className="mt-0.5 font-mono text-sm font-medium text-ink tabular-nums">
                    {formatMoney(Number(current.assiette_nette), currency)}
                  </dd>
                </div>
                <div>
                  <dt className="text-xs text-muted">{t.zakat.nisabGold}</dt>
                  <dd className="mt-0.5 font-mono text-sm font-medium text-gold-text tabular-nums">
                    {details.nisab_gold_grams || 85} g
                  </dd>
                </div>
                <div>
                  <dt className="text-xs text-muted">{t.zakat.nisabCash}</dt>
                  <dd className="mt-0.5 font-mono text-sm font-medium text-gold-text tabular-nums">
                    {formatMoney(Number(details.nisab_cash || 0), currency)}
                  </dd>
                </div>
                <div>
                  <dt className="text-xs text-muted">{t.zakat.rate}</dt>
                  <dd className="mt-0.5 font-mono text-sm font-medium text-ink tabular-nums">
                    {current.taux_applique}%
                  </dd>
                </div>
              </dl>

              {Array.isArray(details.steps) && details.steps.length > 0 ? (
                <div className="mt-6 border-t border-line pt-4">
                  <h3 className="text-sm font-semibold text-primary">{t.zakat.stepsTitle}</h3>
                  <ul className="mt-2 space-y-1.5 text-sm text-ink">
                    {details.steps.map((step, i) => (
                      <li key={i} className="flex items-start gap-2">
                        <span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-gold" />
                        <span>{step}</span>
                      </li>
                    ))}
                  </ul>
                </div>
              ) : null}

              {Array.isArray(details.to_validate_fields) && details.to_validate_fields.length > 0 ? (
                <Alert variant="warn" title={t.zakat.toValidateTitle} className="mt-5">
                  <p className="text-xs">
                    {details.to_validate_fields.join(", ")}
                  </p>
                  {Array.isArray(details.scenarios) && details.scenarios.length > 0 ? (
                    <ul className="mt-2 space-y-1 text-xs">
                      {details.scenarios.map((s) => (
                        <li key={s.name} className="flex flex-wrap justify-between gap-2">
                          <span>{s.name}</span>
                          <span className="font-mono font-semibold tabular-nums">
                            {formatMoney(Number(s.zakat_amount), currency)}
                          </span>
                        </li>
                      ))}
                    </ul>
                  ) : null}
                </Alert>
              ) : null}

              <div className="mt-5 flex flex-wrap items-center justify-between gap-3 border-t border-line pt-4 text-xs text-muted">
                <span>
                  {t.zakat.authority} : <strong className="text-ink">{details.authority}</strong>
                </span>
                <div className="flex flex-wrap items-center gap-3">
                  <Button
                    variant="secondary"
                    onClick={() => api.downloadZakatPdf(current.id).catch((e) => setError(e.message))}
                  >
                    <Download className="h-4 w-4" strokeWidth={1.5} aria-hidden="true" />
                    <span>{t.zakat.exportPdf}</span>
                  </Button>
                  {details.source_url ? (
                    <a
                      href={details.source_url}
                      target="_blank"
                      rel="noreferrer"
                      className="inline-flex items-center gap-1 font-medium text-primary underline underline-offset-4"
                    >
                      <span>{t.zakat.sourceLabel}</span>
                      <ExternalLink className="h-3.5 w-3.5" strokeWidth={1.5} aria-hidden="true" />
                    </a>
                  ) : null}
                </div>
              </div>

              <Alert variant="legal" className="mt-4">
                <p className="text-xs">{details.legal_disclaimer || t.brand.legal}</p>
              </Alert>
            </Card>
          </div>

          <aside className="lg:col-span-4">
            <Card>
              <div className="mb-3 flex items-center gap-2 border-b border-line pb-3 text-sm font-semibold text-primary">
                <History className="h-4 w-4 text-gold-text" strokeWidth={1.5} aria-hidden="true" />
                <span>{t.zakat.historyTitle}</span>
              </div>
              {history.length === 0 ? (
                <p className="text-xs text-muted">{t.zakat.emptyHistory}</p>
              ) : (
                <ul className="divide-y divide-line">
                  {history.map((item) => (
                    <li key={item.id}>
                      <button
                        type="button"
                        onClick={() => setCurrent(item)}
                        className={`flex min-h-[44px] w-full items-center justify-between gap-2 py-2.5 text-start text-xs transition-colors duration-z hover:text-primary ${
                          current?.id === item.id ? "font-semibold text-primary" : "text-ink"
                        }`}
                      >
                        <span className="font-mono tabular-nums">
                          {new Date(item.date_calcul).toLocaleDateString()} · {item.code_pays}
                        </span>
                        <span className="font-mono tabular-nums">
                          {formatMoney(Number(item.montant_zakat_total), item.details_calcul?.currency || "TND")}
                        </span>
                      </button>
                    </li>
                  ))}
                </ul>
              )}
            </Card>
          </aside>
        </div>
      ) : null}
    </div>
  );
}
