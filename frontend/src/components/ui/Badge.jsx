export default function Badge({ variant = "neutral", icon, children, className = "" }) {
  const styles = {
    neutral: "border-line bg-cream text-ink",
    active: "border-active bg-surface text-active",
    gold: "border-gold bg-cream text-gold-text",
    warn: "border-warn bg-cream text-warn",
  };

  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-z border px-2.5 py-1 text-xs font-medium ${
        styles[variant] || styles.neutral
      } ${className}`}
    >
      {icon}
      <span>{children}</span>
    </span>
  );
}
