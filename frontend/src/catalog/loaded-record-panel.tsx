// A record panel whose view (`record-views.ts`) and component (`record-panel.tsx`)
// are loaded when its module is open, so that the shell carries neither. Until both
// are here the panel has the view's own heading and says it is loading; what cannot
// be loaded, or what the asset does not hold, is a stated failure, never an empty
// panel or one that loads for ever.
import { useEffect, useState } from "react";
import type { CommandClient } from "../workbench-client.ts";
import type { CommandScope } from "../workbench-commands.ts";
import { StateNotice } from "../workbench-inspection.ts";
import type { RecordConfig, RecordPanel } from "./record-panel.tsx";

const VIEWS = "/workbench/assets/record-views.js";
const PANEL = "/workbench/assets/record-panel.js";

type Loaded = { config: RecordConfig; Panel: typeof RecordPanel };
type Assets = [
  { default?: Readonly<Record<string, RecordConfig>> },
  { RecordPanel?: typeof RecordPanel },
];

export function LoadedRecordPanel({
  view,
  title,
  ...props
}: {
  view: string;
  title: string;
  client: CommandClient;
  scope: CommandScope;
  purpose: string;
}) {
  const [loaded, setLoaded] = useState<Loaded | null>();
  useEffect(() => {
    let live = true;
    void Promise.all([import(VIEWS), import(PANEL)])
      .then(
        ([views, panel]: Assets) => {
          const config = views.default?.[view];
          const Panel = panel.RecordPanel;
          return config && Panel ? { config, Panel } : null;
        },
        () => null,
      )
      .then((found) => live && setLoaded(found));
    return () => {
      live = false;
    };
  }, [view]);
  return loaded ? (
    <loaded.Panel {...props} config={loaded.config} />
  ) : (
    <section
      className="panel"
      aria-label={title}
      aria-busy={loaded === undefined}
    >
      <h2>{title}</h2>
      <StateNotice
        state={
          loaded === null
            ? {
                kind: "unknown",
                missing: "This view could not be loaded; reload this page.",
              }
            : { kind: "loading" }
        }
      />
    </section>
  );
}
