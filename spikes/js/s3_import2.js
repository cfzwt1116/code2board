const SCH = "1929d4a4750556fb";
const PCB = "593b6be0768de50d";
const out = {};

const countComps = async () => {
  try {
    const c = await eda.pcb_PrimitiveComponent.getAll();
    return Array.isArray(c) ? c.length : -1;
  } catch (e) {
    return "ERR:" + String((e && e.message) || e).slice(0, 80);
  }
};

out.before = await countComps();

try {
  out.importWithSch = await eda.pcb_Document.importChanges(SCH, true);
} catch (e) {
  out.importErr1 = String((e && e.message) || e).slice(0, 160);
}

out.after1 = await countComps();
await new Promise((r) => setTimeout(r, 2500));
out.after2 = await countComps();

try {
  out.saved = await eda.pcb_Document.save();
} catch (e) {
  out.saveErr = String((e && e.message) || e).slice(0, 120);
}

try {
  const cur = await eda.dmt_SelectControl.getCurrentDocumentInfo();
  out.docType = cur ? cur.documentType : null;
} catch (e) {}

return out;
