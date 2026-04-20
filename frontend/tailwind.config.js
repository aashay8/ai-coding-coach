import typography from "@tailwindcss/typography";

/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  darkMode: "class",
  theme: {
    extend: {
      colors: {
        // Keep the palette close to the existing hand-rolled dark theme so the
        // login/register pages don't visibly shift when they pick up Tailwind
        // classes. These mirror the CSS variables in styles.css.
        bg: "#0f1115",
        panel: "#1a1d24",
        panel2: "#222631",
        border: "#2a2f3a",
        muted: "#8b93a7",
        text: "#e6e8ee",
        accent: "#4f8cff",
        danger: "#ff6b6b",
        ok: "#3fb950",
      },
      fontFamily: {
        mono: [
          "ui-monospace",
          "SFMono-Regular",
          "Menlo",
          "Monaco",
          "Consolas",
          "monospace",
        ],
      },
    },
  },
  plugins: [typography],
};
