/** @type {import('tailwindcss').Config} */
export default {
  darkMode: 'class',
  content: [
    "./index.html",
    "./src/**/*.{vue,js,ts,jsx,tsx}", // Memastikan Tailwind membaca file .vue kamu
  ],
  theme: {
    extend: {
      colors: {
        "secondary-container": "#d0e1fb",
        "surface-dim": "#d8dadc",
        "error-container": "#ffdad6",
        "inverse-primary": "#b8c4ff",
        "surface-container": "#eceef0",
        "inverse-on-surface": "#eff1f3",
        "tertiary-fixed-dim": "#ffb59a",
        "on-secondary": "#ffffff",
        "error": "#ba1a1a",
        "primary-container": "#1e40af",
        "on-tertiary": "#ffffff",
        "surface-container-low": "#f2f4f6",
        "on-secondary-fixed": "#0b1c30",
        "on-primary-fixed-variant": "#173bab",
        "on-surface": "#191c1e",
        "inverse-surface": "#2d3133",
        "on-tertiary-fixed": "#380d00",
        "secondary-fixed": "#d3e4fe",
        "on-primary-fixed": "#001453",
        "on-primary-container": "#a8b8ff",
        "surface-variant": "#e0e3e5",
        "surface-container-lowest": "#ffffff",
        "on-surface-variant": "#444653",
        "on-primary": "#ffffff",
        "secondary": "#505f76",
        "background": "#f7f9fb",
        "surface-container-highest": "#e0e3e5",
        "on-tertiary-fixed-variant": "#802a00",
        "on-secondary-container": "#54647a",
        "tertiary-fixed": "#ffdbce",
        "secondary-fixed-dim": "#b7c8e1",
        "primary-fixed-dim": "#b8c4ff",
        "surface-container-high": "#e6e8ea",
        "on-error": "#ffffff",
        "on-background": "#191c1e",
        "primary": "#00288e",
        "outline-variant": "#c4c5d5",
        "tertiary-container": "#872d00",
        "surface-tint": "#3755c3",
        "on-secondary-fixed-variant": "#38485d",
        "tertiary": "#611e00",
        "surface": "#f7f9fb",
        "on-error-container": "#93000a",
        "on-tertiary-container": "#ffa583",
        "primary-fixed": "#dde1ff",
        "surface-bright": "#f7f9fb",
        "outline": "#757684"
      },
      fontFamily: {
        "headline": ["Inter", "sans-serif"],
        "body": ["Inter", "sans-serif"],
        "label": ["Inter", "sans-serif"]
      }
    },
  },
  plugins: [
    require('tailwind-scrollbar-hide')
  ],
}