// The catalog module's mounted documents, pages, segments, extraction runs and
// source locators (C201-UI12): a document by identifier with its pages
// (unknown geometry stays unknown), segments (extracted literals as recorded;
// withheld text is a partial page), immutable extraction versions, and a
// locator's current resolution against the exact retained evidence. Plans and
// reviews are closed E201 bodies; the dedicated page and field views are owed.
import {
  EXTRACTION_COMMANDS,
  EXTRACTION_FAMILIES,
  type CommandClient,
} from "../workbench-client.ts";
import type { CommandScope } from "../workbench-commands.ts";
import { RecordPanel, type RecordConfig } from "./record-panel.tsx";

const EXTRACTION: RecordConfig = {
  title: "Documents and extraction",
  intro: "Locators resolve only against the exact retained evidence.",
  unavailable:
    "Documents and extraction are unavailable: the extraction owner is not connected.",
  service: "the document extraction service",
  families: EXTRACTION_FAMILIES,
  commands: EXTRACTION_COMMANDS,
  listed: false,
  template: () => ({}),
};

export function ExtractionPanel(props: {
  client: CommandClient;
  scope: CommandScope;
  purpose: string;
}) {
  return <RecordPanel {...props} config={EXTRACTION} />;
}
