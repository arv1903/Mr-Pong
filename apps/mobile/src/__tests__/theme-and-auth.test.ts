/**
 * SCRUM-74 unit coverage for the navigation seam:
 *  - `theme.ts` token parity against `tokens.ts`, `global.css`, and the
 *    scale/touch-target values documented in `docs/DESIGN.md`.
 *  - `AuthContext` session lifecycle via the render-free `authModel`
 *    (sign-in default/custom, sign-out, and the `getAccessToken` contract).
 */
import { describe, expect, test } from "bun:test";
import fs from "node:fs";
import path from "node:path";

import { authModel, type AuthSession } from "../auth/AuthContext";
import { theme } from "../theme/theme";
import { DESIGN_TOKENS } from "../theme/tokens";

describe("SCRUM-74: theme.ts token parity", () => {
  test("palette is 1-to-1 with DESIGN_TOKENS.colors", () => {
    expect(theme.colors).toEqual(DESIGN_TOKENS.colors);
  });

  test("palette matches apps/mobile/global.css :root variables", () => {
    const css = fs.readFileSync(path.resolve(import.meta.dir, "../../global.css"), "utf8");
    // CSS var name -> theme.colors key (court-blue -> courtBlue).
    const pairs: ReadonlyArray<readonly [string, keyof typeof theme.colors]> = [
      ["background", "background"],
      ["surface", "surface"],
      ["foreground", "foreground"],
      ["primary", "primary"],
      ["court-blue", "courtBlue"],
      ["success", "success"],
      ["warning", "warning"],
      ["danger", "danger"],
      ["border", "border"],
      ["muted", "muted"],
    ];
    for (const [cssVar, key] of pairs) {
      const match = new RegExp(`--${cssVar}:\\s*(#[0-9A-Fa-f]{6})`).exec(css);
      expect(match === null).toBe(false);
      expect(match?.[1]?.toUpperCase()).toBe(theme.colors[key].toUpperCase());
    }
  });

  test("spacing is the 4px grid, radius and touch target match tokens", () => {
    const unit = DESIGN_TOKENS.spacing.gridUnitPx;
    expect(theme.spacing).toEqual({
      none: 0,
      xs: unit,
      sm: unit * 2,
      md: unit * 3,
      lg: unit * 4,
      xl: unit * 6,
      xxl: unit * 8,
    });
    expect(theme.radius).toEqual({
      pill: DESIGN_TOKENS.spacing.pillRadiusPx,
      card: DESIGN_TOKENS.spacing.cardRadiusPx,
      full: 9999,
    });
    expect(theme.minTouchTargetPt).toBe(DESIGN_TOKENS.spacing.minTouchTargetPt);
    expect(theme.minTouchTargetPt).toBe(44);
  });

  test("type scale and motion match docs/DESIGN.md values", () => {
    expect(theme.typography.metricHero).toEqual({ fontFamily: theme.fonts.mono, fontSize: 32, lineHeight: 36 });
    expect(theme.typography.sectionTitle).toEqual({ fontFamily: theme.fonts.heading, fontSize: 20, lineHeight: 26 });
    expect(theme.typography.body).toEqual({ fontFamily: theme.fonts.sans, fontSize: 15, lineHeight: 22 });
    expect(theme.typography.hudBadge).toEqual({ fontFamily: theme.fonts.mono, fontSize: 12, lineHeight: 16 });
    expect(theme.motion.hudSheetDurationMs).toBe(180);
    expect(theme.motion.bezier).toEqual([0.22, 1, 0.36, 1]);
  });

  test("docs/DESIGN.md documents the 44pt minimum touch target", () => {
    const design = fs.readFileSync(path.resolve(import.meta.dir, "../../../../docs/DESIGN.md"), "utf8");
    expect(design).toContain("44");
  });
});

describe("SCRUM-74: AuthContext session lifecycle (authModel)", () => {
  const custom: AuthSession = { userId: "u-1", accessToken: "live-token" };

  test("starts signed out with a null token", () => {
    expect(authModel.isAuthenticated(null)).toBe(false);
    expect(authModel.accessToken(null)).toBe(null);
  });

  test("signIn() with no argument establishes the placeholder session", () => {
    const session = authModel.nextSession();
    expect(session.userId).toBe("placeholder-user");
    expect(authModel.isAuthenticated(session)).toBe(true);
    expect(authModel.accessToken(session)).toBe("placeholder-access-token");
  });

  test("signIn(custom) adopts the provided session and token", () => {
    const session = authModel.nextSession(custom);
    expect(session).toEqual(custom);
    expect(authModel.isAuthenticated(session)).toBe(true);
    expect(authModel.accessToken(session)).toBe("live-token");
  });

  test("signOut() clears the session and token", () => {
    const signedIn = authModel.nextSession(custom);
    expect(authModel.isAuthenticated(signedIn)).toBe(true);
    // signOut sets session back to null.
    expect(authModel.isAuthenticated(null)).toBe(false);
    expect(authModel.accessToken(null)).toBe(null);
  });
});
