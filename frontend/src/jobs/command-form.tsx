// One command form of the job views: its reason, original root and fields, the
// exact head it acts on, and the shared review and send. A draft is bound to
// the head it was begun on, and to any other version its command names (a
// decision's revision); when either changes the draft is kept, shown with the
// intervening base, and nothing can be reviewed or sent until the current base
// is taken as the new one. A command whose action the server lists as
// unsupported can still be sent: the server's typed refusal is the answer.
import { useEffect, useId, useRef, useState, type ReactNode } from "react";
import {
  strictJSON,
  type CommandClient,
  type CommandJson,
} from "../workbench-client.ts";
import { StateNotice } from "../workbench-inspection.ts";
import {
  CommandReview,
  prepare,
  type CommandScope,
} from "../workbench-commands.ts";
import { isRef, type ActionAvailability, type Ref } from "../wire.generated.ts";
import { refWords, words } from "./facts.tsx";

export type CommandSession = {
  readonly client: CommandClient;
  readonly scope: CommandScope;
  readonly purpose: string;
  /** Read again after a command was sent, and keep the keyboard's place. */
  readonly onSent: () => void;
};

/** A field the review found wrong: the input's id, its name and the reason. */
export type FieldProblem = {
  readonly id: string;
  readonly label: string;
  readonly text: string;
};

export function Field({
  id,
  label,
  value,
  onChange,
  type = "text",
}: {
  id?: string;
  label: string;
  value: string;
  onChange: (value: string) => void;
  type?: "text" | "number" | "json";
}) {
  const own = useId();
  return (
    <label htmlFor={id ?? own}>
      {label}
      {type === "json" ? (
        <textarea
          id={id ?? own}
          value={value}
          onChange={(e) => onChange(e.target.value)}
        />
      ) : (
        <input
          id={id ?? own}
          inputMode={type === "number" ? "numeric" : undefined}
          value={value}
          onChange={(e) => onChange(e.target.value)}
        />
      )}
    </label>
  );
}

function parsed(text: string): unknown {
  try {
    return strictJSON(text);
  } catch {
    return undefined;
  }
}

/** Exact references written as a JSON array, or `undefined` if any is not one. */
export function parseRefs(text: string): Ref[] | undefined {
  const value = parsed(text);
  return Array.isArray(value) && value.every(isRef) ? value : undefined;
}

/** One exact reference written as JSON, or `undefined`. */
export function parseRef(text: string): Ref | undefined {
  const value = parsed(text);
  return isRef(value) ? value : undefined;
}

export function CommandForm({
  session,
  operation,
  path,
  identifier,
  label,
  reviewLabel,
  explain,
  action,
  base,
  bound = "",
  root,
  fresh,
  dirty = false,
  problems,
  input,
  onAdmitted,
  children,
}: {
  session: CommandSession;
  operation: string;
  path: string;
  identifier: string | null;
  label: string;
  reviewLabel: string;
  explain: string;
  /** The served availability; `undefined` when the read serves no action. */
  action?: ActionAvailability;
  /** The exact head the command acts on, or `null` (nothing is bound yet). */
  base: Ref | null;
  /** What else the draft is bound to, in words that change exactly with it. */
  bound?: string;
  /** The original root the command must run under; `null`: the caller names it. */
  root: string | null;
  fresh: boolean;
  /** Whether the form's own fields hold an unsent draft. */
  dirty?: boolean;
  problems?: () => readonly FieldProblem[];
  input: () => CommandJson;
  onAdmitted?: () => void;
  children?: ReactNode;
}) {
  const [reason, setReason] = useState("");
  const [named, setNamed] = useState("");
  const [begun, setBegun] = useState<string | null>(null);
  const [wrong, setWrong] = useState<readonly FieldProblem[]>([]);
  const summary = useRef<HTMLDivElement>(null);
  const drafted = dirty || reason !== "";
  const now = base && refWords(base) + (bound && `, ${bound}`);
  // The base this draft was begun on.
  const from = drafted ? (begun ?? now) : null;
  useEffect(() => {
    if (!drafted) setBegun(null);
    else setBegun((held) => held ?? now);
  }, [drafted, now]);
  useEffect(() => {
    if (wrong.length) summary.current?.focus();
  }, [wrong]);
  const usable =
    !action || action.state === "available" || action.state === "unsupported";
  if (!usable && !drafted)
    return action.state === "blocked" ? (
      <StateNotice
        state={{
          kind: "blocked",
          reason: `${label}: ${words(action.reason_code)}.`,
          owner: action.owner_role,
        }}
      />
    ) : null;
  const changed = !!from && !!now && from !== now;
  const under = root ?? named;
  return (
    <fieldset data-command={operation}>
      <legend>{label}</legend>
      <p>{explain}</p>
      {action?.state === "unsupported" && (
        <p data-field="refused">
          Unsupported: {words(action.reason_code)}. Sending it changes nothing;
          the server answers with its refusal.
        </p>
      )}
      {!usable && (
        <p data-field="refused">
          Now {action.state}: {words(action.reason_code)}. Your draft is kept
          but cannot be sent.
        </p>
      )}
      {changed && (
        <>
          <StateNotice
            state={{
              kind: "conflict",
              base: from,
              intervening: now,
            }}
          />
          <button type="button" onClick={() => setBegun(now)}>
            Use the current head as the base of this draft
          </button>
        </>
      )}
      {wrong.length > 0 && (
        <div role="alert" tabIndex={-1} ref={summary} className="error">
          <p>Correct before review:</p>
          <ul>
            {wrong.map((w) => (
              <li key={w.id}>
                <a href={"#" + w.id}>{w.label}</a>: {w.text}
              </li>
            ))}
          </ul>
        </div>
      )}
      {children}
      <Field label="Reason" value={reason} onChange={setReason} />
      {root === null ? (
        <Field label="Original root" value={named} onChange={setNamed} />
      ) : (
        <p>Original root: {root}</p>
      )}
      <CommandReview
        // What is shown is what is sent: any edit, or another head, discards it.
        key={JSON.stringify([base, bound, reason, under, input()])}
        client={session.client}
        label={reviewLabel}
        disabled={!reason || !under || !fresh || !usable || changed}
        check={() => {
          const found = problems?.() ?? [];
          setWrong(found);
          return found.length === 0;
        }}
        build={() =>
          prepare(
            session.client,
            session.scope,
            session.purpose,
            operation,
            path,
            identifier,
            input(),
            reason,
            under,
          )
        }
        onSent={() => {
          if (session.client.pending()?.step === "admitted") {
            setReason("");
            setBegun(null);
            onAdmitted?.();
          }
          session.onSent();
        }}
      />
    </fieldset>
  );
}
