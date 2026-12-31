// A record panel whose view is loaded when its module is open
// (`record-views.ts`), so that the shell does not carry it. Until the view is
// here the panel says it is loading; a view that cannot be loaded is a stated
// failure, never an empty panel.
import { useEffect, useState } from "react";
import type { CommandClient } from "../workbench-client.ts";
import type { CommandScope } from "../workbench-commands.ts";
import { StateNotice } from "../workbench-inspection.ts";
import { RecordPanel, type RecordConfig } from "./record-panel.tsx";

const ASSET = "/workbench/assets/record-views.js";

export function LoadedRecordPanel({
  view,
  ...props
}: {
  view: string;
  client: CommandClient;
  scope: CommandScope;
  purpose: string;
}) {
  const [config, setConfig] = useState<RecordConfig | null>();
  useEffect(() => {
    let live = true;
    const show = (loaded: RecordConfig | null) => live && setConfig(loaded);
    import(ASSET).then(
      (views: { default: Readonly<Record<string, RecordConfig>> }) =>
        show(views.default[view] ?? null),
      () => show(null),
    );
    return () => {
      live = false;
    };
  }, [view]);
  return config ? (
    <RecordPanel {...props} config={config} />
  ) : (
    <section className="panel">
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
