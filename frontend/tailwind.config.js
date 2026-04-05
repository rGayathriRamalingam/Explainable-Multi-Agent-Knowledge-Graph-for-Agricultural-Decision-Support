/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  // Disable Tailwind's base reset so existing CSS is unaffected
  corePlugins: {
    preflight: false,
  },
  theme: {
    extend: {
      colors: {
        agri: {
          bg:        "#F6F8F4",
          primary:   "#2E7D32",
          secondary: "#8BC34A",
          accent:    "#F9A825",
          danger:    "#c62828",
          warning:   "#e65100",
          info:      "#1565c0",
        },
      },
      fontFamily: {
        sans: [
          "-apple-system", "BlinkMacSystemFont", "Segoe UI",
          "Roboto", "Helvetica Neue", "sans-serif",
        ],
      },
    },
  },
  plugins: [],
}

