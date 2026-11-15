/** @type {import('tailwindcss').Config} */

// Colores como canales RGB en variables CSS (src/index.css) para poder usar opacidad: bg-prussian/60.
const token = (name) => `rgb(var(--af-${name}) / <alpha-value>)`;

export default {
  content: ["./index.html", "./src/**/*.{js,jsx}"],
  theme: {
    extend: {
      // Sistema de diseño (design-reference/Sistema de diseño.dc.html)
      colors: {
        prussian: { DEFAULT: token("prussian"), 700: token("prussian-700") },
        ice: token("ice"),
        cyan: token("cyan"),
        ivory: token("ivory"),
        linen: { DEFAULT: token("linen"), ink: token("linen-ink"), line: token("linen-line") },
        ink: { DEFAULT: token("ink"), muted: token("ink-muted") },
        line: token("line"),
        link: token("link"),
        field: token("field-border"),
        placeholder: token("placeholder"),
        sidebar: { muted: token("sidebar-muted") },
        pending: { fg: token("pending-fg"), bg: token("pending-bg"), dot: token("pending-dot") },
        approved: { fg: token("approved-fg"), bg: token("approved-bg"), dot: token("approved-dot") },
        rejected: { fg: token("rejected-fg"), bg: token("rejected-bg"), dot: token("rejected-dot"), 700: token("rejected-700") },
        error: { fg: token("error-fg"), bg: token("error-bg"), line: token("error-line") },

        // Obsoletos: siguen vivos solo para las pantallas que todavia no migraron al sistema de diseño nuevo.
        brand: {
          DEFAULT: "#2E5FA3",
          light: "#3D72BE",
          soft: "#EAF1FB",
          navy: "#1E3A66",
        },
        primary: {
          50: "#eff6ff",
          100: "#dbeafe",
          500: "#3b82f6",
          600: "#2563eb",
          700: "#1d4ed8",
          800: "#1e3a5f",
          900: "#152a44",
        },
      },
      fontFamily: {
        display: ['"Bricolage Grotesque Variable"', "system-ui", "sans-serif"],
        sans: ['"Atkinson Hyperlegible"', "system-ui", "sans-serif"],
        mono: ['"JetBrains Mono"', "ui-monospace", "monospace"],
      },
      // Escala tipografica del diseño (tamaño / interlineado / peso)
      fontSize: {
        display: ["44px", { lineHeight: "48px", letterSpacing: "-0.03em", fontWeight: "700" }],
        h1: ["32px", { lineHeight: "38px", letterSpacing: "-0.025em", fontWeight: "700" }],
        h2: ["24px", { lineHeight: "30px", letterSpacing: "-0.02em", fontWeight: "700" }],
        h3: ["20px", { lineHeight: "26px", letterSpacing: "-0.01em", fontWeight: "600" }],
        kpi: ["34px", { lineHeight: "1", letterSpacing: "-0.02em", fontWeight: "700" }],
        "body-l": ["16px", { lineHeight: "24px" }],
        body: ["14px", { lineHeight: "21px" }],
        small: ["13px", { lineHeight: "18px" }],
        label: ["12px", { lineHeight: "16px", letterSpacing: "0.06em", fontWeight: "700" }],
      },
      borderRadius: { control: "10px", card: "16px", hero: "20px", "hero-lg": "24px" },
      boxShadow: {
        card: "0 1px 2px rgba(14,28,54,.04), 0 8px 24px -14px rgba(14,28,54,.14)",
        glass: "0 20px 50px -24px rgba(14,28,54,.5)",
        tooltip: "0 8px 24px rgba(14,28,54,.28)",
        toggle: "0 2px 8px rgba(14,28,54,.15)",
      },
    },
  },
  plugins: [],
};
