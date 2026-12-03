// Independent invented transport. No HA, provider, storage or account connection.
const reference = number => number.toString(16).padStart(64, "0");
const activity = number => ({ reference: reference(number), title: number === 1 ? "Actividad sintética <literal>" : "Evento sintético " + number,
  kind: number === 1 ? 0 : 31, signal_type: 31, device_name: "Dispositivo sintético", actor: "Usuario sintético", source: "App",
  occurred_at: number === 1 ? null : "2026-11-24 13:15:00", has_media: number === 3, incident_reported: null });
const message = number => ({ reference: reference(number), title: "Mensaje sintético " + number,
  body: "Texto literal <b>sin HTML</b>\nSegunda línea sintética " + number, occurred_at: number === 1 ? null : "2026-11-24 13:15:00",
  unread: number === 1 ? false : number === 2 ? true : null });
const services = ["list_activity", "list_inbox", "get_inbox_counts"];

export class HistoryFixture {
  constructor() {
    this.reads = 0;
    this.writes = 0;
    this.readStates = new Map();
    this.failure = false;
    this.challenge = false;
    this.unknownCounts = false;
    this.cap = false;
    this.entries = {};
  }
  supports(service) { return services.includes(service); }
  actions(id) { return id === "synthetic-one" ? services : ["list_activity"]; }
  catalog(id, enabled) {
    if (!enabled) { delete this.entries[id]; return {}; }
    const model = this.entries[id];
    return model ? structuredClone({ instance_id: model.instance, sources: model.sources }) : {};
  }
  expire() {
    for (const model of Object.values(this.entries)) for (const item of Object.values(model.sources))
      Object.assign(item, { state: "stale", value: null, receipt: null, next_cursor: null });
  }
  select(id, selection) {
    const model = this.entries[id], source = "inbox_" + selection.category, observation = model?.sources[source];
    if (model?.instance !== selection.instance || observation?.receipt !== selection.receipt
      || !observation?.editable?.includes(selection.reference)) throw Error("Synthetic message unavailable");
    const row = observation.value.items.find(item => item.reference === selection.reference);
    return { row, page: observation.value.query };
  }
  async change(id, selection) {
    const { row, page } = this.select(id, selection);
    this.readStates.set(row.reference, !row.unread);
    this.writes++;
    const counters = this.entries[id].sources.counts;
    if (counters) Object.assign(counters, { state: "unconfirmed", value: null, receipt: null });
    await this.read(id, "list_inbox", page);
  }
  async read(id, service, values) {
    if (!["synthetic-one", "synthetic-two"].includes(id) || !this.actions(id).includes(service)) throw Error("Synthetic history permission denied");
    const model = this.entries[id] ??= { instance: (id === "synthetic-one" ? "d" : "e").repeat(32), sequence: 0, sources: {} };
    let source = service === "list_activity" ? "activity" : service === "get_inbox_counts" ? "counts" : "inbox_" + values.category;
    let query, previous;
    if (values.cursor) {
      const match = Object.entries(model.sources).find(([key, item]) => item.state === "confirmed" && item.next_cursor === values.cursor
        && (service === "list_activity" ? key === "activity" : service === "list_inbox" && key.startsWith("inbox_")));
      if (!match) throw Error("Synthetic continuation expired");
      source = match[0]; previous = match[1].value; query = { ...previous.query };
      if (source === "activity") query.offset += query.limit; else query.page++;
    } else query = source === "activity" ? { ...values } : source === "counts" ? {} : { category: values.category, page: values.page };
    if (!Object.hasOwn({ activity: 1, inbox_ALARM: 1, inbox_EVENT: 1, counts: 1 }, source)) throw Error("Synthetic source unavailable");
    this.reads++;
    const old = model.sources[source], history = old?.last_confirmed ?? null;
    model.sources[source] = { state: "pending", value: null, observed_at: null, receipt: null, next_cursor: null, last_confirmed: history };
    await new Promise(resolve => setTimeout(resolve, 120));
    if (this.failure || this.challenge) {
      const challenged = this.challenge; this.failure = this.challenge = false;
      model.sources[source].state = "unconfirmed";
      if (challenged) return { response: { outcome: "intervention_required" } };
      throw Error("Synthetic PRIVATE history failure");
    }
    let result;
    if (source === "activity") result = { items: query.offset === 0 ? [activity(1), activity(2)] : [activity(2), activity(3)],
      offset: query.offset, limit: query.limit, more_possible: query.offset === 0 };
    else if (source === "counts") {
      const categories = [{ category: "ALARM", unread: 0 }, { category: "EVENT", unread: 2 }];
      if (this.unknownCounts) categories.push({ category: "OTHER", unread: null });
      result = { categories, reported_unread: this.unknownCounts ? null : 2 };
    } else {
      const empty = query.category === "EVENT";
      result = { category: query.category, page: query.page, pages: empty ? 0 : 3,
        items: empty || query.page === 2 ? [] : query.page === 0 ? [message(1), message(2)] : [message(2), message(3)] };
      for (const row of result.items) {
        if (this.readStates.has(row.reference)) row.unread = this.readStates.get(row.reference);
      }
    }
    const now = Date.now() / 1000, receipt = ++model.sequence, value = { ...structuredClone(result), query };
    if (source !== "counts") {
      const combined = [...previous?.items ?? []];
      for (const row of result.items) if (!combined.some(item => item.reference === row.reference)) combined.push(row);
      value.items = combined.slice(0, 200); value.capped = this.cap;
      value.pages_read = [...previous?.pages_read ?? [], { position: source === "activity" ? query.offset : query.page, observed_at: now,
        added: value.items.length - (previous?.items.length ?? 0) }];
    }
    const more = source === "activity" ? result.more_possible : source !== "counts" && query.page + 1 < result.pages;
    const cursor = !this.cap && more ? (id === "synthetic-one" ? "d" : "e").repeat(60) + receipt.toString(16).padStart(4, "0") : null;
    model.sources[source] = { state: "confirmed", value, observed_at: now, receipt, next_cursor: cursor, last_confirmed: { value, observed_at: now } };
    if (source.startsWith("inbox_")) {
      model.sources[source].editable = result.items.filter(row => row.occurred_at && typeof row.unread === "boolean"
        && !previous?.items.some(item => item.reference === row.reference)).map(row => row.reference);
    }
    return { response: { ...result, observation: { instance_id: model.instance, source, receipt } } };
  }
}
