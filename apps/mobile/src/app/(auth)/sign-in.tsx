/**
 * Placeholder sign-in screen. Calling `signIn()` establishes the in-memory
 * placeholder session; the root guard then redirects into the `(tabs)` shell.
 * Replace the placeholder action with a real Supabase Auth form in a
 * follow-up ticket.
 */
import { Link } from "expo-router";

import { ScreenScaffold } from "../../components/ScreenScaffold";
import { TacticalButton } from "../../components/TacticalButton";
import { useAuth } from "../../auth/AuthContext";

export default function SignIn(): JSX.Element {
  const { signIn } = useAuth();

  return (
    <ScreenScaffold title="Sign in" subtitle="Mr-Pong — table tennis telemetry">
      <TacticalButton label="Continue" onPress={() => signIn()} />
      <Link href="/(auth)/sign-up">Create an account</Link>
    </ScreenScaffold>
  );
}
