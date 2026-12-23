"""Sprint 9 tests: Reminder engine, SMTP/Mailpit, Telegram link/stop, WhatsApp simulated."""

from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from uuid import UUID, uuid4
from unittest.mock import patch

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from app.api.notifications import router as notifications_router
from app.core.config import get_settings
from app.core.security import create_access_token, hash_password
from app.db.session import get_db
from app.models.asset import Actif
from app.models.enums import AssetType, UserRole
from app.models.notifications import (
    NotificationChannelLink,
    NotificationOutbox,
    NotificationPreference,
    ReminderLog,
    TelegramLinkCode,
)
from app.models.user import User
from app.services.notifications.channels import (
    EmailChannel,
    NotificationMessage,
    SendResult,
    WhatsAppChannel,
    sanitize_outbox_error,
)
from app.services.notifications.engine import (
    create_unsubscribe_token,
    enqueue_and_dispatch_for_user,
)
from app.services.notifications.templates import render_message
from app.services.notifications.telegram_bot import process_telegram_command


class FakeScalarList:
    def __init__(self, items):
        self._items = items

    def all(self):
        return self._items


class FakeResult:
    def __init__(self, items=None, single=None):
        self._items = items if items is not None else []
        self._single = single

    def scalar_one_or_none(self):
        return self._single

    def scalars(self):
        return FakeScalarList(self._items)


class Sprint9FakeSession:
    def __init__(self, state: dict):
        self.state = state

    async def execute(self, statement):
        compiled = statement.compile()
        sql = str(compiled)
        params = dict(compiled.params or {})

        if "FROM users" in sql:
            for val in params.values():
                if isinstance(val, UUID) and val in self.state["users"]:
                    return FakeResult(single=self.state["users"][val])
            return FakeResult(single=None)

        if "FROM actifs" in sql:
            uid = next((v for v in params.values() if isinstance(v, UUID)), None)
            return FakeResult(items=[a for a in self.state["assets"] if a.utilisateur_id == uid])

        if "FROM revenus_depenses" in sql:
            return FakeResult(items=[])

        if "FROM calculs_zakat" in sql:
            return FakeResult(items=[])

        if "FROM repartitions_asnaf" in sql:
            return FakeResult(items=[])

        if "FROM notification_preferences" in sql:
            uid = next((v for v in params.values() if isinstance(v, UUID)), None)
            rows = [p for p in self.state["prefs"] if p.utilisateur_id == uid]
            if "enabled IS true" in sql or "enabled = true" in sql.lower():
                rows = [p for p in rows if p.enabled]
            for k, v in params.items():
                if "channel" in k and isinstance(v, str):
                    rows = [p for p in rows if p.channel == v]
            return FakeResult(items=rows)

        if "FROM notification_channel_links" in sql:
            uid = next((v for v in params.values() if isinstance(v, UUID)), None)
            ch = next((v for v in params.values() if v in {"email", "telegram", "whatsapp"}), None)
            if uid is not None and ch is not None and "utilisateur_id =" in sql:
                m = next(
                    (lk for lk in self.state["links"] if lk.utilisateur_id == uid and lk.channel == ch),
                    None,
                )
                return FakeResult(single=m)
            rows = list(self.state["links"])
            if uid is not None:
                rows = [lk for lk in rows if lk.utilisateur_id == uid]
            if ch is not None:
                rows = [lk for lk in rows if lk.channel == ch]
            if "revoked_at IS NULL" in sql:
                rows = [lk for lk in rows if lk.revoked_at is None]
            return FakeResult(items=rows)

        if "FROM telegram_link_codes" in sql:
            code = next((v for v in params.values() if isinstance(v, str)), None)
            m = next((c for c in self.state["tg_codes"] if c.code == code and not c.used), None)
            return FakeResult(single=m)

        if "FROM reminder_logs" in sql:
            uid = next((v for v in params.values() if isinstance(v, UUID)), None)
            period = next((v for v in params.values() if isinstance(v, str)), None)
            return FakeResult(
                items=[
                    lg
                    for lg in self.state["logs"]
                    if lg.utilisateur_id == uid and (period is None or lg.due_period == period)
                ]
            )

        if "FROM notification_outbox" in sql:
            uid = next((v for v in params.values() if isinstance(v, UUID)), None)
            return FakeResult(items=[o for o in self.state["outbox"] if o.utilisateur_id == uid])

        return FakeResult()

    def add(self, obj):
        now = datetime.now(UTC)
        if getattr(obj, "id", None) is None:
            obj.id = uuid4()
        if isinstance(obj, NotificationPreference):
            obj.updated_at = now
            self.state["prefs"].append(obj)
        elif isinstance(obj, NotificationChannelLink):
            self.state["links"].append(obj)
        elif isinstance(obj, TelegramLinkCode):
            obj.created_at = now
            self.state["tg_codes"].append(obj)
        elif isinstance(obj, ReminderLog):
            obj.created_at = now
            self.state["logs"].append(obj)
        elif isinstance(obj, NotificationOutbox):
            obj.created_at = now
            self.state["outbox"].append(obj)

    async def flush(self):
        return None

    async def commit(self):
        return None


