import { PrivateInstallationRead, privateInstallationScope } from "./private-installation-read.js";
import { exact } from "./private-rest-flow.js";
import { calendarDate } from "./routines.js";

const clock = /^(?:[01][0-9]|2[0-3]):[0-5][0-9]$/;
const interior = [null, "UNKNOWN", "DISARM", "ARM_DAY", "ARM_NIGHT", "ARM_TOTAL"];
const exterior = [null, "UNKNOWN", "DISARM_PERIMETER", "ARM_PERIMETER"];
const validDate = day => typeof day === "string" && calendarDate(day) === day;
const validClock = value => typeof value === "string" && clock.test(value);

export function longTermScheduleScope(selected) {
  return selected?.reason === null ? privateInstallationScope(selected, "long_term_schedule_scope") : null;
}

export class LongTermSchedule extends PrivateInstallationRead {
  constructor(send, changed, now) {
    super(send, changed, now, {
      scope: longTermScheduleScope,
      path: "long_term_schedule",
      fields: ["schedule"],
      errors: { 409: "long_term_schedule_intervention", 503: "long_term_schedule_paused", unavailable: "long_term_schedule_unavailable" },
      project({ schedule }) {
        if (schedule === null) return { schedule: null };
        if (!exact(schedule, ["start_date", "end_date", "start_time", "end_time", "interior", "exterior"])) throw Error("long_term_schedule_unavailable");
        const { start_date, end_date, start_time, end_time } = schedule;
        if (!validDate(start_date) || !validDate(end_date) || !validClock(start_time) || !validClock(end_time)
          || start_date + start_time >= end_date + end_time || !interior.includes(schedule.interior)
          || !exterior.includes(schedule.exterior)) throw Error("long_term_schedule_unavailable");
        return { schedule: { ...schedule } };
      },
    });
  }
}
