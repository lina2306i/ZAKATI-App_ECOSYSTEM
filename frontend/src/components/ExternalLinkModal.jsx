import { ExternalLink, ShieldAlert } from "lucide-react";
import Button from "./ui/Button";
import { useI18n } from "../i18n/I18nContext";

export default function ExternalLinkModal({ url, onClose }) {
  const { t } = useI18n();
  if (!url) return null;

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="external-link-title"
      className="fixed inset-0 z-50 flex items-center justify-center bg-ink/50 p-4"
    >
      <div className="w-full max-w-md space-y-4 rounded-z border border-line bg-surface p-6 text-start">
        <div className="flex items-center gap-2 text-primary">
          <ShieldAlert className="h-5 w-5 text-gold-text" strokeWidth={1.5} aria-hidden="true" />
          <h2 id="external-link-title" className="text-lg font-semibold">
            {t.vitrine.externalModal.title}
          </h2>
        </div>
        <p className="text-sm text-muted">{t.vitrine.externalModal.body}</p>
        <p className="break-all rounded-z border border-line bg-cream p-2.5 font-mono text-xs text-ink">
          {url}
        </p>
        <div className="flex flex-wrap justify-end gap-2 pt-2">
          <Button type="button" variant="secondary" onClick={onClose} className="min-h-[44px]">
            {t.vitrine.externalModal.cancel}
          </Button>
          <a
            href={url}
            target="_blank"
            rel="noopener noreferrer"
            onClick={onClose}
            className="inline-flex min-h-[44px] items-center gap-2 rounded-z bg-primary px-4 py-2 text-sm font-medium text-surface transition-colors duration-z hover:bg-primary-hover"
          >
            <span>{t.vitrine.externalModal.continue}</span>
            <ExternalLink className="h-4 w-4" strokeWidth={1.5} aria-hidden="true" />
          </a>
        </div>
      </div>
    </div>
  );
}