class FakeChannel:
    def __init__(self, provider: str):
        self.provider = provider
        self.sent: list[NotificationMessage] = []

    def send(self, message: NotificationMessage) -> SendResult:
        self.sent.append(message)
        return SendResult(ok=True, provider=self.provider, detail="fake_ok")


def test_multilingual_templates_contain_no_amounts():
    for lang in ("fr", "en", "ar"):
        msg = render_message(
            "nisab_approaching", lang=lang, unsubscribe_url="http://localhost:8000/unsub"
        )
        assert "TND" not in msg["subject"]
        assert "1010" not in msg["body"]
        assert "34369" not in msg["body"]
        assert "http://localhost:8000/unsub" in msg["body"]
        assert msg["subject"]
        assert msg["body"]


def test_sanitize_outbox_error_hides_secrets():
    assert sanitize_outbox_error(None) is None
    assert "hidden" in (sanitize_outbox_error("Bearer TOKEN abc") or "").lower()
    assert sanitize_outbox_error("SMTPAuthenticationError") == "SMTPAuthenticationError"


def test_email_channel_skips_login_without_credentials(monkeypatch):
    get_settings.cache_clear()
    monkeypatch.setenv("SMTP_HOST", "mailpit")
    monkeypatch.setenv("SMTP_PORT", "1025")
    monkeypatch.setenv("SMTP_TLS", "false")
    monkeypatch.setenv("SMTP_USER", "")
    monkeypatch.setenv("SMTP_PASSWORD", "")
    monkeypatch.setenv("MAIL_FROM", "no-reply@zakati.local")
    get_settings.cache_clear()

    login_called = {"n": 0}

    class FakeSMTP:
        def __init__(self, host, port, timeout=10):
            self.host = host
            self.port = port

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def ehlo(self):
            return True

        def starttls(self):
            raise AssertionError("starttls should not run when SMTP_TLS=false")

        def login(self, user, password):
            login_called["n"] += 1
            raise AssertionError("login must not be called for Mailpit without credentials")

        def send_message(self, msg):
            self.msg = msg

    with patch("app.services.notifications.channels.smtplib.SMTP", FakeSMTP):
        result = EmailChannel().send(
            NotificationMessage(
                destination="user@example.com",
                subject="Zakati reminder",
                body="No amounts here",
                lang="fr",
            )
        )
    assert result.ok is True
    assert login_called["n"] == 0
    get_settings.cache_clear()


