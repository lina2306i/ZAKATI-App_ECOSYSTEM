import {
  ArrowRight,
  BookOpen,
  ChevronDown,
  ChevronUp,
  Download,
  ExternalLink,
  Globe2,
  HeartHandshake,
  Mail,
  ShieldCheck,
  Smartphone,
} from "lucide-react";
import { useState } from "react";
import { Link } from "react-router-dom";
import { useAuth } from "../AuthContext";
import ExternalLinkModal from "../components/ExternalLinkModal";
import Alert from "../components/ui/Alert";
import Badge from "../components/ui/Badge";
import Button from "../components/ui/Button";
import Card from "../components/ui/Card";
import { Input } from "../components/ui/Input";
import Logo from "../components/ui/Logo";
import { useI18n } from "../i18n/I18nContext";
import { PILOT_DATA } from "../i18n/translations";

function formatPilotTnd(value) {
  return new Intl.NumberFormat("fr-TN", {
    minimumFractionDigits: 3,
    maximumFractionDigits: 3,
  }).format(value);
}

export default function Home() {
  const { user } = useAuth();
  const { t } = useI18n();
  const [openFaq, setOpenFaq] = useState(0);
  const [externalUrl, setExternalUrl] = useState("");
  const [contact, setContact] = useState({
    name: "",
    email: "",
    subject: "",
    message: "",
    consent: false,
  });
  const [contactNotice, setContactNotice] = useState("");
  const [contactError, setContactError] = useState("");

  const onContactSubmit = (e) => {
    e.preventDefault();
    setContactNotice("");
    setContactError("");
    if (
      !contact.name.trim() ||
      !contact.email.includes("@") ||
      !contact.subject.trim() ||
      !contact.message.trim() ||
      !contact.consent
    ) {
      setContactError(t.vitrine.contactError);
      return;
    }
    setContactNotice(t.vitrine.contactSuccess);
    setContact({ name: "", email: "", subject: "", message: "", consent: false });
  };

  return (
    <div className="space-y-12 text-start">
      {/* US-056: Hero & Value Proposition */}
      <Card zellige className="p-6 sm:p-10">
        <div className="grid gap-8 lg:grid-cols-12 lg:items-center">
          <div className="space-y-6 lg:col-span-7">
            <Logo variant="primary" />
            <Badge variant="active">{t.vitrine.heroBadge}</Badge>

            <div className="rounded-z border border-gold bg-cream p-4">
              <p lang="ar" dir="rtl" className="text-lg font-semibold text-primary">
                {t.home.verseArabic}
              </p>
              <p className="mt-1 text-sm text-ink">{t.home.verseTranslation}</p>
              <p className="mt-1 flex items-center gap-1.5 text-xs text-gold-text">
                <BookOpen className="h-3.5 w-3.5" strokeWidth={1.5} aria-hidden="true" />
                <span>{t.home.verseRef}</span>
              </p>
            </div>

            <div className="space-y-3">
              <h1 className="text-3xl font-semibold tracking-tight text-primary sm:text-4xl">
                {t.vitrine.heroTitle}
              </h1>
              <p className="text-base text-muted">{t.vitrine.heroSubtitle}</p>
            </div>

            <div className="flex flex-wrap gap-3">
              <Link
                to={user ? "/dashboard" : "/register"}
                className="inline-flex min-h-[44px] items-center gap-2 rounded-z bg-primary px-5 py-2.5 text-sm font-medium text-surface transition-colors duration-z hover:bg-primary-hover"
              >
                <span>{user ? t.vitrine.ctaWebApp : t.vitrine.navItems.logup}</span>
                <ArrowRight className="h-4 w-4 rtl:rotate-180" strokeWidth={1.5} aria-hidden="true" />
              </Link>
              {!user ? (
                <Link
                  to="/login"
                  className="inline-flex min-h-[44px] items-center rounded-z border border-primary bg-surface px-5 py-2.5 text-sm font-medium text-primary transition-colors duration-z hover:bg-cream"
                >
                  {t.vitrine.navItems.login}
                </Link>
              ) : null}
              <a
                href="#download"
                className="inline-flex min-h-[44px] items-center gap-2 rounded-z border border-line bg-cream px-4 py-2.5 text-sm font-medium text-ink transition-colors duration-z hover:border-primary"
              >
                <Download className="h-4 w-4 text-gold-text" strokeWidth={1.5} aria-hidden="true" />
                <span>{t.vitrine.ctaDownload}</span>
              </a>
            </div>
          </div>

          <div className="lg:col-span-5">
            <div className="rounded-z border border-line bg-cream p-5 space-y-4">
              <div className="flex items-center justify-between gap-2 border-b border-line pb-3">
                <span className="text-sm font-semibold text-primary">
                  {t.vitrine.pilotCardTitle}
                </span>
                <Badge variant="warn">{t.auth.pilotRuleStatus}</Badge>
              </div>
              <dl className="space-y-3 text-sm">
                <div className="flex items-baseline justify-between gap-2">
                  <dt className="text-xs text-muted">{t.vitrine.pilotNisabLabel}</dt>
                  <dd className="font-mono text-base font-semibold text-primary tabular-nums">
                    {formatPilotTnd(PILOT_DATA.nisabTnd1448)} {PILOT_DATA.currency}
                  </dd>
                </div>
                <div className="flex items-baseline justify-between gap-2">
                  <dt className="text-xs text-muted">{t.vitrine.pilotCdnLabel}</dt>
                  <dd className="font-mono text-xs text-ink">{t.vitrine.pilotCdnValue}</dd>
                </div>
              </dl>
              <p className="border-t border-line pt-3 text-xs text-muted">{t.auth.pilotRuleNote}</p>
            </div>
          </div>
        </div>
      </Card>

      {/* US-057: Product & Features (ILORA-inspired 01-06 numbered grid) */}
      <section id="product" className="space-y-4">
        <div id="features" className="space-y-1">
          <p className="text-xs font-semibold uppercase tracking-wide text-gold-text">
            {t.vitrine.productEyebrow}
          </p>
          <h2 className="text-2xl font-semibold text-primary">{t.vitrine.productTitle}</h2>
        </div>

        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {t.vitrine.productGrid.map((item) => (
            <Card key={item.num} className="space-y-2">
              <span className="inline-block font-mono text-xs font-semibold text-gold-text tabular-nums">
                {item.num}
              </span>
              <h3 className="text-base font-semibold text-primary">{item.title}</h3>
              <p className="text-sm text-muted">{item.desc}</p>
            </Card>
          ))}
        </div>
      </section>

      {/* US-057: About Zakat & Donation Ways */}
      <section id="about-zakat" className="space-y-4">
        <h2 className="text-2xl font-semibold text-primary">{t.vitrine.aboutZakatTitle}</h2>
        <div className="grid gap-4 sm:grid-cols-2">
          {t.vitrine.aboutZakatCards.map((card) => (
            <Card key={card.title} className="bg-surface space-y-2">
              <h3 className="text-base font-semibold text-primary">{card.title}</h3>
              <p className="text-sm text-muted">{card.desc}</p>
            </Card>
          ))}
        </div>

        <Card className="border-s-4 border-s-gold bg-cream">
          <div className="flex items-start gap-3">
            <HeartHandshake className="mt-0.5 h-5 w-5 shrink-0 text-gold-text" strokeWidth={1.5} aria-hidden="true" />
            <div className="space-y-1">
              <h3 className="text-base font-semibold text-primary">{t.vitrine.donationWaysTitle}</h3>
              <p className="text-sm text-muted">{t.vitrine.donationWaysDesc}</p>
            </div>
          </div>
        </Card>
      </section>

      {/* US-057: About Zakati & Territorial Official Channels */}
      <section id="about-zakati" className="space-y-4">
        <div className="space-y-1">
          <h2 className="text-2xl font-semibold text-primary">{t.vitrine.aboutZakatiTitle}</h2>
          <p className="text-sm text-muted">{t.vitrine.aboutZakatiDesc}</p>
        </div>
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {t.vitrine.territories.map((ter) => (
            <Card key={ter.code} className="flex items-center justify-between gap-3">
              <div>
                <p className="text-sm font-semibold text-primary">
                  {ter.name} ({ter.code})
                </p>
                <p className="text-xs text-muted">{ter.authority}</p>
              </div>
              <Badge variant={ter.status === "to_verify" ? "warn" : "active"}>{ter.status}</Badge>
            </Card>
          ))}
        </div>
      </section>

      {/* US-058: FAQ Accordion */}
      <section id="faq" className="space-y-4">
        <h2 className="text-2xl font-semibold text-primary">{t.vitrine.faqTitle}</h2>
        <div className="space-y-3">
          {t.vitrine.faqItems.map((item, idx) => {
            const isOpen = openFaq === idx;
            return (
              <Card key={item.q}>
                <button
                  type="button"
                  onClick={() => setOpenFaq(isOpen ? -1 : idx)}
                  aria-expanded={isOpen}
                  className="flex min-h-[44px] w-full items-center justify-between gap-3 text-start"
                >
                  <span className="text-sm font-semibold text-primary">{item.q}</span>
                  {isOpen ? (
                    <ChevronUp className="h-4 w-4 shrink-0 text-muted" strokeWidth={1.5} aria-hidden="true" />
                  ) : (
                    <ChevronDown className="h-4 w-4 shrink-0 text-muted" strokeWidth={1.5} aria-hidden="true" />
                  )}
                </button>
                {isOpen ? (
                  <p className="mt-3 border-t border-line pt-3 text-sm text-muted">{item.a}</p>
                ) : null}
              </Card>
            );
          })}
        </div>
      </section>

      {/* US-058: Community & Download */}
      <section className="grid gap-6 lg:grid-cols-2">
        <Card id="community" className="space-y-4">
          <div className="flex items-center gap-2 text-primary">
            <Globe2 className="h-5 w-5 text-gold-text" strokeWidth={1.5} aria-hidden="true" />
            <h2 className="text-xl font-semibold">{t.vitrine.communityTitle}</h2>
          </div>
          <p className="text-sm text-muted">{t.vitrine.communityDesc}</p>
          <Button
            type="button"
            variant="secondary"
            onClick={() => setExternalUrl("https://github.com/lina2306i/ZAKATI-App_ECOSYSTEM")}
            className="min-h-[44px]"
          >
            <span>{t.vitrine.communityCta}</span>
            <ExternalLink className="h-4 w-4" strokeWidth={1.5} aria-hidden="true" />
          </Button>
        </Card>

        <Card id="download" className="space-y-4">
          <div className="flex items-center gap-2 text-primary">
            <Smartphone className="h-5 w-5 text-gold-text" strokeWidth={1.5} aria-hidden="true" />
            <h2 className="text-xl font-semibold">{t.vitrine.downloadTitle}</h2>
          </div>
          <p className="text-sm text-muted">{t.vitrine.downloadDesc}</p>
          <div className="flex flex-wrap gap-2">
            <Link
              to="/dashboard"
              className="inline-flex min-h-[44px] items-center gap-2 rounded-z bg-primary px-4 py-2 text-sm font-medium text-surface hover:bg-primary-hover"
            >
              <ShieldCheck className="h-4 w-4" strokeWidth={1.5} aria-hidden="true" />
              <span>{t.vitrine.ctaWebApp}</span>
            </Link>
          </div>
        </Card>
      </section>

      {/* US-058: Contact Us */}
      <section id="contact">
        <Card className="space-y-4">
          <div className="flex items-center gap-2 text-primary">
            <Mail className="h-5 w-5 text-gold-text" strokeWidth={1.5} aria-hidden="true" />
            <h2 className="text-xl font-semibold">{t.vitrine.contactTitle}</h2>
          </div>

          {contactNotice ? <Alert variant="success">{contactNotice}</Alert> : null}
          {contactError ? <Alert variant="error">{contactError}</Alert> : null}

          <form onSubmit={onContactSubmit} className="grid gap-4 sm:grid-cols-2">
            <Input
              label={t.vitrine.contactName}
              name="contact_name"
              value={contact.name}
              onChange={(e) => setContact((prev) => ({ ...prev, name: e.target.value }))}
              required
            />
            <Input
              label={t.vitrine.contactEmail}
              name="contact_email"
              type="email"
              value={contact.email}
              onChange={(e) => setContact((prev) => ({ ...prev, email: e.target.value }))}
              required
            />
            <div className="sm:col-span-2">
              <Input
                label={t.vitrine.contactSubject}
                name="contact_subject"
                value={contact.subject}
                onChange={(e) => setContact((prev) => ({ ...prev, subject: e.target.value }))}
                required
              />
            </div>
            <div className="sm:col-span-2 space-y-1">
              <label htmlFor="contact-msg" className="block text-xs font-medium text-ink">
                {t.vitrine.contactMessage}
              </label>
              <textarea
                id="contact-msg"
                rows={3}
                value={contact.message}
                onChange={(e) => setContact((prev) => ({ ...prev, message: e.target.value }))}
                required
                className="w-full rounded-z border border-line bg-surface p-3 text-sm text-ink focus:border-primary focus:outline-none"
              />
            </div>
            <label className="sm:col-span-2 flex min-h-[44px] cursor-pointer items-center gap-2 text-xs text-ink">
              <input
                type="checkbox"
                checked={contact.consent}
                onChange={(e) => setContact((prev) => ({ ...prev, consent: e.target.checked }))}
                className="h-4 w-4 accent-primary"
              />
              <span>{t.vitrine.contactConsent}</span>
            </label>
            <div className="sm:col-span-2">
              <Button type="submit" className="min-h-[44px]">
                {t.vitrine.contactSubmit}
              </Button>
            </div>
          </form>
        </Card>
      </section>

      <ExternalLinkModal url={externalUrl} onClose={() => setExternalUrl("")} />
    </div>
  );
}
