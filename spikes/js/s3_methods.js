const listMethods = (ns) => {
  const s = new Set();
  let p = eda[ns];
  while (p && p !== Object.prototype) {
    Object.getOwnPropertyNames(p).forEach((k) => s.add(k));
    p = Object.getPrototypeOf(p);
  }
  return [...s].filter((x) => x !== "constructor").sort();
};
const out = {};
for (const ns of ["dmt_Pcb", "dmt_Board", "dmt_Schematic"]) {
  try {
    out[ns] = listMethods(ns);
  } catch (e) {
    out[ns] = String((e && e.message) || e);
  }
}
try {
  const cur = await eda.dmt_SelectControl.getCurrentDocumentInfo();
  out.current = JSON.stringify(cur === undefined ? null : cur).slice(0, 200);
} catch (e) {
  out.curErr = String((e && e.message) || e);
}
return out;
