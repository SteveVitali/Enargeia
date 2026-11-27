// The typed draft form: labelled fields validated on submit, an error summary
// that takes focus and links to each invalid field, and a draft kept through
// an ordinary conflict (the observed base changed while editing). The draft
// lives only in this component's memory; the shell remounts it on any session
// or realm change, which discards it.
import { useId, useRef, useState, type FormEvent } from "react";
import { StateNotice } from "./state-notice.tsx";

export type DraftField = {
  readonly name: string;
  readonly label: string;
  readonly hint: string;
  /** The field's error in words, or `null` when the value is valid. */
  readonly validate: (value: string) => string | null;
};

export function DraftForm({
  legend,
  fields,
  base,
  applyText,
  onApply,
  disabledReason,
}: {
  legend: string;
  fields: readonly DraftField[];
  /** The version the draft is edited against (the current observation). */
  base: string;
  applyText: string;
  onApply: (values: Readonly<Record<string, string>>) => void;
  /** Set while the base is not current (e.g. stale): applying waits. */
  disabledReason?: string;
}) {
  const id = useId();
  const [values, setValues] = useState<Record<string, string>>({});
  const [draftBase, setDraftBase] = useState<string>();
  const [errors, setErrors] = useState<Record<string, string>>({});
  const summary = useRef<HTMLDivElement>(null);
  const conflict = draftBase !== undefined && draftBase !== base;
  const fieldId = (name: string) => `${id}-${name}`;
  const submit = (event: FormEvent) => {
    event.preventDefault();
    // Submission waits while the base is not current, however it is sent.
    if (disabledReason !== undefined) return;
    const found: Record<string, string> = {};
    for (const f of fields) {
      const error = f.validate(values[f.name] ?? "");
      if (error) found[f.name] = error;
    }
    setErrors(found);
    if (Object.keys(found).length) {
      requestAnimationFrame(() => summary.current?.focus());
      return;
    }
    onApply({ ...values });
    setDraftBase(undefined);
  };
  const invalid = Object.keys(errors).length > 0;
  return (
    <form onSubmit={submit} noValidate className="draft">
      <fieldset>
        <legend>{legend}</legend>
        {invalid && (
          <div
            className="error"
            role="alert"
            tabIndex={-1}
            ref={summary}
            aria-labelledby={id + "-summary"}
          >
            <h4 id={id + "-summary"}>Correct these fields</h4>
            <ul>
              {fields
                .filter((f) => errors[f.name])
                .map((f) => (
                  <li key={f.name}>
                    <a
                      href={"#" + fieldId(f.name)}
                      onClick={(e) => {
                        e.preventDefault();
                        document.getElementById(fieldId(f.name))?.focus();
                      }}
                    >
                      {f.label}: {errors[f.name]}
                    </a>
                  </li>
                ))}
            </ul>
          </div>
        )}
        {conflict && draftBase !== undefined && (
          <StateNotice
            state={{ kind: "conflict", base: draftBase, intervening: base }}
          />
        )}
        {fields.map((f) => (
          <label key={f.name}>
            {f.label}
            <span className="hint" id={fieldId(f.name) + "-hint"}>
              {f.hint}
            </span>
            <input
              id={fieldId(f.name)}
              value={values[f.name] ?? ""}
              aria-invalid={errors[f.name] ? true : undefined}
              aria-describedby={
                fieldId(f.name) +
                "-hint" +
                (errors[f.name] ? " " + fieldId(f.name) + "-error" : "")
              }
              onChange={(e) => {
                if (draftBase === undefined) setDraftBase(base);
                setValues({ ...values, [f.name]: e.target.value });
              }}
            />
            {errors[f.name] && (
              <span className="field-error" id={fieldId(f.name) + "-error"}>
                {errors[f.name]}
              </span>
            )}
          </label>
        ))}
        <button type="submit" disabled={disabledReason !== undefined}>
          {conflict ? `${applyText} to the current version` : applyText}
        </button>
        {disabledReason && <p className="hint">{disabledReason}</p>}
      </fieldset>
    </form>
  );
}
