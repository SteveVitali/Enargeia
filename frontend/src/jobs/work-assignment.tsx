// The assignment of one work item at its exact current observation: an owner,
// the next due time and a disposition, with receipts chosen from the recorded
// outcomes of the item's job effects and remaining children named at their own
// current observations. It runs under the original root of the item's job.
import { useState } from "react";
import {
  isJob,
  isWorkPage,
  jobRoutes,
  listPath,
  type CommandClient,
  type WorkInspection,
} from "../workbench-client.ts";
import { ReadNotice } from "../workbench-commands.ts";
import type { Ref } from "../wire.generated.ts";
import {
  CommandForm,
  Field,
  type CommandSession,
  type FieldProblem,
} from "./command-form.tsx";
import { refWords, useHeld, words } from "./facts.tsx";
import { ExactForm } from "./record-list.tsx";

const DISPOSITIONS = [
  "assigned",
  "waiting",
  "escalated",
  "completed_with_evidence",
  "failed",
] as const;
const ZONED = /^\d{4}-\d\d-\d\dT\d\d:\d\d(:\d\d(\.\d+)?)?(Z|[+-]\d\d:\d\d)$/;
const same = (a: Ref, b: Ref) => JSON.stringify(a) === JSON.stringify(b);

/** The recorded attempt outcomes of one job effect, to choose as receipts. */
function JobReceipts({
  client,
  job,
  generation,
  chosen,
  onToggle,
}: {
  client: CommandClient;
  job: string;
  generation: number;
  chosen: readonly Ref[];
  onToggle: (ref: Ref) => void;
}) {
  const { read, held } = useHeld(client, jobRoutes.job(job), isJob, generation);
  const receipts =
    held?.value.document.effects.flatMap((e) => e.receipt_refs) ?? [];
  return (
    <div role="group" aria-label={"Receipts of job " + job}>
      {read && read.kind !== "current" && <ReadNotice read={read} />}
      {held && !receipts.length && <p>No receipt of job {job} is recorded.</p>}
      {receipts.map((ref) => (
        <label key={refWords(ref)}>
          <input
            type="checkbox"
            checked={chosen.some((c) => same(c, ref))}
            onChange={() => onToggle(ref)}
          />
          {refWords(ref)}
        </label>
      ))}
    </div>
  );
}

/** One remaining child, resolved to its own current observation. */
function Child({
  client,
  id,
  generation,
  onFound,
}: {
  client: CommandClient;
  id: string;
  generation: number;
  onFound: (ref: Ref) => void;
}) {
  const { read, held } = useHeld(
    client,
    listPath(jobRoutes.work, { filter: id }),
    isWorkPage,
    generation,
  );
  const found = held?.value.items[0]?.evidence_refs[0];
  return (
    <div>
      {read && read.kind !== "current" && <ReadNotice read={read} />}
      {held && !found && <p role="alert">No work item {id} can be read.</p>}
      {found && (
        <button type="button" onClick={() => onFound(found)}>
          Name {refWords(found)} as remaining
        </button>
      )}
    </div>
  );
}

