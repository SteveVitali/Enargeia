// The wire of the knowledge module's source records (ARCH-C09
// e201_native_handle_read). Each document is the producer's closed D201
// SourceRecordHandleV2; the server validates it, so the drawer shows every
// member as it is and parses only the E201 envelope (the acquisition reads'
// guards).

/** The one collection ("" is the handle itself); no list, history or command. */
export const NATIVE_HANDLE_FAMILIES = { "source-records": [""] } as const;
