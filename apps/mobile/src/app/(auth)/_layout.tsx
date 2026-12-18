/**
 * Auth stack layout. Renders the unauthenticated journey (sign in / sign up)
 * as a native stack. If a session already exists, redirect into the tab shell
 * so the auth screens are never shown to an authenticated user.
 */
import { Redirect, Stack } from "expo-router";

import { useAuth } from "../../auth/AuthContext";
import { theme } from "../../theme/theme";

export default function AuthLayout(): JSX.Element {
  const { isAuthenticated } = useAuth();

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
