import { Building2, Plus } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { api } from "../api";
import Alert from "../components/ui/Alert";
import Badge from "../components/ui/Badge";
import Button from "../components/ui/Button";
import Card from "../components/ui/Card";
import { Input, Select } from "../components/ui/Input";
import { useI18n } from "../i18n/I18nContext";

export default function Institution() {
  const { t, formatMoney } = useI18n();
  const [summary, setSummary] = useState(null);
  const [asnafId, setAsnafId] = useState("1");
  const [montant, setMontant] = useState("");
  const [reference, setReference] = useState("");
  const [apiKeys, setApiKeys] = useState([]);
  const [keyLabel, setKeyLabel] = useState("");
  const [newRawKey, setNewRawKey] = useState("");
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    try {
      const [data, keys] = await Promise.all([
        api.institutionSummary(),
        api.listPartnerApiKeys().catch(() => []),
      ]);
      setSummary(data);
      setApiKeys(keys);
    } catch (err) {
      setError(err.message || "Accès institution requis.");
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const onSubmit = async (e) => {
    e.preventDefault();
    setError("");
    try {
      await api.institutionAddReceipt({
        asnaf_id: Number(asnafId),
        montant,
        devise: summary?.currency || "TND",
        reference: reference || null,
      });
      setMontant("");
      setReference("");
      await load();
    } catch (err) {
      setError(err.message);
    }
  };

  if (error) return <Alert variant="error">{error}</Alert>;
  if (!summary) return null;

  const cur = summary.currency || "TND";

  return (
    <div className="space-y-6">
      <Card className="border-s-4 border-s-gold">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <div className="flex items-center gap-2">
              <Building2 className="h-5 w-5 text-gold-text" strokeWidth={1.5} aria-hidden="true" />
              <h1 className="text-2xl font-semibold text-primary sm:text-3xl">
                {summary.institution.nom_institution}
              </h1>
            </div>
            <p className="mt-1 text-sm text-muted">{t.institution.subtitle}</p>
          </div>
          <Badge variant="gold">
            {summary.institution.pays_iso} · {summary.institution.agrement_ref || "Partner"}
          </Badge>
        </div>
      </Card>

      <div className="grid gap-6 lg:grid-cols-12">
        <Card className="lg:col-span-5">
          <p className="text-xs text-muted">{t.institution.totalReceived}</p>
          <p className="mt-1 font-mono text-3xl font-semibold text-primary tabular-nums">
            {formatMoney(Number(summary.total_received), cur)}
          </p>

          <form onSubmit={onSubmit} className="mt-6 space-y-3 border-t border-line pt-4">
            <h2 className="text-sm font-semibold text-primary">{t.institution.addReceiptTitle}</h2>
            <Select
              label={t.nav.asnaf}
              name="asnaf_id"
              value={asnafId}
              onChange={(e) => setAsnafId(e.target.value)}
            >
              {summary.asnaf_breakdown.map((a) => (
                <option key={a.asnaf_id} value={a.asnaf_id}>
                  {t.asnaf.categories?.[a.asnaf_id]?.name || a.libelle_fr}
                </option>
              ))}
            </Select>
            <Input
              label={`${t.finances.amount} (${cur})`}
              name="montant"
              type="number"
              step="0.001"
              min="0.001"
              required
              value={montant}
              onChange={(e) => setMontant(e.target.value)}
            />
            <Input
              label={t.institution.reference}
              name="reference"
              value={reference}
              onChange={(e) => setReference(e.target.value)}
            />
            <Button type="submit" className="w-full">
              <Plus className="h-4 w-4" strokeWidth={1.5} aria-hidden="true" />
              <span>{t.institution.addBtn}</span>
            </Button>
          </form>
        </Card>

        <Card zellige className="lg:col-span-7">
          <h2 className="mb-3 text-sm font-semibold text-primary">{t.institution.breakdownTitle}</h2>
          <ul className="divide-y divide-line">
            {summary.asnaf_breakdown.map((row) => (
              <li key={row.asnaf_id} className="flex justify-between py-2.5 text-sm">
                <span>{t.asnaf.categories?.[row.asnaf_id]?.name || row.libelle_fr}</span>
                <span className="font-mono font-medium tabular-nums">
                  {formatMoney(Number(row.montant), cur)}
                </span>
              </li>
            ))}
          </ul>
        </Card>
      </div>

      <Card>
        <h2 className="mb-3 text-sm font-semibold text-primary">{t.institution.apiKeysTitle}</h2>
        <form
          onSubmit={async (e) => {
            e.preventDefault();
            if (!keyLabel.trim()) return;
            const res = await api.createPartnerApiKey(keyLabel);
            setNewRawKey(res.api_key);
            setKeyLabel("");
            await load();
          }}
          className="flex flex-wrap items-end gap-3"
        >
          <div className="min-w-[220px] flex-1">
            <Input
              label={t.institution.apiKeyLabel}
              name="key_label"
              required
              value={keyLabel}
              onChange={(e) => setKeyLabel(e.target.value)}
            />
          </div>
          <Button type="submit">{t.institution.createKeyBtn}</Button>
        </form>
        {newRawKey ? (
          <Alert variant="warn" className="mt-3">
            <p className="text-xs">
              {t.institution.keyCopyNotice} <code className="font-mono">{newRawKey}</code>
            </p>
          </Alert>
        ) : null}
        <ul className="mt-4 divide-y divide-line">
          {apiKeys.map((k) => (
            <li key={k.id} className="flex items-center justify-between py-2 text-xs">
              <span>
                <strong>{k.label}</strong> (<code className="font-mono">{k.key_prefix}…</code>)
              </span>
              {k.is_active ? (
                <Button
                  variant="danger"
                  onClick={async () => {
                    await api.revokePartnerApiKey(k.id);
                    await load();
                  }}
                >
                  {t.institution.revokeKeyBtn}
                </Button>
              ) : (
                <Badge variant="warn">revoked</Badge>
              )}
            </li>
          ))}
        </ul>
      </Card>
    </div>
  );
}
