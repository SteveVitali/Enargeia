// How a record view words one code of what a record or a page leaves out: a code
// reads as words. The one exception is the code by which a page names its item
// ("item 3: <identifier>"), because somebody copies the identifier from there.
export const omission = (code: string) =>
  /^item \d+: /.test(code) ? code : code.replaceAll("_", " ");
