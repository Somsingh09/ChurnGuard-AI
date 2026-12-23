/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        risk: {
          low: "#10B981",
          medium: "#F97316",
          high: "#EF4444",
        },
      },
    },
  },
  plugins: [],
};
