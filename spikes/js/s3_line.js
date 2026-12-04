const PCB = "593b6be0768de50d";
const out = {};

try {
  const cur = await eda.dmt_SelectControl.getCurrentDocumentInfo();
  if (!cur || cur.documentType !== 3) {
    await eda.dmt_EditorControl.openDocument(PCB);
    out.reopened = true;
  }
} catch (e) {
  out.docErr = String((e && e.message) || e).slice(0, 120);
}

const countLines = async () => {
  try {
    const v = await eda.pcb_PrimitiveLine.getAll();
    return Array.isArray(v) ? v.length : -1;
  } catch (e) {
    return "ERR:" + String((e && e.message) || e).slice(0, 90);
  }
};

out.before = await countLines();

let created = null;
try {
  created = await eda.pcb_PrimitiveLine.create("", 1, 20, -300, 120, -300, 10);
  out.createOk = !!created;
  if (created) {
    out.createdKeys = Object.keys(created).slice(0, 18);
    out.createdId = created.primitiveId || created.uuid || null;
  }
} catch (e) {
  out.createErr = String((e && e.message) || e).slice(0, 200);
}

out.after = await countLines();
return out;
