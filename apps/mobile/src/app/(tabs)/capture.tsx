/**
 * Capture tab (placeholder). Per `docs/SPEC.md` this runs the 60fps
 * VisionCamera rally recorder with the live framing HUD. Skeleton only.
 */
import { ScreenScaffold } from "../../components/ScreenScaffold";

export default function CaptureTab(): JSX.Element {
  return (
    <ScreenScaffold
      title="Capture"
      subtitle="60fps rally recording and upload trigger will mount here."
    />
  );
}
