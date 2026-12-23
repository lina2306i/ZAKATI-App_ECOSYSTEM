import { Bell, Mail, MessageCircle, Play, RefreshCw, Send } from "lucide-react";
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

      <div className="grid gap-6 lg:grid-cols-3">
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
      </div>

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
