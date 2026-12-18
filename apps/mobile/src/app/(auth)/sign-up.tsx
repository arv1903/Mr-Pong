/**
 * Placeholder sign-up screen. Mirrors `sign-in` for the skeleton; a later
 * ticket replaces the placeholder action with a real Supabase Auth form.
 */
import { Link } from "expo-router";

import { ScreenScaffold } from "../../components/ScreenScaffold";
import { TacticalButton } from "../../components/TacticalButton";
import { useAuth } from "../../auth/AuthContext";

export default function SignUp(): JSX.Element {
  const { signIn } = useAuth();

  return (
    <ScreenScaffold title="Create account" subtitle="Set up your player profile">
      <TacticalButton label="Create account" onPress={() => signIn()} />
      <Link href="/(auth)/sign-in">Back to sign in</Link>
    </ScreenScaffold>
  );
}
