/** @type {import('tailwindcss').Config} */
module.exports = {
  content: ["./app/**/*.{ts,tsx}", "./components/**/*.{ts,tsx}", "./lib/**/*.{ts,tsx}"],
  darkMode: "class",
  theme: {
    extend: {
      fontFamily: {
        sans: ["var(--font-sans)", "sans-serif"],
        serif: ["var(--font-serif)", "serif"],
      },
      colors: {
        ink: "var(--ink)",
        muted: "var(--muted)",
        paper: "var(--bg)",
        card: "var(--surface)",
        line: "var(--line)",
        accent: "var(--accent)",
        copper: "var(--copper)",
      },
    },
  },
  plugins: [],
};
