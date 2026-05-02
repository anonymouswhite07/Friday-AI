/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        stark: {
          cyan: '#00F0FF',
          darkcyan: '#007A8A',
          orange: '#FF4A00',
          bg: '#0B0F19',
          glass: 'rgba(11, 15, 25, 0.7)'
        }
      },
      animation: {
        spinSlow: 'spin 12s linear infinite',
        pulseGlow: 'pulseGlow 2s ease-in-out infinite',
      },
      keyframes: {
        pulseGlow: {
          '0%, 100%': { opacity: 0.6, transform: 'scale(0.95)' },
          '50%': { opacity: 1, transform: 'scale(1.05)' },
        }
      }
    },
  },
  plugins: [],
}
