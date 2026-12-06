// Amplify Auth v6 with tokens in sessionStorage (11-web.md 5, D-064): Hosted UI, OAuth code +
// PKCE, callback and sign-out at the site root.
import { Amplify } from "aws-amplify";
import { fetchAuthSession, signInWithRedirect, signOut } from "aws-amplify/auth";
import { cognitoUserPoolsTokenProvider } from "aws-amplify/auth/cognito";
import "aws-amplify/auth/enable-oauth-listener";
import { sessionStorage } from "aws-amplify/utils";
import type { RuntimeConfig } from "../config";
import type { TokenSource } from "./tokens";

export const SCOPES = ["openid", "email"];

export function amplifyConfig(cfg: RuntimeConfig, origin: string) {
  const root = origin.replace(/\/+$/, "") + "/";
  return {
    Auth: {
      Cognito: {
        userPoolId: cfg.userPoolId,
        userPoolClientId: cfg.clientId,
        loginWith: {
          oauth: {
            domain: cfg.cognitoDomain,
            scopes: SCOPES,
            redirectSignIn: [root],
            redirectSignOut: [root],
            responseType: "code" as const,
          },
        },
      },
    },
  };
}

export function amplifyTokenSource(cfg: RuntimeConfig, origin: string): TokenSource {
  Amplify.configure(amplifyConfig(cfg, origin));
  cognitoUserPoolsTokenProvider.setKeyValueStorage(sessionStorage);
  return {
    async getToken(forceRefresh = false) {
      try {
        const session = await fetchAuthSession({ forceRefresh });
        return session.tokens?.accessToken?.toString() ?? null;
      } catch {
        return null; // no session or the refresh token expired: sign in again
      }
    },
    signIn: () => signInWithRedirect(),
    signOut: () => signOut(),
  };
}
