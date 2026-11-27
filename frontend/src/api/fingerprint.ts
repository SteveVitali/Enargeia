// The browser's computation of the E201 `http-command/1` request fingerprint,
// which an outcome lookup names after a lost response. It encodes only the
// JSON values the workbench itself builds — strings, booleans, null, arrays,
// objects and safe integers — exactly as the server's sole codec does (keys
// sorted by Unicode scalar value, the canonical number form `1.2e3`, only `"`,
// `\` and U+0000–U+001F escaped). Any other value (a fraction, a non-finite or
// unsafe number, a lone surrogate) is refused rather than encoded differently:
// the server always recomputes the fingerprint from the authenticated
// principal, so a client value can only name a command, never choose one.

export type CommandJson =
  | null
  | boolean
  | number
  | string
  | readonly CommandJson[]
  | { readonly [key: string]: CommandJson };

export class FingerprintError extends Error {}

const PREFIX = "enargeia/http-command/1\n";

function compareScalars(a: string, b: string): number {
  const x = [...a];
  const y = [...b];
  for (let i = 0; i < Math.min(x.length, y.length); i++) {
    const d = x[i]!.codePointAt(0)! - y[i]!.codePointAt(0)!;
    if (d !== 0) return d;
  }
  return x.length - y.length;
}

function encodeString(text: string): string {
  let out = '"';
  for (const char of text) {
    const code = char.codePointAt(0)!;
    if (code >= 0xd800 && code <= 0xdfff)
      throw new FingerprintError("lone surrogate");
    if (char === '"') out += '\\"';
    else if (char === "\\") out += "\\\\";
    else if (code < 0x20) out += "\\u" + code.toString(16).padStart(4, "0");
    else out += char;
  }
  return out + '"';
}

function encodeNumber(value: number): string {
  if (!Number.isSafeInteger(value))
    throw new FingerprintError("only safe integers are encoded");
  if (value === 0) return "0";
  const digits = Math.abs(value).toString();
  const significant = digits.replace(/0+$/, "");
  const rest = significant.slice(1);
  return (
    (value < 0 ? "-" : "") +
    significant[0] +
    (rest ? "." + rest : "") +
    "e" +
    String(digits.length - 1)
  );
}

/** The canonical bytes' text of a workbench-built JSON value. */
export function canonicalText(value: CommandJson, depth = 0): string {
  if (depth > 128) throw new FingerprintError("nesting deeper than 128");
  if (value === null) return "null";
  if (value === true) return "true";
  if (value === false) return "false";
  if (typeof value === "number") return encodeNumber(value);
  if (typeof value === "string") return encodeString(value);
  if (Array.isArray(value)) {
    // A hole would encode here but serialise as null in the body: refuse it.
    for (let i = 0; i < value.length; i++)
      if (!Object.hasOwn(value, i)) throw new FingerprintError("sparse array");
    return (
      "[" +
      (value as readonly CommandJson[])
        .map((item) => canonicalText(item, depth + 1))
        .join(",") +
      "]"
    );
  }
  if (typeof value === "object") {
    // Only plain records: a Date, a class instance or a toJSON value serialises differently.
    const prototype = Object.getPrototypeOf(value) as unknown;
    if (
      (prototype !== Object.prototype && prototype !== null) ||
      "toJSON" in value
    )
      throw new FingerprintError("not a plain JSON object");
    const record = value as { readonly [key: string]: CommandJson };
    const keys = Object.keys(record).sort(compareScalars);
    return (
      "{" +
      keys
        .map(
          (key) =>
            encodeString(key) + ":" + canonicalText(record[key]!, depth + 1),
        )
        .join(",") +
      "}"
    );
  }
  throw new FingerprintError("not a JSON value");
}

export interface CommandSubject {
  readonly principal_id: string;
  readonly tenant_id: string | null;
  readonly realm: string;
  readonly method: string;
  readonly operation_id: string;
  readonly path_parameters: readonly { name: string; value: string }[];
  readonly if_match: string;
  readonly input_body: CommandJson;
}

/** The exact `http-command/1` preimage text. */
export function commandPreimage(subject: CommandSubject): string {
  const ordered = [...subject.path_parameters].sort((a, b) =>
    compareScalars(a.name, b.name),
  );
  return (
    PREFIX +
    canonicalText({
      principal_id: subject.principal_id,
      tenant_id: subject.tenant_id,
      realm: subject.realm,
      method: subject.method.toUpperCase(),
      operation_id: subject.operation_id,
      path_parameters: ordered.map(({ name, value }) => ({ name, value })),
      if_match: subject.if_match,
      input_body: subject.input_body,
    })
  );
}

/** SHA-256 (lowercase hex) of the preimage. */
export async function commandFingerprint(
  subject: CommandSubject,
): Promise<string> {
  const bytes = new TextEncoder().encode(commandPreimage(subject));
  const digest = await crypto.subtle.digest("SHA-256", bytes);
  return [...new Uint8Array(digest)]
    .map((byte) => byte.toString(16).padStart(2, "0"))
    .join("");
}
