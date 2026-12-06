// Routes `/` (OAuth callback lands here) · `/chat` · `/collect` (11-web.md 7). All phase-1
// screens are user+ (11-web.md 5).
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { BrowserRouter, Navigate, NavLink, Route, Routes } from "react-router";
import type { Endpoints } from "./api/endpoints";
import { AuthProvider, RequireAuth, RequireRole, useAuth } from "./auth/AuthProvider";
import type { TokenSource } from "./auth/tokens";
import { TEXT } from "./messages";
import { ChatPage } from "./pages/ChatPage";
import { CollectCsvPage } from "./pages/CollectCsvPage";

function Header() {
  const { state, signOut } = useAuth();
  return (
    <header className="top">
      <nav aria-label="화면">
        <NavLink to="/chat">채팅</NavLink> <NavLink to="/collect">결과 CSV</NavLink>
      </nav>
      {state.status === "done" && (
        <span className="who">
          {state.me.username} · {state.me.rqa_role}{" "}
          <button type="button" onClick={signOut}>
            {TEXT.logout}
          </button>
        </span>
      )}
    </header>
  );
}

export function AppRoutes() {
  return (
    <RequireAuth>
      <Header />
      <main>
        <Routes>
          <Route path="/" element={<Navigate to="/chat" replace />} />
          <Route
            path="/chat"
            element={
              <RequireRole min="user">
                <ChatPage />
              </RequireRole>
            }
          />
          <Route
            path="/collect"
            element={
              <RequireRole min="user">
                <CollectCsvPage />
              </RequireRole>
            }
          />
          <Route path="*" element={<Navigate to="/chat" replace />} />
        </Routes>
      </main>
    </RequireAuth>
  );
}

export function App(props: { tokens: TokenSource; api: Endpoints }) {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return (
    <QueryClientProvider client={queryClient}>
      <AuthProvider tokens={props.tokens} api={props.api}>
        <BrowserRouter>
          <AppRoutes />
        </BrowserRouter>
      </AuthProvider>
    </QueryClientProvider>
  );
}

export function ConfigFailed() {
  return (
    <main className="center">
      <p role="alert">{TEXT.configFailed}</p>
    </main>
  );
}
