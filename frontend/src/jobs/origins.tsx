// Origin politeness and stage capacity: each origin's rate state as its owner
// reports it, the kernel's queue and workers, a rate-policy proposal after
// exactly the latest one (it grants nothing) and the circuit action, whose
// refusal is the server's answer (no circuit transition is contracted).
import { useState } from "react";
import {
  isRatePage,
  isRateState,
  jobRoutes,
  type RateInspection,
  type ResourceState,
} from "../workbench-client.ts";
import { StateNotice, type Column } from "../workbench-inspection.ts";
import type { Ref } from "../wire.generated.ts";
import {
  CommandForm,
  Field,
  parseRef,
  parseRefs,
  type CommandSession,
  type FieldProblem,
} from "./command-form.tsx";
import {
  Actions,
  Facts,
  HeldRecord,
  actionOf,
  refWords,
  stateFacts,
  useHeld,
  words,
  type Fact,
} from "./facts.tsx";
import { RecordList } from "./record-list.tsx";

const unknown = (value: number | string | null) => value ?? "unknown";

function rateFacts(rate: RateInspection): Fact[] {
  return [
    ["Origin", refWords(rate.origin_ref)],
    ["Rate policy", refWords(rate.policy_ref), "policy"],
    ["Rate observed", rate.observed_at],
    [
      "Requests in window",
      `${rate.requests_in_window} in ${rate.window_seconds} seconds`,
    ],
    ["Requests remaining", unknown(rate.remaining_requests), "remaining"],
    ["Retry after", rate.retry_after ?? "none reported"],
    ["Queue depth", rate.queue_depth, "queue"],
    ["Active workers", rate.active_workers, "workers"],
    ["Capacity", unknown(rate.capacity), "capacity"],
    ["Reported unknown", rate.unknown_codes.map(words).join(", ") || "nothing"],
  ];
}

const capacityColumns: readonly Column<RateInspection>[] = [
  { key: "origin", header: "Origin", cell: (r) => r.origin_ref.id },
  { key: "policy", header: "Rate policy", cell: (r) => refWords(r.policy_ref) },
  { key: "observed", header: "Observed", cell: (r) => r.observed_at },
  {
    key: "requests",
    header: "Requests in window",
    cell: (r) => `${r.requests_in_window} in ${r.window_seconds} s`,
  },
  {
    key: "remaining",
    header: "Remaining",
    cell: (r) => unknown(r.remaining_requests),
  },
  {
    key: "retry",
    header: "Retry after",
    cell: (r) => r.retry_after ?? "none reported",
  },
  { key: "queue", header: "Queue depth", cell: (r) => r.queue_depth },
  { key: "workers", header: "Active workers", cell: (r) => r.active_workers },
  { key: "capacity", header: "Capacity", cell: (r) => unknown(r.capacity) },
  {
    key: "unknown",
    header: "Reported unknown",
    cell: (r) => r.unknown_codes.map(words).join(", ") || "nothing",
  },
];

const NUMBERS = [
  ["max_concurrency", "Concurrent requests (1 to 32)", 1, 32],
  ["max_requests", "Requests in a window (1 to 10000)", 1, 10000],
  ["window_seconds", "Window seconds (1 to 86400)", 1, 86400],
  [
    "minimum_delay_ms",
    "Minimum delay in milliseconds",
    0,
    Number.MAX_SAFE_INTEGER,
  ],
] as const;
type Numbers = Record<(typeof NUMBERS)[number][0], string>;
const EMPTY: Numbers = {
  max_concurrency: "",
  max_requests: "",
  window_seconds: "",
  minimum_delay_ms: "",
};
const whole = (text: string) =>
  /^(0|[1-9][0-9]{0,15})$/.test(text) ? Number(text) : NaN;

