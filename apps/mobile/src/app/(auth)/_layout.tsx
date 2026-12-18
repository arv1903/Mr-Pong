/**
 * Auth stack layout. Renders the unauthenticated journey (sign in / sign up)
 * as a native stack. If a session already exists, redirect into the tab shell
 * so the auth screens are never shown to an authenticated user.
 */
import { Redirect, Stack } from "expo-router";
import { ActivityIndicator, StyleSheet, View } from "react-native";

import { useAuth } from "../../auth/AuthContext";
import { theme } from "../../theme/theme";

export default function AuthLayout() {
  const { isAuthenticated, isLoading } = useAuth();

  // Wait for the initial session restore before deciding. Without this, a
  // Supabase-backed `isLoading: true` would momentarily read as
  // unauthenticated and flash the auth stack to a signed-in user.
  if (isLoading) {
    return (
      <View style={styles.loading}>
        <ActivityIndicator color={theme.colors.primary} />
      </View>
    );
  }

  if (isAuthenticated) {
    return <Redirect href="/(tabs)" />;
  }

  return (
    <Stack
      screenOptions={{
        headerShown: false,
        contentStyle: { backgroundColor: theme.colors.background },
      }}
    >
      <Stack.Screen name="sign-in" />
      <Stack.Screen name="sign-up" />
    </Stack>
  );
}

const styles = StyleSheet.create({
  loading: {
    flex: 1,
    alignItems: "center",
    justifyContent: "center",
    backgroundColor: theme.colors.background,
  },
});
