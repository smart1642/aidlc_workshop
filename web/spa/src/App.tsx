// Routes `/` (OAuth callback lands here) · phase-1 `/chat` · `/collect` (11-web.md 7) and the
// phase-2 screens (11-web.md 9). Every route sits behind `RequireRole` with the screen's minimum
// role (WB-09); the menu shows only the screens the role may open. The API checks the role
// again (`require_role()`), so the guard only hides screens.
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import type { ReactNode } from "react";
import { BrowserRouter, Navigate, NavLink, Route, Routes } from "react-router";
import type { Endpoints } from "./api/endpoints";
import { AuthProvider, hasRole, RequireAuth, RequireRole, useAuth } from "./auth/AuthProvider";
import type { TokenSource } from "./auth/tokens";
import { SCREENS, TEXT } from "./messages";
import { AdminPage } from "./pages/AdminPage";
import { ChatPage } from "./pages/ChatPage";
import { CollectCsvPage } from "./pages/CollectCsvPage";
import { CollectResultsPage } from "./pages/CollectResultsPage";
import { DiffPage } from "./pages/DiffPage";
import { DateRulesPage } from "./pages/DateRulesPage";
import { DocumentsPage } from "./pages/DocumentsPage";
import { EvalPage } from "./pages/EvalPage";
import { ReviewsPage } from "./pages/ReviewsPage";
import { RevisionsPage } from "./pages/RevisionsPage";

type ScreenName = keyof typeof SCREENS;

const PAGES: Record<ScreenName, () => ReactNode> = {
  chat: () => <ChatPage />,
  csv: () => <CollectCsvPage />,
  results: () => <CollectResultsPage />,
  documents: () => <DocumentsPage />,
  diff: () => <DiffPage />,
  revisions: () => <RevisionsPage />,
  eval: () => <EvalPage />,
  reviews: () => <ReviewsPage />,
  patterns: () => <DateRulesPage />,
  admin: () => <AdminPage />,
};

const NAMES = Object.keys(SCREENS) as ScreenName[];

function Header() {
  const { state, signOut } = useAuth();
  const role = state.status === "done" ? state.me.rqa_role : "";
  return (
    <header className="top">
      <nav aria-label="화면">
        <ul className="menu">
          {NAMES.filter((name) => hasRole(role, SCREENS[name].min)).map((name) => (
            <li key={name}>
              <NavLink to={SCREENS[name].path}>{SCREENS[name].label}</NavLink>
            </li>
          ))}
        </ul>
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
          {NAMES.map((name) => (
            <Route
              key={name}
              path={SCREENS[name].path}
              element={<RequireRole min={SCREENS[name].min}>{PAGES[name]()}</RequireRole>}
            />
          ))}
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
