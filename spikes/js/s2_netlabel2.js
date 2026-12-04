const pins = await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId("e98210b44e04ac8e");
if (!pins || !pins.length) return { err: "no pins" };
const p = pins.find((x) => String(x.pinNumber) === "9") || pins[0];
const L = p.pinLength || 10;

const tryAt = async (x, y, net) => {
  try {
    const r = await eda.sch_PrimitiveAttribute.createNetLabel(x, y, net);
    return r ? "OK" : "false";
  } catch (e) {
    return "ERR:" + String((e && e.message) || e).slice(0, 100);
  }
};

const out = { pin: { x: p.x, y: p.y, rotation: p.rotation, pinLength: L, pinNumber: p.pinNumber }, tries: {} };
out.tries["x-L"] = await tryAt(p.x - L, p.y, "SDA_TEST");
out.tries["x+L"] = await tryAt(p.x + L, p.y, "SDA_TEST");
out.tries["y-L"] = await tryAt(p.x, p.y - L, "SDA_TEST");
out.tries["y+L"] = await tryAt(p.x, p.y + L, "SDA_TEST");

try {
  const attrs = await eda.sch_PrimitiveAttribute.getAll();
  out.attrCount = Array.isArray(attrs) ? attrs.length : typeof attrs;
  if (Array.isArray(attrs) && attrs[0]) out.attrSample = JSON.parse(JSON.stringify(attrs.slice(0, 2)).slice(0, 400));
} catch (e) {
  out.attrErr = String((e && e.message) || e).slice(0, 120);
}
return out;
