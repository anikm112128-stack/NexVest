/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      colors: {
        canvas: '#FAFAFA',
        ink: '#111827',
        panel: '#FFFFFF',
        line: '#E5E7EB',
        muted: '#6B7280',
        accent: '#065F46',
        green: '#047857',
        red: '#B42318',
        amber: '#B45309',
        blue: '#475569',
      },
    },
  },
  plugins: [],
}
