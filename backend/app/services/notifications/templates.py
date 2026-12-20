"""Multilingual notification templates (FR / EN / AR).

Strict privacy rule (.cursor/rules/notifications.mdc):
Never include financial amounts or personal asset details in subjects or external messages.
"""

REMINDER_TYPES = (
    "nisab_approaching",
    "hawl_due",
    "monthly_savings",
    "allocation_not_validated",
)

CHANNELS = ("email", "telegram", "whatsapp")

TEMPLATES: dict[str, dict[str, dict[str, str]]] = {
    "nisab_approaching": {
        "fr": {
            "subject": "Zakati : Rappel de suivi de votre seuil de référence",
            "body": (
                "Votre situation déclarée approche du seuil de référence (Nisab). "
                "Connectez-vous à votre espace Zakati pour consulter votre tableau de bord."
            ),
        },
        "en": {
            "subject": "Zakati: Reminder to review your reference threshold",
            "body": (
                "Your declared profile is approaching the reference threshold (Nisab). "
                "Sign in to your Zakati workspace to review your dashboard."
            ),
        },
        "ar": {
            "subject": "زكاتي: تذكير بمتابعة بلوغ النصاب",
            "body": (
                "يقترب ملفك المصرح به من بلوغ النصاب المرجعي. "
                "يُرجى تسجيل الدخول إلى حسابك في زكاتي لمراجعة لوحة المتابعة."
            ),
        },
    },
    "hawl_due": {
        "fr": {
            "subject": "Zakati : Rappel d'échéance annuelle (Hawl)",
            "body": (
                "Un ou plusieurs de vos actifs ont atteint la durée d'une année lunaire (Hawl). "
                "Consultez votre espace Zakati pour lancer une estimation détaillée."
            ),
        },
        "en": {
            "subject": "Zakati: Annual lunar cycle (Hawl) reminder",
            "body": (
                "One or more of your declared assets have reached a full lunar year (Hawl). "
                "Sign in to Zakati to review your detailed calculation."
            ),
        },
        "ar": {
            "subject": "زكاتي: تذكير بتمام الحول السنوي",
            "body": (
                "بلغت بعض أصولك المصرح بها تمام الحول القمري. "
                "تفضّل بالدخول إلى حسابك في زكاتي لمراجعة التقدير المفصل."
            ),
        },
    },
    "monthly_savings": {
        "fr": {
            "subject": "Zakati : Rappel mensuel de planification",
            "body": (
                "C'est le moment de vérifier votre planification mensuelle indicative "
                "dans votre tableau de bord Zakati."
            ),
        },
        "en": {
            "subject": "Zakati: Monthly planning reminder",
            "body": (
                "It is time to review your indicative monthly planning "
                "in your Zakati dashboard."
            ),
        },
        "ar": {
            "subject": "زكاتي: تذكير شهري بالتخطيط",
            "body": (
                "حان وقت مراجعة خطتك الشهرية الاسترشادية "
                "في لوحة المتابعة الخاصة بك على زكاتي."
            ),
        },
    },
    "allocation_not_validated": {
        "fr": {
            "subject": "Zakati : Répartition Asnaf en attente de validation",
            "body": (
                "Un calcul récent ne dispose pas encore d'une répartition Asnaf validée par vos soins. "
                "Connectez-vous à Zakati pour choisir ou ajuster votre orientation."
            ),
        },
        "en": {
            "subject": "Zakati: Asnaf allocation awaiting your validation",
            "body": (
                "A recent calculation does not yet have a user-validated Asnaf allocation. "
                "Sign in to Zakati to review or adjust your guidance."
            ),
        },
        "ar": {
            "subject": "زكاتي: توزيع الأصناف بانتظار تأكيدك",
            "body": (
                "يوجد حساب زكاة حديث لم يتم تأكيد توزيعه على الأصناف بعد. "
                "تفضّل بالدخول إلى زكاتي لمراجعة التوجيه واعتماده."
            ),
        },
    },
}


def render_message(reminder_type: str, lang: str = "fr", unsubscribe_url: str | None = None) -> dict[str, str]:
    by_type = TEMPLATES.get(reminder_type, TEMPLATES["monthly_savings"])
    tpl = by_type.get(lang, by_type["fr"])
    body = tpl["body"]
    if unsubscribe_url:
        if lang == "ar":
            body = f"{body}\n\nلإلغاء الاشتراك بنقرة واحدة: {unsubscribe_url}"
        elif lang == "en":
            body = f"{body}\n\nOne-click unsubscribe: {unsubscribe_url}"
        else:
            body = f"{body}\n\nDésinscription en un clic : {unsubscribe_url}"
    return {"subject": tpl["subject"], "body": body}
