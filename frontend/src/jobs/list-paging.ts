// The position of a paged list read: the cursor each page was read with, in
// order, and how many rows came before it. Cursors are the server's own opaque
// values, kept only to send them back; the first page has none.
import type { Refusal } from "../workbench-client.ts";

type Position = { readonly cursor: string | null; readonly before: number };
export type Paging = readonly [Position, ...Position[]];

export const FIRST_PAGE: Paging = [{ cursor: null, before: 0 }];

export function current(paging: Paging): Position {
  return paging[paging.length - 1]!;
}

/** The page the server says follows the one shown with `shown` rows. */
export function nextPage(
  paging: Paging,
  cursor: string,
  shown: number,
): Paging {
  return [...paging, { cursor, before: current(paging).before + shown }];
}

/** The page before, read again with its own cursor; the first page stays. */
export function previousPage(paging: Paging): Paging {
  const [first, ...rest] = paging;
  return [first, ...rest.slice(0, -1)];
}

/** The list changed since its first page (410): only a first page can follow. */
export function isCursorReset(refusal: Refusal): boolean {
  return (
    refusal.kind === "refused" &&
    refusal.problem.status === 410 &&
    refusal.problem.code === "expired"
  );
}

/** Which rows a page shows; the total is never disclosed. */
export function pageWords(paging: Paging, shown: number, more: boolean) {
  const { before } = current(paging);
  const rows = shown
    ? `rows ${before + 1} to ${before + shown}`
    : "no rows shown";
  return `Page ${paging.length}: ${rows}; ${
    more ? "more rows follow" : "no further page"
  }.`;
}
