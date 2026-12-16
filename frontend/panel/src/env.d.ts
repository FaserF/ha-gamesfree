/// <reference types="vite/client" />
declare module "virtual:ha-repo-meta" {
  import type { HaRepoMeta } from "../../shared/vite-repo-meta.ts";
  const repoMeta: HaRepoMeta;
  export default repoMeta;
}