export function WorkAssignment({
  session,
  item,
  head,
  generation,
  fresh,
  onJob,
}: {
  session: CommandSession;
  item: WorkInspection;
  head: Ref;
  generation: number;
  fresh: boolean;
  onJob: (id: string) => void;
}) {
  const { client } = session;
  const { work } = item;
  const [owner, setOwner] = useState("");
  const [due, setDue] = useState("");
  const [disposition, setDisposition] = useState<string>(DISPOSITIONS[0]);
  const [receipts, setReceipts] = useState<readonly Ref[]>([]);
  const [children, setChildren] = useState<readonly Ref[]>([]);
  // The child looked for, once asked for: never while its identifier is typed.
  const [child, setChild] = useState("");
  const [admitted, setAdmitted] = useState(0);
  const trigger = work.trigger_ref;
  const job = trigger.kind === "job" ? trigger.job_id : null;
  // The command runs under the original root of the item's own job.
  const { read, held } = useHeld(
    client,
    job === null ? null : jobRoutes.job(job),
    isJob,
    generation,
  );
  const root = held?.value.document.spec.budget_ledger_id ?? "";
  const toggle = (ref: Ref) =>
    setReceipts((now) =>
      now.some((r) => same(r, ref))
        ? now.filter((r) => !same(r, ref))
        : [...now, ref],
    );
  const jobs = item.current_effect_refs.flatMap((ref) =>
    ref.kind === "job" ? [ref.job_id] : [],
  );
  const problems = (): FieldProblem[] => [
    ...(owner
      ? []
      : [{ id: "work-owner", label: "Owner principal ID", text: "missing" }]),
    ...(ZONED.test(due) && !Number.isNaN(Date.parse(due))
      ? []
      : [
          {
            id: "work-due",
            label: "Next due",
            text: "not a date and time with a zone",
          },
        ]),
  ];
  return (
    <>
      {job !== null && (
        <button type="button" onClick={() => onJob(job)}>
          Open the original job {job}
        </button>
      )}
      {read && read.kind !== "current" && <ReadNotice read={read} />}
      <CommandForm
        session={session}
        operation="c201_ui16_7"
        path={jobRoutes.workAssignments}
        identifier={null}
        label="Assign this work item"
        reviewLabel="Review the assignment"
        explain="Appends one observation of this work item. It closes, retries or settles no effect; a completion without every receipt keeps the work waiting at its original age."
        base={head}
        root={root}
        fresh={fresh && !!root}
        dirty={
          !!owner ||
          !!due ||
          disposition !== DISPOSITIONS[0] ||
          receipts.length + children.length > 0
        }
        problems={problems}
        input={() => ({
          obligation_ref: head,
          owner_id: owner,
          next_due_at: due,
          disposition,
          effect_receipt_refs: [...receipts],
          remaining_children: [...children],
        })}
        onAdmitted={() => {
          setOwner("");
          setDue("");
          setDisposition(DISPOSITIONS[0]);
          setReceipts([]);
          setChildren([]);
          setChild("");
          setAdmitted((n) => n + 1);
        }}
      >
        <Field
          id="work-owner"
          label="Owner principal ID"
          value={owner}
          onChange={setOwner}
        />
        <Field
          id="work-due"
          label="Next due (date and time with zone)"
          value={due}
          onChange={setDue}
        />
        <label>
          Disposition
          <select
            value={disposition}
            onChange={(e) => setDisposition(e.target.value)}
          >
            {DISPOSITIONS.map((d) => (
              <option key={d} value={d}>
                {words(d)}
              </option>
            ))}
          </select>
        </label>
        <p>Effect receipts (recorded outcomes of the original effects):</p>
        {jobs.map((id) => (
          <JobReceipts
            key={id}
            client={client}
            job={id}
            generation={generation}
            chosen={receipts}
            onToggle={toggle}
          />
        ))}
        {!jobs.length && <p>No effect of this item has a receipt kind.</p>}
        <p data-field="children">
          Remaining children:{" "}
          {children.map(refWords).join("; ") || "none named"}
        </p>
        {children.length > 0 && (
          <button type="button" onClick={() => setChildren([])}>
            Name no remaining child
          </button>
        )}
        <ExactForm
          key={`${admitted} ${children.length}`} // emptied once its answer is used
          label="Remaining child work item ID"
          button="Find the remaining child"
          onSubmit={setChild}
        />
        {child && (
          <Child
            client={client}
            id={child}
            generation={generation}
            onFound={(ref) => {
              setChildren((now) =>
                now.some((c) => same(c, ref)) ? now : [...now, ref],
              );
              setChild("");
            }}
          />
        )}
      </CommandForm>
    </>
  );
}
