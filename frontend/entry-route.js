// Native links carry local registry IDs. Navigation performs no provider action.
export function entryRoute(search) {
  const invalid = { requested: true, invalid: true, entryId: null };
  if (typeof search !== "string" || search.length > 1024) return invalid;
  const parameters = new URLSearchParams(search);
  if (![...parameters.keys()].length) return { requested: false, invalid: false, entryId: null };
  const ids = parameters.getAll("config_entry_id");
  if (ids.length !== 1 || [...parameters.keys()].some(key => !["config_entry_id", "key_device_id", "inbox"].includes(key)) || !/^[A-Za-z0-9_-]{1,128}$/.test(ids[0])) return invalid;
  if (parameters.has("key_device_id") && keyDeviceRoute(parameters) === null) return invalid;
  if (parameters.has("inbox") && (parameters.getAll("inbox").join() !== "1" || parameters.has("key_device_id"))) return invalid;
  return { requested: true, invalid: false, entryId: ids[0] };
}

export function keyDeviceRoute(parameters) {
  const ids = parameters.getAll("key_device_id");
  return ids.length === 1 && /^[a-f0-9]{32}$/.test(ids[0]) ? ids[0] : null;
}
