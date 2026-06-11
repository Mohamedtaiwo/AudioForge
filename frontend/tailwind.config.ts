import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./app/**/*.{ts,tsx}", "./components/**/*.{ts,tsx}"],
  theme: {
    extend: {
      fontFamily: {
        display: ["var(--font-display)", "Georgia", "serif"],
        sans: ["var(--font-body)", "ui-sans-serif", "sans-serif"],
        mono: ["var(--font-mono)", "ui-monospace", "monospace"],
      },
      colors: {
        ember: {
          300: "#FCD34D",
          400: "#FBBF24",
          500: "#F59E0B",
          600: "#D97706",
          700: "#B45309",
        },
        coal: {
          950: "#0C0A09",
          900: "#151210",
          850: "#1C1917",
          800: "#292524",
          700: "#44403C",
        },
      },
      boxShadow: {
        ember: "0 0 24px rgba(245, 158, 11, 0.18)",
        "ember-strong": "0 0 40px rgba(245, 158, 11, 0.35)",
      },
      animation: {
        rise: "rise 0.5s ease-out both",
        shimmer: "shimmer 1.6s linear infinite",
      },
      keyframes: {
        rise: {
          from: { opacity: "0", transform: "translateY(10px)" },
          to: { opacity: "1", transform: "translateY(0)" },
        },
        shimmer: {
          from: { backgroundPosition: "200% 0" },
          to: { backgroundPosition: "-200% 0" },
        },
      },
    },
  },
  plugins: [],
};

export default config;
