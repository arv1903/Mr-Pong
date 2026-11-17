"""Pure deterministic biomechanical and tactical coaching rule engine for Mr-Pong."""

from __future__ import annotations

from ..schemas import BounceEvent, CoachingRecommendation, StrokeEvent


def generate_coaching_report(
    session_id: str,
    bounces: list[BounceEvent],
    strokes: list[StrokeEvent],
) -> list[CoachingRecommendation]:
    """Evaluate deterministic kinematic and bounce placement rules.

    Zero external LLM calls: every recommendation is strictly reproducible from
    measured table coordinates and joint angles.
    """
    recommendations: list[CoachingRecommendation] = []

    if bounces:
        deep_count = sum(1 for b in bounces if b.depth_zone == "deep")
        middle_count = sum(1 for b in bounces if b.depth_zone == "middle")
        deep_ratio = deep_count / len(bounces)
        mid_ratio = middle_count / len(bounces)

        if deep_ratio < 0.35 and mid_ratio >= 0.45:
            recommendations.append(
                CoachingRecommendation(
                    id=f"{session_id}-rec-depth-01",
                    rule_id="PLACEMENT_SHALLOW_MID_TABLE",
                    severity="critical",
                    category="placement",
                    headline="Balls are landing mid-table in your opponent's attack zone",
                    metric_evidence=(
                        f"Only {deep_ratio * 100:.0f}% of bounces reached the deep 420mm "
                        f"baseline zone ({middle_count}/{len(bounces)} landed mid-table)."
                    ),
                    prescribed_drill=(
                        "Place a towel target 300mm inside the far baseline and execute 3x20 "
                        "crosscourt topspin loops aiming past the 2320mm mark."
                    ),
                )
            )
        elif deep_ratio >= 0.55:
            recommendations.append(
                CoachingRecommendation(
                    id=f"{session_id}-rec-depth-02",
                    rule_id="PLACEMENT_DEEP_PRESSURE_PASS",
                    severity="positive",
                    category="placement",
                    headline="Strong baseline depth pressure maintained",
                    metric_evidence=(
                        f"{deep_ratio * 100:.0f}% ({deep_count}/{len(bounces)}) of your shots "
                        "landed in the deep baseline zone within 420mm of the endline."
                    ),
                    prescribed_drill=(
                        "Maintain depth while alternating wide forehand and wide backhand "
                        "corners every 2nd ball."
                    ),
                )
            )

    if strokes:
        avg_knee_deg = sum(s.knee_flexion_deg for s in strokes) / len(strokes)
        if avg_knee_deg > 155.0:
            recommendations.append(
                CoachingRecommendation(
                    id=f"{session_id}-rec-stance-01",
                    rule_id="STANCE_HIGH_KNEE_ANGLE",
                    severity="critical",
                    category="stance",
                    headline="Stance is too upright at stroke contact",
                    metric_evidence=(
                        f"Mean knee flexion angle was {avg_knee_deg:.1f} deg "
                        "(optimal athletic base is 125-148 deg)."
                    ),
                    prescribed_drill=(
                        "Shadow-step Falkenberg footwork (BH-FH-Wide FH) keeping hip height "
                        "level and knees flexed below 145 deg."
                    ),
                )
            )

        overextended_loops = [
            s
            for s in strokes
            if s.stroke_type in ("forehand_loop", "forehand_drive")
            and s.elbow_angle_deg > 158.0
        ]
        if overextended_loops:
            worst_elbow = max(s.elbow_angle_deg for s in overextended_loops)
            recommendations.append(
                CoachingRecommendation(
                    id=f"{session_id}-rec-mechanics-01",
                    rule_id="STROKE_LOCKED_ELBOW_FOREHAND",
                    severity="warning",
                    category="stroke_mechanics",
                    headline="Locked elbow reduces forearm snap on forehand topspin",
                    metric_evidence=(
                        f"{len(overextended_loops)} forehand stroke(s) exceeded 158 deg elbow "
                        f"extension (peak {worst_elbow:.1f} deg; target contact angle is "
                        "105-135 deg)."
                    ),
                    prescribed_drill=(
                        "Multi-ball forehand loop drill: start at 120 deg elbow angle and "
                        "accelerate the forearm to 95 deg through contact."
                    ),
                )
            )

        slow_recoveries = [s for s in strokes if s.recovery_time_ms > 550.0]
        if slow_recoveries:
            max_rec = max(s.recovery_time_ms for s in slow_recoveries)
            recommendations.append(
                CoachingRecommendation(
                    id=f"{session_id}-rec-recovery-01",
                    rule_id="RECOVERY_LATENCY_HIGH",
                    severity="warning",
                    category="recovery",
                    headline="Slow neutral-position recovery after stroke completion",
                    metric_evidence=(
                        f"{len(slow_recoveries)} stroke(s) took >550ms to return to ready "
                        f"stance (peak {max_rec:.0f}ms)."
                    ),
                    prescribed_drill=(
                        "Insert a mandatory split-step hop within 350ms of ball contact "
                        "before the ball crosses the net."
                    ),
                )
            )

    return recommendations
