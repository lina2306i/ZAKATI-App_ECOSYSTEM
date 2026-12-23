import { Landmark, Link2, RefreshCw, ShieldOff, Upload } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { api } from "../api";
import Alert from "../components/ui/Alert";
import Badge from "../components/ui/Badge";
import Button from "../components/ui/Button";
import Card from "../components/ui/Card";
import { Input, Select } from "../components/ui/Input";
import { useI18n } from "../i18n/I18nContext";

export default function Banking() {
  const { t, formatMoney } = useI18n();
  const [connections, setConnections] = useState([]);
  const [accounts, setAccounts] = useState([]);
  const [transactions, setTransactions] = useState([]);
  const [bankName, setBankName] = useState("BIAT Tunisie (Sandbox)");
  const [mode, setMode] = useState("mock");
  const [consent, setConsent] = useState(false);
  const [csvFile, setCsvFile] = useState(null);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  const loadAll = useCallback(async () => {
    try {
      const [conns, accs, txs] = await Promise.all([
        api.bankingConnections(),
        api.bankingAccounts(),
        api.bankingTransactions(),
      ]);
      setConnections(conns);
      setAccounts(accs);
      setTransactions(txs);
    } catch (err) {
      setError(err.message);
    }
  }, []);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  const onLink = async (e) => {
    e.preventDefault();
    setLoading(true);
    setError("");
    setMessage("");
    try {
      await api.linkBankConnection({
        institution_name: bankName,
        mode,
        consentement_explicite: consent,
      });
      setConsent(false);
      await loadAll();
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const onSync = async (id) => {
    setLoading(true);
    setError("");
    setMessage("");
    try {
      const res = await api.syncBankConnection(id);
      setMessage(
        `${res.accounts_synced} comptes · +${res.transactions_created} tx`
      );
      await loadAll();
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const onReconnect = async (id) => {
    setError("");
    try {
      await api.reconnectBankConnection(id);
      await loadAll();
    } catch (err) {
      setError(err.message);
    }
  };

  const onRevoke = async (id) => {
    setError("");
    try {
      await api.revokeBankConnection(id);
      await loadAll();
    } catch (err) {
      setError(err.message);
    }
  };

  const onImportAccount = async (accountId) => {
    setError("");
    setMessage("");
    try {
      await api.importAccountToZakat(accountId);
      setMessage(t.banking.importedBadge);
      await loadAll();
    } catch (err) {
      setError(err.message);
    }
  };

  const onToggleExclude = async (tx) => {
    setError("");
    try {
      await api.updateBankTransaction(tx.id, { excluded: !tx.excluded });
      await loadAll();
    } catch (err) {
      setError(err.message);
    }
  };

  const onCsvUpload = async (e) => {
    e.preventDefault();
    if (!csvFile) return;
    setLoading(true);
    setError("");
    setMessage("");
    try {
      const res = await api.importBankCsv(csvFile);
      setMessage(`${res.imported} imported (${res.duplicates_skipped} duplicates skipped)`);
      setCsvFile(null);
      await loadAll();
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-6">
      <Card className="border-s-4 border-s-gold">
        <div className="flex items-center gap-2">
          <Landmark className="h-5 w-5 text-gold-text" strokeWidth={1.5} aria-hidden="true" />
          <h1 className="text-2xl font-semibold text-primary sm:text-3xl">{t.banking.title}</h1>
        </div>
        <p className="mt-1 text-sm text-muted">{t.banking.subtitle}</p>
      </Card>

      {message ? <Alert variant="success">{message}</Alert> : null}
      {error ? <Alert variant="error">{error}</Alert> : null}

      <div className="grid gap-6 lg:grid-cols-12">
        <Card className="lg:col-span-5 space-y-6">
          <form onSubmit={onLink} className="space-y-3">
            <h2 className="text-base font-semibold text-primary">{t.banking.linkTitle}</h2>
            <Input
              label={t.banking.bankNameLabel}
              name="institution_name"
              required
              value={bankName}
              onChange={(e) => setBankName(e.target.value)}
            />
            <Select
              label={t.banking.modeLabel}
              name="mode"
              value={mode}
              onChange={(e) => setMode(e.target.value)}
            >
              <option value="mock">mock</option>
              <option value="sandbox">sandbox</option>
            </Select>
            <label className="flex min-h-[44px] cursor-pointer items-start gap-2.5 text-xs text-ink">
              <input
                type="checkbox"
                checked={consent}
                onChange={(e) => setConsent(e.target.checked)}
                required
                className="mt-0.5 h-4 w-4 accent-primary"
              />
              <span>{t.banking.consentLabel}</span>
            </label>
            <Button type="submit" disabled={!consent || loading} className="w-full">
              <Link2 className="h-4 w-4" strokeWidth={1.5} aria-hidden="true" />
              <span>{t.banking.linkBtn}</span>
            </Button>
          </form>

          <form onSubmit={onCsvUpload} className="space-y-3 border-t border-line pt-4">
            <h2 className="text-sm font-semibold text-primary">{t.banking.csvTitle}</h2>
            <input
              type="file"
              accept=".csv,text/csv"
              onChange={(e) => setCsvFile(e.target.files?.[0] || null)}
              className="block w-full rounded-z border border-line bg-cream p-2 text-xs text-ink"
            />
            <Button type="submit" variant="secondary" disabled={!csvFile || loading} className="w-full">
              <Upload className="h-4 w-4" strokeWidth={1.5} aria-hidden="true" />
              <span>{t.banking.csvBtn}</span>
            </Button>
          </form>
        </Card>

        <Card zellige className="lg:col-span-7 space-y-6">
          <div>
            <h2 className="mb-3 text-base font-semibold text-primary">{t.banking.linkTitle}</h2>
            {connections.length === 0 ? (
              <p className="text-xs text-muted">{t.banking.emptyConnections}</p>
            ) : (
              <ul className="divide-y divide-line">
                {connections.map((c) => (
                  <li key={c.id} className="flex flex-wrap items-center justify-between gap-2 py-3 text-sm">
                    <div>
                      <p className="font-semibold text-ink">{c.institution_name}</p>
                      <div className="mt-1 flex flex-wrap gap-1.5">
                        <Badge variant="gold">{c.mode}</Badge>
                        <Badge variant={c.status === "active" ? "active" : "warn"}>{c.status}</Badge>
                      </div>
                    </div>
                    <div className="flex flex-wrap gap-2">
                      {c.status === "active" ? (
                        <Button variant="secondary" onClick={() => onSync(c.id)} disabled={loading}>
                          <RefreshCw className="h-3.5 w-3.5" strokeWidth={1.5} aria-hidden="true" />
                          <span>{t.banking.syncBtn}</span>
                        </Button>
                      ) : null}
                      {c.status !== "revoked" && c.status !== "active" ? (
                        <Button variant="secondary" onClick={() => onReconnect(c.id)}>
                          {t.banking.reconnectBtn}
                        </Button>
                      ) : null}
                      {c.status !== "revoked" ? (
                        <Button variant="danger" onClick={() => onRevoke(c.id)}>
                          <ShieldOff className="h-3.5 w-3.5" strokeWidth={1.5} aria-hidden="true" />
                          <span>{t.banking.revokeBtn}</span>
                        </Button>
                      ) : null}
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </div>

          <div className="border-t border-line pt-4">
            <h2 className="mb-3 text-base font-semibold text-primary">{t.banking.accountsTitle}</h2>
            {accounts.length === 0 ? (
              <p className="text-xs text-muted">{t.banking.emptyAccounts}</p>
            ) : (
              <ul className="divide-y divide-line">
                {accounts.map((acc) => (
                  <li key={acc.id} className="flex flex-wrap items-center justify-between gap-2 py-2.5 text-sm">
                    <div>
                      <p className="font-medium text-ink">{acc.name}</p>
                      <Badge variant="neutral">{acc.account_type}</Badge>
                    </div>
                    <div className="flex items-center gap-3">
                      <span className="font-mono font-semibold tabular-nums">
                        {formatMoney(Number(acc.balance), acc.currency)}
                      </span>
                      {acc.zakat_imported ? (
                        <Badge variant="active">{t.banking.importedBadge}</Badge>
                      ) : (
                        <Button variant="secondary" onClick={() => onImportAccount(acc.id)}>
                          {t.banking.importZakatBtn}
                        </Button>
                      )}
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </Card>
      </div>

      <Card>
        <h2 className="mb-3 text-base font-semibold text-primary">{t.banking.txTitle}</h2>
        {transactions.length === 0 ? (
          <p className="text-xs text-muted">{t.banking.emptyTx}</p>
        ) : (
          <ul className="divide-y divide-line">
            {transactions.map((tx) => (
              <li key={tx.id} className="flex flex-wrap items-center justify-between gap-2 py-2.5 text-xs">
                <div className="space-y-0.5">
                  <p className={`font-medium ${tx.excluded ? "line-through text-muted" : "text-ink"}`}>
                    {tx.merchant}
                  </p>
                  <div className="flex gap-1.5">
                    <span className="font-mono text-muted tabular-nums">{tx.tx_date}</span>
                    <Badge variant="neutral">{tx.category}</Badge>
                    <Badge variant={tx.status === "posted" ? "active" : "warn"}>{tx.status}</Badge>
                  </div>
                </div>
                <div className="flex items-center gap-3">
                  <span className="font-mono text-sm font-semibold tabular-nums">
                    {tx.direction === "credit" ? "+" : "-"}
                    {formatMoney(Number(tx.amount), tx.currency)}
                  </span>
                  <Button variant="secondary" onClick={() => onToggleExclude(tx)}>
                    {tx.excluded ? t.banking.includeBtn : t.banking.excludeBtn}
                  </Button>
                </div>
              </li>
            ))}
          </ul>
        )}
      </Card>
    </div>
  );
}
