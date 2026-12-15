// SCRUM-58: Supabase RLS tenant isolation against the LOCAL Docker stack.
// Run via `bun run test:rls`; plain `bun test` skips this suite.
import { afterAll, beforeAll, describe, expect, test } from "bun:test";
import { SQL, type SqlClient } from "bun";
import { assertLoopback } from "./local-supabase";

const RLS_ENABLED = process.env.MR_PONG_RLS === "1";

const TENANT_A = "00000000-0000-0000-0000-0000000000a1";
const TENANT_B = "00000000-0000-0000-0000-0000000000b2";
const SESSION_A = "seed-session-tenant-a";
const SESSION_B = "seed-session-tenant-b";
const SESSION_B_EXTRA = "rls-session-b-extra";
const SESSION_A_OWN = "rls-session-a-own";
const RUN_ID = Date.now().toString();

let sql: SqlClient | undefined;

function db(): SqlClient {
  if (!sql) throw new Error("Run this suite via: bun run test:rls");
  return sql;
}

class Rollback extends Error {}

async function inRolledBackTx(fn: (tx: SqlClient) => Promise<void>): Promise<void> {
  try {
    await db().begin(async (tx) => {
      await fn(tx);
      throw new Rollback();
    });
  } catch (e) {
    if (!(e instanceof Rollback)) throw e;
  }
}

async function actAs(tx: SqlClient, sub: string | null, role: "authenticated" | "anon"): Promise<void> {
  const claims = JSON.stringify(sub ? { sub, role, aud: "authenticated" } : { role });
  await tx`select set_config('request.jwt.claims', ${claims}, true)`;
  if (role === "authenticated") {
    await tx`set local role authenticated`;
  } else {
    await tx`set local role anon`;
  }
}

async function asOwner(tx: SqlClient): Promise<void> {
  await tx`reset role`;
}

async function expectSqlState(tx: SqlClient, run: (sp: SqlClient) => Promise<unknown>, state: string): Promise<void> {
  let recorded = "no-error";
  try {
    await tx.savepoint(async (sp) => {
      await run(sp);
    });
  } catch (e) {
    recorded = e instanceof SQL.PostgresError ? e.errno : "non-pg:" + String(e);
  }
  expect(recorded).toBe(state);
}

function insertSession(tx: SqlClient, id: string, userId: string) {
  return tx`insert into sessions (id, user_id, camera_preset, fps) values (${id}, ${userId}, 'side_diagonal', 60) returning id`;
}

function insertCalibration(tx: SqlClient, sessionId: string) {
  return tx`
    insert into table_calibrations (
      session_id, camera_preset, top_left_u, top_left_v, top_right_u, top_right_v,
      bottom_right_u, bottom_right_v, bottom_left_u, bottom_left_v, quad_area_px
    ) values (${sessionId}, 'side_diagonal', 220, 310, 1060, 290, 1180, 650, 120, 670, 342000)
    returning session_id`;
}

function insertBallBounce(tx: SqlClient, id: string, sessionId: string) {
  return tx`
    insert into ball_bounces (
      id, session_id, frame_index, timestamp_ms, pixel_u, pixel_v,
      table_x_mm, table_y_mm, depth_zone, lateral_zone, side, confidence
    ) values (${id}, ${sessionId}, 10, 166.7, 640, 480, 2100, 420, 'deep', 'forehand', 'far', 0.9)
    returning id`;
}

function insertPlayerStroke(tx: SqlClient, id: string, sessionId: string) {
  return tx`
    insert into player_strokes (
      id, session_id, start_frame, contact_frame, end_frame, stroke_type, elbow_angle_deg,
      knee_flexion_deg, shoulder_hip_separation_deg, recovery_time_ms, wrist_speed_px_s
    ) values (${id}, ${sessionId}, 0, 5, 12, 'forehand_loop', 110, 140, 35, 420, 1800)
    returning id`;
}

