const PCB = "593b6be0768de50d";
const out = {};
try {
  out.open = await eda.dmt_EditorControl.openDocument(PCB);
} catch (e) {
  out.openErr = String((e && e.message) || e).slice(0, 150);
}
try {
  const c = await eda.dmt_SelectControl.getCurrentDocumentInfo();
  out.current = JSON.stringify(c === undefined ? null : c).slice(0, 220);
} catch (e) {}
try {
  out.imported = await eda.pcb_Document.importChanges();
} catch (e) {
  out.importErr = String((e && e.message) || e).slice(0, 200);
}
try {
  const comps = await eda.pcb_PrimitiveComponent.getAll();
  out.pcbComponentCount = Array.isArray(comps) ? comps.length : null;
  if (Array.isArray(comps) && comps[0]) {
    out.firstComp = {
      primitiveId: comps[0].primitiveId,
      designator: comps[0].designator || null,
      x: comps[0].x,
      y: comps[0].y,
      layer: comps[0].layer,
    };
  }
} catch (e) {
  out.compErr = String((e && e.message) || e).slice(0, 150);
}
return out;
