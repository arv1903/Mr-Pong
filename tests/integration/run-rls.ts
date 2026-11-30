// SCRUM-58 runner: resolves the LOCAL Supabase stack credentials and runs the RLS suite against it.
// Refuses to run when the stack is down or when any endpoint is not loopback.

// Module scope: keeps top-level names (e.g. `status`) from clashing with lib DOM globals.
export {};

const status = Bun.spawnSync(["bun", "x", "supabase", "status", "-o", "env"], {
  stdout: "pipe",
  stderr: "pipe",
});

if (status.exitCode !== 0) {
  console.error("Local Supabase is not running. Start Docker Desktop, then run: bunx supabase start");
  process.exit(1);
}

const vars = new Map<string, string>();
for (const line of new TextDecoder().decode(status.stdout).split(/\r?\n/)) {
  const match = /^([A-Z_]+)="?(.*?)"?$/.exec(line.trim());
  if (match?.[1] !== undefined && match[2] !== undefined) {
    vars.set(match[1], match[2]);
  }
}

function required(key: string, fallback?: string): string {
  const value = vars.get(key) || (fallback ? vars.get(fallback) : undefined);
  if (!value) {
    console.error(`supabase status is missing ${key}`);
    process.exit(1);
  }
  return value;
}

const apiUrl = required("API_URL");
const dbUrl = required("DB_URL");
const anonKey = required("ANON_KEY", "PUBLISHABLE_KEY");
const serviceRoleKey = required("SERVICE_ROLE_KEY", "SECRET_KEY");

for (const url of [apiUrl, dbUrl]) {
  const hostname = new URL(url).hostname;
  if (hostname !== "127.0.0.1" && hostname !== "localhost") {
    console.error(`Refusing to run RLS suite against non-local Supabase: ${hostname}`);
    process.exit(1);
  }
}

const result = Bun.spawnSync(["bun", "test", "--timeout", "30000", "tests/integration/rls-tenant-isolation.test.ts"], {
  stdout: "inherit",
  stderr: "inherit",
  env: {
    ...process.env,
    MR_PONG_RLS: "1",
    LOCAL_SUPABASE_API_URL: apiUrl,
    LOCAL_SUPABASE_DB_URL: dbUrl,
    LOCAL_SUPABASE_ANON_KEY: anonKey,
    LOCAL_SUPABASE_SERVICE_ROLE_KEY: serviceRoleKey,
  },
});

process.exit(result.exitCode);
