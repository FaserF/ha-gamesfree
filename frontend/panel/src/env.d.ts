/// <reference types="vite/client" />
declare module "virtual:ha-repo-meta" {
  const repoMeta: {
    slug: string;
    name: string;
    title: string;
    tagline: string;
    domain: string;
    version: string;
    license: string;
    docsUrl: string;
    issuesUrl: string;
    repoUrl: string;
    sponsorsUrl: string;
  };
  export default repoMeta;
}
