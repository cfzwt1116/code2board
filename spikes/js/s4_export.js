const mk = async (fn) => {
  try {
    const f = await fn();
    if (!f) return { ok: false, ret: String(f) };
    return { ok: true, name: f.name || null, size: f.size || null, type: f.type || null };
  } catch (e) {
    return { ok: false, err: String((e && e.message) || e).slice(0, 160) };
  }
};
const out = {};
out.gerber = await mk(() => eda.pcb_ManufactureData.getGerberFile());
out.bom = await mk(() => eda.pcb_ManufactureData.getBomFile());
out.pickAndPlace = await mk(() => eda.pcb_ManufactureData.getPickAndPlaceFile());
return out;
