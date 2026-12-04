const all = await eda.sch_PrimitiveComponent.getAll();
const out = { componentCount: Array.isArray(all) ? all.length : null, comps: [] };
if (Array.isArray(all)) {
  for (const c of all.slice(0, 3)) {
    const row = { primitiveId: c.primitiveId, designator: c.designator || null };
    try {
      const pins = await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(c.primitiveId);
      row.pinCount = pins ? pins.length : 0;
      if (pins && pins[0]) {
        row.pinKeys = Object.keys(pins[0]).slice(0, 22);
        row.pinSample = JSON.parse(JSON.stringify(pins.slice(0, 2)).slice(0, 500));
      }
    } catch (e) {
      row.pinErr = String((e && e.message) || e);
    }
    out.comps.push(row);
  }
}
return out;
