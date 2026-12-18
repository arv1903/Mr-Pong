/**
 * Token-consistent navigation link used by the SCRUM-74 navigation skeleton
 * (e.g. the placeholder "Create an account" / "Back to sign in" actions).
 *
 * `expo-router`'s `<Link>` renders a plain `<Text>` in React Native, which
 * inherits no color (black `#000000`) and provides no touch target. Wrapping
 * it with `asChild` is not viable either: `asChild` routes the child through
 * Radix `Slot`, whose `mergeProps` spreads `style` as an object and silently
 * flattens a function `style` callback to `{}`, erasing `styles.base`
 * (minHeight 44, padding, alignment) and the pressed opacity.
 *
 * So instead of `<Link asChild>`, this navigates imperatively with
 * `useRouter().push(href)` from a plain `Pressable`, keeping the full styled
 * pressable (legible contrast on the dark surface and the >= 44pt touch
 * target required by `docs/DESIGN.md`).
 */
import type { ComponentProps } from "react";
import { Link, useRouter } from "expo-router";
import { Pressable, StyleSheet, Text } from "react-native";

import { theme } from "../theme/theme";

export interface TacticalLinkProps {
  readonly href: ComponentProps<typeof Link>["href"];
  readonly label: string;
}

export function TacticalLink({ href, label }: TacticalLinkProps) {
  const router = useRouter();

  return (
    <Pressable
      accessibilityRole="link"
      onPress={() => router.push(href)}
      style={({ pressed }) => [styles.base, { opacity: pressed ? 0.7 : 1 }]}
    >
      <Text style={styles.label}>{label}</Text>
    </Pressable>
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