function Proposal({
  session,
  state,
  fresh,
}: {
  session: CommandSession;
  state: ResourceState;
  fresh: boolean;
}) {
  const [numbers, setNumbers] = useState(EMPTY);
  const [evidence, setEvidence] = useState("[]");
  const [canary, setCanary] = useState("");
  const action = actionOf(state, "c201_ui10_3");
  const previous: Ref | null = action?.prerequisite_refs[0] ?? null;
  const problems = (): FieldProblem[] => [
    ...NUMBERS.filter(([name, , least, most]) => {
      const value = whole(numbers[name]);
      return !(value >= least && value <= most);
    }).map(([name, label]) => ({
      id: "rate-" + name,
      label,
      text: "not a whole number in its bounds",
    })),
    ...(parseRefs(evidence)
      ? []
      : [
          {
            id: "rate-evidence",
            label: "Source limit evidence",
            text: "not a JSON array of exact references",
          },
        ]),
    ...(parseRef(canary)
      ? []
      : [
          {
            id: "rate-canary",
            label: "Canary plan",
            text: "not one exact reference",
          },
        ]),
  ];
  return (
    <CommandForm
      session={session}
      operation="c201_ui10_3"
      path={jobRoutes.rateProposals}
      identifier={null}
      label="Propose a rate policy"
      reviewLabel="Review the rate policy proposal"
      explain="Appends one immutable proposal after exactly the latest one. It changes no limit, policy or dispatch; an admitted tighter limit always wins, and Retry-After is always respected."
      action={action}
      base={state.ref}
      bound={previous ? refWords(previous) : "no proposal"}
      root={null}
      fresh={fresh}
      dirty={numbers !== EMPTY || evidence !== "[]" || canary !== ""}
      problems={problems}
      input={() => ({
        origin_ref: state.ref,
        expected_previous: previous,
        max_concurrency: whole(numbers.max_concurrency),
        max_requests: whole(numbers.max_requests),
        window_seconds: whole(numbers.window_seconds),
        minimum_delay_ms: whole(numbers.minimum_delay_ms),
        respect_retry_after: true,
        source_limit_evidence_refs: parseRefs(evidence) ?? [],
        canary_plan_ref: parseRef(canary) ?? null,
      })}
      onAdmitted={() => {
        setNumbers(EMPTY);
        setEvidence("[]");
        setCanary("");
      }}
    >
      <p data-field="previous">Latest proposal: {refWords(previous)}</p>
      {NUMBERS.map(([name, label]) => (
        <Field
          key={name}
          id={"rate-" + name}
          label={label}
          type="number"
          value={numbers[name]}
          onChange={(value) => setNumbers({ ...numbers, [name]: value })}
        />
      ))}
      <Field
        id="rate-evidence"
        label="Source limit evidence (JSON array of references)"
        type="json"
        value={evidence}
        onChange={setEvidence}
      />
      <Field
        id="rate-canary"
        label="Canary plan (one JSON reference)"
        type="json"
        value={canary}
        onChange={setCanary}
      />
    </CommandForm>
  );
}

function OriginDetail({
  session,
  id,
  generation,
  onRead,
}: {
  session: CommandSession;
  id: string;
  generation: number;
  onRead: () => void;
}) {
  const { read, held } = useHeld(
    session.client,
    jobRoutes.rateState(id),
    isRateState,
    generation,
  );
  return (
    <HeldRecord
      heading={"Origin " + id}
      read={read}
      held={held}
      base={({ state }) => refWords(state.ref)}
      onRead={onRead}
    >
      {({ state, document }, fresh) => (
        <>
          {document.unknown_codes.length > 0 && (
            <StateNotice
              state={{
                kind: "unknown",
                missing: document.unknown_codes.map(words).join(", ") + ".",
              }}
            />
          )}
          <Facts rows={[...rateFacts(document), ...stateFacts(state)]} />
          <Actions state={state} />
          <Proposal session={session} state={state} fresh={fresh} />
          <CommandForm
            session={session}
            operation="c201_ui10_4"
            path={jobRoutes.circuitActions}
            identifier={null}
            label="Act on the circuit"
            reviewLabel="Review the circuit action"
            explain="No circuit state or transition is contracted, so nothing can be opened, closed or tested."
            action={actionOf(state, "c201_ui10_4")}
            base={state.ref}
            root={null}
            fresh={fresh}
            input={() => ({
              target_ref: state.ref,
              checkpoint_ref: null,
              basis_refs: [],
            })}
          />
        </>
      )}
    </HeldRecord>
  );
}

export function OriginSection({
  session,
  generation,
  onRead,
}: {
  session: CommandSession;
  generation: number;
  onRead: () => void;
}) {
  const [origin, setOrigin] = useState<string>();
  return (
    <>
      <RecordList
        client={session.client}
        path={jobRoutes.capacity}
        accepts={isRatePage}
        generation={generation}
        title="Stage capacity"
        frame="the origins you can inspect"
        columns={() => capacityColumns}
        rowKey={(r) => r.origin_ref.id}
        actionText="Inspect origin"
        selected={origin}
        onSelect={setOrigin}
        filterLabel="origin ID"
        openLabel="origin by ID"
      />
      {origin && (
        <OriginDetail
          key={origin}
          session={session}
          id={origin}
          generation={generation}
          onRead={onRead}
        />
      )}
    </>
  );
}
