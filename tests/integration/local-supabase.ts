// Shared guard: the RLS suite creates and deletes auth users with the service-role key,
// so it must only ever touch the LOCAL Supabase stack.

export function assertLoopback(url: string): void {
  const hostname = new URL(url).hostname;
  if (hostname !== "127.0.0.1" && hostname !== "localhost") {
    throw new Error(`Refusing to run RLS suite against non-local Supabase: ${hostname}`);
  }
}
