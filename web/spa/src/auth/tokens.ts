// What the fetch wrapper needs from the login layer (11-web.md 5). Amplify in deployments,
// the local fake source only in the vite dev server.
export interface TokenSource {
  /** The access token, or null when not signed in. `forceRefresh` asks for a new one. */
  getToken(forceRefresh?: boolean): Promise<string | null>;
  signIn(): Promise<void>;
  signOut(): Promise<void>;
}
