/// <reference types="vite/client" />

interface ImportMetaEnv {
  /** Optional absolute backend URL, e.g. https://nexvest-api.example.com. Empty uses the Vite proxy. */
  readonly VITE_API_URL?: string
}

interface ImportMeta {
  readonly env: ImportMetaEnv
}
