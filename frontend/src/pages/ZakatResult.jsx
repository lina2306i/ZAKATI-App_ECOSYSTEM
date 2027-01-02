import {
  Calculator,
  Calendar,
  CheckCircle2,
  Download,
  ExternalLink,
  History,
  Info,
  RotateCcw,
} from "lucide-react";
import { useCallback, useEffect, useMemo, useState } from "react";
import { api } from "../api";
import Alert from "../components/ui/Alert";
import Badge from "../components/ui/Badge";
import Button from "../components/ui/Button";
import Card from "../components/ui/Card";
import { Input } from "../components/ui/Input";
import { useI18n } from "../i18n/I18nContext";

function formatGregorianAndHijri(isoDate, lang) {
  if (!isoDate) return { gregorian: "—", hijri: "" };
  const dateObj = new Date(isoDate);
  const baseLoc = lang === "ar" ? "ar-TN" : lang === "en" ? "en-GB" : "fr-TN";
  const gregorian = new Intl.DateTimeFormat(`${baseLoc}-u-nu-latn`, {
    dateStyle: "medium",
  }).format(dateObj);
  let hijri = "";
  try {
    hijri = new Intl.DateTimeFormat(`${baseLoc}-u-ca-islamic-umalqura-nu-latn`, {
      dateStyle: "medium",
    }).format(dateObj);
  } catch {
    hijri = "";
  }
  return { gregorian, hijri };
}

