# PRODUCT — Mr-Pong

> **How to use this file.** It is the source of product truth: what this is, who it is for, what "done" looks like, and which delivery gates govern release. Keep it focused on product requirements, scope boundaries, and conversion goals. Delete unanswered `<angle-bracket>` prompts rather than guessing.

## What this is & Who it is for

**Mr-Pong** is a mobile table tennis (Ping Pong) performance and coaching application powered by a hybrid computer vision and machine learning pipeline. Players mount their phone on a tripod (side-diagonal or end-line view), align a 4-corner table calibration overlay on the live 60fps camera HUD, record rallies or practice sessions, and receive deep post-rally analysis: 2D-to-table homography bounce heatmaps ($2740\text{ mm} \times 1525\text{ mm}$ ITTF standard table), player pose & stroke classification (forehand/backhand drives, loops, pushes, serves), and deterministic biomechanical coaching feedback.

It is built for competitive club players, amateur learners, and table tennis coaches who want objective shot-placement distributions, ball speed/depth metrics, and biomechanical form corrections using a smartphone camera. "Working" means a player can calibrate the table corners in seconds, capture a rally, and view an accurate bounce heatmap, stroke breakdown, and actionable coaching drills synced to their account.

- **Status:** active development (as of 2026-11-03)
- **Owner / Decision Maker:** Marvin (`arv1903`)
- **Started:** 2026-11-03
- **Delivery profile:** hybrid
  *(Note: marketing projects run marketing release gates; application projects run application auth/data/state gates; hybrid projects run both sets).*

## Primary Conversion & Core Job

- **Core Job-to-be-Done:** Capture table tennis rallies on mobile, project ball bounces onto an exact ITTF table coordinate system via 4-corner homography, classify player strokes from pose keypoints, and prescribe deterministic biomechanical coaching adjustments.
- **Primary Conversion / Success Event:** Completed rally analysis session persisted to Supabase with a rendered bounce heatmap, stroke breakdown, and deterministic coaching report.
- **Key Workflows:**
  1. **Live Camera & 4-Corner Homography Calibration (`apps/mobile`):** User frames the table from a side-diagonal or behind-the-table tripod angle and drags/snaps the 4 outer table corners on the Skia HUD to establish the planar homography matrix $H$ ($2740\text{ mm} \times 1525\text{ mm}$) while verifying framing.
  2. **Hybrid Rally Capture & Post-Analysis (`services/api` + `ml/`):** Mobile app records high-FPS rally video and submits the clip + calibration points to the Python FastAPI/PyTorch CV pipeline (`TrackNet` 3-frame ball heatmap tracker + Pose temporal stroke classifier).
  3. **Bounce Heatmap & Biomechanical Coaching Review:** User inspects the 2D table bounce distribution (short/middle/deep zones, forehand vs. backhand side), stroke kinematics (elbow angle, knee flexion, recovery time), and deterministic coaching recommendations persisted in Supabase.

## Scope Boundaries

- **In Scope (Current Milestone — v1):**
  - React Native (Expo + `react-native-vision-camera` + `@shopify/react-native-skia`) mobile app with 4-corner table calibration HUD, session recorder, Skia bounce heatmap visualizer, and coaching report screen.
  - Python ML package (`ml` / `mr_pong_ml`) implementing 4-point ITTF table homography ($2740\text{ mm} \times 1525\text{ mm}$), TrackNet/TTNet 3-frame ball trajectory & bounce detection, pose keypoint stroke classification, and pure deterministic biomechanical coaching rules.
  - Python FastAPI service (`services/api`) exposing health and session analysis endpoints bridging mobile video/telemetry to `mr_pong_ml`.
  - Supabase integration (Auth, PostgreSQL schema with RLS for matches/rallies/strokes/bounces/coaching reports, and Storage bucket for rally video clips).
- **Out of Scope (Explicit Non-Goals for v1):**
  - Automatic match scorekeeping and dead-time highlight video clipping/trimming.
  - Paid external LLM / Multimodal VLM API dependencies for coaching text generation (v1 uses 100% deterministic biomechanical domain rules).
  - Multi-camera 3D stereo triangulation (single-camera monocular homography is used in v1).

## Content, SEO & CMS Requirements

- **Content & Copy Owner:** Marvin (`arv1903`)
- **SEO & Discoverability:** private application
- **CMS / Headless Store:** none

## Environments & Deployment Ownership

- **Local Development URL:** `http://127.0.0.1:8000` (FastAPI ML service) / `exp://127.0.0.1:8081` (Expo Metro bundler)
- **Staging / Preview URL:** Pending
- **Production URL:** Pending
- **Deployment Platform:** Pending (Expo EAS for mobile client; container/GPU host for FastAPI + PyTorch service; Supabase for Auth/Postgres/Storage)
- **Deployment Owner:** Marvin (`arv1903`)

## Known External Prerequisites

- **Third-Party Services / APIs:** Supabase (Auth, PostgreSQL, Storage)
- **Required Secrets (env var names only):**
  - `EXPO_PUBLIC_SUPABASE_URL`
  - `EXPO_PUBLIC_SUPABASE_ANON_KEY`
  - `EXPO_PUBLIC_API_BASE_URL`
  - `SUPABASE_URL`
  - `SUPABASE_ANON_KEY` (server-side; `services/api` sends it with the caller's JWT so RLS applies)
  - `SUPABASE_SERVICE_ROLE_KEY`
  - `MR_PONG_TRACKNET_WEIGHTS_PATH`
- **Test Accounts / Fixtures:**
  - `$TEST_USER_EMAIL` / `$TEST_USER_PASSWORD`
  - `$TEST_RESTRICTED_EMAIL` / `$TEST_RESTRICTED_PASSWORD`
  - `$TEST_TENANT_A_ID` / `$TEST_TENANT_B_ID`
