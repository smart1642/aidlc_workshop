/// <reference types="vite/client" />

interface ImportMetaEnv {
  /** `fake` only in the vite dev server (11-web.md 5, D-096). */
  readonly VITE_AUTH_MODE?: string;
  /** Groups of the fake login, comma separated (`user` when unset; Q15 role screens). */
  readonly VITE_FAKE_GROUPS?: string;
}

interface ImportMeta {
  readonly env: ImportMetaEnv;
}
