import { Lock, ShieldCheck, ShieldOff } from "lucide-react";
import { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { api } from "../api";
import Alert from "../components/ui/Alert";
import Badge from "../components/ui/Badge";
import Button from "../components/ui/Button";
import Card from "../components/ui/Card";
import { useI18n } from "../i18n/I18nContext";

const REMINDER_TYPES = [
  "nisab_approaching",
  "hawl_due",
  "monthly_savings",
  "allocation_not_validated",
];

export default function OAuthConsent() {
  const [searchParams] = useSearchParams();
  const { t } = useI18n();
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [selectedTypes, setSelectedTypes] = useState(REMINDER_TYPES);

  const clientId = searchParams.get("client_id") || "";
  const clientName = searchParams.get("client_name") || "Claude";
  const redirectUri = searchParams.get("redirect_uri") || "";
  const codeChallenge = searchParams.get("code_challenge") || "";
  const codeChallengeMethod = searchParams.get("code_challenge_method") || "S256";
  const scope = searchParams.get("scope") || "zakati:read";
  const state = searchParams.get("state") || "";

  const isValid = Boolean(clientId && redirectUri && codeChallenge);

  useEffect(() => {
    let active = true;
    api
      .mcpChannelStatus()
      .then((res) => {
        if (active && Array.isArray(res?.default_reminder_types)) {
          setSelectedTypes(res.default_reminder_types);
        }
      })
      .catch(() => {
        /* Ignore if unavailable */
      });
    return () => {
      active = false;
    };
  }, []);

  const toggleType = (rtype) => {
    setSelectedTypes((prev) =>
      prev.includes(rtype) ? prev.filter((item) => item !== rtype) : [...prev, rtype],
    );
  };

  const handleDecision = async (approved) => {
    setError("");
    setLoading(true);
    try {
      const res = await api.oauthConsentDecision({
        client_id: clientId,
        redirect_uri: redirectUri,
        code_challenge: codeChallenge,
        code_challenge_method: codeChallengeMethod,
        scope,
        state,
        approved,
        allowed_reminder_types: selectedTypes,
      });
      if (res?.redirect_to) {
        window.location.assign(res.redirect_to);
      }
    } catch (err) {
      setError(err.message || t.mcp.consentError);
      setLoading(false);
    }
  };

  return (
    <div className="mx-auto max-w-xl space-y-6">
      <Card>
        <div className="space-y-5">
          <div className="flex items-start gap-3">
            <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-z border border-line bg-cream text-primary">
              <ShieldCheck className="h-5 w-5" strokeWidth={1.5} aria-hidden="true" />
            </div>
            <div className="space-y-1 text-start">
              <h1 className="text-xl font-semibold text-primary">{t.mcp.consentTitle}</h1>
              <p className="text-sm text-muted">{t.mcp.consentSubtitle}</p>
            </div>
          </div>

          {!isValid ? (
            <Alert variant="error">{t.mcp.missingParams}</Alert>
          ) : (
            <>
              <div className="rounded-z border border-line bg-cream p-4 space-y-2 text-start">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="text-xs font-medium text-muted">{t.mcp.clientLabel}</span>
                  <Badge variant="active">{clientName}</Badge>
                </div>
                <div className="pt-2 border-t border-line">
                  <p className="text-xs font-semibold text-primary">{t.mcp.scopeTitle}</p>
                  <p className="mt-1 text-sm text-ink">{t.mcp.scopeReadDesc}</p>
                </div>
              </div>

              <div className="rounded-z border border-line bg-surface p-4 space-y-2 text-start">
                <p className="text-xs font-semibold text-primary">
                  {t.notifications.claudeTypesSelectorTitle}
                </p>
                <div className="space-y-1.5">
                  {REMINDER_TYPES.map((rtype) => (
                    <label
                      key={rtype}
                      className="flex min-h-[44px] cursor-pointer items-center gap-3 rounded-z border border-line bg-cream px-3 py-2 text-xs text-ink"
                    >
                      <input
                        type="checkbox"
                        checked={selectedTypes.includes(rtype)}
                        onChange={() => toggleType(rtype)}
                        className="h-4 w-4 accent-primary"
                      />
                      <span>{t.notifications.types[rtype]}</span>
                    </label>
                  ))}
                </div>
              </div>

              <div className="rounded-z border border-line bg-surface p-4 space-y-2 text-start">
                <div className="flex items-center gap-2 text-xs font-semibold text-ink">
                  <Lock className="h-4 w-4 text-gold-text" strokeWidth={1.5} aria-hidden="true" />
                  <span>{t.mcp.notAccessibleTitle}</span>
                </div>
                <ul className="space-y-1.5 text-xs text-muted">
                  {t.mcp.notAccessibleItems.map((item) => (
                    <li key={item} className="flex items-start gap-2">
                      <ShieldOff
                        className="mt-0.5 h-3.5 w-3.5 shrink-0 text-danger"
                        strokeWidth={1.5}
                        aria-hidden="true"
                      />
                      <span>{item}</span>
                    </li>
                  ))}
                </ul>
              </div>

              {error ? <Alert variant="error">{error}</Alert> : null}

              <div className="flex flex-wrap gap-3 pt-1">
                <Button
                  type="button"
                  onClick={() => handleDecision(true)}
                  disabled={loading}
                  className="min-h-[44px] flex-1"
                >
                  {loading ? t.mcp.submitting : t.mcp.approveBtn}
                </Button>
                <Button
                  type="button"
                  variant="secondary"
                  onClick={() => handleDecision(false)}
                  disabled={loading}
                  className="min-h-[44px] flex-1"
                >
                  {t.mcp.denyBtn}
                </Button>
              </div>
            </>
          )}

          <p className="border-t border-line pt-3 text-xs text-muted text-start">
            {t.brand.legal}
          </p>
        </div>
      </Card>
    </div>
  );
}
