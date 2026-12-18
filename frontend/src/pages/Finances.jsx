import { Coins, Plus, Trash2, Wallet } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { api } from "../api";
import Alert from "../components/ui/Alert";
import Badge from "../components/ui/Badge";
import Button from "../components/ui/Button";
import Card from "../components/ui/Card";
import { Input, Select } from "../components/ui/Input";
import { useI18n } from "../i18n/I18nContext";

const TODAY = new Date().toISOString().slice(0, 10);

export default function Finances() {
  const { t, formatTnd } = useI18n();
  const [tab, setTab] = useState("incomes");
  const [incomes, setIncomes] = useState([]);
  const [expenses, setExpenses] = useState([]);
  const [debts, setDebts] = useState([]);
  const [assets, setAssets] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");

  const [fluxForm, setFluxForm] = useState({
    categorie: "salaire",
    montant: "",
    date_operation: TODAY,
    notes: "",
    est_deductible: false,
    due_within_hawl: true,
  });

  const [assetForm, setAssetForm] = useState({
    type_actif: "cash",
    precision_sous_type: "24K",
    quantite_ou_poids: "",
    valeur_monetaire: "",
    soumis_uruf: false,
    date_acquisition: TODAY,
  });

  const loadAll = useCallback(async () => {
    try {
      const [inc, exp, deb, ass] = await Promise.all([
        api.listIncomes(),
        api.listExpenses(),
        api.listDebts(),
        api.listAssets(),
      ]);
      setIncomes(inc);
      setExpenses(exp);
      setDebts(deb);
      setAssets(ass);
    } catch (err) {
      setError(err.message || "Chargement impossible.");
    }
  }, []);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  const switchTab = (nextTab) => {
    setTab(nextTab);
    setError("");
    setMessage("");
    if (nextTab === "incomes") {
      setFluxForm((p) => ({ ...p, categorie: "salaire" }));
    } else if (nextTab === "expenses") {
      setFluxForm((p) => ({ ...p, categorie: "loyer" }));
    } else if (nextTab === "debts") {
      setFluxForm((p) => ({ ...p, categorie: "court_terme" }));
    }
  };

  const completedSections = [incomes.length > 0, expenses.length > 0, debts.length > 0, assets.length > 0].filter(
    Boolean
  ).length;
  const completionPct = Math.round((completedSections / 4) * 100);

  const onCreateFlux = async (e) => {
    e.preventDefault();
    setLoading(true);
    setError("");
    setMessage("");
    try {
      if (tab === "incomes") {
        await api.createIncome({
          categorie: fluxForm.categorie,
          montant: fluxForm.montant,
          date_operation: fluxForm.date_operation,
          notes: fluxForm.notes || null,
        });
      } else if (tab === "expenses") {
        await api.createExpense({
          categorie: fluxForm.categorie,
          montant: fluxForm.montant,
          est_deductible: fluxForm.est_deductible,
          date_operation: fluxForm.date_operation,
          notes: fluxForm.notes || null,
        });
      } else if (tab === "debts") {
        await api.createDebt({
          categorie: fluxForm.categorie,
          montant: fluxForm.montant,
          due_within_hawl: fluxForm.due_within_hawl,
          date_operation: fluxForm.date_operation,
          notes: fluxForm.notes || null,
        });
      }
      setFluxForm((p) => ({ ...p, montant: "", notes: "" }));
      setMessage(t.finances.savedMsg);
      await loadAll();
    } catch (err) {
      setError(err.message || "Enregistrement impossible.");
    } finally {
      setLoading(false);
    }
  };

  const isMetal = ["gold_stored", "gold_worn", "silver"].includes(assetForm.type_actif);

  const onCreateAsset = async (e) => {
    e.preventDefault();
    setLoading(true);
    setError("");
    setMessage("");
    try {
      await api.createAsset({
        type_actif: assetForm.type_actif,
        precision_sous_type: isMetal ? assetForm.precision_sous_type : null,
        quantite_ou_poids: isMetal ? assetForm.quantite_ou_poids : null,
        unite: isMetal ? "g" : "TND",
        valeur_monetaire: assetForm.valeur_monetaire ? assetForm.valeur_monetaire : null,
        soumis_uruf: assetForm.type_actif === "gold_worn" ? true : assetForm.soumis_uruf,
        date_acquisition: assetForm.date_acquisition || null,
      });
      setAssetForm((p) => ({ ...p, quantite_ou_poids: "", valeur_monetaire: "" }));
      setMessage(t.finances.savedMsg);
      await loadAll();
    } catch (err) {
      setError(err.message || "Enregistrement impossible.");
    } finally {
      setLoading(false);
    }
  };

  const onDeleteFlux = async (id) => {
    setError("");
    try {
      if (tab === "incomes") await api.deleteIncome(id);
      if (tab === "expenses") await api.deleteExpense(id);
      if (tab === "debts") await api.deleteDebt(id);
      await loadAll();
    } catch (err) {
      setError(err.message || "Suppression impossible.");
    }
  };

  const onDeleteAsset = async (id) => {
    setError("");
    try {
      await api.deleteAsset(id);
      await loadAll();
    } catch (err) {
      setError(err.message || "Suppression impossible.");
    }
  };

  const activeRows = tab === "incomes" ? incomes : tab === "expenses" ? expenses : debts;

  return (
    <div className="space-y-6">
      <Card className="border-s-4 border-s-gold">
        <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
          <div className="space-y-1">
            <h1 className="text-2xl font-semibold text-primary sm:text-3xl">{t.finances.title}</h1>
            <p className="text-sm text-muted">{t.finances.subtitle}</p>
          </div>
          <div className="min-w-[200px] space-y-1.5">
            <div className="flex items-center justify-between text-xs">
              <span className="text-muted">{t.finances.completionLabel}</span>
              <span className="font-mono font-semibold text-primary tabular-nums">
                {completionPct}%
              </span>
            </div>
            <div className="h-2 w-full overflow-hidden rounded-z border border-line bg-cream">
              <div
                className="h-full bg-active transition-all duration-z"
                style={{ width: `${completionPct}%` }}
              />
            </div>
          </div>
        </div>
      </Card>

      <div className="flex flex-wrap gap-2" role="tablist" aria-label={t.finances.title}>
        {["incomes", "expenses", "debts", "assets"].map((key) => (
          <Button
            key={key}
            role="tab"
            aria-selected={tab === key}
            variant={tab === key ? "primary" : "secondary"}
            onClick={() => switchTab(key)}
          >
            {key === "assets" ? (
              <Coins className="h-4 w-4" strokeWidth={1.5} aria-hidden="true" />
            ) : (
              <Wallet className="h-4 w-4" strokeWidth={1.5} aria-hidden="true" />
            )}
            <span>{t.finances.tabs[key]}</span>
          </Button>
        ))}
      </div>

      {message ? <Alert variant="success">{message}</Alert> : null}
      {error ? <Alert variant="error">{error}</Alert> : null}

      <div className="grid gap-6 lg:grid-cols-12">
        <Card className="lg:col-span-5">
          {tab !== "assets" ? (
            <form onSubmit={onCreateFlux} className="space-y-4">
              <Select
                label={t.finances.category}
                name="categorie"
                value={fluxForm.categorie}
                onChange={(e) => setFluxForm((p) => ({ ...p, categorie: e.target.value }))}
              >
                {tab === "incomes" ? (
                  <>
                    <option value="salaire">Salaire</option>
                    <option value="primes">Primes</option>
                    <option value="freelance">Freelance</option>
                    <option value="passif">Revenus passifs</option>
                    <option value="autre">Autre</option>
                  </>
                ) : tab === "expenses" ? (
                  <>
                    <option value="loyer">Loyer</option>
                    <option value="alimentation">Alimentation</option>
                    <option value="transport">Transport</option>
                    <option value="sante">Santé</option>
                    <option value="education">Éducation</option>
                    <option value="autre">Autre</option>
                  </>
                ) : (
                  <>
                    <option value="court_terme">Court terme</option>
                    <option value="long_terme">Long terme</option>
                  </>
                )}
              </Select>

              <Input
                label={t.finances.amount}
                name="montant"
                type="number"
                step="0.001"
                min="0.001"
                required
                value={fluxForm.montant}
                onChange={(e) => setFluxForm((p) => ({ ...p, montant: e.target.value }))}
              />

              <Input
                label={t.finances.date}
                name="date_operation"
                type="date"
                required
                value={fluxForm.date_operation}
                onChange={(e) => setFluxForm((p) => ({ ...p, date_operation: e.target.value }))}
              />

              <Input
                label={t.finances.notes}
                name="notes"
                type="text"
                value={fluxForm.notes}
                onChange={(e) => setFluxForm((p) => ({ ...p, notes: e.target.value }))}
              />

              {tab === "expenses" ? (
                <label className="flex min-h-[44px] cursor-pointer items-center gap-2.5 text-sm text-ink">
                  <input
                    type="checkbox"
                    checked={fluxForm.est_deductible}
                    onChange={(e) =>
                      setFluxForm((p) => ({ ...p, est_deductible: e.target.checked }))
                    }
                    className="h-4 w-4 accent-primary"
                  />
                  <span>{t.finances.deductible}</span>
                </label>
              ) : null}

              {tab === "debts" ? (
                <label className="flex min-h-[44px] cursor-pointer items-center gap-2.5 text-sm text-ink">
                  <input
                    type="checkbox"
                    checked={fluxForm.due_within_hawl}
                    onChange={(e) =>
                      setFluxForm((p) => ({ ...p, due_within_hawl: e.target.checked }))
                    }
                    className="h-4 w-4 accent-primary"
                  />
                  <span>{t.finances.dueHawl}</span>
                </label>
              ) : null}

              <Button type="submit" disabled={loading} className="w-full">
                <Plus className="h-4 w-4" strokeWidth={1.5} aria-hidden="true" />
                <span>{loading ? t.finances.addingBtn : t.finances.addBtn}</span>
              </Button>
            </form>
          ) : (
            <form onSubmit={onCreateAsset} className="space-y-4">
              <Select
                label={t.finances.assetType}
                name="type_actif"
                value={assetForm.type_actif}
                onChange={(e) => setAssetForm((p) => ({ ...p, type_actif: e.target.value }))}
              >
                <option value="cash">Liquidités (cash)</option>
                <option value="bank">Compte bancaire (bank)</option>
                <option value="savings">Épargne (savings)</option>
                <option value="gold_stored">Or conservé (gold_stored)</option>
                <option value="gold_worn">Bijoux en or portés (gold_worn)</option>
                <option value="silver">Argent métal (silver)</option>
              </Select>

              {isMetal ? (
                <>
                  <Input
                    label={t.finances.weightGrams}
                    name="quantite_ou_poids"
                    type="number"
                    step="0.001"
                    min="0.001"
                    required
                    value={assetForm.quantite_ou_poids}
                    onChange={(e) =>
                      setAssetForm((p) => ({ ...p, quantite_ou_poids: e.target.value }))
                    }
                  />
                  <Select
                    label={t.finances.purity}
                    name="precision_sous_type"
                    value={assetForm.precision_sous_type}
                    onChange={(e) =>
                      setAssetForm((p) => ({ ...p, precision_sous_type: e.target.value }))
                    }
                  >
                    {assetForm.type_actif === "silver" ? (
                      <>
                        <option value="999">999 (99,9%)</option>
                        <option value="925">925 (92,5%)</option>
                      </>
                    ) : (
                      <>
                        <option value="24K">24K (100%)</option>
                        <option value="22K">22K (91,67%)</option>
                        <option value="21K">21K (87,5%)</option>
                        <option value="18K">18K (75%)</option>
                        <option value="14K">14K (58,33%)</option>
                      </>
                    )}
                  </Select>
                  <Input
                    label={t.finances.monetaryValue}
                    name="valeur_monetaire"
                    type="number"
                    step="0.001"
                    min="0"
                    value={assetForm.valeur_monetaire}
                    onChange={(e) =>
                      setAssetForm((p) => ({ ...p, valeur_monetaire: e.target.value }))
                    }
                  />
                </>
              ) : (
                <Input
                  label={t.finances.monetaryValue}
                  name="valeur_monetaire"
                  type="number"
                  step="0.001"
                  min="0"
                  required
                  value={assetForm.valeur_monetaire}
                  onChange={(e) =>
                    setAssetForm((p) => ({ ...p, valeur_monetaire: e.target.value }))
                  }
                />
              )}

              <Input
                label={t.finances.date}
                name="date_acquisition"
                type="date"
                value={assetForm.date_acquisition}
                onChange={(e) =>
                  setAssetForm((p) => ({ ...p, date_acquisition: e.target.value }))
                }
              />

              <Button type="submit" disabled={loading} className="w-full">
                <Plus className="h-4 w-4" strokeWidth={1.5} aria-hidden="true" />
                <span>{loading ? t.finances.addingBtn : t.finances.addBtn}</span>
              </Button>
            </form>
          )}
        </Card>

        <Card zellige className="lg:col-span-7">
          {tab !== "assets" ? (
            activeRows.length === 0 ? (
              <p className="text-sm text-muted">{t.finances.empty}</p>
            ) : (
              <ul className="divide-y divide-line">
                {activeRows.map((row) => (
                  <li key={row.id} className="flex flex-wrap items-center justify-between gap-3 py-3">
                    <div className="space-y-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <Badge variant="neutral">{row.categorie}</Badge>
                        {row.est_deductible ? <Badge variant="gold">hawl / déductible</Badge> : null}
                        <span className="font-mono text-xs text-muted tabular-nums">
                          {row.date_operation}
                        </span>
                      </div>
                      {row.notes ? <p className="text-xs text-muted">{row.notes}</p> : null}
                    </div>
                    <div className="flex items-center gap-3">
                      <span className="font-mono text-sm font-semibold text-ink tabular-nums">
                        {formatTnd(Number(row.montant))}
                      </span>
                      <Button
                        variant="ghost"
                        onClick={() => onDeleteFlux(row.id)}
                        aria-label={t.finances.deleteBtn}
                      >
                        <Trash2 className="h-4 w-4 text-danger" strokeWidth={1.5} aria-hidden="true" />
                      </Button>
                    </div>
                  </li>
                ))}
              </ul>
            )
          ) : assets.length === 0 ? (
            <p className="text-sm text-muted">{t.finances.empty}</p>
          ) : (
            <ul className="divide-y divide-line">
              {assets.map((item) => (
                <li key={item.id} className="flex flex-wrap items-center justify-between gap-3 py-3">
                  <div className="space-y-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <Badge variant="gold">{item.type_actif}</Badge>
                      {item.precision_sous_type ? (
                        <Badge variant="neutral">{item.precision_sous_type}</Badge>
                      ) : null}
                      {item.date_acquisition ? (
                        <span className="font-mono text-xs text-muted tabular-nums">
                          {item.date_acquisition}
                        </span>
                      ) : null}
                    </div>
                    {item.poids_pur_grammes ? (
                      <p className="font-mono text-xs text-active tabular-nums">
                        {t.finances.pureGrams} : {item.poids_pur_grammes} g
                      </p>
                    ) : null}
                  </div>
                  <div className="flex items-center gap-3">
                    <span className="font-mono text-sm font-semibold text-ink tabular-nums">
                      {item.quantite_ou_poids
                        ? `${item.quantite_ou_poids} ${item.unite || "g"}`
                        : formatTnd(Number(item.valeur_monetaire || 0))}
                    </span>
                    <Button
                      variant="ghost"
                      onClick={() => onDeleteAsset(item.id)}
                      aria-label={t.finances.deleteBtn}
                    >
                      <Trash2 className="h-4 w-4 text-danger" strokeWidth={1.5} aria-hidden="true" />
                    </Button>
                  </div>
                </li>
              ))}
            </ul>
          )}
        </Card>
      </div>
    </div>
  );
}
