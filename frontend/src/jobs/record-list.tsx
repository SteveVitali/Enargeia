// A paged list read of the job owner: one server page at a time (at most 50
// rows, the server's own opaque cursors), an exact filter, opening a record by
// its identifier, and what the page leaves out. Every page move is announced by
// moving focus to the page's own line. A list that changed since its first
// page is never continued: the server's reset is shown with the one next step,
// reading it again from the start.
import { useEffect, useRef, useState, type FormEvent } from "react";
import {
  listPath,
  type CommandClient,
  type Page,
} from "../workbench-client.ts";
import {
  PagedTable,
  StateNotice,
  type Column,
} from "../workbench-inspection.ts";
import { ReadNotice } from "../workbench-commands.ts";
import { useHeld, words } from "./facts.tsx";
import { Field } from "./command-form.tsx";
import {
  FIRST_PAGE,
  current,
  isCursorReset,
  nextPage,
  pageWords,
  previousPage,
} from "./list-paging.ts";

/** A one-field form: an identifier typed exactly, submitted by Enter. */
export function ExactForm({
  label,
  button,
  onSubmit,
  onClear,
}: {
  label: string;
  button: string;
  onSubmit: (value: string) => void;
  onClear?: () => void;
}) {
  const [value, setValue] = useState("");
  const submit = (event: FormEvent) => {
    event.preventDefault();
    if (value) onSubmit(value);
  };
  return (
    <form onSubmit={submit}>
      <Field label={label} value={value} onChange={setValue} />
      <button type="submit" disabled={!value}>
        {button}
      </button>
      {onClear && (
        <button
          type="button"
          onClick={() => {
            setValue("");
            onClear();
          }}
        >
          Clear the filter
        </button>
      )}
    </form>
  );
}

/** What a page says it leaves out, or that nothing may be concluded from it. */
export function FrameNotice<T>({
  page,
  frame,
}: {
  page: Page<T>;
  frame: string;
}) {
  const omitted = page.omission_codes.map(words).join(", ");
  if (page.completeness === "unknown")
    return <StateNotice state={{ kind: "unknown", missing: omitted + "." }} />;
  if (page.completeness === "partial")
    return (
      <StateNotice
        state={{
          kind: "partial",
          shown: page.items.length,
          denominator: null,
          omission: omitted + ".",
          next: page.next_cursor
            ? "read the next page."
            : "read the current state again.",
        }}
      />
    );
  return page.items.length ? null : (
    <StateNotice state={{ kind: "empty", frame }} />
  );
}

export function RecordList<T>({
  client,
  path,
  accepts,
  generation,
  title,
  frame,
  columns,
  rowKey,
  actionText,
  selected,
  onSelect,
  filterLabel,
  openLabel,
}: {
  client: CommandClient;
  path: string;
  accepts: (v: unknown) => v is Page<T>;
  generation: number;
  title: string;
  /** What an empty page is complete in ("the jobs you can inspect"). */
  frame: string;
  columns: (page: Page<T>) => readonly Column<T>[];
  rowKey: (row: T) => string;
  actionText?: string;
  selected?: string;
  onSelect?: (key: string) => void;
  /** Present when the read honours a filter: what it names exactly. */
  filterLabel?: string;
  /** Present when a record opens by its identifier. */
  openLabel?: string;
}) {
  const [paging, setPaging] = useState(FIRST_PAGE);
  const [filter, setFilter] = useState("");
  const [again, setAgain] = useState(0);
  const line = useRef<HTMLParagraphElement>(null);
  const moved = useRef(false);
  const { cursor } = current(paging);
  const { read, held } = useHeld(
    client,
    listPath(path, { cursor, filter }),
    accepts,
    generation + again,
  );
  const settled = !!read && read.kind !== "loading";
  useEffect(() => {
    if (!moved.current || !settled) return;
    moved.current = false;
    line.current?.focus();
  }, [settled, paging, filter]);
  // Focus follows a move: asking for the page already shown is none, so it
  // leaves nothing for a later refresh to take the focus with.
  const go = (next: typeof paging, only = filter) => {
    moved.current = next !== paging || only !== filter;
    setPaging(next);
    setFilter(only);
  };
  const restart = () => {
    go(FIRST_PAGE);
    moved.current = true;
    setAgain((n) => n + 1);
  };
  const narrow = (value: string) => go(FIRST_PAGE, value);
  const page = held?.value;
  const reset =
    !!read &&
    (read.kind === "refused" || read.kind === "transport") &&
    isCursorReset(read);
  const more = page?.next_cursor ?? null;
  return (
    <section aria-label={title}>
      {openLabel && onSelect && (
        <ExactForm
          label={openLabel}
          button={"Open " + openLabel}
          onSubmit={onSelect}
        />
      )}
      {filterLabel && (
        <ExactForm
          label={filterLabel}
          button={"Filter by " + filterLabel}
          onSubmit={narrow}
          onClear={filter ? () => narrow("") : undefined}
        />
      )}
      <p tabIndex={-1} ref={line} data-field="page">
        {page
          ? pageWords(paging, page.items.length, !!more)
          : `Page ${paging.length}.`}
        {filter && ` Only ${filterLabel} ${filter}.`}
      </p>
      {read && read.kind !== "current" && <ReadNotice read={read} />}
      {reset && (
        <button type="button" onClick={restart}>
          Read the list again from the start
        </button>
      )}
      {page && <FrameNotice page={page} frame={frame} />}
      {page && page.items.length > 0 && (
        <PagedTable
          caption={`${title}, page ${paging.length}`}
          rows={page.items}
          columns={columns(page)}
          rowKey={rowKey}
          rowLabel={rowKey}
          actionText={actionText}
          selected={selected}
          onSelect={onSelect}
        />
      )}
      {(paging.length > 1 || more) && (
        <nav className="pager" aria-label={title + " server pages"}>
          <button
            type="button"
            disabled={paging.length === 1}
            onClick={() => go(previousPage(paging))}
          >
            Read the previous page
          </button>
          <button
            type="button"
            disabled={!more || !page}
            onClick={() =>
              more && page && go(nextPage(paging, more, page.items.length))
            }
          >
            Read the next page
          </button>
        </nav>
      )}
    </section>
  );
}
