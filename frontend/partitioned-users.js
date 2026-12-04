import { panelDelays } from "./delays.js";
import { PrivateInstallationRead, privateInstallationScope } from "./private-installation-read.js";
import { exact } from "./private-rest-flow.js";

const unavailable = "partitioned_users_unavailable";
const printable = value => value === null || typeof value === "string" && !!value.trim()
  && Array.from(value).length <= 128 && !/[\p{C}\p{Zl}\p{Zp}]|[^\S ]/u.test(value);
const id = value => typeof value === "string" && /^[A-Za-z0-9_-]{1,48}$/.test(value);
const flag = value => value === null || typeof value === "boolean";

export function partitionedUsersScope(selected) {
  return privateInstallationScope(selected, "partitioned_users_scope");
}

function indexed(rows, valid) {
  return rows === null || Array.isArray(rows) && rows.length <= 64 && rows.every(valid)
    && new Set(rows.map(row => row.id)).size === rows.length;
}

function mode(row) {
  return exact(row, ["id", "enter", "leave"]) && id(row.id) && flag(row.enter) && flag(row.leave);
}

function partition(row) {
  return exact(row, ["id", "modes"]) && id(row.id) && indexed(row.modes, mode);
}

function validUser(row) {
  return exact(row, ["alias", "role", "app_access", "has_pin", "partitions"]) && printable(row.alias)
    && (row.role === null || id(row.role)) && flag(row.app_access) && flag(row.has_pin) && indexed(row.partitions, partition);
}

function addLabel(labels, id, label) {
  if (!labels.has(id)) labels.set(id, label);
  else if (labels.get(id) !== label) labels.set(id, null);
}

export function partitionPermissionLabels(selected, now) {
  const partitions = new Map(), modes = new Map();
  const delays = panelDelays(selected, now);
  if (delays.kind === "partitioned" && delays.read.state === "confirmed") {
    for (const resource of delays.resources) {
      addLabel(partitions, resource.partition_id, resource.partition_name);
      addLabel(modes, `${resource.partition_id}:${resource.mode_id}`, resource.mode_label);
    }
  }
  return {
    partition: id => partitions.get(id) ?? id,
    mode: (partition, id) => modes.get(`${partition}:${id}`) ?? id,
  };
}

export class PartitionedUsersRead extends PrivateInstallationRead {
  constructor(send, changed, now) {
    super(send, changed, now, {
      scope: partitionedUsersScope,
      path: "partitioned_users",
      fields: ["users"],
      errors: { 409: "partitioned_users_verification", 503: "partitioned_users_paused", unavailable },
      project: ({ users }) => {
        if (!Array.isArray(users) || users.length > 256 || !users.every(validUser)) throw Error(unavailable);
        return users;
      },
    });
  }
}
