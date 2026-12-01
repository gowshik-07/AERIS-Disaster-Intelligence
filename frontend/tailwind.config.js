/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        command: {
          bg: '#070c16',
          panel: '#0d1526',
          card: '#111c32',
          border: '#1e2e4d',
        },
      },
    },
  },
  plugins: [],
}
