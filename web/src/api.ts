export type CauseState = "open" | "fixing" | "fixed" | "not a bug";

export interface Night {
  id: number;
  started_at: string;
  state: string;
  tests: number;
  failed: number;
  sims: number;
  causes: number;
  open: number;
}

export interface Cause {
  id: number;
  change_id: string;
  title: string;
  file: string;
  diff: string;
  hidden: boolean;
  state: CauseState;
  note: string;
  failures: number;
  tests: string[];
  signatures: string[];
}

export interface NightDetail extends Omit<Night, "causes" | "open"> {
  changes: { position: number; change_id: string; title: string; file: string }[];
  causes: Cause[];
  lost: number;
}

export interface RunRow {
  id: number;
  test: string;
  seed: number;
  signature: string;
  first_error_at: number;
}

export interface RunDetail extends RunRow {
  log: string;
}

export interface Wave {
  start: number;
  end: number;
  error_at: number;
  signals: { name: string; points: [number, string][] }[];
}

export async function call<T>(path: string, init?: RequestInit): Promise<T> {
  const reply = await fetch(`/api${path}`, {
    ...init,
    headers: { "content-type": "application/json" },
  });
  if (!reply.ok) throw new Error(`The server answered ${reply.status} for ${path}.`);
  return reply.json() as Promise<T>;
}
