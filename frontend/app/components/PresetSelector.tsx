"use client";

interface Preset {
  id: string;
  label: string;
  description: string;
  icon: string;
  collections: string;
}

const PRESETS: Preset[] = [
  {
    id: "bail_application",
    label: "Bail Application",
    description: "Analyse bail eligibility — CrPC 437/438/439, SC guidelines",
    icon: "⚖",
    collections: "Corpus + Precedents",
  },
  {
    id: "fir_analysis",
    label: "FIR Analysis",
    description: "Verify IPC/BNS sections, spot gaps, assess quashing viability",
    icon: "§",
    collections: "Corpus + Precedents",
  },
  {
    id: "contract_review",
    label: "Contract Review",
    description: "Enforceability, unfair clauses, risk assessment per provision",
    icon: "📋",
    collections: "Corpus only",
  },
  {
    id: "charge_sheet",
    label: "Charge Sheet",
    description: "Review challan, discharge viability, defence arguments",
    icon: "⚑",
    collections: "Corpus + Precedents",
  },
  {
    id: "judgment_summary",
    label: "Judgment Summary",
    description: "Ratio, obiter dicta, impact on precedent",
    icon: "🏛",
    collections: "Precedents",
  },
  {
    id: "base_system",
    label: "Custom Query",
    description: "Open-ended legal analysis across all collections",
    icon: "◈",
    collections: "All collections",
  },
];

interface PresetSelectorProps {
  selected: string;
  onChange: (preset: string) => void;
}

export default function PresetSelector({ selected, onChange }: PresetSelectorProps) {
  return (
    <div className="flex flex-col gap-2">
      {/* Section header */}
      <div className="divider mb-1">
        <span>Analysis Mode</span>
      </div>

      <div className="flex flex-col gap-1.5">
        {PRESETS.map((preset) => {
          const isSelected = selected === preset.id;
          return (
            <button
              key={preset.id}
              onClick={() => onChange(preset.id)}
              className="w-full text-left transition-all duration-200 group"
              style={{
                background: isSelected ? "var(--gold-glow)" : "transparent",
                border: `1px solid ${isSelected ? "var(--border-gold)" : "var(--border-subtle)"}`,
                borderRadius: 2,
                padding: "10px 12px",
                cursor: "pointer",
              }}
              onMouseEnter={(e) => {
                if (!isSelected) {
                  e.currentTarget.style.background = "var(--bg-surface)";
                  e.currentTarget.style.borderColor = "var(--border-default)";
                }
              }}
              onMouseLeave={(e) => {
                if (!isSelected) {
                  e.currentTarget.style.background = "transparent";
                  e.currentTarget.style.borderColor = "var(--border-subtle)";
                }
              }}
            >
              <div className="flex items-start gap-2.5">
                {/* Icon */}
                <span
                  className="mt-0.5 text-base leading-none shrink-0"
                  style={{
                    color: isSelected ? "var(--gold-bright)" : "var(--text-muted)",
                    transition: "color 0.2s",
                  }}
                >
                  {preset.icon}
                </span>

                <div className="flex flex-col gap-0.5 min-w-0">
                  {/* Title */}
                  <span
                    className="font-display text-sm block leading-tight"
                    style={{
                      color: isSelected ? "var(--gold-bright)" : "var(--text-primary)",
                      letterSpacing: "0.04em",
                      transition: "color 0.2s",
                    }}
                  >
                    {preset.label}
                  </span>

                  {/* Description */}
                  <span
                    className="font-body text-xs leading-snug block"
                    style={{ color: "var(--text-muted)", fontSize: "0.78rem" }}
                  >
                    {preset.description}
                  </span>

                  {/* Collections badge */}
                  {isSelected && (
                    <span
                      className="font-mono text-xs mt-1 animate-fade-in"
                      style={{ color: "var(--gold-dim)", fontSize: "0.65rem", letterSpacing: "0.08em" }}
                    >
                      {preset.collections}
                    </span>
                  )}
                </div>
              </div>
            </button>
          );
        })}
      </div>
    </div>
  );
}
