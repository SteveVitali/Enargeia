# ADR-359: The component of the record views is loaded with the first of them, and runs with the shell's React

- **Status:** Accepted
- **Date:** 2027-01-02
- **Ticket:** RES04E
- **Requirement ids:** REQ-P2-ADMIN-0014
- **Spec:** the workbench's transfer budget (153,600 compressed bytes, D-ADMIN01A2-2)

## Context

The page, its script and its styles were 8 to 13 bytes over 153,600 on head 900080a2. Each coming ticket adds a line there. The configurations of the record views are in an asset of their own already (`record-views.js`), but the component that shows them was in the shell, which needs it only when such a view is open.

## Decision

1. **`RecordPanel` is an asset, `record-panel.js`.** `LoadedRecordPanel` loads both assets together. It waited for one before, so there is no new state to see: it loads, it is there, or it could not be loaded.
2. **It brings no React of its own.** Two Reacts in one page have separate hooks. What the component takes from the shell is in one typed module, `src/shell/shared.ts`. The shell exports it, and the build (`frontend/build.ts`) leaves it out of the asset and names `/workbench/assets/workbench.js` instead. A browser loads a module once for each URL, so this is the one that runs. An import of React past that module stops the build.
3. **The licences of what is built in are a file of their own**, `workbench.js.LEGAL.txt`. It is served, and the script names it.
4. **Each asset has its own limit in the browser test**: 8,192 for `record-views.js` and 4,096 for `record-panel.js`. The limit of the page is unchanged.

Measured with the test's own compression, on this build:

| asset | before | now |
|---|---|---|
| `workbench.js` | 150,120 | 148,574 |
| `workbench.css` | 1,955 | 1,955 |
| the page, as CI measured it | 1,533 to 1,538 | the same |
| **together, of 153,600** | 153,608 to 153,613 | **152,062 to 152,067** |
| `record-views.js`, on demand | 6,674 | 6,737 |
| `record-panel.js`, on demand | – | 2,293 |

The shell is 1,546 bytes smaller. About 1,350 are the component; the rest are the comments with licences.

## Consequences

- About 1,530 bytes are free. Another panel can go the same way: it imports from `shared.ts`, gets an entry in `build.ts` and a route.
- Whoever opens a record view loads 2.3 KB more, once.
- The shell's script has exports. Nobody else may use them.

## Alternatives considered

- *Put the component into `record-views.js`.* It would pass the limit of that asset, and its configurations need no React.
- *Let the build split the code.* Its names have a digest, and the routes are a closed list.
- *Give the component to the asset as an argument.* Each new part would be one more argument without a type at the border.

## Revisit trigger

The page comes near to its limit again, or an asset has to change without the shell.
