import { PrivateInstallationRead, privateInstallationScope } from "./private-installation-read.js";
import { exact } from "./private-rest-flow.js";

const unavailable = "camera_inventory_unavailable";
const families = ["samsung", "photo_detector", "vc4", "verisure", "arlo_linked", "arlo_installation"];
export const cameraCapabilities = ["streaming", "gallery", "settings", "snapshot", "streaming_blocked"];
const nonprintable = /[\p{C}\p{Zl}\p{Zp}]|[^\S ]/u;
const literal = value => value === null || typeof value === "string" && !!value.trim()
  && Array.from(value).length <= 128 && !nonprintable.test(value);

export function cameraInventoryScope(selected) {
  return [null, "inventory_unavailable"].includes(selected?.reason) ? privateInstallationScope(selected, "camera_inventory_scope") : null;
}

function parseCamera(value) {
  if (!exact(value, ["alias", "brand", "model", "capabilities"]) || !literal(value.alias)
    || !literal(value.brand) || !literal(value.model) || !exact(value.capabilities, cameraCapabilities)
    || Object.values(value.capabilities).some(flag => flag !== null && typeof flag !== "boolean")) throw Error(unavailable);
  return { ...value, capabilities: { ...value.capabilities } };
}

function parse({ families: rows }) {
  if (!Array.isArray(rows) || rows.length !== families.length) throw Error(unavailable);
  return { families: rows.map((row, index) => {
    if (!exact(row, ["family", "cameras", "omitted"]) || row.family !== families[index]
      || !Number.isInteger(row.omitted) || row.omitted < 0 || row.omitted > 64) throw Error(unavailable);
    if (row.cameras === null) {
      if (row.omitted !== 0) throw Error(unavailable);
      return { ...row };
    }
    if (!Array.isArray(row.cameras) || row.cameras.length + row.omitted > 64) throw Error(unavailable);
    return { ...row, cameras: row.cameras.map(parseCamera) };
  }) };
}

export class ConnectedCameraInventory extends PrivateInstallationRead {
  constructor(send, changed, now) {
    super(send, changed, now, {
      scope: cameraInventoryScope,
      path: "connected_camera_inventory",
      fields: ["families"],
      errors: { 409: "camera_inventory_verification", 503: "camera_inventory_paused", unavailable },
      project: parse,
    });
  }
}
