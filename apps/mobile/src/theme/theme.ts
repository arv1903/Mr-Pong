/**
 * Mr-Pong design system — typed theme derived strictly from the project's
 * existing tokens (`apps/mobile/global.css` `@theme` / `:root`,
 * `apps/mobile/src/theme/tokens.ts`) and the scale rules documented in
 * `docs/DESIGN.md`. No invented palette: colors, radius and font families
 * re-use `DESIGN_TOKENS`; this module only adds the scale/typography/motion
 * structure that screens and components consume.
 */
import { DESIGN_TOKENS } from "./tokens";

/** Tactical sports telemetry color palette (1-to-1 with `DESIGN_TOKENS.colors`). */
export const colors = DESIGN_TOKENS.colors;

/**
 * 4px / 8px spatial grid (`docs/DESIGN.md` → Spacing System).
 * Index keys map to multiples of the 4px grid unit.
 */
export const spacing = {
  none: 0,
  xs: DESIGN_TOKENS.spacing.gridUnitPx, // 4px
  sm: DESIGN_TOKENS.spacing.gridUnitPx * 2, // 8px  (gap-2)
  md: DESIGN_TOKENS.spacing.gridUnitPx * 3, // 12px
  lg: DESIGN_TOKENS.spacing.gridUnitPx * 4, // 16px (gap-4 / p-4)
  xl: DESIGN_TOKENS.spacing.gridUnitPx * 6, // 24px
  xxl: DESIGN_TOKENS.spacing.gridUnitPx * 8, // 32px
} as const;

/** Border radii (`docs/DESIGN.md` → Radius: 12px cards, 8px HUD pills). */
export const radius = {
  pill: DESIGN_TOKENS.spacing.pillRadiusPx, // 8px
  card: DESIGN_TOKENS.spacing.cardRadiusPx, // 12px
  full: 9999,
} as const;

/** Font families (`docs/DESIGN.md` → Typography). */
export const fonts = {
  heading: DESIGN_TOKENS.typography.fontHeading,
  sans: DESIGN_TOKENS.typography.fontSans,
  mono: DESIGN_TOKENS.typography.fontMono,
} as const;

export interface TypeStyle {
  readonly fontFamily: string;
  readonly fontSize: number;
  readonly lineHeight: number;
}

/**
 * Type scale & line heights (`docs/DESIGN.md` → Scale / Line Heights).
 * `metric` uses tabular mono numerals for jitter-free telemetry readouts.
 */
export const typography = {
  metricHero: { fontFamily: fonts.mono, fontSize: 32, lineHeight: 36 },
  sectionTitle: { fontFamily: fonts.heading, fontSize: 20, lineHeight: 26 },
  body: { fontFamily: fonts.sans, fontSize: 15, lineHeight: 22 },
  hudBadge: { fontFamily: fonts.mono, fontSize: 12, lineHeight: 16 },
} as const satisfies Record<string, TypeStyle>;

/** Minimum accessible touch target for tripod operation (pt). */
export const minTouchTargetPt = DESIGN_TOKENS.spacing.minTouchTargetPt;

/**
 * Motion tokens (`docs/DESIGN.md` → Interaction & Motion).
 * `bezier` is the standard HUD sheet easing curve.
 */
export const motion = {
  hudSheetDurationMs: 180,
  bezier: [0.22, 1, 0.36, 1] as const,
} as const;

/** Aggregate theme object consumed by screens and layout surfaces. */
export const theme = {
  colors,
  spacing,
  radius,
  fonts,
  typography,
  motion,
  minTouchTargetPt,
} as const;

export type Theme = typeof theme;
