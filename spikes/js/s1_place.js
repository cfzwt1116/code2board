const t0 = Date.now();
const devs = await eda.lib_Device.getByLcscIds(["C2040"]);
const tDev = Date.now() - t0;
if (!devs || !devs.length) return { stage: "getByLcscIds", ok: false, ms: tDev };

const t1 = Date.now();
let comp = null;
let err = null;
try {
  comp = await eda.sch_PrimitiveComponent.create(devs[0], 200, 200);
} catch (e) {
  err = String((e && e.message) || e);
}
const tCreate = Date.now() - t1;

return {
  stage: "createComponent",
  deviceMs: tDev,
  createMs: tCreate,
  ok: !!comp,
  err: err,
  keys: comp ? Object.keys(comp).slice(0, 30) : null,
  primitiveId: comp ? (comp.primitiveId || comp.uuid || comp.id || null) : null,
};
