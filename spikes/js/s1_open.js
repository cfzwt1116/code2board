const PAGE = "eb0ced0be71dab96";
const out = {};
try {
  out.open = await eda.dmt_EditorControl.openDocument(PAGE);
} catch (e) {
  out.openErr = String((e && e.message) || e);
}
try {
  const c = await eda.dmt_SelectControl.getCurrentDocumentInfo();
  out.current = JSON.stringify(c === undefined ? null : c).slice(0, 400);
} catch (e) {
  out.curErr = String((e && e.message) || e);
}
return out;
