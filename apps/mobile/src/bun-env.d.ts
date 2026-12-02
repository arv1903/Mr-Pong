declare module "bun:test" {
  export function describe(name: string, fn: () => void): void;
  export namespace describe {
    function skipIf(condition: boolean): (name: string, fn: () => void) => void;
  }
  export function test(name: string, fn: () => void | Promise<void>): void;
  export function beforeAll(fn: () => void | Promise<void>): void;
  export function afterAll(fn: () => void | Promise<void>): void;
  export function expect(actual: unknown): {
    toBe(expected: unknown): void;
    toEqual(expected: unknown): void;
    toBeCloseTo(expected: number, precision?: number): void;
    toHaveLength(expected: number): void;
    toThrow(expected?: unknown): void;
    toBeDefined(): void;
    toContain(expected: unknown): void;
  };
}

declare module "bun" {
  export interface SqlClient {
    <T = Record<string, unknown>>(strings: TemplateStringsArray, ...values: unknown[]): Promise<T[]>;
    begin<T>(fn: (tx: SqlClient) => Promise<T>): Promise<T>;
    savepoint<T>(fn: (sp: SqlClient) => Promise<T>): Promise<T>;
    close(): Promise<void>;
  }
  export const SQL: {
    new (url: string): SqlClient;
    PostgresError: new (...args: never[]) => Error & { errno: string; code: string };
  };
}

declare module "bun:sqlite" {
  export class Statement {
    run(...params: unknown[]): void;
  }
  export class Database {
    constructor(filename: string);
    exec(sql: string): void;
    run(sql: string, params?: unknown[]): void;
    prepare(sql: string): Statement;
    close(): void;
  }
}

declare module "node:fs" {
  export function readFileSync(path: string, encoding: "utf8"): string;
  const fs: { readFileSync: typeof readFileSync };
  export default fs;
}

declare module "node:path" {
  export function resolve(...paths: string[]): string;
  const path: { resolve: typeof resolve };
  export default path;
}

interface ImportMeta {
  readonly dir: string;
}

declare const process: { env: Record<string, string | undefined>; exit(code: number): never };
declare const Bun: {
  spawnSync(
    cmd: string[],
    opts?: { env?: Record<string, string | undefined>; stdout?: "pipe" | "inherit"; stderr?: "pipe" | "inherit" }
  ): { exitCode: number | null; success: boolean; stdout: Uint8Array; stderr: Uint8Array };
};
