import {
  Bell,
  Bot,
  ChevronDown,
  ChevronUp,
  Copy,
  Mail,
  MessageCircle,
  Play,
  RefreshCw,
  Send,
} from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "../api";
import Alert from "../components/ui/Alert";
import Badge from "../components/ui/Badge";
import Button from "../components/ui/Button";
import Card from "../components/ui/Card";
import { Input } from "../components/ui/Input";
import { useI18n } from "../i18n/I18nContext";

const REMINDER_TYPES = [
  "nisab_approaching",
  "hawl_due",
  "monthly_savings",
  "allocation_not_validated",
];
const CHANNELS = ["email", "telegram", "whatsapp"];

function outboxBadgeVariant(status) {
  if (status === "sent") return "active";
  if (status === "failed") return "warn";
  return "neutral";
}

export default function Notifications() {
  const { lang, t } = useI18n();
  const [data, setData] = useState(null);
  const [matrix, setMatrix] = useState({});
  const [outbox, setOutbox] = useState([]);
  const [tgCode, setTgCode] = useState(null);
  const [waitingTelegram, setWaitingTelegram] = useState(false);
  const [waPhone, setWaPhone] = useState("");
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const pollRef = useRef(null);

  const [mcpData, setMcpData] = useState(null);
  const [mcpUnavailable, setMcpUnavailable] = useState(false);
  const [mcpConsentChecked, setMcpConsentChecked] = useState(false);
  const [mcpPreTypes, setMcpPreTypes] = useState(REMINDER_TYPES);
  const [grantTypesMap, setGrantTypesMap] = useState({});
  const [mcpGuideOpen, setMcpGuideOpen] = useState(false);
  const [waitingClaude, setWaitingClaude] = useState(false);
  const [confirmRevokeClaude, setConfirmRevokeClaude] = useState(false);
  const [confirmRevokeGrantId, setConfirmRevokeGrantId] = useState(null);
  const claudePollRef = useRef(null);

  const load = useCallback(async () => {
    try {
      const [prefsData, outboxList] = await Promise.all([
        api.notificationPreferences(),
        api.notificationOutbox(),
      ]);
      setData(prefsData);
      const map = {};
      for (const p of prefsData.preferences || []) {
        map[`${p.reminder_type}:${p.channel}`] = p.enabled;
      }
      setMatrix(map);
      setOutbox(outboxList);
      try {
        const mcpStatus = await api.mcpChannelStatus();
        setMcpData(mcpStatus);
        setMcpUnavailable(!mcpStatus?.mcp_enabled_on_server);
        if (Array.isArray(mcpStatus?.default_reminder_types)) {
          setMcpPreTypes(mcpStatus.default_reminder_types);
        }
        const gMap = {};
        for (const g of mcpStatus?.grants || []) {
          gMap[g.id] = g.allowed_reminder_types || REMINDER_TYPES;
        }
        setGrantTypesMap(gMap);
      } catch {
        setMcpUnavailable(true);
        setMcpData(null);
      }
      return prefsData;
    } catch (err) {
      setError(err.message);
      return null;
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  useEffect(() => {
    if (!waitingTelegram) {
      if (pollRef.current) {
        clearInterval(pollRef.current);
        pollRef.current = null;
      }
      return undefined;
    }
    pollRef.current = setInterval(async () => {
      const prefs = await load();
      if (prefs?.channels?.telegram?.consented) {
        setWaitingTelegram(false);
        setTgCode(null);
        setMessage(t.notifications.telegramLinkedMsg);
      }
    }, 4000);
    return () => {
      if (pollRef.current) clearInterval(pollRef.current);
    };
  }, [waitingTelegram, load, t.notifications.telegramLinkedMsg]);

  useEffect(() => {
    if (!waitingClaude) {
      if (claudePollRef.current) {
        clearInterval(claudePollRef.current);
        claudePollRef.current = null;
      }
      return undefined;
    }
    claudePollRef.current = setInterval(async () => {
      try {
        const mcpStatus = await api.mcpChannelStatus();
        setMcpData(mcpStatus);
        if (mcpStatus?.channel_enabled) {
          setWaitingClaude(false);
          await load();
        }
      } catch {
        /* ignore transient */
      }
    }, 4000);
    return () => {
      if (claudePollRef.current) clearInterval(claudePollRef.current);
    };
  }, [waitingClaude, load]);

  const toggleMcpPreType = (rtype) => {
    setMcpPreTypes((prev) =>
      prev.includes(rtype) ? prev.filter((item) => item !== rtype) : [...prev, rtype],
    );
  };

  const toggleGrantType = (grantId, rtype) => {
    setGrantTypesMap((prev) => {
      const current = prev[grantId] || [];
      const next = current.includes(rtype)
        ? current.filter((item) => item !== rtype)
        : [...current, rtype];
      return { ...prev, [grantId]: next };
    });
  };

  const onActivateClaude = async () => {
    setError("");
    setMessage("");
    setLoading(true);
    try {
      await api.saveMcpPreconsent({
        consentement_explicite: mcpConsentChecked,
        allowed_reminder_types: mcpPreTypes,
      });
      setMessage(t.notifications.claudeSavedConsentMsg);
      setMcpGuideOpen(true);
      setWaitingClaude(true);
      await load();
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const onSaveGrantTypes = async (grantId) => {
    setError("");
    setMessage("");
    setLoading(true);
    try {
      await api.updateMcpGrantReminderTypes(grantId, grantTypesMap[grantId] || []);
      setMessage(t.notifications.claudeSavedTypesMsg);
      await load();
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const onRevokeClaudeChannel = async () => {
    setError("");
    setMessage("");
    setLoading(true);
    try {
      await api.revokeMcpChannel();
      setConfirmRevokeClaude(false);
      setWaitingClaude(false);
      setMcpConsentChecked(false);
      setMessage(t.notifications.claudeRevokedMsg);
      await load();
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const onRevokeSingleGrant = async (grantId) => {
    setError("");
    setMessage("");
    setLoading(true);
    try {
      await api.revokeMcpGrant(grantId);
      setConfirmRevokeGrantId(null);
      setMessage(t.mcp.revokedMsg);
      await load();
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const onCopyConnectorUrl = async () => {
    if (!mcpData?.connector_url) return;
    try {
      await navigator.clipboard.writeText(mcpData.connector_url);
      setMessage(t.notifications.claudeCopiedMsg);
    } catch {
      setMessage(mcpData.connector_url);
    }
  };

  const togglePref = (rtype, ch) => {
    const key = `${rtype}:${ch}`;
    setMatrix((prev) => ({ ...prev, [key]: !prev[key] }));
  };

  const onSavePrefs = async () => {
    setLoading(true);
    setError("");
    setMessage("");
    try {
      const preferences = [];
      for (const rtype of REMINDER_TYPES) {
        for (const ch of CHANNELS) {
          preferences.push({
            reminder_type: rtype,
            channel: ch,
            enabled: Boolean(matrix[`${rtype}:${ch}`]),
          });
        }
      }
      await api.updateNotificationPreferences(preferences);
      setMessage(t.notifications.savedPrefsMsg);
      await load();
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const onConsentEmail = async () => {
    setError("");
    try {
      await api.consentChannel("email", { consentement_explicite: true });
      await load();
    } catch (err) {
      setError(err.message);
    }
  };

  const onConsentWhatsapp = async (e) => {
    e.preventDefault();
    setError("");
    try {
      await api.consentChannel("whatsapp", {
        destination: waPhone,
        consentement_explicite: true,
      });
      setWaPhone("");
      await load();
    } catch (err) {
      setError(err.message);
    }
  };

  const onRevoke = async (ch) => {
    setError("");
    try {
      await api.revokeChannel(ch);
      if (ch === "telegram") {
        setWaitingTelegram(false);
        setTgCode(null);
      }
      await load();
    } catch (err) {
      setError(err.message);
    }
  };

  const onGenerateTgCode = async () => {
    setError("");
    setMessage("");
    try {
      const code = await api.createTelegramLinkCode();
      setTgCode(code);
      setWaitingTelegram(true);
    } catch (err) {
      setError(err.message);
    }
  };

  const onRunOnce = async () => {
    setLoading(true);
    setError("");
    setMessage("");
    try {
      const res = await api.runRemindersOnce(lang);
      if (res.dispatched_count === 0) {
        setMessage(`${res.dispatched_count} · ${t.notifications.runOnceZeroNote}`);
      } else {
        setMessage(`${res.dispatched_count} notification(s) · lang=${res.lang || lang}`);
      }
      await load();
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const channels = data?.channels || {};
  const waMode = data?.whatsapp_mode || "simulated";
  const tgMode = data?.telegram_mode || "polling";

  return (
    <div className="space-y-6" dir={lang === "ar" ? "rtl" : "ltr"}>
      <Card className="border-s-4 border-s-gold">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <div className="flex items-center gap-2">
              <Bell className="h-5 w-5 text-gold-text" strokeWidth={1.5} aria-hidden="true" />
              <h1 className="text-2xl font-semibold text-primary sm:text-3xl">
                {t.notifications.title}
              </h1>
            </div>
            <p className="mt-1 text-sm text-muted">{t.notifications.subtitle}</p>
          </div>
          <div className="flex flex-wrap gap-2">
            <Button variant="ghost" onClick={() => load()} disabled={loading}>
              <RefreshCw className="h-4 w-4" strokeWidth={1.5} aria-hidden="true" />
              <span>{t.notifications.refreshBtn}</span>
            </Button>
            <Button variant="secondary" onClick={onRunOnce} disabled={loading}>
              <Play className="h-4 w-4" strokeWidth={1.5} aria-hidden="true" />
              <span>{t.notifications.runOnceBtn}</span>
            </Button>
          </div>
        </div>
      </Card>

      {message ? <Alert variant="success">{message}</Alert> : null}
      {error ? <Alert variant="error">{error}</Alert> : null}

      <div className="grid gap-6 md:grid-cols-2 xl:grid-cols-4">
        <Card>
          <div className="flex items-center justify-between gap-2">
            <span className="flex items-center gap-2 font-semibold text-primary">
              <Mail className="h-4 w-4 text-gold-text" strokeWidth={1.5} aria-hidden="true" />
              <span>{t.notifications.emailLabel}</span>
            </span>
            <Badge variant={channels.email?.consented ? "active" : "neutral"}>
              {channels.email?.consented ? t.notifications.consented : t.notifications.notConsented}
            </Badge>
          </div>
          <div className="mt-4">
            {channels.email?.consented ? (
              <Button variant="danger" onClick={() => onRevoke("email")} className="w-full">
                {t.notifications.revokeBtn}
              </Button>
            ) : (
              <Button onClick={onConsentEmail} className="w-full">
                {t.notifications.consentEmailBtn}
              </Button>
            )}
          </div>
        </Card>

        <Card>
          <div className="flex items-center justify-between gap-2">
            <span className="flex items-center gap-2 font-semibold text-primary">
              <Send className="h-4 w-4 text-gold-text" strokeWidth={1.5} aria-hidden="true" />
              <span>{t.notifications.telegramLabel}</span>
            </span>
            <Badge variant={channels.telegram?.consented ? "active" : "neutral"}>
              {channels.telegram?.consented ? t.notifications.consented : t.notifications.notConsented}
            </Badge>
          </div>
          <p className="mt-2 text-xs text-muted">
            {t.notifications.telegramModeLabel} :{" "}
            <code className="font-mono text-ink">{tgMode}</code>
            {data?.telegram_bot_username ? (
              <>
                {" "}
                · @{data.telegram_bot_username}
              </>
            ) : null}
          </p>
          <div className="mt-4 space-y-3">
            {channels.telegram?.consented ? (
              <Button variant="danger" onClick={() => onRevoke("telegram")} className="w-full">
                {t.notifications.revokeBtn}
              </Button>
            ) : (
              <Button variant="secondary" onClick={onGenerateTgCode} className="w-full">
                {t.notifications.telegramCodeBtn}
              </Button>
            )}
            {tgCode ? (
              <Alert variant="info">
                <p className="text-xs">{t.notifications.telegramInstruction}</p>
                <p className="mt-1 font-mono text-xs font-semibold text-primary">{tgCode.command}</p>
                {waitingTelegram ? (
                  <p className="mt-2 text-xs text-muted">{t.notifications.telegramWaiting}</p>
                ) : null}
              </Alert>
            ) : null}
          </div>
        </Card>

        <Card>
          <div className="flex items-center justify-between gap-2">
            <span className="flex items-center gap-2 font-semibold text-primary">
              <MessageCircle className="h-4 w-4 text-gold-text" strokeWidth={1.5} aria-hidden="true" />
              <span>{t.notifications.whatsappLabel}</span>
            </span>
            <Badge variant={channels.whatsapp?.consented ? "active" : "neutral"}>
              {channels.whatsapp?.consented ? t.notifications.consented : t.notifications.notConsented}
            </Badge>
          </div>
          <p className="mt-2 text-xs text-muted">
            {t.notifications.whatsappModeLabel} :{" "}
            <code className="font-mono text-ink">{waMode}</code>
          </p>
          <div className="mt-3">
            {channels.whatsapp?.consented ? (
              <Button variant="danger" onClick={() => onRevoke("whatsapp")} className="w-full">
                {t.notifications.revokeBtn}
              </Button>
            ) : (
              <form onSubmit={onConsentWhatsapp} className="space-y-2">
                <Input
                  label={t.notifications.whatsappPhoneLabel}
                  name="wa_phone"
                  required
                  placeholder="+216..."
                  value={waPhone}
                  onChange={(e) => setWaPhone(e.target.value)}
                />
                <Button type="submit" className="w-full">
                  {t.notifications.consentWhatsappBtn}
                </Button>
              </form>
            )}
          </div>
        </Card>

        <Card className={mcpUnavailable ? "bg-cream opacity-75" : ""}>
          <div className="flex items-center justify-between gap-2">
            <span className="flex items-center gap-2 font-semibold text-primary">
              <Bot className="h-4 w-4 text-gold-text" strokeWidth={1.5} aria-hidden="true" />
              <span>{t.notifications.claudeLabel}</span>
            </span>
            <Badge
              variant={
                mcpUnavailable
                  ? "neutral"
                  : mcpData?.channel_enabled
                    ? "active"
                    : mcpData?.pre_consented_at
                      ? "warn"
                      : "neutral"
              }
            >
              {mcpUnavailable
                ? t.notifications.claudeUnavailable
                : mcpData?.channel_enabled
                  ? t.notifications.consented
                  : mcpData?.pre_consented_at
                    ? t.notifications.claudePending
                    : t.notifications.notConsented}
            </Badge>
          </div>
          <p className="mt-2 text-xs text-muted">{t.notifications.claudeConsultativeNote}</p>

          {mcpUnavailable ? (
            <p className="mt-3 text-xs text-muted">{t.notifications.claudeUnavailableDesc}</p>
          ) : (
            <div className="mt-3 space-y-3">
              {!mcpData?.channel_enabled ? (
                <div className="space-y-2.5">
                  <label className="flex min-h-[44px] cursor-pointer items-start gap-2 rounded-z border border-line bg-cream p-2.5 text-xs text-ink">
                    <input
                      type="checkbox"
                      checked={mcpConsentChecked || Boolean(mcpData?.pre_consented_at)}
                      onChange={(e) => setMcpConsentChecked(e.target.checked)}
                      className="mt-0.5 h-4 w-4 shrink-0 accent-primary"
                    />
                    <span>{t.notifications.claudeConsentText}</span>
                  </label>
                  <div className="space-y-1">
                    <p className="text-xs font-medium text-muted">
                      {t.notifications.claudeTypesSelectorTitle}
                    </p>
                    {REMINDER_TYPES.map((rtype) => (
                      <label
                        key={rtype}
                        className="flex min-h-[44px] cursor-pointer items-center gap-2 text-xs text-ink"
                      >
                        <input
                          type="checkbox"
                          checked={mcpPreTypes.includes(rtype)}
                          onChange={() => toggleMcpPreType(rtype)}
                          className="h-4 w-4 accent-primary"
                        />
                        <span>{t.notifications.types[rtype]}</span>
                      </label>
                    ))}
                  </div>
                  <Button
                    type="button"
                    onClick={onActivateClaude}
                    disabled={loading || (!mcpConsentChecked && !mcpData?.pre_consented_at)}
                    className="min-h-[44px] w-full"
                  >
                    {t.notifications.claudeActivateBtn}
                  </Button>
                </div>
              ) : (
                <div className="space-y-2">
                  {!confirmRevokeClaude ? (
                    <Button
                      variant="danger"
                      onClick={() => setConfirmRevokeClaude(true)}
                      className="min-h-[44px] w-full"
                    >
                      {t.notifications.claudeRevokeAllBtn}
                    </Button>
                  ) : (
                    <Alert variant="error" title={t.notifications.claudeRevokeAllConfirm}>
                      <div className="mt-2 flex flex-wrap gap-2">
                        <Button
                          variant="danger"
                          onClick={onRevokeClaudeChannel}
                          disabled={loading}
                          className="min-h-[44px]"
                        >
                          {t.notifications.revokeBtn}
                        </Button>
                        <Button
                          variant="secondary"
                          onClick={() => setConfirmRevokeClaude(false)}
                          disabled={loading}
                          className="min-h-[44px]"
                        >
                          {t.mcp.cancelBtn}
                        </Button>
                      </div>
                    </Alert>
                  )}
                </div>
              )}
            </div>
          )}
        </Card>
      </div>

      {!mcpUnavailable ? (
        <Card>
          <div className="space-y-4">
            <button
              type="button"
              onClick={() => setMcpGuideOpen((prev) => !prev)}
              aria-expanded={mcpGuideOpen}
              className="flex min-h-[44px] w-full items-center justify-between gap-3 text-start"
            >
              <span className="flex items-center gap-2 text-base font-semibold text-primary">
                <Bot className="h-4 w-4 text-gold-text" strokeWidth={1.5} aria-hidden="true" />
                <span>{t.notifications.claudeGuideTitle}</span>
              </span>
              {mcpGuideOpen ? (
                <ChevronUp className="h-4 w-4 text-muted" strokeWidth={1.5} aria-hidden="true" />
              ) : (
                <ChevronDown className="h-4 w-4 text-muted" strokeWidth={1.5} aria-hidden="true" />
              )}
            </button>

            {mcpData?.connector_url ? (
              <div className="flex flex-wrap items-center justify-between gap-2 rounded-z border border-line bg-cream p-3">
                <div className="min-w-0 flex-1">
                  <p className="text-xs text-muted">{t.notifications.claudeConnectorUrlLabel}</p>
                  <p className="truncate font-mono text-xs text-ink">{mcpData.connector_url}</p>
                </div>
                <Button
                  type="button"
                  variant="secondary"
                  onClick={onCopyConnectorUrl}
                  className="min-h-[44px]"
                >
                  <Copy className="h-4 w-4" strokeWidth={1.5} aria-hidden="true" />
                  <span>{t.notifications.claudeCopyBtn}</span>
                </Button>
              </div>
            ) : null}

            {mcpGuideOpen ? (
              <div className="space-y-4 border-t border-line pt-4 text-sm">
                <ol className="list-decimal space-y-2 ps-5 text-xs text-ink">
                  {t.notifications.claudeGuideSteps.map((step) => (
                    <li key={step}>{step}</li>
                  ))}
                </ol>

                <div className="grid gap-3 sm:grid-cols-2">
                  <div className="rounded-z border border-dashed border-line bg-cream p-4 text-center text-xs text-muted">
                    {t.notifications.claudeGuideScreenshotsTitle} · 1/2
                  </div>
                  <div className="rounded-z border border-dashed border-line bg-cream p-4 text-center text-xs text-muted">
                    {t.notifications.claudeGuideScreenshotsTitle} · 2/2
                  </div>
                </div>

                <div className="space-y-2">
                  <Alert variant="info">{t.notifications.claudeGuideFreeNote}</Alert>
                  <Alert variant="info">{t.notifications.claudeGuideTunnelNote}</Alert>
                  <Alert variant="info">{t.notifications.claudeGuideRevokeNote}</Alert>
                  <Alert variant="warn">{t.notifications.claudeGuideWarning}</Alert>
                </div>
              </div>
            ) : null}

            {(mcpData?.grants || []).length > 0 ? (
              <div className="space-y-3 border-t border-line pt-4">
                <h3 className="text-sm font-semibold text-primary">{t.mcp.grantsTitle}</h3>
                <ul className="space-y-3">
                  {mcpData.grants.map((g) => {
                    const locale = lang === "ar" ? "ar-TN" : lang === "en" ? "en-GB" : "fr-TN";
                    const consented = g.consented_at
                      ? new Date(g.consented_at).toLocaleDateString(locale)
                      : "—";
                    const lastUsed = g.last_used_at
                      ? new Date(g.last_used_at).toLocaleString(locale)
                      : t.mcp.neverUsed;
                    const selected = grantTypesMap[g.id] || [];
                    return (
                      <li
                        key={g.id}
                        className="space-y-3 rounded-z border border-line bg-cream p-4 text-xs"
                      >
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <span className="font-semibold text-ink">{g.client_name}</span>
                          <Badge variant="active">{t.mcp.statusActive}</Badge>
                        </div>
                        <dl className="grid gap-2 sm:grid-cols-2">
                          <div>
                            <dt className="text-muted">{t.mcp.consentedAt}</dt>
                            <dd className="font-mono text-ink tabular-nums">{consented}</dd>
                          </div>
                          <div>
                            <dt className="text-muted">{t.mcp.lastUsedAt}</dt>
                            <dd className="font-mono text-ink tabular-nums">{lastUsed}</dd>
                          </div>
                        </dl>
                        <div className="space-y-1.5 border-t border-line pt-2">
                          <p className="font-medium text-primary">
                            {t.notifications.claudeTypesSelectorTitle}
                          </p>
                          <div className="grid gap-1 sm:grid-cols-2">
                            {REMINDER_TYPES.map((rtype) => (
                              <label
                                key={rtype}
                                className="flex min-h-[44px] cursor-pointer items-center gap-2 text-ink"
                              >
                                <input
                                  type="checkbox"
                                  checked={selected.includes(rtype)}
                                  onChange={() => toggleGrantType(g.id, rtype)}
                                  className="h-4 w-4 accent-primary"
                                />
                                <span>{t.notifications.types[rtype]}</span>
                              </label>
                            ))}
                          </div>
                        </div>
                        <div className="flex flex-wrap gap-2">
                          <Button
                            type="button"
                            onClick={() => onSaveGrantTypes(g.id)}
                            disabled={loading}
                            className="min-h-[44px]"
                          >
                            {t.notifications.claudeSaveTypesBtn}
                          </Button>
                          {confirmRevokeGrantId === g.id ? (
                            <>
                              <Button
                                variant="danger"
                                onClick={() => onRevokeSingleGrant(g.id)}
                                disabled={loading}
                                className="min-h-[44px]"
                              >
                                {t.mcp.revokeBtn}
                              </Button>
                              <Button
                                variant="secondary"
                                onClick={() => setConfirmRevokeGrantId(null)}
                                disabled={loading}
                                className="min-h-[44px]"
                              >
                                {t.mcp.cancelBtn}
                              </Button>
                            </>
                          ) : (
                            <Button
                              variant="danger"
                              onClick={() => setConfirmRevokeGrantId(g.id)}
                              className="min-h-[44px]"
                            >
                              {t.mcp.revokeBtn}
                            </Button>
                          )}
                        </div>
                      </li>
                    );
                  })}
                </ul>
              </div>
            ) : null}
          </div>
        </Card>
      ) : null}

      <Card zellige>
        <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
          <h2 className="text-base font-semibold text-primary">{t.notifications.matrixTitle}</h2>
          <Button onClick={onSavePrefs} disabled={loading}>
            {t.notifications.savePrefsBtn}
          </Button>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-start text-sm">
            <thead>
              <tr className="border-b border-line text-xs text-muted">
                <th className="py-2 text-start">{t.notifications.matrixTitle}</th>
                <th className="py-2 text-center">{t.notifications.emailLabel}</th>
                <th className="py-2 text-center">{t.notifications.telegramLabel}</th>
                <th className="py-2 text-center">{t.notifications.whatsappLabel}</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-line">
              {REMINDER_TYPES.map((rtype) => (
                <tr key={rtype}>
                  <td className="py-3 font-medium text-ink">{t.notifications.types[rtype]}</td>
                  {CHANNELS.map((ch) => (
                    <td key={ch} className="py-3 text-center">
                      <input
                        type="checkbox"
                        aria-label={`${t.notifications.types[rtype]} - ${ch}`}
                        checked={Boolean(matrix[`${rtype}:${ch}`])}
                        onChange={() => togglePref(rtype, ch)}
                        className="h-5 w-5 min-h-[44px] min-w-[44px] accent-primary"
                      />
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>

      <Card>
        <h2 className="mb-3 text-base font-semibold text-primary">{t.notifications.outboxTitle}</h2>
        {outbox.length === 0 ? (
          <p className="text-xs text-muted">{t.notifications.emptyOutbox}</p>
        ) : (
          <ul className="divide-y divide-line">
            {outbox.map((item) => (
              <li
                key={item.id}
                className="flex flex-wrap items-center justify-between gap-2 py-2.5 text-xs"
              >
                <div className="min-w-0 flex-1">
                  <p className="font-medium text-ink">{item.subject}</p>
                  <p className="text-muted">
                    {item.channel} · {item.reminder_type} · {item.lang || "fr"}
                  </p>
                  {item.status === "failed" && item.last_error ? (
                    <p className="mt-1 text-warn">
                      {t.notifications.outboxError}: {item.last_error}
                    </p>
                  ) : null}
                </div>
                <Badge variant={outboxBadgeVariant(item.status)}>{item.status}</Badge>
              </li>
            ))}
          </ul>
        )}
      </Card>
    </div>
  );
}
