// Strict wire parsing: bounded UTF-8 bodies, JSON without duplicate members,
// lone surrogates or nonintegral integer tokens, and frozen page values.
import { parseTree, type Node, type ParseError } from "jsonc-parser";
import { ReadError } from "./errors.ts";

export type Immutable<T> = { readonly [K in keyof T]: Immutable<T[K]> };
export function freezePage(page: object): void {
  for (const child of Object.values(page)) {
    if (child !== null && typeof child === "object") freezePage(child);
  }
  Object.freeze(page);
}

export function scalarString(text: string): boolean {
  return !/[\uD800-\uDFFF]/u.test(text);
}

function integerToken(literal: string): boolean {
  // The JSON parser has already checked number grammar. An integer-valued JS
  // result may still come from a nonintegral token (including underflow to zero).
  const [coefficient = "", exponent = "0"] = literal.toLowerCase().split("e");
  const fractionLength = coefficient.split(".")[1]?.length ?? 0;
  const digits = coefficient.replace(/[-.]/g, "");
  const significant = digits.replace(/0+$/, "");
  return (
    !significant ||
    Number(exponent) >= fractionLength - (digits.length - significant.length)
  );
}

export function strictJSON(text: string): unknown {
  // jsonc-parser exposes duplicate member occurrences that JSON.parse would discard.
  const errors: ParseError[] = [];
  const root = parseTree(text, errors, {
    disallowComments: true,
    allowTrailingComma: false,
  });
  if (!root || errors.length)
    throw new ReadError(502, "Invalid JSON response.");
  const stack: Node[] = [root];
  while (stack.length) {
    const node = stack.pop()!;
    if (node.type === "object") {
      const keys = node.children?.map((p) => p.children?.[0]?.value) ?? [];
      if (new Set(keys).size !== keys.length)
        throw new ReadError(502, "Duplicate JSON member.");
    }
    if (
      (node.type === "number" &&
        (!Number.isFinite(node.value) ||
          (Number.isInteger(node.value) &&
            !integerToken(
              text.slice(node.offset, node.offset + node.length),
            )))) ||
      (node.type === "string" && !scalarString(node.value))
    )
      throw new ReadError(502, "Invalid JSON scalar.");
    if (node.children) for (const child of node.children) stack.push(child);
  }
  return JSON.parse(text) as unknown;
}

export function isObject(v: unknown): v is Record<string, unknown> {
  return typeof v === "object" && v !== null && !Array.isArray(v);
}

export async function readJSON(
  response: Response,
  current: () => void,
  maximum: number,
  signal: AbortSignal,
): Promise<unknown> {
  const reader = response.body?.getReader();
  if (!reader) throw new ReadError(502, "Missing response body.");
  const decoder = new TextDecoder("utf-8", { fatal: true });
  const decode = (chunk?: Uint8Array) => {
    try {
      return decoder.decode(chunk, { stream: chunk !== undefined });
    } catch (error) {
      if (error instanceof TypeError)
        throw new ReadError(502, "Invalid UTF-8 response.");
      throw error;
    }
  };
  const parts: string[] = [];
  let bytes = 0;
  const cancel = () => {
    void reader.cancel().catch(() => undefined);
  };
  signal.addEventListener("abort", cancel);
  try {
    current();
    while (true) {
      const chunk = await reader.read();
      current();
      if (chunk.done) break;
      bytes += chunk.value.byteLength;
      if (bytes > maximum)
        throw new ReadError(502, "Read exceeds the workbench response bound.");
      parts.push(decode(chunk.value));
    }
    parts.push(decode());
    return strictJSON(parts.join(""));
  } catch (error) {
    await reader.cancel().catch(() => undefined);
    throw error;
  } finally {
    signal.removeEventListener("abort", cancel);
    reader.releaseLock();
  }
}

export function mediaType(response: Response): string | undefined {
  return response.headers
    .get("Content-Type")
    ?.split(";")[0]
    ?.trim()
    .toLowerCase();
}
