import { CheckCircle2, FileText, ScanText, Trash2, Upload } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { api } from "../api";
import Alert from "../components/ui/Alert";
import Badge from "../components/ui/Badge";
import Button from "../components/ui/Button";
import Card from "../components/ui/Card";
import { Input, Select } from "../components/ui/Input";
import { useI18n } from "../i18n/I18nContext";

export default function Documents() {
  const { t } = useI18n();
  const [docs, setDocs] = useState([]);
  const [file, setFile] = useState(null);
  const [activeDoc, setActiveDoc] = useState(null);
  const [reviewForm, setReviewForm] = useState({
    type_flux: "depense",
    categorie: "autre",
    montant: "",
    date_operation: "",
    notes: "",
    est_deductible: false,
  });
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  const load = useCallback(async () => {
    try {
      setDocs(await api.listDocuments());
    } catch (err) {
      setError(err.message);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const onUpload = async (e) => {
    e.preventDefault();
    if (!file) return;
    setLoading(true);
    setError("");
    setMessage("");
    try {
      await api.uploadDocument(file);
      setFile(null);
      await load();
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const onExtract = async (docId) => {
    setLoading(true);
    setError("");
    setMessage("");
    try {
      const res = await api.extractDocument(docId);
      const ex = res.extracted_data || {};
      setActiveDoc(res);
      setReviewForm({
        type_flux: "depense",
        categorie: ex.suggested_category || "autre",
        montant: ex.montant || "",
        date_operation: ex.date_operation || new Date().toISOString().slice(0, 10),
        notes: ex.commercant || "",
        est_deductible: false,
      });
      await load();
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const onValidateImport = async (e) => {
    e.preventDefault();
    if (!activeDoc) return;
    setLoading(true);
    setError("");
    try {
      await api.validateDocumentImport(activeDoc.id, reviewForm);
      setMessage(t.documents.importedMsg);
      setActiveDoc(null);
      await load();
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const onDelete = async (docId) => {
    setError("");
    try {
      await api.deleteDocument(docId);
      if (activeDoc?.id === docId) setActiveDoc(null);
      await load();
    } catch (err) {
      setError(err.message);
    }
  };

  const conf = activeDoc?.extracted_data?.confidence || {};

  return (
    <div className="space-y-6">
      <Card className="border-s-4 border-s-gold">
        <div className="flex items-center gap-2">
          <FileText className="h-5 w-5 text-gold-text" strokeWidth={1.5} aria-hidden="true" />
          <h1 className="text-2xl font-semibold text-primary sm:text-3xl">{t.documents.title}</h1>
        </div>
        <p className="mt-1 text-sm text-muted">{t.documents.subtitle}</p>
      </Card>

      {message ? <Alert variant="success">{message}</Alert> : null}
      {error ? <Alert variant="error">{error}</Alert> : null}

      <div className="grid gap-6 lg:grid-cols-12">
        <Card className="lg:col-span-5">
          <form onSubmit={onUpload} className="space-y-4">
            <label className="block space-y-1.5 text-sm font-medium text-ink">
              <span>{t.documents.uploadLabel}</span>
              <input
                type="file"
                accept=".pdf,.jpg,.jpeg,.png,application/pdf,image/jpeg,image/png"
                onChange={(e) => setFile(e.target.files?.[0] || null)}
                className="block w-full rounded-z border border-line bg-cream p-2 text-xs text-ink"
              />
            </label>
            <Button type="submit" disabled={!file || loading} className="w-full">
              <Upload className="h-4 w-4" strokeWidth={1.5} aria-hidden="true" />
              <span>{t.documents.uploadBtn}</span>
            </Button>
          </form>

          <div className="mt-6 border-t border-line pt-4">
            {docs.length === 0 ? (
              <p className="text-xs text-muted">{t.documents.empty}</p>
            ) : (
              <ul className="divide-y divide-line">
                {docs.map((d) => (
                  <li key={d.id} className="flex flex-wrap items-center justify-between gap-2 py-2.5 text-xs">
                    <div className="min-w-0">
                      <p className="truncate font-medium text-ink">{d.filename}</p>
                      <Badge variant={d.status === "validated" ? "active" : "neutral"}>
                        {d.status}
                      </Badge>
                    </div>
                    <div className="flex gap-1.5">
                      <Button variant="secondary" onClick={() => onExtract(d.id)} disabled={loading}>
                        <ScanText className="h-3.5 w-3.5" strokeWidth={1.5} aria-hidden="true" />
                        <span>{t.documents.extractBtn}</span>
                      </Button>
                      <Button
                        variant="ghost"
                        onClick={() => onDelete(d.id)}
                        aria-label={t.documents.deleteBtn}
                      >
                        <Trash2 className="h-4 w-4 text-danger" strokeWidth={1.5} aria-hidden="true" />
                      </Button>
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </Card>

        <Card zellige className="lg:col-span-7">
          <h2 className="mb-4 text-base font-semibold text-primary">{t.documents.reviewTitle}</h2>
          {activeDoc ? (
            <form onSubmit={onValidateImport} className="space-y-4">
              <div className="flex flex-wrap gap-2 text-xs">
                <Badge variant="gold">
                  {t.finances.amount} · {t.documents.confidenceLabel}: {Math.round((conf.montant || 0) * 100)}%
                </Badge>
                <Badge variant="gold">
                  {t.finances.date} · {t.documents.confidenceLabel}: {Math.round((conf.date_operation || 0) * 100)}%
                </Badge>
                <Badge variant="gold">
                  {t.documents.merchantLabel} · {t.documents.confidenceLabel}: {Math.round((conf.commercant || 0) * 100)}%
                </Badge>
              </div>

              <div className="grid gap-4 sm:grid-cols-2">
                <Select
                  label={t.documents.typeLabel}
                  name="type_flux"
                  value={reviewForm.type_flux}
                  onChange={(e) => setReviewForm((p) => ({ ...p, type_flux: e.target.value }))}
                >
                  <option value="depense">{t.documents.typeExpense}</option>
                  <option value="revenu">{t.documents.typeIncome}</option>
                </Select>

                <Select
                  label={t.finances.category}
                  name="categorie"
                  value={reviewForm.categorie}
                  onChange={(e) => setReviewForm((p) => ({ ...p, categorie: e.target.value }))}
                >
                  {Object.entries(
                    reviewForm.type_flux === "depense"
                      ? t.finances.options.expenses
                      : t.finances.options.incomes
                  ).map(([val, label]) => (
                    <option key={val} value={val}>
                      {label}
                    </option>
                  ))}
                </Select>
              </div>

              <div className="grid gap-4 sm:grid-cols-2">
                <Input
                  label={t.finances.amount}
                  name="montant"
                  type="number"
                  step="0.001"
                  min="0.001"
                  required
                  value={reviewForm.montant}
                  onChange={(e) => setReviewForm((p) => ({ ...p, montant: e.target.value }))}
                />
                <Input
                  label={t.finances.date}
                  name="date_operation"
                  type="date"
                  required
                  value={reviewForm.date_operation}
                  onChange={(e) => setReviewForm((p) => ({ ...p, date_operation: e.target.value }))}
                />
              </div>

              <Input
                label={t.documents.merchantLabel}
                name="notes"
                value={reviewForm.notes}
                onChange={(e) => setReviewForm((p) => ({ ...p, notes: e.target.value }))}
              />

              <Button type="submit" disabled={loading} className="w-full">
                <CheckCircle2 className="h-4 w-4" strokeWidth={1.5} aria-hidden="true" />
                <span>{t.documents.validateBtn}</span>
              </Button>
            </form>
          ) : (
            <p className="text-sm text-muted">{t.documents.subtitle}</p>
          )}
        </Card>
      </div>
    </div>
  );
}
