/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,jsx}"],
  theme: {
    extend: {
      colors: {
        primary: {
          DEFAULT: "var(--z-primary)",
          hover: "var(--z-primary-hover)",
        },
        active: "var(--z-active)",
        gold: {
          DEFAULT: "var(--z-gold)",
          text: "var(--z-gold-text)",
        },
        cream: "var(--z-bg)",
        surface: "var(--z-surface)",
        line: "var(--z-border)",
        ink: "var(--z-ink)",
        muted: "var(--z-muted)",
        warn: "var(--z-warn)",
        danger: "var(--z-error)",
      },
      borderRadius: {
        z: "var(--z-radius)",
      },
      fontFamily: {
        sans: ['"IBM Plex Sans"', '"IBM Plex Sans Arabic"', "system-ui", "sans-serif"],
        mono: ['"IBM Plex Mono"', "ui-monospace", "monospace"],
      },
      transitionDuration: {
        z: "200ms",
      },
    },
  },
  plugins: [],
};