def test_email_channel_login_when_credentials_present(monkeypatch):
    get_settings.cache_clear()
    monkeypatch.setenv("SMTP_HOST", "smtp.example.com")
    monkeypatch.setenv("SMTP_PORT", "587")
    monkeypatch.setenv("SMTP_TLS", "true")
    monkeypatch.setenv("SMTP_USER", "zakati")
    monkeypatch.setenv("SMTP_PASSWORD", "secret")
    monkeypatch.setenv("MAIL_FROM", "no-reply@zakati.local")
    get_settings.cache_clear()

    calls = {"login": 0, "starttls": 0}

    class FakeSMTP:
        def __init__(self, host, port, timeout=10):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def ehlo(self):
            return True

        def starttls(self):
            calls["starttls"] += 1

        def login(self, user, password):
            calls["login"] += 1
            assert user == "zakati"
            assert password == "secret"

        def send_message(self, msg):
            return None

    with patch("app.services.notifications.channels.smtplib.SMTP", FakeSMTP):
        result = EmailChannel().send(
            NotificationMessage(
                destination="user@example.com",
                subject="Zakati reminder",
                body="Body",
                lang="en",
            )
        )
    assert result.ok is True
    assert calls["login"] == 1
    assert calls["starttls"] == 1
    get_settings.cache_clear()


def test_whatsapp_simulated_never_calls_network(monkeypatch):
    get_settings.cache_clear()
    monkeypatch.setenv("WHATSAPP_MODE", "simulated")
    get_settings.cache_clear()
    with patch("app.services.notifications.channels.httpx.post") as post:
        result = WhatsAppChannel().send(
            NotificationMessage(
                destination="+21620000000",
                subject="Zakati",
                body="Planning reminder — no amounts",
                lang="fr",
            )
        )
        post.assert_not_called()
    assert result.ok is True
    assert result.provider == "whatsapp_simulated"
    assert "TND" not in result.detail
    get_settings.cache_clear()


@pytest.mark.asyncio
async def test_telegram_start_expired_and_used_codes():
    user = User(
        id=uuid4(),
        nom="Lina",
        email="lina@example.com",
        password_hash=hash_password("Pass1234"),
        role=UserRole.USER,
        pays_residence="TN",
        devise_preferee="TND",
        consentement_rgpd=True,
        date_consentement=datetime.now(UTC),
        is_active=True,
        date_creation=datetime.now(UTC),
        date_mise_a_jour=datetime.now(UTC),
    )
    expired = TelegramLinkCode(
        id=uuid4(),
        utilisateur_id=user.id,
        code="EXPIRED1",
        expires_at=datetime.now(UTC) - timedelta(minutes=1),
        used=False,
        created_at=datetime.now(UTC),
    )
    state = {
        "users": {user.id: user},
        "assets": [],
        "prefs": [],
        "links": [],
        "tg_codes": [expired],
        "logs": [],
        "outbox": [],
    }
    session = Sprint9FakeSession(state)
    rejected = await process_telegram_command(session, chat_id="111", text="/start EXPIRED1")
    assert rejected["action"] == "rejected"
    assert rejected["reason"] == "expired"

    used = TelegramLinkCode(
        id=uuid4(),
        utilisateur_id=user.id,
        code="USEDCODE",
        expires_at=datetime.now(UTC) + timedelta(minutes=10),
        used=True,
        created_at=datetime.now(UTC),
    )
    state["tg_codes"] = [used]
    rejected2 = await process_telegram_command(session, chat_id="111", text="/start USEDCODE")
    assert rejected2["action"] == "rejected"


