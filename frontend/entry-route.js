// Native links carry a local entry ID only. No action or secret is accepted here.
export function entryRoute(search) {
  const invalid = { requested: true, invalid: true, entryId: null };
  if (typeof search !== "string" || search.length > 1024) return invalid;
  const parameters = new URLSearchParams(search);
  if (![...parameters.keys()].length) return { requested: false, invalid: false, entryId: null };
  const ids = parameters.getAll("config_entry_id");
  if (ids.length !== 1 || [...parameters.keys()].some(key => key !== "config_entry_id") || !/^[A-Za-z0-9_-]{1,128}$/.test(ids[0])) return invalid;
  return { requested: true, invalid: false, entryId: ids[0] };
}
