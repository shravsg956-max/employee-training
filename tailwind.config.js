/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        dark: {
          bg: "#050515",
          card: "rgba(10, 10, 30, 0.45)",
          border: "rgba(255, 255, 255, 0.08)",
        },
        neon: {
          blue: "#00f0ff",
          purple: "#bd00ff",
          magenta: "#ff007f",
          green: "#00ff66"
        }
      },
      boxShadow: {
        neon: "0 0 15px rgba(0, 240, 255, 0.3)",
        neonPurple: "0 0 15px rgba(189, 0, 255, 0.3)",
        neonMagenta: "0 0 15px rgba(255, 0, 127, 0.3)",
        glass: "0 8px 32px 0 rgba(0, 0, 0, 0.37)"
      },
      fontFamily: {
        orbitron: ["Orbitron", "sans-serif"],
        inter: ["Inter", "sans-serif"]
      },
      animation: {
        'pulse-slow': 'pulse 4s cubic-bezier(0.4, 0, 0.6, 1) infinite',
        'float': 'float 6s ease-in-out infinite',
      },
      keyframes: {
        float: {
          '0%, 100%': { transform: 'translateY(0)' },
          '50%': { transform: 'translateY(-10px)' },
        }
      }
    },
  },
  plugins: [],
}
