# SPEC — Mr-Pong

> **How to use this file.** It is the source of technical acceptance truth: exact runnable commands, readiness conditions, route/journey matrices, required test accounts, and the definitive release gate evidence table.

## Exact Manifest Commands

*(Commands derived strictly from root `package.json` and `pyproject.toml` — as of 2026-11-03).*

- **Install:** `bun install`
- **Dev Server (Mobile):** `bun run dev:mobile`
- **Dev Server (ML API):** `bun run dev:api`
- **Readiness Condition:** FastAPI `GET http://127.0.0.1:8000/health` returns `{"status":"ok","service":"mr-pong-api"}` in `<=5s`
- **Typecheck:** `bun run typecheck`
- **Lint / Format:** `bun run lint`
- **Unit / Integration Tests (All — TS + Python ML/API):** `bun test && bun run test:py`
- **Python ML & API Tests Only:** `python -m unittest discover -s ml/tests -t . && python -m unittest discover -s services/api/tests -t .`
- **RLS Tenant Isolation (local Supabase, needs Docker):** `bunx supabase start && bun run test:rls`
- **E2E / Browser Tests:** Pending
- **Build / Bundle:** `bun run build`

## Acceptance Criteria

1. **4-Corner ITTF Table Homography Calibration:** Given 4 pixel corner coordinates of a standard table tennis table (side-diagonal or end-line view), `compute_table_homography` and the mobile calibration module project 2D image coordinates $(u, v)$ onto canonical ITTF table coordinates $(X \in [0, 2740]\text{ mm}, Y \in [0, 1525]\text{ mm})$ with sub-millimeter exactness at the 4 corners and `1370 mm` net line.
2. **TrackNet 3-Frame Trajectory & Bounce Detection:** Given a sequence of 3-frame sliding window detections/heatmaps, the `mr_pong_ml.tracking` detector identifies vertical velocity reversal ($\Delta v_y$ sign flip) inside the calibrated table polygon, projects each bounce to $(X, Y)\text{ mm}$, and classifies the table zone (`short`, `middle`, `deep` $\times$ `forehand`, `center`, `backhand`).
3. **Pose & Stroke Classification:** Given temporal sequences of player upper- and lower-body keypoints, `mr_pong_ml.pose` computes elbow flexion, knee flexion, hip rotation, and wrist velocity to classify strokes (`forehand_loop`, `forehand_drive`, `backhand_drive`, `backhand_push`, `serve`) and measure stance recovery latency.
4. **Deterministic Biomechanical Coaching Engine:** Given aggregated bounce heatmap metrics and stroke kinematics, `mr_pong_ml.coaching` evaluates pure deterministic table-tennis rules (zero LLM dependency) and emits prioritized, reproducible `CoachingRecommendation` records with metric evidence and concrete practice drills.
5. **Dual-Contract Parity & Supabase Persistence Schema:** Mobile TypeScript contracts (`apps/mobile/src/types/telemetry.ts`), FastAPI Pydantic schemas (`services/api/schemas.py`), and Supabase SQL constraints (`supabase/migrations/0001_initial_mr_pong_schema.sql`) enforce identical table bounds ($X \in [0, 2740]$, $Y \in [0, 1525]$), valid stroke enums, and tenant row-level security (`auth.uid() = user_id`).

## Route, State & Journey Matrix

| Route / Surface | Allowed States | User Roles | Description / Core Action |
| :--- | :--- | :--- | :--- |
| `apps/mobile` — `/(auth)/sign-in` | Unauthenticated | Player, Coach | Sign in to an existing account; on success the root guard redirects into `(tabs)` |
| `apps/mobile` — `/(auth)/sign-up` | Unauthenticated | Player, Coach | Create a new player account; on success the root guard redirects into `(tabs)` |
| `apps/mobile` — `/` (Home / Sessions) | Authenticated | Player, Coach | View recent rally sessions, aggregate bounce accuracy, and launch new capture |
| `apps/mobile` — `/calibrate` | Authenticated | Player, Coach | Interactive 4-corner Skia table calibration overlay (side-diagonal or end-line view) |
| `apps/mobile` — `/capture` | Authenticated | Player, Coach | 60fps VisionCamera rally recording with live framing HUD and upload trigger |
| `apps/mobile` — `/(tabs)/profile` | Authenticated | Player, Coach | View and edit player profile settings and sign out of the current session |
| `apps/mobile` — `/session/[id]` | Authenticated | Player, Coach | Skia 2D ITTF bounce heatmap, stroke classification breakdown, and coaching drills |
| `services/api` — `GET /health` | Public | All | Health and ML pipeline readiness probe |
| `services/api` — `POST /api/v1/sessions/analyze` | Authenticated | Player, Coach | Run TrackNet bounce projection, pose stroke classification, and deterministic coaching |
| `services/api` — `GET /api/v1/profile` | Authenticated | Player, Coach | Retrieve the caller's profile settings; RLS-scoped via the caller's JWT (anon key + `Authorization: Bearer`) |
| `services/api` — `PATCH /api/v1/profile` | Authenticated | Player, Coach | Update the caller's profile settings; RLS-scoped via the caller's JWT (anon key + `Authorization: Bearer`) |
| `services/api` — `GET /api/v1/home/summary` | Authenticated | Player, Coach | Return the caller's training streak and session totals (UTC-date streak calculation); RLS-scoped via the caller's JWT (anon key + `Authorization: Bearer`) |
| `services/api` — `GET /api/v1/guidelines` | Public | All | List public coaching guidelines from the in-repo catalog, optional `?category=` filter (unknown category → 422 `validation_error`) |
| `services/api` — `GET /api/v1/guidelines/{slug}` | Public | All | One guideline with ordered steps and public media URLs (unknown slug → 404 `not_found`; media without `SUPABASE_URL` → 503 `storage_unconfigured`) |

