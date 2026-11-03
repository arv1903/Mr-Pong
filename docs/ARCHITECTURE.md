# ARCHITECTURE — Mr-Pong

> **How to use this file.** `docs/PRODUCT.md` defines the product purpose and requirements, and `docs/SPEC.md`
> defines exact commands and release gates. This file defines *how it is built* — the boundaries,
> the flow, and the decisions that are expensive to reverse. Write this file for someone about to add a feature: they need
> to know where the seams are. Delete unanswered `<angle-bracket>` prompts rather than guessing.
>
> **Keep it about structure, not behaviour.** If a section restates what the code obviously
> does, cut it. The value here is the *why* behind a boundary, and the rules that are invisible
> from any single file.

## System shape

```mermaid
flowchart LR
  subgraph Mobile["apps/mobile (React Native + Expo + VisionCamera + Skia)"]
    HUD["4-Corner Homography Calibration & 60fps Capture HUD"]
    ReportUI["Skia 2D Bounce Heatmap + Stroke & Coaching View"]
  end

  subgraph API["services/api (Python FastAPI)"]
    AnalyzeEP["POST /api/v1/sessions/analyze"]
  end

  subgraph ML["ml/ (mr_pong_ml — PyTorch / Geometry / Rules)"]
    Calib["calibration: 4-Point DLT Homography (2740x1525mm)"]
    TrackNet["tracking: TrackNet 3-Frame Ball Heatmap & Bounce Detector"]
    Pose["pose: Keypoint Kinematics & Temporal Stroke Classifier"]
    Coach["coaching: Deterministic Biomechanical Rule Engine"]
  end

  subgraph Supabase["Supabase (Auth + Postgres + Storage)"]
    Auth["Supabase Auth (JWT)"]
    Storage[("Storage: rally-videos")]
    DB[("Postgres: sessions, bounces, strokes, coaching_reports")]
  end

  HUD -->|Upload MP4| Storage
  HUD -->|JWT + Calibration + Frame Telemetry| AnalyzeEP
  AnalyzeEP --> Calib
  AnalyzeEP --> TrackNet
  AnalyzeEP --> Pose
  Calib --> TrackNet
  TrackNet --> Coach
  Pose --> Coach
  Coach -->|Structured Analysis Payload| AnalyzeEP
  AnalyzeEP -->|Persist Session + Telemetry| DB
  DB -->|RLS-Protected Read| ReportUI
```

## Module boundaries

### `apps/mobile` (React Native / Expo Client)
- **Owns:** Camera capture (`react-native-vision-camera`), interactive 4-corner table calibration UI, client-side homography preview math (`apps/mobile/src/lib/homography.ts`), Skia canvas rendering (`BounceHeatmap`, `TableHomographyOverlay`), and Supabase client session state.
- **Exposes:** Expo Router screen tree (`apps/mobile/src/app/`) and shared TypeScript telemetry contracts (`apps/mobile/src/types/telemetry.ts`).
- **Must not:** Import Python ML code, hardcode Supabase service-role credentials, or mutate coaching recommendations outside the deterministic backend contract.
- **Enforced by:** TypeScript strict mode (`bun run typecheck`) and workspace package boundaries.

### `ml` (`mr_pong_ml` Python Package)
- **Owns:** Pure computer-vision geometry, TrackNet 3-frame heatmap trajectory & bounce kinematics (`ml/src/mr_pong_ml/tracking/`), 4-corner planar homography to ITTF table coordinates $2740\text{ mm} \times 1525\text{ mm}$ (`ml/src/mr_pong_ml/calibration/`), pose keypoint angle extraction & stroke classification (`ml/src/mr_pong_ml/pose/`), and the deterministic biomechanical coaching rule engine (`ml/src/mr_pong_ml/coaching/`).
- **Exposes:** `mr_pong_ml.pipeline.analyze_rally_session` and typed dataclasses in `mr_pong_ml.schemas`.
- **Must not:** Import FastAPI/HTTP request objects, manage database connections, or call external LLM network APIs during inference.
- **Enforced by:** Python module structure and unit tests (`ml/tests/`) running with zero network or web-framework dependencies.

