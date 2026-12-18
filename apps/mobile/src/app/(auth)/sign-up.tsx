/**
 * Placeholder sign-up screen. Mirrors `sign-in` for the skeleton; a later
 * ticket replaces the placeholder action with a real Supabase Auth form.
 */
import { ScreenScaffold } from "../../components/ScreenScaffold";
import { TacticalButton } from "../../components/TacticalButton";
import { TacticalLink } from "../../components/TacticalLink";
import { useAuth } from "../../auth/AuthContext";

export default function SignUp() {
  const { signIn } = useAuth();

  return (
    <ScreenScaffold title="Create account" subtitle="Set up your player profile">
      <TacticalButton label="Create account" onPress={() => signIn()} />
      <TacticalLink href="/(auth)/sign-in" label="Back to sign in" />
    </ScreenScaffold>
  );
}
