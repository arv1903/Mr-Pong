/**
 * Token-consistent placeholder screen scaffold used by the SCRUM-74
 * navigation skeleton. Renders a dark tactical surface with a heading,
 * optional subtitle, and children (e.g. placeholder actions). Real screens
 * replace this with their own composition; it exists so the route skeleton
 * is visually coherent without inventing palette or layout values.
 */
import type { PropsWithChildren } from "react";
import { StyleSheet, Text, View } from "react-native";

import { theme } from "../theme/theme";

export interface ScreenScaffoldProps {
  readonly title: string;
  readonly subtitle?: string;
}

export function ScreenScaffold({
  title,
  subtitle,
  children,
}: PropsWithChildren<ScreenScaffoldProps>): JSX.Element {
  return (
    <View style={styles.container}>
      <Text style={styles.title}>{title}</Text>
      {subtitle !== undefined ? <Text style={styles.subtitle}>{subtitle}</Text> : null}
      {children !== undefined ? <View style={styles.body}>{children}</View> : null}
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: theme.colors.background,
    paddingHorizontal: theme.spacing.lg,
    paddingVertical: theme.spacing.xxl,
    gap: theme.spacing.sm,
    justifyContent: "center",
  },
  title: {
    color: theme.colors.foreground,
    fontFamily: theme.typography.sectionTitle.fontFamily,
    fontSize: theme.typography.sectionTitle.fontSize,
    lineHeight: theme.typography.sectionTitle.lineHeight,
  },
  subtitle: {
    color: theme.colors.muted,
    fontFamily: theme.typography.body.fontFamily,
    fontSize: theme.typography.body.fontSize,
    lineHeight: theme.typography.body.lineHeight,
  },
  body: {
    marginTop: theme.spacing.lg,
    gap: theme.spacing.md,
  },
});
