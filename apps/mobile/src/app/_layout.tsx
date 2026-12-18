/**
 * Root layout for the Mr-Pong Expo Router tree.
 *
 * Mounts the auth seam (`AuthProvider`) and a root `Stack` that hosts two
 * route groups:
 *   - `(auth)`  → unauthenticated auth stack (sign in / sign up)
 *   - `(tabs)`  → authenticated bottom-tab app shell
 *
 * The dark tactical surface from the design system is applied to the stack
 * container; `app.json` already pins `userInterfaceStyle: "dark"`.
 */
import { Stack } from "expo-router";

import { AuthProvider } from "../auth/AuthContext";
import { theme } from "../theme/theme";

export default function RootLayout(): JSX.Element {
  return (
    <AuthProvider>
      <Stack
        screenOptions={{
          headerShown: false,
          contentStyle: { backgroundColor: theme.colors.background },
          animation: "fade",
        }}
      >
        <Stack.Screen name="(auth)" />
        <Stack.Screen name="(tabs)" />
      </Stack>
    </AuthProvider>
  );
}
