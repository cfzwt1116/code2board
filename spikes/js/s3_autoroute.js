const out = {};
const comps = await eda.pcb_PrimitiveComponent.getAll();
out.compCount = Array.isArray(comps) ? comps.length : null;
if (Array.isArray(comps) && comps[0]) {
  const c = comps[0];
  out.comp = {
    primitiveId: c.primitiveId,
    designator: c.designator || null,
    x: c.x,
    y: c.y,
    layer: c.layer,
  };
  try {
    const pads = await eda.pcb_PrimitiveComponent.getAllPinsByPrimitiveId(c.primitiveId);
    out.padCount = pads ? pads.length : 0;
    if (pads && pads[0]) out.padKeys = Object.keys(pads[0]).slice(0, 20);
  } catch (e) {
    out.padErr = String((e && e.message) || e).slice(0, 120);
  }
}

try {
  const src = await eda.pcb_Document.getAutoRouteBoardSources();
  out.sourcesType = typeof src;
  out.sources = JSON.stringify(src === undefined ? null : src).slice(0, 500);
} catch (e) {
  out.srcErr = String((e && e.message) || e).slice(0, 160);
}

try {
  const f = await eda.pcb_ManufactureData.getAutoRouteJsonFile();
  out.autoRouteFile = f ? { name: f.name, size: f.size, type: f.type } : null;
} catch (e) {
  out.fileErr = String((e && e.message) || e).slice(0, 160);
}
return out;