### `services/api` (FastAPI Analysis Service)
- **Owns:** HTTP request validation, authentication verification, invocation of `mr_pong_ml.pipeline`, and persistence of analysis results to Supabase.
- **Exposes:** `services/api/main.py` (`GET /health`, `POST /api/v1/sessions/analyze`) and `services/api/schemas.py`.
- **Must not:** Implement custom CV geometry or coaching heuristics inline — all domain math lives in `mr_pong_ml`.
- **Enforced by:** Review and contract tests (`services/api/tests/`).

### `supabase` (Database Schema & RLS Migrations)
- **Owns:** Relational integrity (`sessions`, `table_calibrations`, `ball_bounces`, `player_strokes`, `coaching_reports`), table coordinate check constraints ($X \in [0, 2740]$, $Y \in [0, 1525]$), and Row-Level Security (`auth.uid() = user_id`).
- **Exposes:** Declarative SQL migrations in `supabase/migrations/`.
- **Must not:** Allow anonymous cross-tenant reads or accept out-of-bounds table coordinates.
- **Enforced by:** PostgreSQL `CHECK` constraints and `ROW LEVEL SECURITY` policies.

## Data flow

1. **Calibration & Entry (`apps/mobile` -> `services/api`)** — User aligns the 4 outer corners of the ITTF table in the mobile HUD (`top-left`, `top-right`, `bottom-right`, `bottom-left`) for either a `side_diagonal` or `end_line` camera preset. Validation rejects degenerate/collinear polygons (area $\le 0$ or self-intersecting quad) before upload.
2. **Transform (`ml/src/mr_pong_ml/pipeline.py`)** —
   - `compute_table_homography` solves the $3\times 3$ Direct Linear Transform (DLT) homography matrix $H$ mapping image pixels $(u, v)$ to table coordinates $(X \in [0, 2740]\text{ mm}, Y \in [0, 1525]\text{ mm})$. Fails with `CalibrationError` if the 4 corners are singular.
   - `detect_bounces_from_trajectory` processes 3-frame TrackNet ball observations, identifies local vertical velocity reversals ($\Delta v_y$ sign flip from downward to upward in image space), projects the contact point via $H$, and filters out off-table trajectories.
   - `classify_strokes_from_poses` computes elbow flexion, knee flexion, shoulder-hip separation, and wrist velocity across pose windows to classify each hit (`forehand_loop`, `forehand_drive`, `backhand_drive`, `backhand_push`, `serve`) and measure stance recovery time.
   - `generate_coaching_report` applies deterministic biomechanical and tactical thresholds (e.g., shallow bounce depth $< 60\%$, knee flexion $> 155^\circ$ indicating upright stiff stance, slow recovery $> 650\text{ ms}$, or over-extended elbow $> 160^\circ$ on loop contact) to emit prioritized `CoachingRecommendation` items.
3. **Persist (`Supabase Postgres`)** — Analysis output writes atomically to `sessions`, `ball_bounces`, `player_strokes`, and `coaching_reports`. Fails if any bounce violates $X \in [0, 2740]$ or $Y \in [0, 1525]$.
4. **Respond (`services/api` -> `apps/mobile`)** — Returns a validated `SessionAnalysisResponse` JSON payload rendered by the mobile Skia heatmap and coaching views.

**Transactions:** Persisting a session analysis report and its child bounce, stroke, and coaching rows is logically atomic per `session_id`; re-analyzing a session replaces child telemetry rows in a single transaction.

**Idempotency:** `POST /api/v1/sessions/analyze` is deterministic and idempotent for a given `(session_id, calibration_corners, ball_observations, pose_frames)` input because the coaching engine uses pure deterministic biomechanical rules with zero stochastic LLM sampling.

