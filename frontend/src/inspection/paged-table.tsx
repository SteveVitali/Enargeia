// The paged native table: 50 rows by default, at most 200, a sortable header,
// an announced page range, a labelled horizontal-scroll region and an
// alternative record view that renders the same rows and actions as lists.
import { useId, useRef, useState, type ReactNode } from "react";
import { PAGE_SIZE_DEFAULT, PAGE_SIZE_MAX, pageOf } from "./bounds.ts";

export type Column<T> = {
  readonly key: string;
  readonly header: string;
  readonly cell: (row: T) => ReactNode;
  /** Present when the column sorts; the text it sorts by. */
  readonly sortText?: (row: T) => string;
};

const SIZES = [25, PAGE_SIZE_DEFAULT, 100, PAGE_SIZE_MAX];

export function PagedTable<T>({
  caption,
  rows,
  columns,
  rowKey,
  rowLabel,
  selected,
  onSelect,
  actionText = "Inspect",
}: {
  caption: string;
  rows: readonly T[];
  columns: readonly Column<T>[];
  rowKey: (row: T) => string;
  /** The row's name in its action button ("Inspect <name>"). */
  rowLabel: (row: T) => string;
  selected?: string;
  onSelect?: (key: string) => void;
  actionText?: string;
}) {
  const [start, setStart] = useState(0);
  const [size, setSize] = useState(PAGE_SIZE_DEFAULT);
  const [sort, setSort] = useState<{ key: string; up: boolean }>();
  const [records, setRecords] = useState(false);
  const captionRef = useRef<HTMLTableCaptionElement & HTMLHeadingElement>(null);
  const id = useId();
  const by = columns.find((c) => c.key === sort?.key)?.sortText;
  const ordered =
    by && sort
      ? [...rows].sort(
          (a, b) => (sort.up ? 1 : -1) * by(a).localeCompare(by(b), "en"),
        )
      : rows;
  const page = pageOf(ordered, start, size);
  // Page changes move focus to the caption: the new range is read there and
  // the next Tab reaches the first row of the new page.
  const go = (next: number) => {
    setStart(next);
    requestAnimationFrame(() => captionRef.current?.focus());
  };
  const range = page.total
    ? `Rows ${page.first}–${page.last} of ${page.total}`
    : "No rows";
  const action = (row: T) =>
    onSelect && (
      <button
        aria-pressed={selected === rowKey(row)}
        onClick={() => onSelect(rowKey(row))}
      >
        {actionText} {rowLabel(row)}
      </button>
    );
  return (
    <div className="paged">
      <div className="paged-controls">
        <label>
          Rows per page
          <select
            value={page.size}
            onChange={(e) => {
              setSize(Number(e.target.value));
              setStart(0);
            }}
          >
            {SIZES.map((n) => (
              <option key={n}>{n}</option>
            ))}
          </select>
        </label>
        <button aria-pressed={records} onClick={() => setRecords(!records)}>
          Record view
        </button>
      </div>
      {records ? (
        <section aria-labelledby={id}>
          <h4 id={id} tabIndex={-1} ref={captionRef}>
            {caption} · {range}
          </h4>
          {page.rows.map((row) => (
            <dl key={rowKey(row)} className="record">
              {columns.map((c) => (
                <div key={c.key}>
                  <dt>{c.header}</dt>
                  <dd>{c.cell(row)}</dd>
                </div>
              ))}
              {onSelect && (
                <div>
                  <dt>Action</dt>
                  <dd>{action(row)}</dd>
                </div>
              )}
            </dl>
          ))}
        </section>
      ) : (
        <div className="scroll" role="region" aria-labelledby={id} tabIndex={0}>
          <table>
            <caption id={id} tabIndex={-1} ref={captionRef}>
              {caption} · {range}
            </caption>
            <thead>
              <tr>
                {columns.map((c) => (
                  <th
                    key={c.key}
                    scope="col"
                    aria-sort={
                      sort?.key === c.key
                        ? sort.up
                          ? "ascending"
                          : "descending"
                        : undefined
                    }
                  >
                    {c.sortText ? (
                      <button
                        className="sort"
                        onClick={() =>
                          setSort({
                            key: c.key,
                            up: sort?.key !== c.key || !sort.up,
                          })
                        }
                      >
                        {c.header}
                      </button>
                    ) : (
                      c.header
                    )}
                  </th>
                ))}
                {onSelect && <th scope="col">Action</th>}
              </tr>
            </thead>
            <tbody>
              {page.rows.map((row) => (
                <tr
                  key={rowKey(row)}
                  className={selected === rowKey(row) ? "selected" : undefined}
                >
                  {columns.map((c, i) =>
                    i === 0 ? (
                      <th key={c.key} scope="row">
                        {c.cell(row)}
                      </th>
                    ) : (
                      <td key={c.key}>{c.cell(row)}</td>
                    ),
                  )}
                  {onSelect && <td>{action(row)}</td>}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {page.total > page.size && (
        <nav className="pager" aria-label={caption + " pages"}>
          <button
            disabled={page.start === 0}
            onClick={() => go(page.start - page.size)}
          >
            Previous page
          </button>
          <button
            disabled={page.last >= page.total}
            onClick={() => go(page.start + page.size)}
          >
            Next page
          </button>
        </nav>
      )}
    </div>
  );
}
