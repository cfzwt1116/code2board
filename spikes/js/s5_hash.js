const PCB = "593b6be0768de50d";
const out = {};

try {
  const cur = await eda.dmt_SelectControl.getCurrentDocumentInfo();
  out.docType = cur ? cur.documentType : null;
  if (!cur || cur.documentType !== 3) {
    await eda.dmt_EditorControl.openDocument(PCB);
    out.reopened = true;
  }
} catch (e) {
  out.docErr = String((e && e.message) || e).slice(0, 120);
}

const grab = async () => {
  try {
    const v = await eda.pcb_Net.getNetlist();
    return typeof v === "string" ? v : JSON.stringify(v);
  } catch (e) {
    return "ERR:" + String((e && e.message) || e).slice(0, 100);
  }
};

const a = await grab();
await new Promise((r) => setTimeout(r, 900));
const b = await grab();

out.lenA = a.length;
out.lenB = b.length;
out.identical = a === b;
out.prefixA = a.slice(0, 260);
return out;
