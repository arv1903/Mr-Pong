import type { GuidelineCategory, GuidelineMediaKind } from "../../types/api";
import type { SessionAnalysisResult } from "../../types/telemetry";

interface GuidelineCatalogEntry {
  readonly slug: string;
  readonly title: string;
  readonly category: GuidelineCategory;
  readonly summary: string;
  readonly steps: readonly string[];
  readonly related_rule_ids: readonly string[];
  readonly media: readonly {
    readonly kind: GuidelineMediaKind;
    readonly path: string;
    readonly alt_text: string;
  }[];
}

export const MOCK_STORAGE_BASE_URL = "http://127.0.0.1:54321";

/** Verbatim copy of services/api/data/guidelines.json (parity is asserted in api-service.test.ts). */
export const MOCK_GUIDELINE_CATALOG: readonly GuidelineCatalogEntry[] = [
  {
    "slug": "setup-side-diagonal-camera",
    "title": "Side-diagonal camera setup",
    "category": "setup",
    "summary": "Film from a raised diagonal behind your playing corner so the whole table and your full body stay in frame.",
    "steps": [
      "Place the tripod 1.5–2.5 m behind and to the side of your playing corner, lens at about 1.6 m.",
      "Tilt down until all four table corners and the net are visible with margin on every edge.",
      "Keep your body visible from head to ankles through your whole hitting zone.",
      "Lock landscape orientation and do not move the phone after calibrating."
    ],
    "related_rule_ids": [],
    "media": []
  },
  {
    "slug": "setup-end-line-camera",
    "title": "End-line camera setup",
    "category": "setup",
    "summary": "Film straight down the table from behind your end line for the most accurate left-right placement.",
    "steps": [
      "Center the tripod 2–3 m behind your end line, lens at about 1.8 m.",
      "Frame the full table length with the far end line clearly visible above the net.",
      "Step slightly aside of center so your body does not hide the near table corners.",
      "Lock landscape orientation and do not move the phone after calibrating."
    ],
    "related_rule_ids": [],
    "media": []
  },
  {
    "slug": "setup-four-corner-calibration",
    "title": "Four-corner table calibration",
    "category": "setup",
    "summary": "Mark the four outer table corners so bounces can be mapped to the 2740 × 1525 mm ITTF table.",
    "steps": [
      "Drag the handles to the outer edges of the table corners in order: top-left, top-right, bottom-right, bottom-left.",
      "Zoom the loupe and snap each handle onto the white edge line, not the table shadow.",
      "Check that the outline is a clean four-sided shape; crossed or collinear corners are rejected.",
      "Recalibrate any time the phone or the table moves."
    ],
    "related_rule_ids": [],
    "media": []
  },
  {
    "slug": "placement-baseline-depth",
    "title": "Push your bounces deep to the baseline",
    "category": "placement",
    "summary": "Deep balls landing within 420 mm of the end line take time away from your opponent; mid-table balls invite their attack.",
    "steps": [
      "Place a towel target 300 mm inside the far end line.",
      "Play 3 × 20 crosscourt topspin loops aiming past the 2320 mm mark.",
      "Once over half of your bounces land deep, alternate wide forehand and wide backhand corners every second ball."
    ],
    "related_rule_ids": [
      "PLACEMENT_SHALLOW_MID_TABLE",
      "PLACEMENT_DEEP_PRESSURE_PASS"
    ],
    "media": []
  },
  {
    "slug": "stance-knee-flexion",
    "title": "Stay low: knee flexion at contact",
    "category": "stance",
    "summary": "An athletic base keeps knee flexion between 125° and 148° at contact; above 155° you are standing too upright.",
    "steps": [
      "Set feet slightly wider than shoulder width with weight on the balls of the feet.",
      "Shadow-step Falkenberg footwork (backhand, forehand, wide forehand) keeping hip height level.",
      "Keep knees bent below 145° through every contact."
    ],
    "related_rule_ids": [
      "STANCE_HIGH_KNEE_ANGLE"
    ],
    "media": []
  },
  {
    "slug": "stroke-forehand-elbow-angle",
    "title": "Keep the elbow bent on forehand topspin",
    "category": "stroke_mechanics",
    "summary": "Contact forehand topspin with the elbow at 105–135°; a locked arm above 158° loses forearm snap.",
    "steps": [
      "Start the stroke with the elbow at about 120°.",
      "Accelerate the forearm through contact, closing to about 95° on the follow-through.",
      "Drill it with multi-ball forehand loops before adding footwork."
    ],
    "related_rule_ids": [
      "STROKE_LOCKED_ELBOW_FOREHAND"
    ],
    "media": []
  },
  {
    "slug": "recovery-split-step",
    "title": "Recover to ready stance with a split-step",
    "category": "recovery",
    "summary": "Return to a ready stance quickly after each stroke; recovery slower than 550 ms leaves you late for the next ball.",
    "steps": [
      "Finish the follow-through and bring the racket back in front of your body.",
      "Make a small split-step hop within 350 ms of ball contact, before the ball crosses the net.",
      "Land balanced on both feet, ready to move either way."
    ],
    "related_rule_ids": [
      "RECOVERY_LATENCY_HIGH"
    ],
    "media": []
  }
];

