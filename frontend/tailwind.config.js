/** @type {import('tailwindcss').Config} */
export default {
  darkMode: ["class"],
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        terminal: {
          bg: "#070b12",
          panel: "#0e1522",
          elevated: "#131c2e",
          border: "#1e293b",
          accent: "#38bdf8",
          brand: "#f59e0b",
          up: "#22c55e",
          down: "#ef4444",
          warn: "#f59e0b",
        },
      },
    },
  },
  plugins: [],
};
