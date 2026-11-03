declare module "bun:test" {
  export function describe(name: string, fn: () => void): void;
  export function test(name: string, fn: () => void | Promise<void>): void;
  export function expect(actual: unknown): {
    toBe(expected: unknown): void;
    toEqual(expected: unknown): void;
    toBeCloseTo(expected: number, precision?: number): void;
    toHaveLength(expected: number): void;
    toThrow(expected?: unknown): void;
    toBeDefined(): void;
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
