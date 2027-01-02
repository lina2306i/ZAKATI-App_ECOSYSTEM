import { AlertTriangle, Building2, Check, Download, Shield, Users, X } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { api } from "../api";
import Alert from "../components/ui/Alert";
import Badge from "../components/ui/Badge";
import Button from "../components/ui/Button";
import Card from "../components/ui/Card";
import { Input } from "../components/ui/Input";
import { useI18n } from "../i18n/I18nContext";

export default function Admin() {
  const { t, formatTnd } = useI18n();
  const [tab, setTab] = useState("users");
  const [users, setUsers] = useState([]);
  const [rules, setRules] = useState([]);
  const [dashboard, setDashboard] = useState(null);
  const [anomaliesData, setAnomaliesData] = useState({ anomalies: [], asnaf_priorities: [] });
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");

  const [instForm, setInstForm] = useState({
    nom_institution: "",
    email: "",
    password: "",
    pays_iso: "TN",
    agrement_ref: "",
  });

  const loadAll = useCallback(async () => {
    try {
      const [u, r, d, a] = await Promise.all([
        api.adminUsers(),
        api.adminRules(),
        api.adminDashboard(),
        api.adminAnomalies(),
      ]);
      setUsers(u);
      setRules(r);
      setDashboard(d);
      setAnomaliesData(a);
    } catch (err) {
      setError(err.message || "Accès administrateur requis.");
    }
  }, []);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  const toggleUser = async (u) => {
    setError("");
    try {
      await api.adminToggleUser(u.id, !u.is_active);
      await loadAll();
    } catch (err) {
      setError(err.message);
    }
  };

  const onCreateInstitution = async (e) => {
    e.preventDefault();
    setError("");
    setMessage("");
    try {
      await api.adminCreateInstitution(instForm);
      setInstForm({ nom_institution: "", email: "", password: "", pays_iso: "TN", agrement_ref: "" });
      setMessage("Compte institution créé.");
      await loadAll();
    } catch (err) {
      setError(err.message);
    }
  };

  const onReviewAnomaly = async (id, statut) => {
    setError("");
    try {
      await api.adminReviewAnomaly(id, statut);
      await loadAll();
    } catch (err) {
      setError(err.message);
    }
  };

  return (
    <div className="space-y-6">
      <Card className="border-s-4 border-s-gold">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <Shield className="h-5 w-5 text-gold-text" strokeWidth={1.5} aria-hidden="true" />
            <h1 className="text-2xl font-semibold text-primary sm:text-3xl">{t.admin.title}</h1>
          </div>
          <a
            href="http://localhost:3000"
            target="_blank"
            rel="noreferrer"
            className="inline-flex min-h-[44px] items-center rounded-z border border-primary bg-surface px-4 py-2 text-xs font-medium text-primary hover:bg-cream"
          >
            Metabase BI (localhost:3000)
          </a>
        </div>
        <p className="mt-1 text-sm text-muted">{t.admin.subtitle}</p>
      </Card>

      <div className="flex flex-wrap gap-2" role="tablist">
        {["users", "rules", "bi", "anomalies"].map((key) => (
          <Button
            key={key}
            role="tab"
            aria-selected={tab === key}
            variant={tab === key ? "primary" : "secondary"}
            onClick={() => setTab(key)}
          >
            {t.admin.tabs[key]}
          </Button>
        ))}
      </div>

      {message ? <Alert variant="success">{message}</Alert> : null}
      {error ? <Alert variant="error">{error}</Alert> : null}

      {tab === "users" ? (
        <div className="grid gap-6 lg:grid-cols-12">
          <Card className="lg:col-span-7">
            <div className="mb-3 flex items-center gap-2 text-sm font-semibold text-primary">
              <Users className="h-4 w-4 text-gold-text" strokeWidth={1.5} aria-hidden="true" />
              <span>{t.admin.tabs.users}</span>
            </div>
            <ul className="divide-y divide-line">
              {users.map((u) => (
                <li key={u.id} className="flex flex-wrap items-center justify-between gap-2 py-3 text-sm">
                  <div>
                    <p className="font-medium text-ink">
                      {u.nom} <span className="text-xs text-muted">({u.email})</span>
                    </p>
                    <div className="mt-1 flex gap-2">
                      <Badge variant="gold">{u.role}</Badge>
                      <Badge variant={u.is_active ? "active" : "warn"}>
                        {u.is_active ? "active" : "inactive"}
                      </Badge>
                    </div>
                  </div>
                  <Button variant="secondary" onClick={() => toggleUser(u)}>
                    {u.is_active ? t.admin.deactivate : t.admin.activate}
                  </Button>
                </li>
              ))}
            </ul>
          </Card>

          <Card className="lg:col-span-5">
            <div className="mb-4 flex items-center gap-2 text-sm font-semibold text-primary">
              <Building2 className="h-4 w-4 text-gold-text" strokeWidth={1.5} aria-hidden="true" />
              <span>{t.admin.createInstTitle}</span>
            </div>
            <form onSubmit={onCreateInstitution} className="space-y-3">
              <Input
                label={t.admin.instName}
                name="nom_institution"
                required
                value={instForm.nom_institution}
                onChange={(e) => setInstForm((p) => ({ ...p, nom_institution: e.target.value }))}
              />
              <Input
                label={t.auth.email}
                name="email"
                type="email"
                required
                value={instForm.email}
                onChange={(e) => setInstForm((p) => ({ ...p, email: e.target.value }))}
              />
              <Input
                label={t.auth.password}
                name="password"
                type="password"
                minLength={8}
                required
                value={instForm.password}
                onChange={(e) => setInstForm((p) => ({ ...p, password: e.target.value }))}
              />
              <Input
                label={t.admin.instRef}
                name="agrement_ref"
                value={instForm.agrement_ref}
                onChange={(e) => setInstForm((p) => ({ ...p, agrement_ref: e.target.value }))}
              />
              <Button type="submit" className="w-full">
                {t.admin.createInstBtn}
              </Button>
            </form>
          </Card>
        </div>
      ) : null}

      {tab === "rules" ? (
        <Card>
          <ul className="divide-y divide-line">
            {rules.map((r) => (
              <li key={r.file} className="flex flex-wrap items-center justify-between gap-3 py-3 text-sm">
                <div>
                  <p className="font-semibold text-primary">
                    {r.country_name_fr} ({r.country_code}) · {r.authority}
                  </p>
                  <p className="text-xs text-muted">
                    Nisab : <span className="font-mono tabular-nums">{r.nisab_cash} {r.currency}</span> · {r.last_updated}
                  </p>
                </div>
                <Badge variant={r.statut === "validé" ? "active" : "warn"}>{r.statut}</Badge>
              </li>
            ))}
          </ul>
        </Card>
      ) : null}

      {tab === "bi" && dashboard ? (
        <div className="space-y-4">
          <div className="grid gap-4 sm:grid-cols-3">
            <Card>
              <p className="text-xs text-muted">{t.admin.activeUsers}</p>
              <p className="mt-1 font-mono text-2xl font-semibold text-primary tabular-nums">
                {dashboard.active_users}
              </p>
            </Card>
            <Card>
              <p className="text-xs text-muted">{t.admin.totalCalcs}</p>
              <p className="mt-1 font-mono text-2xl font-semibold text-primary tabular-nums">
                {dashboard.total_calculations}
              </p>
            </Card>
            <Card>
              <p className="text-xs text-muted">{t.admin.totalZakat}</p>
              <p className="mt-1 font-mono text-2xl font-semibold text-primary tabular-nums">
                {formatTnd(Number(dashboard.total_zakat_calculated))}
              </p>
            </Card>
          </div>
          <Card>
            <div className="mb-3 flex items-center justify-between">
              <h2 className="text-sm font-semibold text-primary">{t.admin.tabs.bi}</h2>
              <Button variant="secondary" onClick={() => api.adminExportCsv()}>
                <Download className="h-4 w-4" strokeWidth={1.5} aria-hidden="true" />
                <span>{t.admin.exportCsv}</span>
              </Button>
            </div>
            <ul className="divide-y divide-line">
              {dashboard.asnaf_breakdown.map((row) => (
                <li key={row.asnaf_id} className="flex justify-between py-2 text-sm">
                  <span>{row.libelle_fr}</span>
                  <span className="font-mono tabular-nums">{formatTnd(Number(row.montant_total))}</span>
                </li>
              ))}
            </ul>
          </Card>
        </div>
      ) : null}

      {tab === "anomalies" ? (
        <div className="grid gap-6 lg:grid-cols-12">
          <Card className="lg:col-span-7">
            <h2 className="mb-3 flex items-center gap-2 text-sm font-semibold text-primary">
              <AlertTriangle className="h-4 w-4 text-warn" strokeWidth={1.5} aria-hidden="true" />
              <span>{t.admin.tabs.anomalies}</span>
            </h2>
            {anomaliesData.anomalies.length === 0 ? (
              <p className="text-sm text-muted">{t.admin.noAnomalies}</p>
            ) : (
              <ul className="divide-y divide-line">
                {anomaliesData.anomalies.map((al) => (
                  <li key={al.id} className="space-y-2 py-3 text-sm">
                    <div className="flex items-center justify-between">
                      <Badge variant="warn">{al.categorie_anomalie}</Badge>
                      <Badge variant={al.statut === "validated" ? "active" : "neutral"}>
                        {al.statut}
                      </Badge>
                    </div>
                    <p className="text-xs text-ink">{al.description}</p>
                    <div className="flex gap-2">
                      <Button variant="secondary" onClick={() => onReviewAnomaly(al.id, "validated")}>
                        <Check className="h-4 w-4" strokeWidth={1.5} aria-hidden="true" />
                        <span>{t.admin.validate}</span>
                      </Button>
                      <Button variant="danger" onClick={() => onReviewAnomaly(al.id, "rejected")}>
                        <X className="h-4 w-4" strokeWidth={1.5} aria-hidden="true" />
                        <span>{t.admin.reject}</span>
                      </Button>
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </Card>
          <Card className="lg:col-span-5">
            <h2 className="mb-3 text-sm font-semibold text-primary">{t.asnaf.title}</h2>
            <ul className="divide-y divide-line">
              {anomaliesData.asnaf_priorities.map((p) => (
                <li key={p.asnaf_id} className="flex justify-between py-2 text-xs">
                  <span>{p.libelle_fr}</span>
                  <span className="font-mono tabular-nums">{formatTnd(Number(p.montant_demande))}</span>
                </li>
              ))}
            </ul>
          </Card>
        </div>
      ) : null}
    </div>
  );
}
