/**
 * Entry route. Acts as the navigation guard between the auth stack and the
 * authenticated tab shell: it redirects to `(tabs)` when a session exists and
 * to `(auth)` otherwise. Keeping the guard here (rather than in `_layout`)
 * avoids redirect loops while each group renders its own layout.
 */
import { Redirect } from "expo-router";
import { ActivityIndicator, View } from "react-native";

import { useAuth } from "../auth/AuthContext";
import { theme } from "../theme/theme";

export default function Index(): JSX.Element {
  const { isAuthenticated, isLoading } = useAuth();

  if (isLoading) {
    return (
      <View
        style={{
          flex: 1,
          alignItems: "center",
          justifyContent: "center",
          backgroundColor: theme.colors.background,
        }}
      >
        <ActivityIndicator color={theme.colors.primary} />
      </View>
    );
  }

  return <Redirect href={isAuthenticated ? "/(tabs)" : "/(auth)/sign-in"} />;
}