@pytest.mark.asyncio
async def test_notifications_engine_dedup_and_api_flows():
    user = User(
        id=uuid4(),
        nom="Lina",
        email="lina@example.com",
        password_hash=hash_password("Pass1234"),
        role=UserRole.USER,
        pays_residence="TN",
        devise_preferee="TND",
        consentement_rgpd=True,
        date_consentement=datetime.now(UTC),
        is_active=True,
        date_creation=datetime.now(UTC),
        date_mise_a_jour=datetime.now(UTC),
    )
    gold = Actif(
        id=uuid4(),
        utilisateur_id=user.id,
        type_actif=AssetType.GOLD_STORED,
        precision_sous_type="24K",
        quantite_ou_poids=Decimal("100.000"),
        unite="g",
        soumis_uruf=False,
        date_acquisition=date(2025, 10, 1),
        date_creation=datetime.now(UTC),
    )
    state = {
        "users": {user.id: user},
        "assets": [gold],
        "prefs": [],
        "links": [],
        "tg_codes": [],
        "logs": [],
        "outbox": [],
    }

    app = FastAPI()
    app.include_router(notifications_router)

    async def override_db():
        yield Sprint9FakeSession(state)

    app.dependency_overrides[get_db] = override_db
    headers = {"Authorization": f"Bearer {create_access_token(user.id, 'user')}"}

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        c_email = await client.post(
            "/notifications/consent/email",
            headers=headers,
            json={"consentement_explicite": True},
        )
        assert c_email.status_code == 200

        c_wa = await client.post(
            "/notifications/consent/whatsapp",
            headers=headers,
            json={"destination": "+21620000000", "consentement_explicite": True},
        )
        assert c_wa.status_code == 200

        prefs = await client.get("/notifications/preferences", headers=headers)
        assert prefs.status_code == 200
        body = prefs.json()
        assert body["whatsapp_mode"] in {"simulated", "cloud"}
        assert "telegram_mode" in body
        assert body["channels"]["email"]["consented"] is True
        assert body["channels"]["whatsapp"]["consented"] is True

        tg_code_res = await client.post("/notifications/telegram/link-code", headers=headers)
        assert tg_code_res.status_code == 201
        cmd = tg_code_res.json()["command"]

        wh_start = await client.post(
            "/notifications/telegram/webhook",
            json={"chat_id": "998877", "text": cmd},
        )
        assert wh_start.status_code == 200
        assert wh_start.json()["action"] == "linked"

        # Re-using same code must fail
        wh_reuse = await client.post(
            "/notifications/telegram/webhook",
            json={"chat_id": "998877", "text": cmd},
        )
        assert wh_reuse.status_code == 400

        put_res = await client.put(
            "/notifications/preferences",
            headers=headers,
            json={
                "preferences": [
                    {"reminder_type": "hawl_due", "channel": "email", "enabled": True},
                    {"reminder_type": "hawl_due", "channel": "telegram", "enabled": True},
                    {"reminder_type": "hawl_due", "channel": "whatsapp", "enabled": True},
                ]
            },
        )
        assert put_res.status_code == 200

        fake_email = FakeChannel("email")
        fake_tg = FakeChannel("telegram")
        fake_wa = FakeChannel("whatsapp_simulated")
        session = Sprint9FakeSession(state)

        for lang in ("fr", "en", "ar"):
            # Reset logs/outbox between langs would break dedupe test; only first lang sends.
            pass

        first_run = await enqueue_and_dispatch_for_user(
            session,
            user,
            lang="ar",
            channels_map={"email": fake_email, "telegram": fake_tg, "whatsapp": fake_wa},
            today=date(2026, 12, 20),
        )
        assert len(first_run) == 3
        assert fake_email.sent[0].lang == "ar"
        assert "TND" not in fake_email.sent[0].subject
        assert "TND" not in fake_wa.sent[0].body

        second_run = await enqueue_and_dispatch_for_user(
            session,
            user,
            lang="fr",
            channels_map={"email": fake_email, "telegram": fake_tg, "whatsapp": fake_wa},
            today=date(2026, 12, 20),
        )
        assert len(second_run) == 0  # ReminderLog YYYY-MM anti-doublon

        run_once = await client.post(
            "/notifications/run-once",
            headers=headers,
            json={"lang": "en"},
        )
        assert run_once.status_code == 200
        assert "lang" in run_once.json()

        wh_stop = await client.post(
            "/notifications/telegram/webhook",
            json={"chat_id": "998877", "text": "/stop"},
        )
        assert wh_stop.status_code == 200
        assert wh_stop.json()["revoked"] == 1

        unsub_tok = create_unsubscribe_token(user.id, "email")
        unsub_res = await client.get(f"/notifications/unsubscribe?token={unsub_tok}")
        assert unsub_res.status_code == 200
        assert unsub_res.json()["status"] == "unsubscribed"

        outbox = await client.get("/notifications/outbox", headers=headers)
        assert outbox.status_code == 200
