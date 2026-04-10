import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./app/**/*.{ts,tsx}", "./components/**/*.{ts,tsx}"],
  theme: {
    extend: {
      fontFamily: {
        display: ["Cormorant SC", "serif"],
        body: ["Crimson Pro", "serif"],
        mono: ["JetBrains Mono", "monospace"],
      },
      colors: {
        void: "#07090f",
        base: "#0d1117",
        panel: "#141928",
        surface: "#1c2338",
        elevated: "#232d47",
        gold: {
          bright: "#d4a843",
          DEFAULT: "#c4a84f",
          dim: "#7a6430",
          glow: "rgba(196,168,79,0.15)",
        },
        cream: {
          DEFAULT: "#e4d5b3",
          dim: "#8a96b0",
          muted: "#4a5470",
        },
        corpus: { bg: "#1e3a5f", text: "#6eb3ff", border: "#2a4f80" },
        precedent: { bg: "#3a1e5f", text: "#b36eff", border: "#502a80" },
        casedoc: { bg: "#1e3a2a", text: "#6eff9e", border: "#2a5040" },
        border: {
          subtle: "#1e2a40",
          DEFAULT: "#2a3a58",
          gold: "#c4a84f",
        },
      },
      animation: {
        "fade-in": "fadeIn 0.4s ease forwards",
        "slide-up": "slideUp 0.35s ease forwards",
        "pulse-gold": "pulseGold 2s ease-in-out infinite",
        "typing-cursor": "typingCursor 1s step-end infinite",
        shimmer: "shimmer 2.5s linear infinite",
        "stamp-in": "stampIn 0.3s cubic-bezier(0.22,1,0.36,1) forwards",
      },
      keyframes: {
        fadeIn: { from: { opacity: "0" }, to: { opacity: "1" } },
        slideUp: {
          from: { opacity: "0", transform: "translateY(12px)" },
          to: { opacity: "1", transform: "translateY(0)" },
        },
        pulseGold: {
          "0%,100%": { opacity: "1" },
          "50%": { opacity: "0.5" },
        },
        typingCursor: {
          "0%,100%": { opacity: "1" },
          "50%": { opacity: "0" },
        },
        shimmer: {
          from: { backgroundPosition: "200% center" },
          to: { backgroundPosition: "-200% center" },
        },
        stampIn: {
          from: { opacity: "0", transform: "scale(0.85) rotate(-2deg)" },
          to: { opacity: "1", transform: "scale(1) rotate(0deg)" },
        },
      },
    },
  },
  plugins: [],
};

export default config;
