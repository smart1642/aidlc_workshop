// Start-up (11-web.md 2.1): read /config.json -> configure Amplify (sessionStorage) -> render.
// Without a readable config the app stops on "설정을 읽지 못했어요".
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { createApiClient } from "./api/client";
import { createEndpoints } from "./api/endpoints";
import { App, ConfigFailed } from "./App";
import { UNAUTHORIZED_EVENT } from "./auth/AuthProvider";
import type { TokenSource } from "./auth/tokens";
import { loadConfig } from "./config";
import "./styles.css";

async function tokenSource(): Promise<TokenSource> {
  // Dead code in production builds: import.meta.env.DEV is replaced by false (D-096).
  if (import.meta.env.DEV && import.meta.env.VITE_AUTH_MODE === "fake") {
    const { fakeTokenSource } = await import("./auth/fake");
    return fakeTokenSource(
      fetch,
      window.sessionStorage,
      import.meta.env.VITE_FAKE_GROUPS || "user",
    );
  }
  const config = await loadConfig();
  const { amplifyTokenSource } = await import("./auth/amplify");
  return amplifyTokenSource(config, window.location.origin);
}

async function start(): Promise<void> {
  const root = createRoot(document.getElementById("root") as HTMLElement);
  let tokens: TokenSource;
  try {
    tokens = await tokenSource();
  } catch {
    root.render(<ConfigFailed />);
    return;
  }
  const client = createApiClient({
    tokens,
    onUnauthorized: () => window.dispatchEvent(new Event(UNAUTHORIZED_EVENT)),
  });
  root.render(
    <StrictMode>
      <App tokens={tokens} api={createEndpoints(client)} />
    </StrictMode>,
  );
}

void start();