## External services

| Service | Used for | If it is down | Fallback |
|---|---|---|---|
| Supabase Auth | User sign-in & JWT verification | New sign-ins fail | Cached mobile session token until expiry |
| Supabase Postgres | Storing match sessions, bounces, strokes, coaching reports | Cloud sync & history fetch fail | Local mobile session cache (`apps/mobile`) holds unsynced analysis |
| Supabase Storage | Storing recorded rally `.mp4` clips | Raw video upload fails | Telemetry JSON analysis still runs and persists |
| Python FastAPI + ML Service (`services/api`) | Running TrackNet + Pose + Coaching post-analysis | Deep post-analysis requests queue/fail | Client-side 4-corner homography preview still works offline on device |

**Secrets:** Stored in `~/.omp/agent/.env` or local `.env` (gitignored) and referenced strictly by environment-variable name (`EXPO_PUBLIC_SUPABASE_URL`, `EXPO_PUBLIC_SUPABASE_ANON_KEY`, `SUPABASE_SERVICE_ROLE_KEY`, `MR_PONG_TRACKNET_WEIGHTS_PATH`).

## State model

- **Source of truth:** Supabase PostgreSQL (`sessions`, `ball_bounces`, `player_strokes`, `coaching_reports`) for persisted match history; `mr_pong_ml` deterministic pipeline for computed telemetry.
- **Caches:** Mobile client caches completed `SessionAnalysisResponse` payloads locally by `session_id`; immutable once status is `completed` unless explicitly re-analyzed.
- **Client state:** `apps/mobile` maintains ephemeral live camera state (4 calibration corner handles, active recording timer, framing status) and reconciles completed session reports from the API response.
- **Conflict resolution:** Server-authoritative per `session_id` analysis run (`services/api` + `mr_pong_ml` output overwrites draft telemetry).

## Decisions worth not re-litigating

| Decision | Chosen | Because | ADR |
|---|---|---|---|
| CV inference topology & coaching engine | Hybrid Edge HUD + Python FastAPI/PyTorch (`TrackNet` + Pose) + Pure Deterministic Biomechanical Rules + Supabase | Preserves 60fps mobile camera/calibration UX without thermal throttling while keeping post-analysis 100% reproducible, offline-testable, and zero-LLM-cost | [0001](adr/0001-hybrid-cv-inference-and-deterministic-coaching.md) |

## Known weaknesses

- **Monocular 2D homography assumes contact occurs on the table plane ($Z = 0$)** — accepted because bounce events by definition happen at $Z = 0$ on the $2740\text{ mm} \times 1525\text{ mm}$ surface, making planar homography exact for bounce heatmaps even though airborne trajectory height is an approximation; revisit when multi-camera stereo or 3D trajectory physics reconstruction is required.
- **TrackNet + Pose deep pass requires Python service connectivity in v1** — accepted to iterate quickly on PyTorch models without native C++ mobile video-decoder bottlenecks; revisit when exporting quantized `.onnx` / `.tflite` weights for offline on-device post-processing.

## Testing strategy

- **Unit (`apps/mobile/src/__tests__/` & `ml/tests/`):** Dual-language parity tests verifying 4-corner ITTF table homography math ($2740\text{ mm} \times 1525\text{ mm}$), TrackNet bounce apex/reversal detection, pose angle kinematics, and deterministic coaching rule triggers on boundary inputs.
- **Integration (`services/api/tests/`):** End-to-end pipeline contract tests driving `services/api` + `mr_pong_ml` from raw calibration corners, ball frames, and pose keypoints through to validated `SessionAnalysisResponse` payloads.
- **E2E:** Live mobile device/simulator + FastAPI + Supabase flow (pending initial screen implementation).
- **Not tested:** Real-time physical camera sensor capture in headless CI — hardware camera frames are mocked with deterministic synthetic rally trajectories in unit/integration suites.
