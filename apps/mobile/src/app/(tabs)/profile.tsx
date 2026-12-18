/**
 * Profile tab (placeholder). Includes a sign-out action wired to the auth
 * seam so the guard routes back to the auth stack — exercising the full
 * Auth ↔ Tabs navigation flow for SCRUM-74.
 */
import { ScreenScaffold } from "../../components/ScreenScaffold";
import { TacticalButton } from "../../components/TacticalButton";
import { useAuth } from "../../auth/AuthContext";

export default function ProfileTab(): JSX.Element {
  const { signOut } = useAuth();

  return (
    <ScreenScaffold title="Profile" subtitle="Player settings and preferences.">
      <TacticalButton label="Sign out" variant="surface" onPress={signOut} />
    </ScreenScaffold>
  );
}
