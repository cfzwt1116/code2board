const PCB = "593b6be0768de50d";
const out = {};

try {
  const cur = await eda.dmt_SelectControl.getCurrentDocumentInfo();
  out.docTypeBefore = cur ? cur.documentType : null;
  if (!cur || cur.documentType !== 3) {
    out.reopened = await eda.dmt_EditorControl.openDocument(PCB);
  }
} catch (e) {
  out.docErr = String((e && e.message) || e).slice(0, 120);
}

try {
  const c = await eda.pcb_PrimitiveComponent.getAll();
  out.compCount = Array.isArray(c) ? c.length : null;
} catch (e) {}

try {
  const r = await eda.pcb_Drc.check();
  out.drcType = typeof r;
  out.drc = JSON.stringify(r === undefined ? null : r).slice(0, 700);
} catch (e) {
  out.drcErr = String((e && e.message) || e).slice(0, 200);
}

try {
  const r2 = await eda.pcb_Drc.getDrcResult();
  out.drcResult = JSON.stringify(r2 === undefined ? null : r2).slice(0, 700);
} catch (e) {
  out.drcResultErr = String((e && e.message) || e).slice(0, 160);
}
return out;
