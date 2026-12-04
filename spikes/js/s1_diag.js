const hits = { getCurrentDocumentInfo: [], activateDocument: [], openers: [], docLike: [] };
for (const ns of Object.keys(eda)) {
  if (!/^(sch|dmt|sys|lib|pcb)_/.test(ns)) continue;
  const o = eda[ns];
  if (!o) continue;
  if (typeof o.getCurrentDocumentInfo === "function") hits.getCurrentDocumentInfo.push(ns);
  if (typeof o.activateDocument === "function") hits.activateDocument.push(ns);
  if (typeof o.openDocument === "function") hits.openers.push(ns + ".openDocument");
  if (typeof o.openSchematic === "function") hits.openers.push(ns + ".openSchematic");
  if (typeof o.openPage === "function") hits.openers.push(ns + ".openPage");
  if (hits.docLike.length < 12 && typeof o.getDocuments === "function") hits.docLike.push(ns + ".getDocuments");
}

const info = {};
try {
  const ns = hits.getCurrentDocumentInfo[0];
  if (ns) info.current = JSON.parse(JSON.stringify(await eda[ns].getCurrentDocumentInfo()).slice(0, 400));
} catch (e) {
  info.currentErr = String((e && e.message) || e);
}
try {
  const p = await eda.dmt_Project.getCurrentProjectInfo();
  info.project = p ? { uuid: p.uuid, friendlyName: p.friendlyName || p.name, keys: Object.keys(p).slice(0, 20) } : null;
} catch (e) {
  info.projectErr = String((e && e.message) || e);
}

return { hits: hits, info: info };
