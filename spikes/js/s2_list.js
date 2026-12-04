const names = new Set();
let p = eda.sch_PrimitiveComponent;
while (p && p !== Object.prototype) {
  Object.getOwnPropertyNames(p).forEach((k) => names.add(k));
  p = Object.getPrototypeOf(p);
}
const out = { methods: [...names].filter((n) => n !== "constructor").sort() };

for (const cand of ["getAll", "getAllPrimitives", "getPrimitives", "getAllComponents"]) {
  const fn = eda.sch_PrimitiveComponent[cand];
  if (typeof fn !== "function") continue;
  try {
    const v = await fn();
    out[cand] = Array.isArray(v) ? v.length : v === undefined ? "undefined" : typeof v;
    if (Array.isArray(v) && v[0]) {
      out[cand + "First"] = {
        primitiveId: v[0].primitiveId,
        designator: v[0].designator,
        x: v[0].x,
        y: v[0].y,
      };
    }
    break;
  } catch (e) {
    out[cand + "Err"] = String((e && e.message) || e);
  }
}
return out;
