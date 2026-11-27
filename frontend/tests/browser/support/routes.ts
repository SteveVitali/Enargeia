/** The workbench's fixed browser routes (engine/workbench/routes.py, urls.py). */
export const ROUTES = {
  signup: "/signup",
  verify: "/verify",
  recover: "/recover",
  signin: "/signin",
  workbench: "/workbench",
  reauth: "/workbench/reauth",
  logout: "/workbench/logout",
  registration: "/workbench/registration",
  script: "/workbench/assets/workbench.js",
  stylesheet: "/workbench/assets/workbench.css",
} as const;

/** The six workbench module pages, in navigation order. */
export const MODULES = [
  "catalog",
  "meaning",
  "knowledge",
  "evaluation",
  "operations",
  "access",
] as const;

export const modulePage = (name: (typeof MODULES)[number]) =>
  `${ROUTES.workbench}/${name}`;
