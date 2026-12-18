/**
 * Minimal token-consistent pressable used by the SCRUM-74 navigation
 * skeleton (e.g. the placeholder sign-in / sign-out actions). Honors the
 * >= 44pt touch target from `docs/DESIGN.md`.
 */
import { Pressable, StyleSheet, Text } from "react-native";

import { theme } from "../theme/theme";

export interface TacticalButtonProps {
  readonly label: string;
  readonly onPress: () => void;
  readonly variant?: "primary" | "surface";
}

export function TacticalButton({
  label,
  onPress,
  variant = "primary",
}: TacticalButtonProps): JSX.Element {
  const isPrimary = variant === "primary";
  return (
    <Pressable
      accessibilityRole="button"
      onPress={onPress}
      style={({ pressed }) => [
        styles.base,
        {
          backgroundColor: isPrimary ? theme.colors.primary : theme.colors.surface,
          borderColor: isPrimary ? theme.colors.primary : theme.colors.border,
          opacity: pressed ? 0.85 : 1,
        },
      ]}
    >
      <Text
        style={[
          styles.label,
          { color: isPrimary ? theme.colors.background : theme.colors.foreground },
        ]}
      >
        {label}
      </Text>
    </Pressable>
  );
}

const styles = StyleSheet.create({
  base: {
    minHeight: theme.minTouchTargetPt,
    borderRadius: theme.radius.pill,
    borderWidth: 1,
    paddingHorizontal: theme.spacing.lg,
    alignItems: "center",
    justifyContent: "center",
  },
  label: {
    fontFamily: theme.typography.body.fontFamily,
    fontSize: theme.typography.body.fontSize,
    lineHeight: theme.typography.body.lineHeight,
  },
});
