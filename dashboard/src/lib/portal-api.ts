export async function portalFetch<T>(
  path: string,
  idToken: string,
  init?: RequestInit,
): Promise<T> {
  const base = portalBase();
  const res = await fetch(`${base}${path}`, {
    ...init,
    headers: {
      Authorization: `Bearer ${idToken}`,
      "Content-Type": "application/json",
      ...(init?.headers ?? {}),
    },
  });

  const text = await res.text();
  if (!res.ok) {
    throw new Error(text || `Portal API error (${res.status})`);
  }
  return text ? (JSON.parse(text) as T) : ({} as T);
}

function portalBase() {
  const base = import.meta.env.VITE_PORTAL_API_BASE?.replace(/\/$/, "");
  if (!base) {
    throw new Error("Set VITE_PORTAL_API_BASE in dashboard/.env.local (terraform output portal_api_base_url)");
  }
  return base;
}

export type ApiKeyRecord = {
  key_id: string;
  label: string;
  created_at?: string;
  revoked?: boolean;
  prefix?: string;
};

export type CreateKeyResponse = {
  key_id: string;
  label: string;
  key: string;
  created_at: string;
  message: string;
};

export type RunSummary = {
  run_id: string;
  agent?: string;
  sealed_at?: string;
  step_count?: number;
  merkle_root?: string;
  verified?: boolean;
  ingested_at?: string;
};

export type RunReceipt = {
  run_id?: string;
  agent?: string;
  sealed_at?: number;
  steps?: Array<{
    id?: string;
    tool?: string;
    hash?: string;
    prev_hash?: string | null;
    started_at?: number;
    duration_ms?: number;
    error?: string;
    inputs?: Record<string, unknown>;
    output?: Record<string, unknown>;
  }>;
  merkle_root?: string;
  kms_signature?: string;
  timeline?: string[];
  verification?: {
    overall?: boolean;
    chain_ok?: boolean;
    hashes_ok?: boolean;
    merkle_ok?: boolean;
    signature_ok?: boolean | null;
    computed_merkle_root?: string | null;
  };
};

export async function listApiKeys(idToken: string) {
  return portalFetch<{ keys: ApiKeyRecord[] }>("/api-keys", idToken);
}

export async function createApiKey(idToken: string, label: string) {
  return portalFetch<CreateKeyResponse>("/api-keys", idToken, {
    method: "POST",
    body: JSON.stringify({ label }),
  });
}

export async function revokeApiKey(idToken: string, keyId: string) {
  return portalFetch<{ key_id: string; revoked: boolean }>(
    `/api-keys/${encodeURIComponent(keyId)}`,
    idToken,
    { method: "DELETE" },
  );
}

export async function listRuns(idToken: string, cursor?: string) {
  const qs = cursor ? `?cursor=${encodeURIComponent(cursor)}` : "";
  return portalFetch<{ runs: RunSummary[]; next_cursor?: string }>(`/runs${qs}`, idToken);
}

export async function getRunReceipt(idToken: string, runId: string) {
  return portalFetch<RunReceipt>(`/runs/${encodeURIComponent(runId)}/receipt`, idToken);
}

export async function downloadRunReceiptPdf(idToken: string, runId: string) {
  const base = portalBase();
  const res = await fetch(`${base}/runs/${encodeURIComponent(runId)}/receipt.pdf`, {
    headers: { Authorization: `Bearer ${idToken}` },
  });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(text || `PDF download failed (${res.status})`);
  }

  const buf = new Uint8Array(await res.arrayBuffer());
  const pdfBytes = isPdfBytes(buf) ? buf : decodeBase64Pdf(buf);

  const blob = new Blob([pdfBytes], { type: "application/pdf" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = `${runId}.pdf`;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 60_000);
}

function isPdfBytes(buf: Uint8Array) {
  return buf.length >= 4 && buf[0] === 0x25 && buf[1] === 0x50 && buf[2] === 0x44 && buf[3] === 0x46;
}

function decodeBase64Pdf(buf: Uint8Array) {
  const text = new TextDecoder().decode(buf).replace(/\s/g, "");
  const binary = atob(text);
  return Uint8Array.from(binary, (c) => c.charCodeAt(0));
}

export function formatTimestamp(value?: string | number) {
  if (value == null || value === "") return "—";
  const n = typeof value === "string" ? Number(value) : value;
  if (Number.isNaN(n)) return String(value);
  return new Date(n * 1000).toLocaleString();
}
