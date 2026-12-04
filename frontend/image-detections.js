import { exact } from "./private-rest-flow.js";

const kinds = new Set(["person", "pet", "bus", "bicycle", "car", "machinery", "motorcycle", "truck", "unknown"]);
export const detectionStates = new Set(["reported", "empty", "unavailable", "verification", "paused"]);

function percentage(value) {
  return Number.isFinite(value) && value >= 0 && value <= 100;
}

export function detectionBoxes(boxes, unavailable) {
  if (!Array.isArray(boxes) || boxes.length > 32) throw Error(unavailable);
  for (const box of boxes) {
    if (!exact(box, ["kind", "left", "top", "width", "height"]) || !kinds.has(box.kind)
        || ![box.left, box.top, box.width, box.height].every(percentage) || box.width === 0 || box.height === 0
        || box.left + box.width > 100.00000001 || box.top + box.height > 100.00000001) throw Error(unavailable);
  }
  return boxes;
}