function insertCoachingReport(tx: SqlClient, id: string, sessionId: string) {
  return tx`
    insert into coaching_reports (
      id, session_id, rule_id, severity, category, headline, metric_evidence, prescribed_drill
    ) values (${id}, ${sessionId}, 'RLS_TEST_RULE', 'warning', 'placement', 'rls test', 'rls test', 'rls test')
    returning id`;
}

async function insertChildFixtures(tx: SqlClient, suffix: string, sessionId: string): Promise<void> {
  await insertBallBounce(tx, `rls-ball_bounces-${suffix}`, sessionId);
  await insertPlayerStroke(tx, `rls-player_strokes-${suffix}`, sessionId);
  await insertCoachingReport(tx, `rls-coaching_reports-${suffix}`, sessionId);
}

async function tenantBSnapshot(tx: SqlClient) {
  return {
    sessions: await tx`select * from sessions where user_id = ${TENANT_B} order by id`,
    table_calibrations:
      await tx`select * from table_calibrations where session_id in (${SESSION_B}, ${SESSION_B_EXTRA}) order by session_id`,
    ball_bounces: await tx`select * from ball_bounces where session_id in (${SESSION_B}, ${SESSION_B_EXTRA}) order by id`,
    player_strokes: await tx`select * from player_strokes where session_id in (${SESSION_B}, ${SESSION_B_EXTRA}) order by id`,
    coaching_reports:
      await tx`select * from coaching_reports where session_id in (${SESSION_B}, ${SESSION_B_EXTRA}) order by id`,
  };
}

function distinctSessionIds(rows: Record<string, unknown>[], key: string): unknown[] {
  return [...new Set(rows.map((row) => row[key]))];
}

// ---------------------------------------------------------------------------
// HTTP helpers (real GoTrue / PostgREST / Storage behind the local API gateway)
// ---------------------------------------------------------------------------

interface TestUser {
  id: string;
  email: string;
  token: string;
}

let API = "";
let ANON_KEY = "";
let SERVICE_ROLE_KEY = "";
const PASSWORD = `rls-${RUN_ID}-Pw!`;
let userA: TestUser | undefined;
let userB: TestUser | undefined;

function serviceHeaders(): Record<string, string> {
  return { apikey: SERVICE_ROLE_KEY, Authorization: `Bearer ${SERVICE_ROLE_KEY}` };
}

function userHeaders(user: TestUser): Record<string, string> {
  return { apikey: ANON_KEY, Authorization: `Bearer ${user.token}` };
}

function requireUser(user: TestUser | undefined): TestUser {
  if (!user) throw new Error("beforeAll did not create the RLS test users");
  return user;
}

async function expectOk(res: Response, what: string): Promise<Response> {
  if (!res.ok) {
    throw new Error(`${what} failed: ${res.status} ${await res.text()}`);
  }
  return res;
}

async function createUser(email: string, metadata: Record<string, string>): Promise<TestUser> {
  const created = await expectOk(
    await fetch(`${API}/auth/v1/admin/users`, {
      method: "POST",
      headers: { ...serviceHeaders(), "Content-Type": "application/json" },
      body: JSON.stringify({ email, password: PASSWORD, email_confirm: true, user_metadata: metadata }),
    }),
    `create user ${email}`,
  );
  const { id } = (await created.json()) as { id: string };
  const session = await expectOk(
    await fetch(`${API}/auth/v1/token?grant_type=password`, {
      method: "POST",
      headers: { apikey: ANON_KEY, "Content-Type": "application/json" },
      body: JSON.stringify({ email, password: PASSWORD }),
    }),
    `sign in ${email}`,
  );
  const { access_token } = (await session.json()) as { access_token: string };
  return { id, email, token: access_token };
}

async function bytesOf(res: Response): Promise<number[]> {
  return Array.from(new Uint8Array(await res.arrayBuffer()));
}

