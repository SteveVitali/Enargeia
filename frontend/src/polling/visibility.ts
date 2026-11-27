// Document visibility refreshes: one dispatch is one refresh, numbered in
// dispatch order across every document.

export type Visibility = Pick<
  Document,
  "hidden" | "addEventListener" | "removeEventListener"
>;
// Dispatch order, independent of wall-clock deadlines or the number of documents.
let visibilitySequence = 0;
export type Refresh = number;
type VisibilityListener = (refresh: Refresh) => void;
type VisibilityGroup = {
  listeners: Set<VisibilityListener>;
  changed: () => void;
};
const visibilityGroups = new WeakMap<Visibility, VisibilityGroup>();

/** The latest refresh any document dispatched (0 before the first). */
export function latestRefresh(): Refresh {
  return visibilitySequence;
}

// One dispatch is one refresh, even when the same Event object is dispatched
// twice. Deferred reads retain the refresh they received from their document.
export function subscribeVisibility(
  visibility: Visibility,
  listener: VisibilityListener,
) {
  let group = visibilityGroups.get(visibility);
  if (!group) {
    const listeners = new Set<VisibilityListener>();
    let latest: Refresh;
    const changed = () => {
      const refresh = (latest = ++visibilitySequence);
      for (const subscriber of [...listeners]) {
        if (latest !== refresh) break;
        if (listeners.has(subscriber)) subscriber(refresh);
      }
    };
    group = { listeners, changed };
    visibilityGroups.set(visibility, group);
    visibility.addEventListener("visibilitychange", changed);
  }
  const { listeners, changed } = group;
  listeners.add(listener);
  return () => {
    if (listeners.delete(listener) && !listeners.size) {
      visibility.removeEventListener("visibilitychange", changed);
      visibilityGroups.delete(visibility);
    }
  };
}
