import type { Config } from "tailwindcss";

export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        ink: {
          50: "#f8fafc",
          100: "#f1f5f9",
          200: "#e2e8f0",
          400: "#94a3b8",
          600: "#475569",
          800: "#1e293b",
          900: "#0f172a",
        },
      },
      keyframes: {
        flash: {
          "0%": { backgroundColor: "rgb(254 240 138)" },
          "100%": { backgroundColor: "transparent" },
        },
      },
      animation: {
        flash: "flash 2.5s ease-out",
      },
    },
  },
  plugins: [],
} satisfies Config;
