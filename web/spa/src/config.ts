// `/config.json` written at deploy time by RqaWeb (11-web.md 2.1, D-096). The repository has
// only config.example.json with fake values.
export interface RuntimeConfig {
  region: string;
  userPoolId: string;
  clientId: string;
  cognitoDomain: string;
}

const KEYS: (keyof RuntimeConfig)[] = ["region", "userPoolId", "clientId", "cognitoDomain"];

export class ConfigLoadError extends Error {}

export function parseConfig(value: unknown): RuntimeConfig {
  if (typeof value !== "object" || value === null) {
    throw new ConfigLoadError("config is not an object");
  }
  const record = value as Record<string, unknown>;
  const out: Partial<RuntimeConfig> = {};
  for (const key of KEYS) {
    const v = record[key];
    if (typeof v !== "string" || v.trim() === "") {
      throw new ConfigLoadError("config key missing: " + key);
    }
    out[key] = v;
  }
  return out as RuntimeConfig;
}

export async function loadConfig(fetcher: typeof fetch = fetch): Promise<RuntimeConfig> {
  let response: Response;
  try {
    response = await fetcher("/config.json", { cache: "no-store" });
  } catch (e) {
    throw new ConfigLoadError("config fetch failed: " + String(e));
  }
  if (!response.ok) {
    throw new ConfigLoadError("config status " + response.status);
  }
  let body: unknown;
  try {
    body = await response.json();
  } catch {
    throw new ConfigLoadError("config is not JSON");
  }
  return parseConfig(body);
}
