import type { Config } from "tailwindcss";

const config: Config = {
  darkMode: "class",
  content: ["./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      fontFamily: {
        serif: ["var(--font-serif)", "Georgia", "serif"],
        sans: ["var(--font-sans)", "system-ui", "sans-serif"],
        mono: ["var(--font-mono)", "ui-monospace", "monospace"],
      },
      colors: {
        canvas: "var(--canvas)",
        surface: {
          DEFAULT: "var(--surface)",
          soft: "var(--surface-soft)",
          card: "var(--surface-card)",
          strong: "var(--surface-strong)",
        },
        line: {
          DEFAULT: "var(--hairline)",
          soft: "var(--hairline-soft)",
        },
        ink: {
          DEFAULT: "var(--ink)",
          body: "var(--body)",
          muted: "var(--muted)",
          soft: "var(--muted-soft)",
        },
        accent: {
          DEFAULT: "var(--accent)",
          active: "var(--accent-active)",
          teal: "#5db8a6",
          amber: "#e8a55a",
        },
        market: {
          up: "var(--up)",
          down: "var(--down)",
        },
      },
    },
  },
  plugins: [],
};

export default config;
