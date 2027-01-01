import {
  AlertTriangle,
  CheckCircle2,
  FileText,
  ScanText,
  Trash2,
  Upload,
} from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "../api";
import { useAuth } from "../AuthContext";
import Alert from "../components/ui/Alert";
import Badge from "../components/ui/Badge";
import Button from "../components/ui/Button";
import Card from "../components/ui/Card";
import { Input, Select } from "../components/ui/Input";
import { useI18n } from "../i18n/I18nContext";

function docStatusVariant(status) {
  if (status === "validated") return "active";
  if (status === "needs_review") return "warn";
  return "neutral";
}

export default function Documents() {
  const { user } = useAuth();
  const { t } = useI18n();
  const [docs, setDocs] = useState([]);
  const [file, setFile] = useState(null);
  const [localPreviewUrl, setLocalPreviewUrl] = useState("");
  const [docPreviewUrl, setDocPreviewUrl] = useState("");
  const [activeDoc, setActiveDoc] = useState(null);
  const [duplicates, setDuplicates] = useState([]);
  const [currencyMismatch, setCurrencyMismatch] = useState(false);
  const [reviewForm, setReviewForm] = useState({
    type_flux: "depense",
    categorie: "autre",
    montant: "",
    date_operation: "",
    notes: "",
    est_deductible: false,
    detected_currency: "",
    currency_action: "keep_original",
    exchange_rate: "",
    rate_date: new Date().toISOString().slice(0, 10),
    rate_source: "",
    confirm_duplicate: false,
  });
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const amountInputRef = useRef(null);

  const userCurrency = (user?.devise_preferee || "TND").toUpperCase();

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

  useEffect(() => {
    if (!file || !file.type?.startsWith("image/")) {
      setLocalPreviewUrl("");
      return undefined;
    }
    const url = URL.createObjectURL(file);
    setLocalPreviewUrl(url);
    return () => URL.revokeObjectURL(url);
  }, [file]);

  useEffect(() => {
    let revoked = false;
    let objUrl = "";
    if (!activeDoc?.id) {
      setDocPreviewUrl("");
      return undefined;
    }
    const matching = docs.find((d) => d.id === activeDoc.id);
    if (!matching?.content_type?.startsWith("image/")) {
      setDocPreviewUrl("");
      return undefined;
    }
    api
      .fetchDocumentPreview(activeDoc.id)
      .then((blob) => {
        if (revoked) return;
        objUrl = URL.createObjectURL(blob);
        setDocPreviewUrl(objUrl);
      })
      .catch(() => {
        setDocPreviewUrl("");
      });
    return () => {
      revoked = true;
      if (objUrl) URL.revokeObjectURL(objUrl);
    };
  }, [activeDoc, docs]);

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
      const detCurr = (ex.detected_currency || "").toUpperCase();
      setActiveDoc(res);
      setDuplicates(res.potential_duplicates || []);
      setCurrencyMismatch(Boolean(res.currency_mismatch));
      setReviewForm({
        type_flux: ex.suggested_type_flux || "depense",
        categorie: ex.suggested_category || "autre",
        montant: ex.montant || "",
        date_operation: ex.date_operation || new Date().toISOString().slice(0, 10),
        notes: ex.commercant || "",
        est_deductible: false,
        detected_currency: detCurr,
        currency_action: "keep_original",
        exchange_rate: "",
        rate_date: new Date().toISOString().slice(0, 10),
        rate_source: "",
        confirm_duplicate: false,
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
      const payload = {
        type_flux: reviewForm.type_flux,
        categorie: reviewForm.categorie,
        montant: reviewForm.montant,
        date_operation: reviewForm.date_operation,
        notes: reviewForm.notes,
        est_deductible: reviewForm.est_deductible,
        detected_currency: reviewForm.detected_currency || null,
        currency_action: reviewForm.currency_action,
        exchange_rate:
          reviewForm.currency_action === "convert" && reviewForm.exchange_rate
            ? reviewForm.exchange_rate
            : null,
        rate_date:
          reviewForm.currency_action === "convert" && reviewForm.rate_date
            ? reviewForm.rate_date
            : null,
        rate_source:
          reviewForm.currency_action === "convert" && reviewForm.rate_source
            ? reviewForm.rate_source
            : null,
        confirm_duplicate: reviewForm.confirm_duplicate,
      };
      await api.validateDocumentImport(activeDoc.id, payload);
      setMessage(t.documents.importedMsg);
      setActiveDoc(null);
      setDuplicates([]);
      setCurrencyMismatch(false);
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
      if (activeDoc?.id === docId) {
        setActiveDoc(null);
        setDuplicates([]);
        setCurrencyMismatch(false);
      }
      await load();
    } catch (err) {
      setError(err.message);
    }
  };

  const conf = activeDoc?.extracted_data?.confidence || {};
  const missingFields = activeDoc?.extracted_data?.missing_fields || [];
  const isNeedsReview = activeDoc?.status === "needs_review";
  const isAmountValid = Number(reviewForm.montant) > 0;
  const needsDupConfirm = duplicates.length > 0 && !reviewForm.confirm_duplicate;
  const needsRateFields =
    currencyMismatch &&
    reviewForm.currency_action === "convert" &&
    (!reviewForm.exchange_rate || !reviewForm.rate_date || !reviewForm.rate_source.trim());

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

      <div className="grid gap-6 lg:grid-cols-12 lg:items-start">
        <div className="lg:col-span-5 lg:sticky lg:top-6">
          <Card className="space-y-5">
            <form onSubmit={onUpload} className="space-y-4">
              <label className="block space-y-1.5 text-sm font-medium text-ink">
                <span>{t.documents.uploadLabel}</span>
                <input
                  type="file"
                  accept=".pdf,.jpg,.jpeg,.png,application/pdf,image/jpeg,image/png"
                  onChange={(e) => setFile(e.target.files?.[0] || null)}
                  className="block min-h-[44px] w-full rounded-z border border-line bg-cream p-2 text-xs text-ink"
                />
              </label>

              {localPreviewUrl ? (
                <div className="rounded-z border border-line bg-cream p-2">
                  <p className="mb-1 text-xs text-muted">{t.documents.previewLabel}</p>
                  <img
                    src={localPreviewUrl}
                    alt={file?.name || t.documents.previewLabel}
                    className="max-h-40 w-full rounded-z object-contain"
                  />
                </div>
              ) : null}

              <Button type="submit" disabled={!file || loading} className="min-h-[44px] w-full">
                <Upload className="h-4 w-4" strokeWidth={1.5} aria-hidden="true" />
                <span>{t.documents.uploadBtn}</span>
              </Button>
            </form>

            <div className="border-t border-line pt-4">
              {docs.length === 0 ? (
                <p className="text-xs text-muted">{t.documents.empty}</p>
              ) : (
                <ul className="divide-y divide-line">
                  {docs.map((d) => (
                    <li
                      key={d.id}
                      className="flex flex-wrap items-center justify-between gap-2 py-2.5 text-xs"
                    >
                      <div className="min-w-0 flex-1 space-y-1">
                        <p className="truncate font-medium text-ink">{d.filename}</p>
                        <Badge variant={docStatusVariant(d.status)}>{d.status}</Badge>
                      </div>
                      <div className="flex gap-1.5">
                        <Button
                          variant="secondary"
                          onClick={() => onExtract(d.id)}
                          disabled={loading}
                          className="min-h-[44px]"
                        >
                          <ScanText className="h-3.5 w-3.5" strokeWidth={1.5} aria-hidden="true" />
                          <span>{t.documents.extractBtn}</span>
                        </Button>
                        <Button
                          variant="ghost"
                          onClick={() => onDelete(d.id)}
                          aria-label={t.documents.deleteBtn}
                          className="min-h-[44px] min-w-[44px]"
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
        </div>

        <Card zellige className="lg:col-span-7">
          <h2 className="mb-4 text-base font-semibold text-primary">{t.documents.reviewTitle}</h2>
          {activeDoc ? (
            <form onSubmit={onValidateImport} className="space-y-4">
              {docPreviewUrl ? (
                <div className="rounded-z border border-line bg-cream p-3">
                  <p className="mb-1.5 text-xs text-muted">{t.documents.previewLabel}</p>
                  <img
                    src={docPreviewUrl}
                    alt={t.documents.previewLabel}
                    className="max-h-48 w-full rounded-z object-contain"
                  />
                </div>
              ) : null}

              {isNeedsReview ? (
                <Alert variant="warn" title={t.documents.needsReviewTitle}>
                  <p className="text-xs">{t.documents.needsReviewDesc}</p>
                  <Button
                    type="button"
                    variant="secondary"
                    onClick={() => amountInputRef.current?.focus()}
                    className="mt-2 min-h-[44px]"
                  >
                    {t.documents.fixBeforeImportBtn}
                  </Button>
                </Alert>
              ) : null}

              {currencyMismatch ? (
                <Alert variant="warn" title={t.documents.currencyMismatchTitle}>
                  <p className="text-xs">
                    {t.documents.currencyMismatchDesc} ({reviewForm.detected_currency} ≠ {userCurrency})
                  </p>
                  <div className="mt-2 space-y-2 text-xs">
                    <label className="flex min-h-[44px] cursor-pointer items-center gap-2">
                      <input
                        type="radio"
                        name="currency_action"
                        checked={reviewForm.currency_action === "keep_original"}
                        onChange={() =>
                          setReviewForm((p) => ({ ...p, currency_action: "keep_original" }))
                        }
                        className="h-4 w-4 accent-primary"
                      />
                      <span>
                        {t.documents.keepOriginalLabel} ({reviewForm.detected_currency})
                      </span>
                    </label>
                    <label className="flex min-h-[44px] cursor-pointer items-center gap-2">
                      <input
                        type="radio"
                        name="currency_action"
                        checked={reviewForm.currency_action === "convert"}
                        onChange={() =>
                          setReviewForm((p) => ({ ...p, currency_action: "convert" }))
                        }
                        className="h-4 w-4 accent-primary"
                      />
                      <span>
                        {t.documents.convertLabel} ({reviewForm.detected_currency} → {userCurrency})
                      </span>
                    </label>
                    {reviewForm.currency_action === "convert" ? (
                      <div className="grid gap-2 pt-1 sm:grid-cols-3">
                        <Input
                          label={t.documents.rateLabel}
                          name="exchange_rate"
                          type="number"
                          step="0.000001"
                          min="0.000001"
                          required
                          value={reviewForm.exchange_rate}
                          onChange={(e) =>
                            setReviewForm((p) => ({ ...p, exchange_rate: e.target.value }))
                          }
                        />
                        <Input
                          label={t.documents.rateDateLabel}
                          name="rate_date"
                          type="date"
                          required
                          value={reviewForm.rate_date}
                          onChange={(e) =>
                            setReviewForm((p) => ({ ...p, rate_date: e.target.value }))
                          }
                        />
                        <Input
                          label={t.documents.rateSourceLabel}
                          name="rate_source"
                          placeholder="BCT / BCE"
                          required
                          value={reviewForm.rate_source}
                          onChange={(e) =>
                            setReviewForm((p) => ({ ...p, rate_source: e.target.value }))
                          }
                        />
                      </div>
                    ) : null}
                  </div>
                </Alert>
              ) : null}

              {duplicates.length > 0 ? (
                <Alert variant="warn">
                  <div className="space-y-2 text-xs">
                    <p className="flex items-center gap-1.5 font-medium">
                      <AlertTriangle className="h-4 w-4 shrink-0" strokeWidth={1.5} aria-hidden="true" />
                      <span>{t.documents.duplicateWarning}</span>
                    </p>
                    <label className="flex min-h-[44px] cursor-pointer items-center gap-2">
                      <input
                        type="checkbox"
                        checked={reviewForm.confirm_duplicate}
                        onChange={(e) =>
                          setReviewForm((p) => ({ ...p, confirm_duplicate: e.target.checked }))
                        }
                        className="h-4 w-4 accent-primary"
                      />
                      <span>{t.documents.confirmDuplicateLabel}</span>
                    </label>
                  </div>
                </Alert>
              ) : null}

              <div className="flex flex-wrap gap-2 text-xs">
                <Badge variant={missingFields.includes("montant") ? "warn" : "gold"}>
                  {t.finances.amount} · {t.documents.confidenceLabel}:{" "}
                  {Math.round((conf.montant || 0) * 100)}%
                </Badge>
                <Badge variant={missingFields.includes("date_operation") ? "warn" : "gold"}>
                  {t.finances.date} · {t.documents.confidenceLabel}:{" "}
                  {Math.round((conf.date_operation || 0) * 100)}%
                </Badge>
                <Badge variant={missingFields.includes("commercant") ? "warn" : "gold"}>
                  {t.documents.merchantLabel} · {t.documents.confidenceLabel}:{" "}
                  {Math.round((conf.commercant || 0) * 100)}%
                </Badge>
                {reviewForm.detected_currency ? (
                  <Badge variant={currencyMismatch ? "warn" : "active"}>
                    {t.documents.currencyLabel}: {reviewForm.detected_currency}
                  </Badge>
                ) : null}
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
                      : t.finances.options.incomes,
                  ).map(([val, label]) => (
                    <option key={val} value={val}>
                      {label}
                    </option>
                  ))}
                </Select>
              </div>

              <div className="grid gap-4 sm:grid-cols-2">
                <Input
                  ref={amountInputRef}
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
                  onChange={(e) =>
                    setReviewForm((p) => ({ ...p, date_operation: e.target.value }))
                  }
                />
              </div>

              <Input
                label={t.documents.merchantLabel}
                name="notes"
                value={reviewForm.notes}
                onChange={(e) => setReviewForm((p) => ({ ...p, notes: e.target.value }))}
              />

              <Button
                type="submit"
                disabled={loading || !isAmountValid || needsDupConfirm || needsRateFields}
                className="min-h-[44px] w-full"
              >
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
