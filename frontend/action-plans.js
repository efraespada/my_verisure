import { PrivateInstallationRead, privateInstallationScope } from "./private-installation-read.js";
import { exact } from "./private-rest-flow.js";
import { calendarDate } from "./routines.js";

const clock = /^(?:[01][0-9]|2[0-3]):[0-5][0-9](?::[0-5][0-9])?$/;
const validDate = day => day === null || typeof day === "string" && calendarDate(day) === day;
const validTime = time => time === null || typeof time === "string" && clock.test(time);

export function actionPlanScope(selected) {
  return selected?.reason === null ? privateInstallationScope(selected, "action_plan_scope") : null;
}

export class ActionPlans extends PrivateInstallationRead {
  constructor(send, changed, now) {
    super(send, changed, now, {
      scope: actionPlanScope,
      path: "action_plan_overview",
      fields: ["overview"],
      errors: { 409: "action_plans_intervention", 503: "action_plans_paused", unavailable: "action_plans_unavailable" },
      project({ overview }) {
        if (!exact(overview, ["general_present", "vacation_present", "vacation"])
          || typeof overview.general_present !== "boolean" || typeof overview.vacation_present !== "boolean")
          throw Error("action_plans_unavailable");
        const { vacation } = overview;
        if (vacation === null) return { overview: { ...overview } };
        if (!overview.vacation_present || !exact(vacation, ["enabled", "start_date", "end_date", "start_time", "end_time"])
          || vacation.enabled !== null && typeof vacation.enabled !== "boolean"
          || !validDate(vacation.start_date) || !validDate(vacation.end_date)
          || !validTime(vacation.start_time) || !validTime(vacation.end_time)) throw Error("action_plans_unavailable");
        return { overview: { ...overview, vacation: { ...vacation } } };
      },
    });
  }
}
