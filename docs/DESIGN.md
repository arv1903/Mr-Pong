# DESIGN — Mr-Pong

> **How to use this file.** It is the source of design and UI truth: brand voice, visual tokens, approved references, component primitives, motion behaviors, and visual baselines. Tokens come from the project's actual CSS/design system, not an invented global palette. Visual baseline approvals belong to the user, not the implementing agent.

## Approved References & Inspiration

- **Approved References:** Professional sports telemetry & swing/rally vision analyzers (HomeCourt, SwingVision, TrackMan mobile HUDs) paired with ITTF tournament broadcast court graphics.
- **What to Borrow:** High-contrast dark-room camera viewfinders, crisp Skia vector overlays for court homography grids and ball bounce heatmaps, tabular monospace telemetry readouts (`km/h`, `mm` depth, elbow/knee angles in degrees), and thumb-friendly bottom control sheets for tripod operation.
- **What to Avoid:** Low-contrast light-mode overlays over live video feeds, cluttered chart chrome that obscures the table geometry, non-tabular numbers that jitter during playback, and decorative animations that compete with 60fps camera HUD rendering.

## Brand Voice & Content Hierarchy

- **Tone & Voice:** Precise, athletic, tactical, and biomechanically grounded. Coaching cues read like a concise table tennis coach at courtside ("Contact 12 cm earlier in front of hip; knee flexion dropped below 145° on backhand recovery").
- **Heading & Copy Rhythm:** Short uppercase section telemetry headers, bold tabular metric callouts, and 1–2 sentence actionable drill prescriptions with explicit target thresholds.
- **Visual Density:** Compact data-dense sports telemetry HUD on dark slate surfaces designed for dimly lit table tennis clubs and gyms.

## Design Tokens

*(Derived strictly from `apps/mobile/global.css` `@theme` / `:root` and `apps/mobile/src/theme/tokens.ts` — as of 2026-11-03).*

- **Colors:**
  - Background: `var(--background)` (`#090D16` — Deep Court Slate)
  - Surface / Card: `var(--surface)` (`#111827` — Arena Panel)
  - Foreground / Text: `var(--foreground)` (`#F8FAFC` — Crisp White)
  - Primary / Accent: `var(--primary)` (`#FF6B00` — 3-Star ITTF Ball Amber/Orange)
  - Secondary / Court Surface: `var(--court-blue)` (`#1E40AF` — ITTF Table Blue)
  - Success / Optimal Zone: `var(--success)` (`#10B981` — Deep Placement / Clean Kinematics)
  - Warning / Drift Zone: `var(--warning)` (`#F59E0B` — High Net Clearance / Late Contact)
  - Danger / Fault Zone: `var(--danger)` (`#EF4444` — Out / Net Fault / Poor Recovery)
  - Muted / Border: `var(--border)` (`#1E293B`) / `var(--muted)` (`#94A3B8`)
- **Typography:**
  - Font Family (Heading): `var(--font-heading)` (`SpaceGrotesk-Bold`, system sans fallback)
  - Font Family (Body / Mono): `var(--font-sans)` (`Inter`, system sans) / `var(--font-mono)` (`JetBrainsMono-Medium`, tabular numerals `font-variant-numeric: tabular-nums`)
  - Scale / Line Heights: Metric hero `32px/36px`, Section title `20px/26px`, Body `15px/22px`, HUD badge `12px/16px`
- **Spacing, Radius & Layout:**
  - Radius: `var(--radius)` (`12px` cards, `8px` HUD pills)
  - Container Max Widths: Mobile viewport (`375px–430px` primary, `768px` tablet coach view)
  - Grid / Spacing System: `4px` / `8px` spatial grid (`gap-2` = `8px`, `gap-4` = `16px`, `p-4` = `16px`)

## Component Primitives & Registry Source

- **Base Registry:** React Native / Expo primitives + `@shopify/react-native-skia` for hardware-accelerated canvas overlays (`TableHomographyOverlay`, `BounceHeatmapCanvas`, `PoseSkeletonHUD`).
- **UI Component Directory:** `apps/mobile/src/components/`
- **Prebuilt Primitives Rule:** Never build interactive primitives (dialogs, dropdowns, sheets, tabs, comboboxes) from scratch; scaffold via CLI or MCP and reskin to token parity.

## Interaction & Motion

- **Animation Standard:** `react-native-reanimated` + `@shopify/react-native-skia` for 60fps mobile HUD overlays; `motion` / CSS transitions for web/preview surfaces.
- **Hover & Focus:** High-contrast accessible touch targets ($\ge 44\times 44\text{ pt}$ for tripod adjustments) and visible focus rings (`focus-visible:ring-2`).
- **Motion Tokens:** `180ms` cubic-bezier `(0.22, 1, 0.36, 1)` for HUD sheet transitions; zero interpolation lag on 4-corner calibration loupe handles.
- **Reduced Motion:** Respect `AccessibilityInfo.isReduceMotionEnabled()` / `prefers-reduced-motion: reduce`; disable trajectory trail particle animations when active.

## Asset Inventory & Licensing

- **Icons:** Lucide (`lucide-react-native`)
- **Images / Illustrations:** Programmatic Skia vector court diagrams ($2740\text{ mm} \times 1525\text{ mm}$ scaled SVG/Canvas geometry); no unlicensed external raster assets.
- **Brand Logos:** Custom SVG table-tennis trajectory mark (`apps/mobile/src/components/`).

## Approved Baselines & Visual Proof

- **Visual Baseline Status:** unapproved (as of 2026-11-03)
- **Approved Screenshot Paths:**
  - Desktop (1280px): Pending
  - Tablet (768px): Pending
  - Mobile (375px): Pending
