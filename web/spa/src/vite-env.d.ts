/// <reference types="vite/client" />

interface ImportMetaEnv {
  /** `fake` only in the vite dev server (11-web.md 5, D-096). */
  readonly VITE_AUTH_MODE?: string;
}

interface ImportMeta {
  readonly env: ImportMetaEnv;
}
