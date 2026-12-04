/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,jsx,ts,tsx}'],
  theme: {
    extend: {
      colors: {
        brand: { 50: '#f0f9ff', 500: '#0ea5e9', 900: '#0c4a6e' },
        powerA: '#3b82f6',   // blue
        powerB: '#22c55e',   // green
        powerC: '#f97316',   // orange
        unknown: '#9ca3af',  // grey
      }
    }
  },
  plugins: [],
}
