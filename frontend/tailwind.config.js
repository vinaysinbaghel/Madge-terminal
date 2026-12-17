/** @type {import('tailwindcss').Config} */
export default {
  darkMode: ["class"],
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        terminal: {
          bg: "#0b0f17",
          panel: "#111827",
          border: "#1f2937",
          accent: "#38bdf8",
          up: "#22c55e",
          down: "#ef4444",
          warn: "#f59e0b",
        },
      },
    },
  },
  plugins: [],
};
