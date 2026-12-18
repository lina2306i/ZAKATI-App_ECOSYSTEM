export default function Card({ children, zellige = false, className = "" }) {
  return (
    <div
      className={`relative overflow-hidden rounded-z border border-line bg-surface p-6 ${className}`}
    >
      {zellige ? (
        <div
          aria-hidden="true"
          className="z-zellige-corner pointer-events-none absolute -bottom-2 -end-2 h-24 w-24"
        />
      ) : null}
      <div className="relative z-10">{children}</div>
    </div>
  );
}
