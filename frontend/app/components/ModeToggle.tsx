"use client";

import { useEffect, useState } from "react";

interface ModeToggleProps {
  mode: "local" | "online";
  onChange: (mode: "local" | "online") => void;
}

export default function ModeToggle({ mode, onChange }: ModeToggleProps) {
  const [tooltip, setTooltip] = useState(false);

  const descriptions = {
    local: "All inference on your machine via Ollama. Data never leaves your device.",
    online: "E2E Networks cloud endpoint. Faster responses — ChromaDB and all case data still stay local.",
  };

  return (
    <div className="relative flex items-center gap-3">
      {/* Label */}
      <span
        className="font-mono text-xs tracking-widest uppercase cursor-help"
        style={{ color: "var(--text-muted)" }}
        onMouseEnter={() => setTooltip(true)}
        onMouseLeave={() => setTooltip(false)}
      >
        Mode
      </span>

      {/* Toggle pill */}
      <div
        className="relative flex items-center rounded-sm cursor-pointer select-none"
        style={{
          background: "var(--bg-surface)",
          border: "1px solid var(--border-default)",
          padding: "2px",
        }}
      >
        {/* Sliding indicator */}
        <div
          className="absolute top-[2px] bottom-[2px] rounded-sm transition-all duration-300 ease-in-out"
          style={{
            background: "var(--gold-glow)",
            border: "1px solid var(--gold-dim)",
            width: "calc(50% - 2px)",
            left: mode === "local" ? "2px" : "calc(50%)",
          }}
        />

        {/* LOCAL button */}
        <button
          onClick={() => onChange("local")}
          className="relative z-10 font-mono text-xs tracking-widest uppercase transition-colors duration-200"
          style={{
            padding: "5px 14px",
            color: mode === "local" ? "var(--gold-bright)" : "var(--text-muted)",
            letterSpacing: "0.1em",
          }}
        >
          Local
        </button>

        {/* ONLINE button */}
        <button
          onClick={() => onChange("online")}
          className="relative z-10 font-mono text-xs tracking-widest uppercase transition-colors duration-200"
          style={{
            padding: "5px 14px",
            color: mode === "online" ? "var(--gold-bright)" : "var(--text-muted)",
            letterSpacing: "0.1em",
          }}
        >
          Online
        </button>
      </div>

      {/* Status dot */}
      <div className="flex items-center gap-1.5">
        <div
          className="rounded-full"
          style={{
            width: 6,
            height: 6,
            background: mode === "local" ? "#6eff9e" : "#6eb3ff",
            boxShadow: `0 0 6px ${mode === "local" ? "#6eff9e" : "#6eb3ff"}`,
          }}
        />
      </div>

      {/* Tooltip */}
      {tooltip && (
        <div
          className="absolute right-0 top-9 z-50 font-body text-sm animate-fade-in"
          style={{
            background: "var(--bg-elevated)",
            border: "1px solid var(--border-default)",
            color: "var(--text-secondary)",
            padding: "8px 12px",
            borderRadius: 2,
            maxWidth: 280,
            whiteSpace: "normal",
          }}
        >
          <span style={{ color: "var(--gold)", fontFamily: "'Cormorant SC', serif", fontSize: "0.8rem" }}>
            {mode === "local" ? "Local Mode" : "Online Mode"}
          </span>
          <br />
          {descriptions[mode]}
        </div>
      )}
    </div>
  );
}
