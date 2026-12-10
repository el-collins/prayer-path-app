/** @type {import('tailwindcss').Config} */
module.exports = {
  darkMode: "class",
  content: ["./app/**/*.{ts,tsx}", "./src/**/*.{ts,tsx}"],
  presets: [require("nativewind/preset")],
  theme: {
    extend: {
      colors: { forest: "#143b33", paper: "#f8f5ee", muted: "#465c55" },
    },
  },
  plugins: [],
};
