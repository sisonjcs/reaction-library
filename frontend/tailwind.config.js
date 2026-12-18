/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      fontFamily: {
        sans: ["Inter", "ui-sans-serif", "system-ui", "Segoe UI", "sans-serif"],
      },
      colors: {
        ink: "#17181c",
        paper: "#f7f5f0",
        sand: "#e9e4da",
      },
      boxShadow: {
        soft: "0 18px 50px -28px rgba(23, 24, 28, 0.35)",
      },
    },
  },
  plugins: [],
};
