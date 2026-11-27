// Retry timing: Retry-After parsing and per-resource retry deadlines.

// Only timing survives ordinary cache invalidation. Keys identify physical
// resources (including query parameters), never pages, Problems or credentials.
export class RetrySchedule extends EventTarget {
  private readonly deadlines = new Map<string, number>();
  generation = 0;

  deadline(resource: string): number {
    return this.deadlines.get(resource) ?? 0;
  }

  remaining(resource: string): number {
    return Math.max(0, this.deadline(resource) - Date.now());
  }

  record(resource: string, receivedAt: number, delay: number): void {
    if (!delay) return;
    for (const [key, until] of this.deadlines)
      if (until <= receivedAt) this.deadlines.delete(key);
    const until = receivedAt + delay;
    if (until > (this.deadlines.get(resource) ?? 0)) {
      this.deadlines.set(resource, until);
      this.dispatchEvent(new Event("change"));
    }
  }

  reset(): void {
    this.generation++;
    this.deadlines.clear();
    this.dispatchEvent(new Event("change"));
  }

  // Wake to re-evaluate the path on expiry, replacement or poll teardown.
  wait(remainingDelay: () => number, signal: AbortSignal): Promise<void> {
    return new Promise((resolve) => {
      let timer: ReturnType<typeof setTimeout>;
      const wake = () => {
        clearTimeout(timer);
        this.removeEventListener("change", check);
        signal.removeEventListener("abort", wake);
        resolve();
      };
      const check = () => {
        clearTimeout(timer);
        const remaining = remainingDelay();
        if (remaining <= 0) wake();
        else timer = setTimeout(check, Math.min(remaining, 2147483647));
      };
      this.addEventListener("change", check);
      signal.addEventListener("abort", wake);
      check();
    });
  }
}

export function retryDelay(header: string | null, now: number): number {
  if (!header) return 0;
  if (/^\d+$/.test(header))
    return Math.min(Number(header) * 1000, Number.MAX_SAFE_INTEGER);
  const deadline = Date.parse(header);
  return Number.isFinite(deadline) ? Math.max(0, deadline - now) : 0;
}
