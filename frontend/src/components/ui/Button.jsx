export default function Button({
  children,
  variant = "primary",
  type = "button",
  className = "",
  ...props
}) {
  const base =
    "inline-flex min-h-[44px] items-center justify-center gap-2 rounded-z px-4 py-2.5 text-sm font-medium transition-colors duration-z disabled:cursor-not-allowed disabled:opacity-60";

  const variants = {
    primary: "bg-primary text-surface hover:bg-primary-hover",
    secondary: "border border-primary bg-surface text-primary hover:bg-cream",
    danger: "border border-danger bg-surface text-danger hover:bg-danger hover:text-surface",
    ghost: "text-ink hover:bg-cream",
  };

  return (
    <button type={type} className={`${base} ${variants[variant] || variants.primary} ${className}`} {...props}>
      {children}
    </button>
  );
}
