// Local fake login (11-web.md 5, D-096): only loaded by main.tsx when import.meta.env.DEV and
// VITE_AUTH_MODE=fake, so production builds do not contain it. The API serves the token
// route only with RQA_AUTH_MODE=fake and RQA_ENV=local.
import type { TokenSource } from "./tokens";

export const FAKE_TOKEN_KEY = "rqa.fake.access_token";
export const FAKE_TOKEN_PATH = "/api/dev/token";

export function fakeTokenSource(
  fetcher: typeof fetch = fetch,
  storage: Storage = window.sessionStorage,
  groups = "user",
): TokenSource {
  async function fetchToken(): Promise<string> {
    const response = await fetcher(
      FAKE_TOKEN_PATH + "?sub=local-user&groups=" + encodeURIComponent(groups),
    );
    if (!response.ok) {
      throw new Error("fake token status " + response.status);
    }
    const body = (await response.json()) as { access_token?: unknown };
    if (typeof body.access_token !== "string") {
      throw new Error("fake token missing");
    }
    storage.setItem(FAKE_TOKEN_KEY, body.access_token);
    return body.access_token;
  }
  return {
    async getToken(forceRefresh = false) {
      const stored = storage.getItem(FAKE_TOKEN_KEY);
      if (stored === null) return null;
      return forceRefresh ? fetchToken() : stored;
    },
    async signIn() {
      await fetchToken();
    },
    async signOut() {
      storage.removeItem(FAKE_TOKEN_KEY);
    },
  };
}
