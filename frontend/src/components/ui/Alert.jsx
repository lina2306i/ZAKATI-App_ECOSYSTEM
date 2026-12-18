import { AlertCircle, AlertTriangle, CheckCircle2, Info, Scale } from "lucide-react";

export default function Alert({ variant = "info", title, children, className = "" }) {
  const styles = {
    info: {
      box: "border-line bg-cream text-ink",
      icon: <Info className="h-4 w-4 shrink-0 text-primary" strokeWidth={1.5} aria-hidden="true" />,
    },
    success: {
      box: "border-active bg-surface text-active",
      icon: <CheckCircle2 className="h-4 w-4 shrink-0 text-active" strokeWidth={1.5} aria-hidden="true" />,
    },
    warn: {
      box: "border-warn bg-cream text-ink",
      icon: <AlertTriangle className="h-4 w-4 shrink-0 text-warn" strokeWidth={1.5} aria-hidden="true" />,
    },
    error: {
      box: "border-danger bg-surface text-danger",
      icon: <AlertCircle className="h-4 w-4 shrink-0 text-danger" strokeWidth={1.5} aria-hidden="true" />,
    },
    legal: {
      box: "border-gold bg-cream text-ink",
      icon: <Scale className="h-4 w-4 shrink-0 text-gold-text" strokeWidth={1.5} aria-hidden="true" />,
    },
  };

  const current = styles[variant] || styles.info;

  return (
    <div
      role={variant === "error" ? "alert" : "status"}
      className={`flex items-start gap-2.5 rounded-z border p-3 text-start text-sm ${current.box} ${className}`}
    >
      <span className="mt-0.5">{current.icon}</span>
      <div className="space-y-0.5">
        {title ? <p className="font-semibold">{title}</p> : null}
        <div>{children}</div>
      </div>
    </div>
  );
}
