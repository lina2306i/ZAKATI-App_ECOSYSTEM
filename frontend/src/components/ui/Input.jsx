import { AlertCircle } from "lucide-react";

export function Input({ label, hint, error, id, className = "", ...props }) {
  const inputId = id || props.name;
  return (
    <div className="space-y-1.5 text-start">
      {label ? (
        <label htmlFor={inputId} className="block text-sm font-medium text-ink">
          {label}
        </label>
      ) : null}
      <input
        id={inputId}
        className={`min-h-[44px] w-full rounded-z border bg-surface px-3 py-2 text-sm text-ink placeholder:text-muted ${
          error ? "border-danger" : "border-line"
        } ${className}`}
        {...props}
      />
      {hint && !error ? <p className="text-xs text-muted">{hint}</p> : null}
      {error ? (
        <p className="flex items-center gap-1.5 text-xs text-danger" role="alert">
          <AlertCircle className="h-4 w-4 shrink-0" strokeWidth={1.5} aria-hidden="true" />
          <span>{error}</span>
        </p>
      ) : null}
    </div>
  );
}

export function Select({ label, hint, error, id, children, className = "", ...props }) {
  const selectId = id || props.name;
  return (
    <div className="space-y-1.5 text-start">
      {label ? (
        <label htmlFor={selectId} className="block text-sm font-medium text-ink">
          {label}
        </label>
      ) : null}
      <select
        id={selectId}
        className={`min-h-[44px] w-full rounded-z border bg-surface px-3 py-2 text-sm text-ink ${
          error ? "border-danger" : "border-line"
        } ${className}`}
        {...props}
      >
        {children}
      </select>
      {hint && !error ? <p className="text-xs text-muted">{hint}</p> : null}
      {error ? (
        <p className="flex items-center gap-1.5 text-xs text-danger" role="alert">
          <AlertCircle className="h-4 w-4 shrink-0" strokeWidth={1.5} aria-hidden="true" />
          <span>{error}</span>
        </p>
      ) : null}
    </div>
  );
}
