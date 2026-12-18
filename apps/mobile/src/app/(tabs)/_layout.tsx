/**
 * Bottom-tab shell for the authenticated app. Tabs map to the core surfaces
 * from the `docs/SPEC.md` route matrix (Home/Sessions, Calibrate, Capture)
 * plus a Profile tab. Guards the group: an unauthenticated user is redirected
 * back to the auth stack.
 *
 * Icons come from `lucide-react-native` (the design-system icon set).
 */
import { Redirect, Tabs } from "expo-router";
import { Crosshair, House, User, Video } from "lucide-react-native";
import { ActivityIndicator, StyleSheet, View } from "react-native";

import { useAuth } from "../../auth/AuthContext";
import { theme } from "../../theme/theme";

export default function TabsLayout() {
  const { isAuthenticated, isLoading } = useAuth();

  // Wait for the initial session restore before guarding. Without this, a
  // deep link into `(tabs)/*` during a Supabase-backed `isLoading: true`
  // would redirect to sign-in before the persisted session is known.
  if (isLoading) {
    return (
      <View style={styles.loading}>
        <ActivityIndicator color={theme.colors.primary} />
      </View>
    );
  }

  if (!isAuthenticated) {
    return <Redirect href="/(auth)/sign-in" />;
  }

  return (
    <Tabs
      screenOptions={{
        headerShown: false,
        tabBarActiveTintColor: theme.colors.primary,
        tabBarInactiveTintColor: theme.colors.muted,
        sceneStyle: { backgroundColor: theme.colors.background },
        tabBarStyle: {
          backgroundColor: theme.colors.surface,
          borderTopColor: theme.colors.border,
        },
      }}
    >
      <Tabs.Screen
        name="index"
        options={{
          title: "Home",
          tabBarIcon: ({ color, size }) => <House color={color} size={size} />,
        }}
      />
      <Tabs.Screen
        name="calibrate"
        options={{
          title: "Calibrate",
          tabBarIcon: ({ color, size }) => <Crosshair color={color} size={size} />,
        }}
      />
      <Tabs.Screen
        name="capture"
        options={{
          title: "Capture",
          tabBarIcon: ({ color, size }) => <Video color={color} size={size} />,
        }}
      />
      <Tabs.Screen
        name="profile"
        options={{
          title: "Profile",
          tabBarIcon: ({ color, size }) => <User color={color} size={size} />,
        }}
      />
    </Tabs>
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
