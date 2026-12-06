import { beforeEach, describe, expect, it, vi } from "vitest";

const amplify = vi.hoisted(() => ({
  configure: vi.fn(),
  fetchAuthSession: vi.fn(),
  signInWithRedirect: vi.fn(async () => undefined),
  signOut: vi.fn(async () => undefined),
  setKeyValueStorage: vi.fn(),
}));

vi.mock("aws-amplify", () => ({ Amplify: { configure: amplify.configure } }));
vi.mock("aws-amplify/auth", () => ({
  fetchAuthSession: amplify.fetchAuthSession,
  signInWithRedirect: amplify.signInWithRedirect,
  signOut: amplify.signOut,
}));
vi.mock("aws-amplify/auth/cognito", () => ({
  cognitoUserPoolsTokenProvider: { setKeyValueStorage: amplify.setKeyValueStorage },
}));
vi.mock("aws-amplify/auth/enable-oauth-listener", () => ({}));
vi.mock("aws-amplify/utils", () => ({ sessionStorage: { kind: "session" } }));

import { amplifyConfig, amplifyTokenSource, SCOPES } from "../src/auth/amplify";
import { FAKE_TOKEN_KEY, FAKE_TOKEN_PATH, fakeTokenSource } from "../src/auth/fake";
import example from "../config.example.json";

describe("Amplify token source", () => {
  beforeEach(() => {
    amplify.fetchAuthSession.mockReset();
  });

  it("configures Hosted UI code flow with the site root and sessionStorage", () => {
    amplifyTokenSource(example, "https://d111111abcdef8.cloudfront.net/");
    expect(amplify.configure).toHaveBeenCalledWith(
      amplifyConfig(example, "https://d111111abcdef8.cloudfront.net"),
    );
    const oauth = amplifyConfig(example, "https://x.example").Auth.Cognito.loginWith.oauth;
    expect(oauth).toEqual({
      domain: example.cognitoDomain,
      scopes: SCOPES,
      redirectSignIn: ["https://x.example/"],
      redirectSignOut: ["https://x.example/"],
      responseType: "code",
    });
    expect(amplify.setKeyValueStorage).toHaveBeenCalledWith({ kind: "session" });
  });

  it("returns the access token, forwards forceRefresh, and null without a session", async () => {
    const source = amplifyTokenSource(example, "https://x.example");
    amplify.fetchAuthSession.mockResolvedValueOnce({
      tokens: { accessToken: { toString: () => "access-1" } },
    });
    expect(await source.getToken(true)).toBe("access-1");
    expect(amplify.fetchAuthSession).toHaveBeenCalledWith({ forceRefresh: true });
    amplify.fetchAuthSession.mockResolvedValueOnce({});
    expect(await source.getToken()).toBeNull();
    amplify.fetchAuthSession.mockRejectedValueOnce(new Error("refresh expired"));
    expect(await source.getToken()).toBeNull();
    await source.signIn();
    await source.signOut();
    expect(amplify.signInWithRedirect).toHaveBeenCalled();
    expect(amplify.signOut).toHaveBeenCalled();
  });
});

describe("fake token source (dev server only)", () => {
  it("gets a token from the local route and keeps it in sessionStorage", async () => {
    const fetcher = vi.fn(async () => Response.json({ access_token: "fake-1" }));
    const source = fakeTokenSource(fetcher, window.sessionStorage, "reviewer");
    expect(await source.getToken()).toBeNull();
    await source.signIn();
    expect(fetcher).toHaveBeenCalledWith(FAKE_TOKEN_PATH + "?sub=local-user&groups=reviewer");
    expect(window.sessionStorage.getItem(FAKE_TOKEN_KEY)).toBe("fake-1");
    expect(window.localStorage.length).toBe(0);
    expect(await source.getToken()).toBe("fake-1");
    expect(await source.getToken(true)).toBe("fake-1");
    expect(fetcher).toHaveBeenCalledTimes(2);
    await source.signOut();
    expect(await source.getToken()).toBeNull();
  });

  it("fails on a bad status or body", async () => {
    const bad = fakeTokenSource(vi.fn(async () => new Response("", { status: 404 })));
    await expect(bad.signIn()).rejects.toThrow("404");
    const empty = fakeTokenSource(vi.fn(async () => Response.json({})));
    await expect(empty.signIn()).rejects.toThrow("missing");
  });
});