## Required Test Accounts & Seeding

*(Secrets and credentials must be referenced strictly by environment-variable name; never hardcode credentials).*

- **Ordinary User Email/Password:** `$TEST_USER_EMAIL` / `$TEST_USER_PASSWORD`
- **Restricted / Read-Only User:** `$TEST_RESTRICTED_EMAIL` / `$TEST_RESTRICTED_PASSWORD`
- **Tenant A Identity:** `$TEST_TENANT_A_ID`
- **Tenant B Identity:** `$TEST_TENANT_B_ID`
- **Seeding / Reset Command:** `bunx supabase db reset`

## Release Gate Evidence Table

Allowed statuses: `PASS`, `FAIL`, `BLOCKED`, `NOT_APPLICABLE` (`NOT_APPLICABLE` requires a concrete reason; it cannot be used to waive missing auth, broken forms, or production credentials).

### Shared Release Gates

| Gate | Status | Command or journey | Evidence | Blocker |
| :--- | :--- | :--- | :--- | :--- |
| Real Manifest Commands | PASS | `bun run typecheck && bun run lint && bun test && bun run test:py && bun run build` | Verified on 2026-11-03 | None |
| Responsive Captures & Errors | BLOCKED | Native browser / Expo device preview | Initial scaffold; UI runtime verification pending first interactive screen milestone | Needs live device/web preview run |
| Keyboard & Accessibility | BLOCKED | Touch target $\ge 44\text{pt}$, focus rings, reduced motion | Token rules scaffolded; full screen audit pending | Needs live UI run |
| Performance & Assets | BLOCKED | Real fonts/assets loaded, no 4xx/5xx | Pending live runtime check | Needs live UI run |
| Approved Visual Baseline | BLOCKED | User comparison against baseline | Unapproved initial scaffold | Needs user approval |

### Marketing Release Gates

*(Applicable when Delivery profile is `marketing` or `hybrid`).*

| Gate | Status | Command or journey | Evidence | Blocker |
| :--- | :--- | :--- | :--- | :--- |
| SEO & Meta Tags | NOT_APPLICABLE | Private mobile application (`SEO: private application` in `docs/PRODUCT.md`) | Mobile client + API only | No public marketing site in v1 |
| Social Preview & Assets | NOT_APPLICABLE | Private mobile application | Mobile client + API only | No public marketing site in v1 |
| Routing & 404 Pages | BLOCKED | Expo Router unmatched route handler | Pending live navigation test | Needs live UI run |
| Form Validation & Delivery | BLOCKED | Calibration & session submission validation | Unit-tested in TS + Python; live UI form test pending | Needs live UI run |
| Analytics & Consent | NOT_APPLICABLE | Private mobile application without marketing ad trackers | Telemetry stored per-user in Supabase | No marketing analytics in v1 |

### Application Release Gates

*(Applicable when Delivery profile is `application` or `hybrid`).*

| Gate | Status | Command or journey | Evidence | Blocker |
| :--- | :--- | :--- | :--- | :--- |
| Session Lifecycle | BLOCKED | Supabase Auth sign-in, token refresh, sign-out | Schema scaffolded; live Supabase project credentials pending | Needs `$EXPO_PUBLIC_SUPABASE_URL` |
| Access & Role Boundaries | PASS | `bun run test:rls` | Verified 2026-11-30 against local Supabase (Postgres 17): anon 42501/401 on 6 tables; cross-tenant select/insert/update/delete/re-parent blocked; rally-videos & avatars cross-tenant writes blocked | None |
| UI State Completeness | BLOCKED | Empty, calibrating, recording, analyzing, and report states | State models defined in `apps/mobile`; visual capture pending | Needs live UI run |
| Tenant Isolation | PASS | `bun run test:rls` | Verified 2026-11-30 against local Supabase (Postgres 17): anon 42501/401 on 6 tables; cross-tenant select/insert/update/delete/re-parent blocked; rally-videos & avatars cross-tenant writes blocked | None |
| Data Persistence (CRUD) | BLOCKED | Persist session analysis result & reload | Contract verified in unit tests; live DB roundtrip pending | Needs live Supabase DB run |
| Billing & Webhooks | NOT_APPLICABLE | No billing/subscriptions in v1 (`docs/PRODUCT.md` scope) | N/A for v1 | Out of scope for v1 |
