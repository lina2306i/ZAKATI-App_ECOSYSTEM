import { useState } from "react";

export default function Logo({ variant = "compact", showWordmark = true, className = "" }) {
  const [imgFailed, setImgFailed] = useState(false);
  const isPrimary = variant === "primary";
  const src = isPrimary ? "/brand/logo-primary.svg" : "/brand/logo-compact.svg";
  const sizeClass = isPrimary ? "h-12 w-12" : "h-8 w-8";

  return (
    <span className={`inline-flex items-center gap-3 p-1.5 ${className}`}>
      {!imgFailed ? (
        <img
          src={src}
          alt="Zakati"
          onError={() => setImgFailed(true)}
          className={`${sizeClass} shrink-0 select-none`}
        />
      ) : (
        <svg
          xmlns="http://www.w3.org/2000/svg"
          viewBox="0 0 32 32"
          className={`${sizeClass} shrink-0`}
          fill="none"
          aria-hidden="true"
        >
          <g stroke="currentColor" strokeWidth="2" className="text-primary">
            <rect x="7" y="7" width="18" height="18" />
            <rect x="7" y="7" width="18" height="18" transform="rotate(45 16 16)" />
          </g>
          <circle cx="16" cy="10.5" r="1.75" className="fill-gold" />
        </svg>
      )}
      {showWordmark ? (
        <span className="flex items-baseline gap-2">
          <span
            className={`font-semibold tracking-tight text-primary ${
              isPrimary ? "text-2xl" : "text-lg"
            }`}
          >
            Zakati
          </span>
          <span
            lang="ar"
            dir="rtl"
            className={`font-semibold text-gold-text ${isPrimary ? "text-xl" : "text-base"}`}
          >
            زكاتي
          </span>
        </span>
      ) : null}
    </span>
  );
}
