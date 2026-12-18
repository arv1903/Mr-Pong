/**
 * Token-consistent navigation link used by the SCRUM-74 navigation skeleton
 * (e.g. the placeholder "Create an account" / "Back to sign in" actions).
 *
 * `expo-router`'s `<Link>` renders a plain `<Text>` in React Native, which
 * inherits no color (black `#000000`) and provides no touch target. This
 * wraps it with `asChild` + a styled `Pressable` so the link renders on the
 * dark tactical surface with legible contrast and the >= 44pt touch target
 * required by `docs/DESIGN.md`.
 */
import type { ComponentProps } from "react";
import { Link } from "expo-router";
import { Pressable, StyleSheet, Text } from "react-native";

import { theme } from "../theme/theme";

export interface TacticalLinkProps {
  readonly href: ComponentProps<typeof Link>["href"];
  readonly label: string;
}

export function TacticalLink({ href, label }: TacticalLinkProps) {
  return (
    <Link href={href} asChild>
      <Pressable
        accessibilityRole="link"
        style={({ pressed }) => [styles.base, { opacity: pressed ? 0.7 : 1 }]}
      >
        <Text style={styles.label}>{label}</Text>
      </Pressable>
    </Link>
  );
}

const styles = StyleSheet.create({
  base: {
    minHeight: theme.minTouchTargetPt,
    alignItems: "center",
    justifyContent: "center",
    paddingHorizontal: theme.spacing.lg,
  },
  label: {
    color: theme.colors.primary,
    fontFamily: theme.typography.body.fontFamily,
    fontSize: theme.typography.body.fontSize,
    lineHeight: theme.typography.body.lineHeight,
  },
});
