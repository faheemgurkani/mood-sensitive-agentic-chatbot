/** @type {import('tailwindcss').Config} */
module.exports = {
  content: [
    './src/pages/**/*.{js,ts,jsx,tsx,mdx}',
    './src/components/**/*.{js,ts,jsx,tsx,mdx}',
    './src/app/**/*.{js,ts,jsx,tsx,mdx}',
  ],
  theme: {
    extend: {
      colors: {
        primary: {
          50: '#f0f9ff',
          100: '#e0f2fe',
          500: '#0ea5e9',
          600: '#0284c7',
          700: '#0369a1',
        },
        emotion: {
          joy: '#fbbf24',
          sadness: '#60a5fa',
          anger: '#ef4444',
          fear: '#8b5cf6',
          neutral: '#6b7280',
          surprise: '#ec4899',
        }
      },
    },
  },
  plugins: [],
}

