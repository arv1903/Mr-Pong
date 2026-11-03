# Mr-Pong 🏓

> **Hybrid Computer Vision & Biomechanical Coaching for Table Tennis on Mobile**

[![TypeScript Strict](https://img.shields.io/badge/TypeScript-Strict-blue.svg)](tsconfig.json)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-blue.svg)](pyproject.toml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![ITTF Standard](https://img.shields.io/badge/ITTF-2740%C3%971525mm-orange.svg)](docs/SPEC.md)

Mr-Pong is an intelligent sports telemetry and mobile computer vision platform designed for competitive and club table tennis players. By mounting a smartphone on a tripod (side-diagonal or behind-the-table view), players calibrate the court in seconds, record high-FPS rally clips, and receive instant post-rally telemetry: **2D ITTF table bounce heatmaps**, **biomechanical stroke kinematics**, and **deterministic coaching prescriptions**.

---

## 🌟 Project Highlights

- **4-Corner ITTF Planar Homography ($2740\text{ mm} \times 1525\text{ mm}$):** Direct Linear Transform (DLT) projects 2D image pixels $(u, v)$ onto physical table coordinates $(X \in [0, 2740], Y \in [0, 1525])$, supporting both `side_diagonal` and `end_line` camera angles with sub-millimeter precision.
- **TrackNet 3-Frame Trajectory & Bounce Detection:** Multi-frame Gaussian heatmap trajectory tracking with vertical velocity reversal ($\Delta v_y$ sign flip) filtering out non-table bounces and classifying depth zones (`short`, `middle`, `deep`).
- **Pose Kinematics & Temporal Stroke Classification:** Extracts joint angles (elbow flexion, knee athletic base angle, shoulder-hip separation, wrist speed) to classify strokes (`forehand_loop`, `forehand_drive`, `backhand_drive`, `backhand_push`, `serve`) and measure stance recovery latency.
- **100% Deterministic Coaching Engine:** Zero hallucination, zero per-session LLM API token cost, and fully reproducible biomechanical drill prescriptions derived directly from kinematic thresholds.
- **Hardware-Accelerated Mobile HUD:** Built on React Native (Expo Dev Client + `react-native-vision-camera` + `@shopify/react-native-skia`) for responsive 60fps viewfinder overlays without thermal throttling.
- **Dual-Assertion Parity & Supabase RLS:** Strict parity across TypeScript contracts, Python dataclasses, and PostgreSQL schemas with Row-Level Security (`auth.uid() = user_id`) and table boundary `CHECK` constraints.

---

## 📐 System Architecture

Mr-Pong follows a **hybrid inference topology** to balance real-time mobile viewfinder responsiveness with heavy multi-frame computer vision compute:

```mermaid
flowchart LR
  subgraph Mobile["apps/mobile (React Native + Expo + Skia)"]
    HUD["60fps Camera HUD & 4-Corner Calibration"]
    View["Skia Bounce Heatmap & Coaching Cards"]
  end

  subgraph API["services/api (Python HTTP Service)"]
    Server["POST /api/v1/sessions/analyze (Bearer JWT)"]
  end

  subgraph ML["ml/ (mr_pong_ml)"]
    Homography["calibration: 4-Point DLT Homography"]
    TrackNet["tracking: TrackNet Bounce Detector"]
    Pose["pose: Stroke Kinematics Classifier"]
    Rules["coaching: Deterministic Rule Engine"]
  end

  subgraph Cloud["Supabase"]
    Auth["Supabase Auth"]
    DB[("PostgreSQL (RLS)") ]
    Storage[("Rally MP4 Clips")]
  end

  HUD -->|Calibration JSON + Telemetry| Server
  HUD -->|Rally Video Upload| Storage
  Server --> Homography
  Server --> TrackNet
  Server --> Pose
  Homography --> TrackNet
  TrackNet --> Rules
  Pose --> Rules
  Rules -->|Session Analysis JSON| DB
  DB -->|RLS-Protected Session Fetch| View
```

---

## 📂 Monorepo Structure

```text
Mr-Pong/
├── docs/                                 # Centralized project documentation
│   ├── PRODUCT.md                        # Product requirements, personas & v1 scope boundaries
│   ├── DESIGN.md                         # Sports telemetry dark UI tokens & Skia HUD spec
│   ├── SPEC.md                           # Manifest commands, route matrix & release gate audit
│   ├── ARCHITECTURE.md                   # Module seams, data flow, failure modes & state model
│   └── adr/
│       └── 0001-hybrid-cv-inference...   # Architecture Decision Record for CV & coaching split
├── apps/
│   └── mobile/                           # React Native mobile client
│       ├── app.json                      # Expo camera permissions & landscape config
│       ├── global.css                    # Tailwind v4 CSS-first design tokens
│       ├── package.json
│       └── src/
│           ├── app/                      # Expo Router screens (Calibration, Capture, Match Report)
│           ├── components/               # Skia TableHomographyOverlay & Heatmap components
│           ├── lib/homography.ts         # Client-side 4-corner DLT math for the 60fps preview
│           ├── theme/tokens.ts           # Typed tactical sports UI tokens
│           ├── types/telemetry.ts        # Shared TypeScript contracts & boundary validators
│           └── __tests__/                # Dual-assertion parity test against SQLite schema
├── ml/                                   # Pure Python computer vision & kinematics package
│   ├── pyproject.toml
│   ├── src/mr_pong_ml/
│   │   ├── calibration/                  # 4-point table homography (pixel -> 2740x1525mm ITTF)
│   │   ├── tracking/                     # TrackNet 3-frame ball trajectory & bounce detector
│   │   ├── pose/                         # Joint angle kinematics & temporal stroke classifier
│   │   ├── coaching/                     # Pure deterministic biomechanical rule engine
│   │   ├── schemas.py                    # Domain types and ITTF regulation constants
│   │   └── pipeline.py                   # End-to-end analyze_rally_session orchestrator
│   └── tests/                            # Comprehensive Python unit test suite
├── services/
│   └── api/                              # HTTP service bridging mobile payloads to mr_pong_ml
│       ├── main.py                       # /health and Bearer-authenticated /api/v1/sessions/analyze
│       ├── schemas.py                    # Request validation & serialization
│       └── tests/                        # Endpoint contract & authentication tests
├── supabase/
│   └── migrations/
│       └── 0001_initial_mr_pong_schema.sql # Postgres schema, ITTF CHECK constraints & RLS policies
├── package.json                          # Monorepo scripts (typecheck, lint, test, build)
├── pyproject.toml                        # Python workspace configuration
└── tsconfig.json                         # Strict root TypeScript configuration
```

---

## ⚡ Quickstart

### Prerequisites

- [Node.js](https://nodejs.org/) $\ge 20$ & `npm`
- [Python](https://www.python.org/) $\ge 3.11$
- [Git](https://git-scm.com/)

### 1. Installation

```bash
# Clone the repository
git clone https://github.com/arv1903/Mr-Pong.git
cd Mr-Pong

# Install root dependencies
npm install
```

### 2. Verify Everything (One-Liner)

Run the full cross-language test, typecheck, lint, and build verification suite:

```bash
npm run typecheck && npm run lint && npm test && npm run test:py && npm run build
```

Expected output:
- `tsc --noEmit` passes with 0 type errors across strict TypeScript.
- Manifest and JSON lint validation passes.
- TypeScript unit & dual-assertion SQLite/Postgres boundary parity tests pass.
- Python `unittest` & `pytest` suites pass 100% across ML geometry, bounce detection, stroke kinematics, and API contracts.
- Python bytecode compiles cleanly (`compileall`).

### 3. Running Services

```bash
# Run the Python Analysis API service (listens on http://127.0.0.1:8000)
npm run dev:api

# Run the Expo mobile client dev server
npm run dev:mobile
```

---

## 📖 Documentation Index

All in-depth technical and product specifications reside in the `/docs` directory:

| Document | Description |
| :--- | :--- |
| **[docs/PRODUCT.md](docs/PRODUCT.md)** | Product truth, target audience, core jobs-to-be-done, and v1 scope boundaries. |
| **[docs/DESIGN.md](docs/DESIGN.md)** | Tactical sports telemetry dark UI tokens, Skia HUD rules, and typography. |
| **[docs/SPEC.md](docs/SPEC.md)** | Exact manifest commands, acceptance criteria, route matrix, and release gates. |
| **[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)** | Module boundaries, end-to-end data flow, state model, and testing strategy. |
| **[docs/adr/0001-...](docs/adr/0001-hybrid-cv-inference-and-deterministic-coaching.md)** | Architectural Decision Record: Hybrid CV split, 4-corner homography, and deterministic rules. |

---

## 📄 License

This project is licensed under the MIT License — see the [LICENSE](LICENSE) file for details.
