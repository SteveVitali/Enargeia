# ADR-036: Pinned workbench toolchain and PostgreSQL fixture teardown

- **Status:** Accepted
- **Date:** 2026-11-18
- **Ticket:** ADMIN01A1
- **Requirement ids:** REQ-P2-ADMIN-0004, REQ-P2-ADMIN-0021
- **Spec:** 115a deliverables 5–6, G5/G7, B35/B41 and F-031

## Context

Django serves a single offline-testable React application. The release pins must be at least two weeks old. The PostgreSQL harness must remove only the anonymous storage of its own container, even when Docker's automatic removal obscures which cleanup command ran.

## Decision

Node 26.13.0 (Lithium LTS, 2026-10-28, MIT with bundled third-party notices) and its npm 11.20.0 (2026-09-22, Artistic-2.0) run only during setup, build and verification. The primary release dates below are publisher metadata, read on 2026-11-18 UTC. The lock was resolved with npm's publication cutoff set to the UTC clock minus 14 days. The exact Darwin arm64 and Linux x64 distributions are in the official checksums. [Node release index](https://nodejs.org/dist/index.json) · [Node checksums](https://nodejs.org/dist/v26.13.0/SHASUMS256.txt) · [Node license](https://github.com/nodejs/node/blob/v26.13.0/LICENSE) · [npm metadata](https://registry.npmjs.org/npm)

| Package | Pin | Publisher UTC date | Declared license | Source |
|---|---|---|---|---|
| react | 19.3.1 | 2026-10-14 | MIT | [npm publisher metadata](https://registry.npmjs.org/react) |
| react-dom | 19.3.1 | 2026-10-14 | MIT | [npm publisher metadata](https://registry.npmjs.org/react-dom) |
| @types/react | 19.3.0 | 2026-09-09 | MIT | [npm publisher metadata](https://registry.npmjs.org/@types/react) |
| @types/react-dom | 19.3.0 | 2026-09-09 | MIT | [npm publisher metadata](https://registry.npmjs.org/@types/react-dom) |
| @tanstack/react-query | 5.105.3 | 2026-11-02 | MIT | [npm publisher metadata](https://registry.npmjs.org/@tanstack/react-query) |
| typescript | 5.9.3 | 2025-09-30 | Apache-2.0 | [npm publisher metadata](https://registry.npmjs.org/typescript) |
| eslint | 10.14.0 | 2026-10-30 | MIT | [npm publisher metadata](https://registry.npmjs.org/eslint) |
| typescript-eslint | 8.72.1 | 2026-10-26 | MIT | [npm publisher metadata](https://registry.npmjs.org/typescript-eslint) |
| esbuild | 0.28.2 | 2026-08-08 | MIT | [npm publisher metadata](https://registry.npmjs.org/esbuild) |
| @playwright/test | 1.64.1 | 2026-10-14 | Apache-2.0 | [npm publisher metadata](https://registry.npmjs.org/@playwright/test) |
| axe-core | 4.14.0 | 2026-10-05 | MPL-2.0 | [npm publisher metadata](https://registry.npmjs.org/axe-core) |
| @types/node | 24.19.2 | 2026-10-09 | MIT | [npm publisher metadata](https://registry.npmjs.org/@types/node) |
| jsonc-parser | 3.3.1 | 2024-06-24 | MIT | [npm publisher metadata](https://registry.npmjs.org/jsonc-parser) |
| prettier | 3.6.2 | 2025-06-27 | MIT | [npm publisher metadata](https://registry.npmjs.org/prettier) |

Playwright and playwright-core 1.64.1 were both published on 2026-10-14 (Apache-2.0). Their browser manifest pins Chromium headless shell revision 1248, Chrome for Testing 156.0.8078.4. axe-core is a development-only inspection dependency. CI pins actions/setup-node v6.0.0 to 2028fbc5c25fe9cf00d9f06a71cc4710d4507903, released 2025-10-14 (MIT). [Playwright browser manifest](https://github.com/microsoft/playwright/blob/v1.64.1/packages/playwright-core/browsers.json) · [setup-node release](https://github.com/actions/setup-node/releases/tag/v6.0.0) · [pinned action](https://github.com/actions/setup-node/tree/2028fbc5c25fe9cf00d9f06a71cc4710d4507903)

Commit TypeScript, CSS, generated typed wire bindings and npm's integrity lockfile. Build same-origin JS/CSS locally and in CI. The working bundle, browser binaries and node_modules stay outside Git. make setup runs npm ci with scripts off, then explicitly installs the pinned browser. make lint verifies regenerated wire bindings, tsc and ESLint alongside Python checks. make test rebuilds assets and runs PostgreSQL, Node and headless keyboard/axe/reflow verification. Runtime is one Python process. Policies prohibit inline script/eval, client persistence and third-party analytics.

**B35/F-031.** The default pytest session now calls docker rm --force --volumes on its exact container ID. The external DSN path never starts or removes Docker resources. The command-path test observes the fixture's real finally block. The separate make test-pg-teardown proof captures the actual anonymous mount before session teardown, then accepts only exact Docker absence diagnostics for those two observed identities. Neither the proof nor the build lists or removes foreign or named volumes.

## Consequences

Development and CI require Node and the pinned headless browser in addition to the locked Python toolchain. Test installation may download packages and the browser. Product verification after setup uses loopback and installed dependencies. Automation records fixture evidence only. The byte target is measured on the served artifacts; human/AT and representative latency and availability claims remain gated.

## Alternatives considered

A Node application server would introduce a second authentication boundary. Committing minified bundles would duplicate reproducible build output. Checking Docker's generic nonzero exit or relying only on --rm would leave the explicit storage cleanup untested.

## Revisit trigger

Change a pinned dependency, action, browser revision, supported CI environment or built-asset policy; change the PostgreSQL data mount, base image or teardown command; or reach H101/H105 runtime and representative-device qualification.
