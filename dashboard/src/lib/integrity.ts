/** Client-side integrity helpers — mirrors drashta/hasher.py + verify.py */

export type ReceiptStep = {
  id?: string;
  tool?: string;
  hash?: string;
  prev_hash?: string | null;
  started_at?: number;
  duration_ms?: number;
  error?: string;
  inputs?: Record<string, unknown>;
  output?: Record<string, unknown>;
};

export type StepIntegrity = {
  index: number;
  tool: string;
  hashOk: boolean;
  linkOk: boolean;
};

export type MerkleNode = {
  id: string;
  hash: string;
  label: string;
  level: number;
  isLeaf: boolean;
  isDuplicate: boolean;
  left?: MerkleNode;
  right?: MerkleNode;
};

export type MerkleTreeResult = {
  root: MerkleNode | null;
  levels: MerkleNode[][];
  computedRoot: string | null;
  rootMatches: boolean;
};

function sortKeys(value: unknown): unknown {
  if (value === null || typeof value !== "object") {
    return value;
  }
  if (Array.isArray(value)) {
    return value.map(sortKeys);
  }
  const obj = value as Record<string, unknown>;
  const sorted: Record<string, unknown> = {};
  for (const key of Object.keys(obj).sort()) {
    sorted[key] = sortKeys(obj[key]);
  }
  return sorted;
}

function canonicalJson(obj: unknown): string {
  return JSON.stringify(sortKeys(obj), (_k, v) => (typeof v === "bigint" ? String(v) : v));
}

async function sha256Hex(message: string): Promise<string> {
  const data = new TextEncoder().encode(message);
  const digest = await crypto.subtle.digest("SHA-256", data);
  return Array.from(new Uint8Array(digest))
    .map((b) => b.toString(16).padStart(2, "0"))
    .join("");
}

export async function hashStepDict(step: ReceiptStep): Promise<string> {
  const payload = {
    id: step.id ?? null,
    tool: step.tool ?? null,
    inputs: step.inputs ?? null,
    output: step.output ?? null,
    error: step.error ?? null,
    started_at: step.started_at ?? null,
    duration_ms: step.duration_ms ?? null,
    prev_hash: step.prev_hash ?? null,
  };
  return sha256Hex(canonicalJson(payload));
}

export async function analyzeSteps(steps: ReceiptStep[]): Promise<StepIntegrity[]> {
  const out: StepIntegrity[] = [];
  for (let i = 0; i < steps.length; i++) {
    const step = steps[i];
    const expectedHash = step.hash ?? "";
    const actualHash = await hashStepDict(step);
    const hashOk = Boolean(expectedHash) && actualHash === expectedHash;

    let linkOk = true;
    if (i === 0) {
      linkOk = step.prev_hash == null;
    } else {
      linkOk = step.prev_hash === steps[i - 1].hash;
    }

    out.push({
      index: i,
      tool: step.tool ?? step.id ?? `step ${i + 1}`,
      hashOk,
      linkOk,
    });
  }
  return out;
}

async function merkleParent(left: string, right: string): Promise<string> {
  return sha256Hex(left + right);
}

/** Build tree structure for visualization (same odd-leaf duplication as hasher.py). */
export async function buildMerkleTree(
  steps: ReceiptStep[],
  storedRoot?: string | null,
): Promise<MerkleTreeResult> {
  const leaves: MerkleNode[] = steps
    .filter((s) => s.hash)
    .map((s, i) => ({
      id: `leaf-${i}`,
      hash: s.hash!,
      label: s.tool ?? `step ${i + 1}`,
      level: 0,
      isLeaf: true,
      isDuplicate: false,
    }));

  if (leaves.length === 0) {
    return { root: null, levels: [], computedRoot: null, rootMatches: storedRoot == null };
  }

  const levels: MerkleNode[][] = [leaves];
  let current = [...leaves];
  let level = 1;

  while (current.length > 1) {
    const row = [...current];
    if (row.length % 2 !== 0) {
      const dup = row[row.length - 1];
      row.push({
        ...dup,
        id: `dup-L${level}-${row.length}`,
        isDuplicate: true,
        isLeaf: false,
        level,
      });
    }

    const next: MerkleNode[] = [];
    for (let i = 0; i < row.length; i += 2) {
      const left = row[i];
      const right = row[i + 1];
      const hash = await merkleParent(left.hash, right.hash);
      next.push({
        id: `node-L${level}-${i / 2}`,
        hash,
        label: `↑${level}`,
        level,
        isLeaf: false,
        isDuplicate: false,
        left,
        right,
      });
    }
    levels.push(next);
    current = next;
    level += 1;
  }

  const root = current[0] ?? null;
  if (root) {
    root.label = "root";
  }
  const computedRoot = root?.hash ?? null;
  const rootMatches = storedRoot ? computedRoot === storedRoot : true;

  return { root, levels, computedRoot, rootMatches };
}
