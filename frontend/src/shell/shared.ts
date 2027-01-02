// What the running shell gives to a component that is loaded on demand
// (`build.ts`): its own React, and the shared parts that the shell has anyway.
// Such a component imports from here alone what the shell holds, and nothing that
// is here is built into its asset.
export { Fragment, useState, useSyncExternalStore } from "react";
export { jsx, jsxs } from "react/jsx-runtime";
export {
  isAcquisitionHistory,
  isAcquisitionInspection,
  isAcquisitionPage,
} from "../workbench-client.ts";
export { StateNotice } from "../workbench-inspection.ts";
export {
  CommandReview,
  History,
  PageNotice,
  PendingView,
  ReadNotice,
  prepare,
  useRead,
} from "../workbench-commands.ts";
