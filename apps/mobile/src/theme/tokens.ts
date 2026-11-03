/**
 * Design tokens for Mr-Pong mobile Skia HUD & tactical telemetry surfaces.
 * Mirrors `apps/mobile/global.css` and `docs/DESIGN.md` 1-to-1.
 */
export const DESIGN_TOKENS = {
  colors: {
    background: "#090D16",
    surface: "#111827",
    foreground: "#F8FAFC",
    primary: "#FF6B00",
    courtBlue: "#1E40AF",
    success: "#10B981",
    warning: "#F59E0B",
    danger: "#EF4444",
    border: "#1E293B",
    muted: "#94A3B8",
  },
  typography: {
    fontHeading: "SpaceGrotesk-Bold",
    fontSans: "Inter",
    fontMono: "JetBrainsMono-Medium",
  },
  spacing: {
    gridUnitPx: 4,
    cardRadiusPx: 12,
    pillRadiusPx: 8,
    minTouchTargetPt: 44,
  },
} as const;
