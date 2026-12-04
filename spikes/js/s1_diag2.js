const res = {};
for (const ns of ["dmt_Schematic", "dmt_Project", "dmt_EditorControl", "dmt_SelectControl"]) {
  const o = eda[ns];
  if (!o) continue;
  res[ns] = {};
  if (typeof o.getAllSchematicsInfo === "function") {
    try {
      const v = await o.getAllSchematicsInfo();
      res[ns].schematics = JSON.stringify(v === undefined ? null : v).slice(0, 900);
    } catch (e) {
      res[ns].schErr = String((e && e.message) || e);
    }
  }
  if (typeof o.getCurrentDocumentInfo === "function") {
    try {
      const v = await o.getCurrentDocumentInfo();
      res[ns].current = JSON.stringify(v === undefined ? null : v).slice(0, 400);
    } catch (e) {
      res[ns].curErr = String((e && e.message) || e);
    }
  }
}
return res;
