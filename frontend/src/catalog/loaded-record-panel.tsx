// A record panel whose view is loaded when its module is open
// (`record-views.ts`), so that the shell does not carry it. Until the view is
// here the panel has the view's own heading and says it is loading; a view that
// cannot be loaded, or that the asset does not hold, is a stated failure, never
// an empty panel or one that loads for ever.
import { useEffect, useState } from "react";
import type { CommandClient } from "../workbench-client.ts";
import type { CommandScope } from "../workbench-commands.ts";
import { StateNotice } from "../workbench-inspection.ts";
import { RecordPanel, type RecordConfig } from "./record-panel.tsx";

const ASSET = "/workbench/assets/record-views.js";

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
  const [config, setConfig] = useState<RecordConfig | null>();
  useEffect(() => {
    let live = true;
    void import(ASSET)
      .then(
        (views: { default?: Readonly<Record<string, RecordConfig>> }) =>
          views.default?.[view],
        () => undefined,
      )
      .then((loaded) => live && setConfig(loaded ?? null));
    return () => {
      live = false;
    };
  }, [view]);
  return config ? (
    <RecordPanel {...props} config={config} />
  ) : (
    <section
      className="panel"
      aria-label={title}
      aria-busy={config === undefined}
    >
      <h2>{title}</h2>
      <StateNotice
        state={
          config === null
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
