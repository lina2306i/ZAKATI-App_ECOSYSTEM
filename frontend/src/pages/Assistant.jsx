import { BookOpen, Calculator, MessageSquare, Send } from "lucide-react";
import { useState } from "react";
import { api } from "../api";
import Alert from "../components/ui/Alert";
import Badge from "../components/ui/Badge";
import Button from "../components/ui/Button";
import Card from "../components/ui/Card";
import { Input } from "../components/ui/Input";
import { useI18n } from "../i18n/I18nContext";

export default function Assistant() {
  const { t, formatMoney } = useI18n();
  const [question, setQuestion] = useState("");
  const [response, setResponse] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const submitQuestion = async (qText) => {
    const trimmed = qText.trim();
    if (!trimmed) return;
    setLoading(true);
    setError("");
    try {
      const res = await api.askAssistant(trimmed);
      setResponse(res);
    } catch (err) {
      setError(err.message || "Erreur.");
    } finally {
      setLoading(false);
    }
  };

  const onSubmit = (e) => {
    e.preventDefault();
    submitQuestion(question);
  };

  return (
    <div className="space-y-6">
      <Card className="border-s-4 border-s-gold">
        <div className="flex items-center gap-2">
          <MessageSquare className="h-5 w-5 text-gold-text" strokeWidth={1.5} aria-hidden="true" />
          <h1 className="text-2xl font-semibold text-primary sm:text-3xl">{t.assistant.title}</h1>
        </div>
        <p className="mt-1 text-sm text-muted">{t.assistant.subtitle}</p>
      </Card>

      <Card zellige>
        <form onSubmit={onSubmit} className="flex flex-col gap-3 sm:flex-row sm:items-end">
          <div className="flex-1">
            <Input
              name="question"
              placeholder={t.assistant.placeholder}
              minLength={3}
              required
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
            />
          </div>
          <Button type="submit" disabled={loading}>
            <Send className="h-4 w-4" strokeWidth={1.5} aria-hidden="true" />
            <span>{loading ? t.assistant.askingBtn : t.assistant.askBtn}</span>
          </Button>
        </form>

        <div className="mt-4 flex flex-wrap gap-2">
          {t.assistant.samples.map((sample) => (
            <button
              key={sample}
              type="button"
              onClick={() => {
                setQuestion(sample);
                submitQuestion(sample);
              }}
              className="min-h-[36px] rounded-z border border-line bg-cream px-3 py-1 text-xs text-ink transition-colors duration-z hover:border-primary hover:text-primary"
            >
              {sample}
            </button>
          ))}
        </div>
      </Card>

      {error ? <Alert variant="error">{error}</Alert> : null}

      {response ? (
        <div className="space-y-4">
          <Card>
            <div className="mb-3 flex items-center justify-between">
              <Badge variant={response.confidence === "sourced" ? "active" : "warn"}>
                {response.confidence}
              </Badge>
            </div>
            <p className="whitespace-pre-line text-sm leading-relaxed text-ink">
              {response.answer}
            </p>

            {response.calculation ? (
              <div className="mt-4 rounded-z border border-gold bg-cream p-4">
                <p className="flex items-center gap-2 text-xs font-semibold text-primary">
                  <Calculator className="h-4 w-4 text-gold-text" strokeWidth={1.5} aria-hidden="true" />
                  <span>{t.assistant.calcTitle}</span>
                </p>
                <p className="mt-1 font-mono text-xl font-semibold text-primary tabular-nums">
                  {formatMoney(
                    Number(response.calculation.montant_zakat_total),
                    response.calculation.currency || "TND"
                  )}
                </p>
              </div>
            ) : null}

            {Array.isArray(response.sources) && response.sources.length > 0 ? (
              <div className="mt-5 border-t border-line pt-4">
                <h2 className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-muted">
                  <BookOpen className="h-3.5 w-3.5 text-gold-text" strokeWidth={1.5} aria-hidden="true" />
                  <span>{t.assistant.sourcesTitle}</span>
                </h2>
                <ul className="mt-2 space-y-2">
                  {response.sources.map((src, idx) => (
                    <li
                      key={`${src.doc_id}-${idx}`}
                      className="rounded-z border border-line bg-cream p-2.5 text-xs"
                    >
                      <p className="font-semibold text-primary">
                        {src.title} — {src.section}
                      </p>
                      <p className="text-muted">{src.source}</p>
                    </li>
                  ))}
                </ul>
              </div>
            ) : null}

            <Alert variant="legal" className="mt-4">
              <p className="text-xs">{response.legal_disclaimer || t.brand.legal}</p>
            </Alert>
          </Card>
        </div>
      ) : null}
    </div>
  );
}