describe.skipIf(!RLS_ENABLED)("SCRUM-58: Supabase RLS tenant isolation", () => {
  beforeAll(async () => {
    if (!RLS_ENABLED) return;
    const { LOCAL_SUPABASE_API_URL, LOCAL_SUPABASE_DB_URL, LOCAL_SUPABASE_ANON_KEY, LOCAL_SUPABASE_SERVICE_ROLE_KEY } =
      process.env;
    if (!LOCAL_SUPABASE_API_URL || !LOCAL_SUPABASE_DB_URL || !LOCAL_SUPABASE_ANON_KEY || !LOCAL_SUPABASE_SERVICE_ROLE_KEY) {
      throw new Error("Run this suite via: bun run test:rls");
    }
    assertLoopback(LOCAL_SUPABASE_API_URL);
    assertLoopback(LOCAL_SUPABASE_DB_URL);
    API = LOCAL_SUPABASE_API_URL;
    ANON_KEY = LOCAL_SUPABASE_ANON_KEY;
    SERVICE_ROLE_KEY = LOCAL_SUPABASE_SERVICE_ROLE_KEY;
    sql = new SQL(LOCAL_SUPABASE_DB_URL);

    userA = await createUser(`rls-a-${RUN_ID}@mr-pong.local`, { display_name: "RLS Lefty", dominant_hand: "left" });
    userB = await createUser(`rls-b-${RUN_ID}@mr-pong.local`, { display_name: "   ", dominant_hand: "ambidextrous" });
  });

  afterAll(async () => {
    if (!RLS_ENABLED) return;
    const errors: unknown[] = [];
    const users = [userA, userB].filter((u): u is TestUser => u !== undefined);
    const a = userA;

    if (a) {
      const buckets: [string, string[]][] = [
        ["rally-videos", [`${a.id}/rls-test.mp4`, `${a.id}/forged.mp4`]],
        ["avatars", [`${a.id}/avatar.png`, `${a.id}/forged.png`]],
        [
          "guidelines-media",
          [`rls-test/probe-${RUN_ID}.png`, `rls-test/forged-a-${RUN_ID}.png`, `rls-test/forged-anon-${RUN_ID}.png`],
        ],
      ];
      for (const [bucket, prefixes] of buckets) {
        try {
          await expectOk(
            await fetch(`${API}/storage/v1/object/${bucket}`, {
              method: "DELETE",
              headers: { ...serviceHeaders(), "Content-Type": "application/json" },
              body: JSON.stringify({ prefixes }),
            }),
            `cleanup storage ${bucket}`,
          );
        } catch (e) {
          errors.push(e);
        }
      }
    }

    for (const user of users) {
      try {
        await expectOk(
          await fetch(`${API}/auth/v1/admin/users/${user.id}`, { method: "DELETE", headers: serviceHeaders() }),
          `cleanup auth user ${user.email}`,
        );
      } catch (e) {
        errors.push(e);
      }
    }

    if (users.length > 0 && sql) {
      const ids = users.map((u) => u.id);
      try {
        await sql`delete from profiles where id in (${ids[0]}, ${ids[1] ?? ids[0]})`;
      } catch (e) {
        errors.push(e);
      }
    }

    await sql?.close();
    if (errors.length > 0) throw errors[0];
  });

  // -------------------------------------------------------------------------
  // SQL-level policy tests (every transaction is rolled back)
  // -------------------------------------------------------------------------

  test("anon is denied on all 6 public tables", async () => {
    await inRolledBackTx(async (tx) => {
      await actAs(tx, null, "anon");
      await expectSqlState(tx, (sp) => sp`select id from profiles`, "42501");
      await expectSqlState(tx, (sp) => sp`select id from sessions`, "42501");
      await expectSqlState(tx, (sp) => sp`select session_id from table_calibrations`, "42501");
      await expectSqlState(tx, (sp) => sp`select id from ball_bounces`, "42501");
      await expectSqlState(tx, (sp) => sp`select id from player_strokes`, "42501");
      await expectSqlState(tx, (sp) => sp`select id from coaching_reports`, "42501");
    });
  });

  test("profiles: tenant A sees and mutates only its own row", async () => {
    await inRolledBackTx(async (tx) => {
      await actAs(tx, TENANT_A, "authenticated");
      expect(await tx`select id from profiles`).toEqual([{ id: TENANT_A }]);

      await expectSqlState(
        tx,
        (sp) =>
          sp`insert into profiles (id, email, display_name) values ('00000000-0000-0000-0000-0000000000c3', 'rls-c3@mr-pong.local', 'Forged C3')`,
        "42501",
      );
      expect(await tx`update profiles set bio = 'hijack' where id = ${TENANT_B} returning id`).toHaveLength(0);
      expect(await tx`delete from profiles where id = ${TENANT_B} returning id`).toHaveLength(0);
      expect(await tx`update profiles set bio = 'rls-own' where id = ${TENANT_A} returning id`).toHaveLength(1);

      await asOwner(tx);
      expect(await tx`select bio from profiles where id = ${TENANT_B}`).toEqual([{ bio: "" }]);
    });
  });

  test("profiles owner select/update policies scope GET/PATCH /api/v1/profile to the caller", async () => {
    await inRolledBackTx(async (tx) => {
      const bBefore = await tx`select * from profiles where id = ${TENANT_B}`;
      expect(bBefore).toHaveLength(1);
      const [aBefore] = await tx`select updated_at from profiles where id = ${TENANT_A}`;

      await actAs(tx, TENANT_A, "authenticated");

      // profiles_owner_select_policy: own row visible, tenant B's row is not.
      expect(await tx`select id, display_name from profiles where id = ${TENANT_A}`).toEqual([
        { id: TENANT_A, display_name: "Player Tenant A" },
      ]);
      expect(await tx`select id from profiles where id = ${TENANT_B}`).toHaveLength(0);

      // profiles_owner_update_policy USING: tenant B's row matches nothing.
      expect(
        await tx`update profiles set display_name = 'Hijacked', club = 'hijack' where id = ${TENANT_B} returning id`,
      ).toHaveLength(0);

      // profiles_owner_update_policy WITH CHECK: own row cannot be re-keyed to another identity.
      await expectSqlState(tx, (sp) => sp`update profiles set id = 'rls-forged-profile' where id = ${TENANT_A}`, "42501");

      // Owner update succeeds, and the 0004 BEFORE UPDATE trigger stamps updated_at.
      const updated =
        await tx`update profiles set display_name = 'RLS Renamed', club = 'RLS Club' where id = ${TENANT_A} returning display_name, club, updated_at`;
      const [now] = await tx`select current_timestamp::text as updated_at`;
      expect(updated).toEqual([{ display_name: "RLS Renamed", club: "RLS Club", updated_at: now?.updated_at }]);
      expect(updated[0]?.updated_at === aBefore?.updated_at).toBe(false);

      await asOwner(tx);
      expect(await tx`select * from profiles where id = ${TENANT_B}`).toEqual(bBefore);
    });
  });

  test("sessions + child tables: tenant A cannot touch tenant B telemetry", async () => {
    await inRolledBackTx(async (tx) => {
      await insertChildFixtures(tx, "a", SESSION_A);
      await insertChildFixtures(tx, "b", SESSION_B);
      await tx`insert into sessions (id, user_id, camera_preset, fps) values (${SESSION_B_EXTRA}, ${TENANT_B}, 'end_line', 60)`;
      const before = await tenantBSnapshot(tx);

      await actAs(tx, TENANT_A, "authenticated");

      // Reads are scoped to tenant A's sessions.
      expect(distinctSessionIds(await tx`select id from sessions`, "id")).toEqual([SESSION_A]);
      expect(distinctSessionIds(await tx`select session_id from table_calibrations`, "session_id")).toEqual([SESSION_A]);
      expect(distinctSessionIds(await tx`select session_id from ball_bounces`, "session_id")).toEqual([SESSION_A]);
      expect(distinctSessionIds(await tx`select session_id from player_strokes`, "session_id")).toEqual([SESSION_A]);
      expect(distinctSessionIds(await tx`select session_id from coaching_reports`, "session_id")).toEqual([SESSION_A]);

      // Inserts into tenant B's space violate WITH CHECK.
      await expectSqlState(tx, (sp) => insertSession(sp, "rls-session-forged", TENANT_B), "42501");
      await expectSqlState(tx, (sp) => insertCalibration(sp, SESSION_B_EXTRA), "42501");
      await expectSqlState(tx, (sp) => insertBallBounce(sp, "rls-ball_bounces-forged", SESSION_B), "42501");
      await expectSqlState(tx, (sp) => insertPlayerStroke(sp, "rls-player_strokes-forged", SESSION_B), "42501");
      await expectSqlState(tx, (sp) => insertCoachingReport(sp, "rls-coaching_reports-forged", SESSION_B), "42501");

      // Updates and deletes on tenant B rows affect nothing.
      expect(await tx`update sessions set title = 'hijack' where id = ${SESSION_B} returning id`).toHaveLength(0);
      expect(
        await tx`update table_calibrations set quad_area_px = 1 where session_id = ${SESSION_B} returning session_id`,
      ).toHaveLength(0);
      expect(await tx`update ball_bounces set confidence = 0.1 where session_id = ${SESSION_B} returning id`).toHaveLength(0);
      expect(
        await tx`update player_strokes set wrist_speed_px_s = 1 where session_id = ${SESSION_B} returning id`,
      ).toHaveLength(0);
      expect(
        await tx`update coaching_reports set headline = 'hijack' where session_id = ${SESSION_B} returning id`,
      ).toHaveLength(0);

      expect(await tx`delete from sessions where id = ${SESSION_B} returning id`).toHaveLength(0);
      expect(await tx`delete from table_calibrations where session_id = ${SESSION_B} returning session_id`).toHaveLength(0);
      expect(await tx`delete from ball_bounces where session_id = ${SESSION_B} returning id`).toHaveLength(0);
      expect(await tx`delete from player_strokes where session_id = ${SESSION_B} returning id`).toHaveLength(0);
      expect(await tx`delete from coaching_reports where session_id = ${SESSION_B} returning id`).toHaveLength(0);

      // Re-parenting own rows into tenant B violates WITH CHECK.
      await expectSqlState(tx, (sp) => sp`update sessions set user_id = ${TENANT_B} where id = ${SESSION_A}`, "42501");
      await expectSqlState(
        tx,
        (sp) => sp`update ball_bounces set session_id = ${SESSION_B} where id = 'rls-ball_bounces-a'`,
        "42501",
      );

      // Positive control: tenant A can fully manage its own session tree.
      expect(await insertSession(tx, SESSION_A_OWN, TENANT_A)).toEqual([{ id: SESSION_A_OWN }]);
      expect(await insertCalibration(tx, SESSION_A_OWN)).toEqual([{ session_id: SESSION_A_OWN }]);
      expect(await insertBallBounce(tx, "rls-ball_bounces-a-own", SESSION_A_OWN)).toHaveLength(1);
      expect(await insertPlayerStroke(tx, "rls-player_strokes-a-own", SESSION_A_OWN)).toHaveLength(1);
      expect(await insertCoachingReport(tx, "rls-coaching_reports-a-own", SESSION_A_OWN)).toHaveLength(1);
      expect(await tx`select id from sessions where id = ${SESSION_A_OWN}`).toHaveLength(1);
      expect(await tx`select session_id from table_calibrations where session_id = ${SESSION_A_OWN}`).toHaveLength(1);
      expect(await tx`select id from ball_bounces where session_id = ${SESSION_A_OWN}`).toHaveLength(1);
      expect(await tx`select id from player_strokes where session_id = ${SESSION_A_OWN}`).toHaveLength(1);
      expect(await tx`select id from coaching_reports where session_id = ${SESSION_A_OWN}`).toHaveLength(1);
      expect(await tx`update sessions set title = 'rls-own' where id = ${SESSION_A_OWN} returning id`).toHaveLength(1);
      expect(await tx`delete from sessions where id = ${SESSION_A_OWN} returning id`).toHaveLength(1);

      // Tenant B's rows are byte-for-byte unchanged.
      await asOwner(tx);
      const after = await tenantBSnapshot(tx);
      expect(after).toEqual(before);
      expect(after.sessions).toHaveLength(2);
      expect(after.table_calibrations).toHaveLength(1);
      expect(after.ball_bounces).toHaveLength(1);
      expect(after.player_strokes).toHaveLength(1);
      expect(after.coaching_reports).toHaveLength(1);
    });
  });

  // -------------------------------------------------------------------------
  // HTTP tests through GoTrue / PostgREST / Storage
  // -------------------------------------------------------------------------

  test("register trigger creates profiles through real GoTrue signup", async () => {
    const a = requireUser(userA);
    const b = requireUser(userB);
    expect(await db()`select email, display_name, dominant_hand from profiles where id = ${a.id}`).toEqual([
      { email: a.email, display_name: "RLS Lefty", dominant_hand: "left" },
    ]);
    expect(await db()`select email, display_name, dominant_hand from profiles where id = ${b.id}`).toEqual([
      { email: b.email, display_name: `rls-b-${RUN_ID}`, dominant_hand: "right" },
    ]);
  });

  test("PostgREST: anon gets 401, tenant sees only own profile", async () => {
    const a = requireUser(userA);
    const anon = await fetch(`${API}/rest/v1/sessions?select=id`, {
      headers: { apikey: ANON_KEY, Authorization: `Bearer ${ANON_KEY}` },
    });
    await anon.text();
    expect(anon.status).toBe(401);

    const own = await fetch(`${API}/rest/v1/profiles?select=id`, { headers: userHeaders(a) });
    expect(own.status).toBe(200);
    expect(await own.json()).toEqual([{ id: a.id }]);
  });

  test("Storage rally-videos (private): cross-tenant read/write/delete blocked", async () => {
    const a = requireUser(userA);
    const b = requireUser(userB);
    const original = [0, 0, 0, 24, 102, 116, 121, 112];
    const objectUrl = `${API}/storage/v1/object/rally-videos/${a.id}/rls-test.mp4`;

    const upload = await fetch(objectUrl, {
      method: "POST",
      headers: { ...userHeaders(a), "Content-Type": "video/mp4" },
      body: new Uint8Array(original),
    });
    await upload.text();
    expect(upload.status).toBe(200);

    const forged = await fetch(`${API}/storage/v1/object/rally-videos/${a.id}/forged.mp4`, {
      method: "POST",
      headers: { ...userHeaders(b), "Content-Type": "video/mp4" },
      body: new Uint8Array([1, 2, 3]),
    });
    expect(forged.status).toBe(400);
    expect(await forged.text()).toContain("new row violates row-level security policy");

    const overwrite = await fetch(objectUrl, {
      method: "PUT",
      headers: { ...userHeaders(b), "Content-Type": "video/mp4", "x-upsert": "true" },
      body: new Uint8Array([1, 2, 3]),
    });
    expect(overwrite.status).toBe(400);
    expect(await overwrite.text()).toContain("new row violates row-level security policy");

    const crossRead = await fetch(`${API}/storage/v1/object/authenticated/rally-videos/${a.id}/rls-test.mp4`, {
      headers: userHeaders(b),
    });
    expect(crossRead.status).toBe(400);
    expect(await crossRead.text()).toContain("Object not found");

    const crossDelete = await fetch(objectUrl, { method: "DELETE", headers: userHeaders(b) });
    expect(crossDelete.status).toBe(400);
    expect(await crossDelete.text()).toContain("Access denied");

    const ownRead = await fetch(`${API}/storage/v1/object/authenticated/rally-videos/${a.id}/rls-test.mp4`, {
      headers: userHeaders(a),
    });
    expect(ownRead.status).toBe(200);
    expect(await bytesOf(ownRead)).toEqual(original);
  });

  test("Storage avatars (public): owner-only writes, public read", async () => {
    const a = requireUser(userA);
    const b = requireUser(userB);
    const original = [137, 80, 78, 71, 13, 10, 26, 10];
    const objectUrl = `${API}/storage/v1/object/avatars/${a.id}/avatar.png`;

    const upload = await fetch(objectUrl, {
      method: "POST",
      headers: { ...userHeaders(a), "Content-Type": "image/png" },
      body: new Uint8Array(original),
    });
    await upload.text();
    expect(upload.status).toBe(200);

    const forged = await fetch(`${API}/storage/v1/object/avatars/${a.id}/forged.png`, {
      method: "POST",
      headers: { ...userHeaders(b), "Content-Type": "image/png" },
      body: new Uint8Array([1, 2, 3]),
    });
    expect(forged.status).toBe(400);
    expect(await forged.text()).toContain("new row violates row-level security policy");

    const overwrite = await fetch(objectUrl, {
      method: "PUT",
      headers: { ...userHeaders(b), "Content-Type": "image/png", "x-upsert": "true" },
      body: new Uint8Array([1, 2, 3]),
    });
    expect(overwrite.status).toBe(400);
    expect(await overwrite.text()).toContain("new row violates row-level security policy");

    const crossDelete = await fetch(objectUrl, { method: "DELETE", headers: userHeaders(b) });
    expect(crossDelete.status).toBe(400);
    expect(await crossDelete.text()).toContain("Access denied");

    const publicRead = await fetch(`${API}/storage/v1/object/public/avatars/${a.id}/avatar.png`);
    expect(publicRead.status).toBe(200);
    expect(await bytesOf(publicRead)).toEqual(original);
  });

  test("SCRUM-57: Storage guidelines-media (public): service-role write only, public read", async () => {
    const a = requireUser(userA);
    const probePath = `rls-test/probe-${RUN_ID}.png`;
    const original = [137, 80, 78, 71, 13, 10, 26, 10];
    const probeUrl = `${API}/storage/v1/object/guidelines-media/${probePath}`;

    const serviceUpload = await fetch(probeUrl, {
      method: "POST",
      headers: { ...serviceHeaders(), "Content-Type": "image/png" },
      body: new Uint8Array(original),
    });
    await serviceUpload.text();
    expect(serviceUpload.status).toBe(200);

    const tenantUpload = await fetch(`${API}/storage/v1/object/guidelines-media/rls-test/forged-a-${RUN_ID}.png`, {
      method: "POST",
      headers: { ...userHeaders(a), "Content-Type": "image/png" },
      body: new Uint8Array([1, 2, 3]),
    });
    await tenantUpload.text();
    expect(tenantUpload.ok).toBe(false);

    const anonUpload = await fetch(`${API}/storage/v1/object/guidelines-media/rls-test/forged-anon-${RUN_ID}.png`, {
      method: "POST",
      headers: { apikey: ANON_KEY, Authorization: `Bearer ${ANON_KEY}`, "Content-Type": "image/png" },
      body: new Uint8Array([1, 2, 3]),
    });
    await anonUpload.text();
    expect(anonUpload.ok).toBe(false);

    const overwrite = await fetch(probeUrl, {
      method: "PUT",
      headers: { ...userHeaders(a), "Content-Type": "image/png", "x-upsert": "true" },
      body: new Uint8Array([1, 2, 3]),
    });
    await overwrite.text();
    expect(overwrite.ok).toBe(false);

    const publicRead = await fetch(`${API}/storage/v1/object/public/guidelines-media/${probePath}`);
    expect(publicRead.status).toBe(200);
    expect(await bytesOf(publicRead)).toEqual(original);
  });
});
