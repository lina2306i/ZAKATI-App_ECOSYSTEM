import { CheckCircle2, HeartHandshake, XCircle } from "lucide-react";
import { useEffect, useState } from "react";
import { api } from "../api";
import Alert from "../components/ui/Alert";
import Badge from "../components/ui/Badge";
import Button from "../components/ui/Button";
import Card from "../components/ui/Card";
import { Input, Select } from "../components/ui/Input";
import { useI18n } from "../i18n/I18nContext";

export default function Asnaf() {
  const { lang, t, formatMoney } = useI18n();
  const [categories, setCategories] = useState([]);
  const [latestCalc, setLatestCalc] = useState(null);
  const [amount, setAmount] = useState("1000.000");
  const [mode, setMode] = useState("social_urgency");
  const [proposal, setProposal] = useState(null);
  const [pcts, setPcts] = useState({});
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    api.listAsnaf().then(setCategories).catch(() => setCategories([]));
    api
      .zakatHistory()
      .then((list) => {
        if (list.length > 0) {
          setLatestCalc(list[0]);
          if (Number(list[0].montant_zakat_total) > 0) {
            setAmount(String(list[0].montant_zakat_total));
          }
        }
      })
      .catch(() => {});
  }, []);

  const onRecommend = async (e) => {
    e.preventDefault();
    setLoading(true);
    setError("");
    setMessage("");
    try {
      const res = await api.recommendAsnaf({ montant_zakat: amount, mode });
      setProposal(res);
      const next = {};
      for (const c of categories) next[c.id] = "0.00";
      for (const a of res.allocations) next[a.asnaf_id] = a.pourcentage_attribue;
      setPcts(next);
    } catch (err) {
      setError(err.message || "Erreur.");
    } finally {
      setLoading(false);
    }
  };

  const onReject = () => {
    setProposal(null);
    setMessage(t.asnaf.rejectedMsg);
  };

  const totalPct = Object.values(pcts).reduce((sum, v) => sum + Number(v || 0), 0);

  const onSave = async () => {
    if (!latestCalc) {
      setError(t.asnaf.noCalcHint);
      return;
    }
    setLoading(true);
    setError("");
    setMessage("");
    try {
      const allocations = Object.entries(pcts)
        .filter(([, pct]) => Number(pct) > 0)
        .map(([id, pct]) => ({
          asnaf_id: Number(id),
          pourcentage_attribue: Number(pct).toFixed(2),
          montant_alloue: ((Number(amount) * Number(pct)) / 100).toFixed(3),
        }));
      await api.saveAsnafAllocations({ calcul_id: latestCalc.id, allocations });
      setMessage(t.asnaf.savedMsg);
    } catch (err) {
      setError(err.message || "Erreur.");
    } finally {
      setLoading(false);
    }
  };

  const cur = latestCalc?.details_calcul?.currency || "TND";

  return (
    <div className="space-y-6">
      <Card className="border-s-4 border-s-gold">
        <div className="flex flex-wrap items-center gap-2">
          <HeartHandshake className="h-5 w-5 text-gold-text" strokeWidth={1.5} aria-hidden="true" />
          <h1 className="text-2xl font-semibold text-primary sm:text-3xl">{t.asnaf.title}</h1>
        </div>
        <p className="mt-1 text-sm text-muted">{t.asnaf.subtitle}</p>
      </Card>

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {categories.map((cat) => {
          const localized = t.asnaf.categories?.[cat.id];
          return (
            <Card key={cat.id} className="p-4">
              <div className="flex items-center justify-between gap-2">
                <Badge variant="gold">#{cat.id}</Badge>
                <span lang="ar" dir="rtl" className="text-sm font-semibold text-primary">
                  {cat.code_arabe}
                </span>
              </div>
              <p className="mt-2 text-sm font-semibold text-ink">
                {localized?.name || (lang === "en" ? cat.libelle_en || cat.libelle_fr : cat.libelle_fr)}
              </p>
              <p className="mt-1 text-xs text-muted">{localized?.desc || cat.description}</p>
            </Card>
          );
        })}
      </div>

      <Card zellige>
        <form onSubmit={onRecommend} className="grid gap-4 sm:grid-cols-3 sm:items-end">
          <Input
            label={`${t.asnaf.amountLabel} (${cur})`}
            name="montant_zakat"
            type="number"
            step="0.001"
            min="0.001"
            required
            value={amount}
            onChange={(e) => setAmount(e.target.value)}
          />
          <Select
            label={t.asnaf.modeLabel}
            name="mode"
            value={mode}
            onChange={(e) => setMode(e.target.value)}
          >
            <option value="social_urgency">{t.asnaf.modeUrgency}</option>
            <option value="balanced">{t.asnaf.modeBalanced}</option>
            <option value="debt_relief">{t.asnaf.modeDebt}</option>
          </Select>
          <Button type="submit" disabled={loading}>
            {t.asnaf.recommendBtn}
          </Button>
        </form>

        {message ? <Alert variant="success" className="mt-4">{message}</Alert> : null}
        {error ? <Alert variant="error" className="mt-4">{error}</Alert> : null}

        {proposal ? (
          <div className="mt-6 space-y-4 border-t border-line pt-4">
            <Alert variant="legal">
              <p className="text-xs">{t.asnaf.proposalDisclaimer}</p>
            </Alert>

            <div className="grid gap-3 sm:grid-cols-2">
              {categories.map((cat) => {
                const pct = Number(pcts[cat.id] || 0);
                const allocated = (Number(amount) * pct) / 100;
                return (
                  <div
                    key={cat.id}
                    className="flex items-center justify-between gap-3 rounded-z border border-line bg-cream p-3"
                  >
                    <div className="min-w-0">
                      <p className="truncate text-sm font-medium text-ink">
                        {t.asnaf.categories?.[cat.id]?.name ||
                          (lang === "ar" ? cat.code_arabe : lang === "en" ? cat.libelle_en : cat.libelle_fr)}
                      </p>
                      <p className="font-mono text-xs text-muted tabular-nums">
                        {formatMoney(allocated, cur)}
                      </p>
                    </div>
                    <input
                      type="number"
                      min="0"
                      max="100"
                      step="1"
                      aria-label={cat.libelle_fr}
                      value={pct}
                      onChange={(e) =>
                        setPcts((prev) => ({ ...prev, [cat.id]: e.target.value }))
                      }
                      className="min-h-[44px] w-20 rounded-z border border-line bg-surface px-2 text-end font-mono text-sm tabular-nums"
                    />
                  </div>
                );
              })}
            </div>

            <div className="flex flex-wrap items-center justify-between gap-3">
              <p className="font-mono text-sm font-semibold tabular-nums">
                {t.asnaf.totalLabel} : {totalPct.toFixed(2)}%
              </p>
              <div className="flex flex-wrap gap-2">
                <Button variant="secondary" onClick={onReject} disabled={loading}>
                  <XCircle className="h-4 w-4" strokeWidth={1.5} aria-hidden="true" />
                  <span>{t.asnaf.rejectBtn}</span>
                </Button>
                <Button onClick={onSave} disabled={loading || Math.abs(totalPct - 100) > 0.01}>
                  <CheckCircle2 className="h-4 w-4" strokeWidth={1.5} aria-hidden="true" />
                  <span>{t.asnaf.acceptBtn}</span>
                </Button>
              </div>
            </div>
          </div>
        ) : null}
      </Card>
    </div>
  );
}