/** Output of the real analysis pipeline for a 1 bounce / 1 stroke / 4 recommendation rally. */
export const MOCK_ANALYSIS_RESULT: SessionAnalysisResult = {
  "session_id": "mock-session-001",
  "camera_preset": "side_diagonal",
  "quad_area_px": 500000.0,
  "homography_matrix": [
    [
      2.7399999999999993,
      5.5511151231257815e-17,
      -273.99999999999994
    ],
    [
      -5.95079541199084e-17,
      3.0499999999999994,
      -609.9999999999999
    ],
    [
      -1.1182311907044198e-19,
      -4.7510672971814436e-36,
      1.0
    ]
  ],
  "bounces": [
    {
      "id": "mock-session-001-bounce-11",
      "frame_index": 11,
      "timestamp_ms": 183.0,
      "pixel_u": 800.0,
      "pixel_v": 440.0,
      "table_x_mm": 1918.0,
      "table_y_mm": 732.0,
      "depth_zone": "middle",
      "lateral_zone": "center",
      "side": "far",
      "confidence": 0.96
    }
  ],
  "strokes": [
    {
      "id": "mock-session-001-stroke-9",
      "start_frame": 8,
      "contact_frame": 9,
      "end_frame": 10,
      "stroke_type": "forehand_drive",
      "elbow_angle_deg": 180.0,
      "knee_flexion_deg": 175.42,
      "shoulder_hip_separation_deg": 0.0,
      "recovery_time_ms": 625.0,
      "wrist_speed_px_s": 3766.54
    }
  ],
  "recommendations": [
    {
      "id": "mock-session-001-rec-depth-01",
      "rule_id": "PLACEMENT_SHALLOW_MID_TABLE",
      "severity": "critical",
      "category": "placement",
      "headline": "Balls are landing mid-table in your opponent's attack zone",
      "metric_evidence": "Only 0% of bounces reached the deep 420mm baseline zone (1/1 landed mid-table).",
      "prescribed_drill": "Place a towel target 300mm inside the far baseline and execute 3x20 crosscourt topspin loops aiming past the 2320mm mark."
    },
    {
      "id": "mock-session-001-rec-stance-01",
      "rule_id": "STANCE_HIGH_KNEE_ANGLE",
      "severity": "critical",
      "category": "stance",
      "headline": "Stance is too upright at stroke contact",
      "metric_evidence": "Mean knee flexion angle was 175.4 deg (optimal athletic base is 125-148 deg).",
      "prescribed_drill": "Shadow-step Falkenberg footwork (BH-FH-Wide FH) keeping hip height level and knees flexed below 145 deg."
    },
    {
      "id": "mock-session-001-rec-mechanics-01",
      "rule_id": "STROKE_LOCKED_ELBOW_FOREHAND",
      "severity": "warning",
      "category": "stroke_mechanics",
      "headline": "Locked elbow reduces forearm snap on forehand topspin",
      "metric_evidence": "1 forehand stroke(s) exceeded 158 deg elbow extension (peak 180.0 deg; target contact angle is 105-135 deg).",
      "prescribed_drill": "Multi-ball forehand loop drill: start at 120 deg elbow angle and accelerate the forearm to 95 deg through contact."
    },
    {
      "id": "mock-session-001-rec-recovery-01",
      "rule_id": "RECOVERY_LATENCY_HIGH",
      "severity": "warning",
      "category": "recovery",
      "headline": "Slow neutral-position recovery after stroke completion",
      "metric_evidence": "1 stroke(s) took >550ms to return to ready stance (peak 625ms).",
      "prescribed_drill": "Insert a mandatory split-step hop within 350ms of ball contact before the ball crosses the net."
    }
  ]
};