export default function ZakatResult() {
  const { lang, t, formatMoney } = useI18n();
  const [manualGoldPrice, setManualGoldPrice] = useState("");
  const [current, setCurrent] = useState(null);
  const [history, setHistory] = useState([]);
  const [loading, setLoading] = useState(false);
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");
  const [showDeductionTip, setShowDeductionTip] = useState(false);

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

  const runCalculation = async (priceOverride, scenarioOpts = {}) => {
    setLoading(true);
    setError("");
    setNotice("");
    try {
      const payload = {
        ...(priceOverride ? { manual_gold_price_per_gram: priceOverride } : {}),
        ...scenarioOpts,
      };
      const res = await api.calculateZakat(payload);
      setCurrent(res);
      setHistory(await api.zakatHistory());
      if (scenarioOpts.debts_scenario || scenarioOpts.jewelry_scenario) {
        setNotice(t.zakat.scenarioSavedMsg);
      }
    } catch (err) {
      setError(err.message || "Calcul impossible.");
    } finally {
      setLoading(false);
    }
  };

  const onCalculate = async (e) => {
    e.preventDefault();
    await runCalculation(manualGoldPrice);
  };

  const onResetManualGold = async () => {
    setManualGoldPrice("");
    await runCalculation("");
  };

  const onRecalculateScenario = async (scenarioIndex) => {
    const isAlternative = scenarioIndex > 0;
    await runCalculation(manualGoldPrice, {
      debts_scenario: isAlternative ? "deduct_short_term" : "conservative",
      jewelry_scenario: isAlternative ? "include_jewelry" : "conservative",
    });
  };

  const deduplicatedHistory = useMemo(() => {
    const groups = [];
    for (const item of history) {
      const sig = `${item.code_pays}|${item.assiette_nette}|${item.montant_zakat_total}|${item.details_calcul?.selected_scenario || ""}`;
      const last = groups[groups.length - 1];
      if (last && last.sig === sig) {
        last.count += 1;
      } else {
        groups.push({ sig, item, count: 1 });
      }
    }
    return groups;
  }, [history]);

  const details = current?.details_calcul || {};
  const currency = details.currency || "TND";
  const baseLoc = lang === "ar" ? "ar-TN" : lang === "en" ? "en-GB" : "fr-TN";

  const formatRate = (val) =>
    new Intl.NumberFormat(`${baseLoc}-u-nu-latn`, {
      minimumFractionDigits: 1,
      maximumFractionDigits: 2,
    }).format(Number(val || 0));

  const calcDates = formatGregorianAndHijri(current?.date_calcul, lang);
  const hawlDates = details.hawl_due_date
    ? formatGregorianAndHijri(details.hawl_due_date, lang)
    : null;
  const refGoldPrice = Number(details.gold_price_per_gram || 0);
  const manualGoldNum = Number(manualGoldPrice || 0);
  const isManualPriceFar =
    manualGoldNum > 0 &&
    refGoldPrice > 0 &&
    Math.abs(manualGoldNum - refGoldPrice) / refGoldPrice >= 0.3;

  return (
    <div className="space-y-6">
      <Card className="border-s-4 border-s-gold">
        <div className="flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between">
          <div className="space-y-1">
            <h1 className="text-2xl font-semibold text-primary sm:text-3xl">{t.zakat.title}</h1>
            <p className="text-sm text-muted">{t.zakat.subtitle}</p>
            {details.gold_price_per_gram ? (
              <p className="text-xs text-muted">
                {t.zakat.goldRefLabel} :{" "}
                <strong className="font-mono text-ink tabular-nums">
                  {formatMoney(Number(details.gold_price_per_gram), currency)}/g
                </strong>{" "}
                · {details.gold_price_source}
                {details.gold_price_last_updated ? ` (${details.gold_price_last_updated})` : ""}
              </p>
            ) : null}
          </div>
          <form onSubmit={onCalculate} className="flex flex-wrap items-end gap-2">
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
            <Button type="submit" disabled={loading} className="min-h-[44px]">
              <Calculator className="h-4 w-4" strokeWidth={1.5} aria-hidden="true" />
              <span>{loading ? t.zakat.calculatingBtn : t.zakat.calculateBtn}</span>
            </Button>
            {manualGoldPrice ? (
              <Button
                type="button"
                variant="secondary"
                onClick={onResetManualGold}
                disabled={loading}
                className="min-h-[44px]"
              >
                <RotateCcw className="h-4 w-4" strokeWidth={1.5} aria-hidden="true" />
                <span>{t.zakat.resetGoldBtn}</span>
              </Button>
            ) : null}
          </form>
        </div>
      </Card>

      {notice ? <Alert variant="success">{notice}</Alert> : null}
      {error ? <Alert variant="error">{error}</Alert> : null}
      {isManualPriceFar ? <Alert variant="warn">{t.zakat.manualPriceFarWarn}</Alert> : null}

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
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <p className="text-xs text-muted">{t.zakat.finalAmount}</p>
                  {details.selected_scenario ? (
                    <Badge variant="active">
                      {t.zakat.selectedScenarioBadge}: {details.selected_scenario}
                    </Badge>
                  ) : null}
                </div>
                <p className="mt-1 font-mono text-3xl font-semibold text-primary tabular-nums">
                  {formatMoney(Number(current.montant_zakat_total), currency)}
                </p>
                <div className="mt-3 flex flex-wrap gap-4 border-t border-line pt-2 text-xs text-muted">
                  <span className="inline-flex items-center gap-1.5">
                    <Calendar className="h-3.5 w-3.5 text-gold-text" strokeWidth={1.5} aria-hidden="true" />
                    <span>
                      {t.zakat.calcDateLabel} :{" "}
                      <strong className="font-mono text-ink tabular-nums">{calcDates.gregorian}</strong>
                      {calcDates.hijri ? ` · ${calcDates.hijri}` : ""}
                    </span>
                  </span>
                  {hawlDates ? (
                    <span>
                      {t.zakat.hawlDueDateLabel} :{" "}
                      <strong className="font-mono text-ink tabular-nums">{hawlDates.gregorian}</strong>
                      {hawlDates.hijri ? ` · ${hawlDates.hijri}` : ""}
                    </span>
                  ) : null}
                </div>
              </div>

              {/* Visual Calculation Bridge (+ / - / =) from details_calcul only */}
              <div className="mt-6 space-y-3 rounded-z border border-line bg-surface p-4">
                <h3 className="text-sm font-semibold text-primary">{t.zakat.bridgeTitle}</h3>
                <div className="grid gap-3 sm:grid-cols-3">
                  <div className="rounded-z border border-line bg-cream p-3">
                    <p className="text-xs font-medium text-primary">{t.zakat.bridgeAssetsLabel}</p>
                    <p className="mt-1 font-mono text-sm font-semibold text-ink tabular-nums">
                      + {formatMoney(Number(current.assiette_brute), currency)}
                    </p>
                    <p className="mt-1 text-xs text-muted">
                      {t.zakat.goldStoredLabel}:{" "}
                      <span className="font-mono tabular-nums">
                        {formatMoney(Number(details.gold_stored_value || 0), currency)}
                      </span>
                    </p>
                    <p className="text-xs text-muted">
                      {t.zakat.liquidsEligibleLabel}:{" "}
                      <span className="font-mono tabular-nums">
                        {formatMoney(Number(details.liquid_assets_eligible || 0), currency)}
                      </span>
                    </p>
                  </div>

                  <div className="rounded-z border border-line bg-cream p-3">
                    <div className="flex items-center justify-between gap-1">
                      <p className="text-xs font-medium text-primary">{t.zakat.bridgeDeductionsLabel}</p>
                      <button
                        type="button"
                        onClick={() => setShowDeductionTip((p) => !p)}
                        aria-expanded={showDeductionTip}
                        aria-label={t.zakat.bridgeDeductionsHint}
                        className="inline-flex min-h-[28px] min-w-[28px] items-center justify-center rounded-z text-muted hover:text-primary"
                      >
                        <Info className="h-3.5 w-3.5" strokeWidth={1.5} aria-hidden="true" />
                      </button>
                    </div>
                    <p className="mt-1 font-mono text-sm font-semibold text-ink tabular-nums">
                      − {formatMoney(Number(current.deductions_totales), currency)}
                    </p>
                    <p className="mt-1 text-xs text-muted">
                      {t.zakat.bridgePendingHawlLabel}:{" "}
                      <span className="font-mono tabular-nums">
                        {formatMoney(Number(details.liquid_assets_pending_hawl || 0), currency)}
                      </span>
                    </p>
                    {showDeductionTip ? (
                      <p className="mt-1.5 rounded-z border border-line bg-surface p-2 text-xs text-muted">
                        {t.zakat.bridgeDeductionsHint}
                      </p>
                    ) : null}
                  </div>

                  <div className="rounded-z border border-gold bg-cream p-3">
                    <p className="text-xs font-medium text-primary">{t.zakat.bridgeNetLabel}</p>
                    <p className="mt-1 font-mono text-sm font-semibold text-primary tabular-nums">
                      = {formatMoney(Number(current.assiette_nette), currency)}
                    </p>
                    <p className="mt-1 font-mono text-xs text-gold-text tabular-nums">
                      {t.zakat.nisabGold}: {details.nisab_gold_grams || 85} g ·{" "}
                      {formatMoney(Number(details.nisab_cash || 0), currency)} ·{" "}
                      {formatRate(current.taux_applique)}%
                    </p>
                  </div>
                </div>
              </div>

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
                  <div className="flex flex-wrap gap-1.5 pt-1">
                    {details.to_validate_fields.map((fieldKey) => (
                      <Badge key={fieldKey} variant="warn">
                        {t.zakat.fieldLabels?.[fieldKey] || fieldKey}
                      </Badge>
                    ))}
                  </div>
                  {Array.isArray(details.scenarios) && details.scenarios.length > 0 ? (
                    <div className="mt-3 grid gap-3 sm:grid-cols-2 text-xs">
                      {details.scenarios.map((s, idx) => (
                        <div
                          key={s.name}
                          className="flex flex-col justify-between gap-3 rounded-z border border-line bg-surface p-3"
                        >
                          <div className="space-y-1">
                            <p className="font-semibold text-ink">{s.name}</p>
                            <p className="text-muted">{s.description}</p>
                          </div>
                          <div className="flex items-center justify-between gap-2 border-t border-line pt-2">
                            <span className="font-mono text-sm font-semibold text-primary tabular-nums">
                              {formatMoney(Number(s.zakat_amount), currency)}
                            </span>
                            <Button
                              type="button"
                              variant="secondary"
                              onClick={() => onRecalculateScenario(idx)}
                              disabled={loading}
                              className="min-h-[44px]"
                            >
                              {t.zakat.applyScenarioBtn}
                            </Button>
                          </div>
                        </div>
                      ))}
                    </div>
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
                    className="min-h-[44px]"
                  >
                    <Download className="h-4 w-4" strokeWidth={1.5} aria-hidden="true" />
                    <span>{t.zakat.exportPdf}</span>
                  </Button>
                  {details.source_url ? (
                    <a
                      href={details.source_url}
                      target="_blank"
                      rel="noreferrer"
                      className="inline-flex min-h-[44px] items-center gap-1 font-medium text-primary underline underline-offset-4"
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
              {deduplicatedHistory.length === 0 ? (
                <p className="text-xs text-muted">{t.zakat.emptyHistory}</p>
              ) : (
                <ul className="divide-y divide-line">
                  {deduplicatedHistory.map(({ item, count }, idx) => {
                    const itemDetails = item.details_calcul || {};
                    const itemCurr = itemDetails.currency || "TND";
                    const isLatest = idx === 0;
                    return (
                      <li key={item.id}>
                        <button
                          type="button"
                          onClick={() => setCurrent(item)}
                          className={`flex min-h-[44px] w-full flex-col gap-1 py-2.5 text-start text-xs transition-colors duration-z hover:text-primary ${
                            current?.id === item.id ? "font-semibold text-primary" : "text-ink"
                          }`}
                        >
                          <div className="flex w-full items-center justify-between gap-2">
                            <span className="font-mono tabular-nums">
                              {new Date(item.date_calcul).toLocaleDateString(`${baseLoc}-u-nu-latn`)} ·{" "}
                              {item.code_pays} ({itemCurr})
                            </span>
                            <span className="font-mono tabular-nums">
                              {formatMoney(Number(item.montant_zakat_total), itemCurr)}
                            </span>
                          </div>
                          <div className="flex flex-wrap items-center justify-between gap-1.5">
                            <span className="truncate text-muted">{itemDetails.authority}</span>
                            <div className="flex gap-1">
                              <Badge variant={isLatest ? "active" : "neutral"}>
                                {isLatest ? t.zakat.historyLatestBadge : t.zakat.historyPreviousBadge}
                              </Badge>
                              {count > 1 ? (
                                <Badge variant="neutral">
                                  ×{count} {t.zakat.identicalGroupLabel}
                                </Badge>
                              ) : null}
                            </div>
                          </div>
                        </button>
                      </li>
                    );
                  })}
                </ul>
              )}
            </Card>
          </aside>
        </div>
      ) : null}
    </div>
  );
}
