const pins = await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId("e98210b44e04ac8e");
const byNum = (n) => pins.find((p) => String(p.pinNumber) === String(n));
const put = async (p, net) =>
  eda.sch_PrimitiveAttribute.createNetLabel(p.x - (p.pinLength || 10), p.y, net);

const p9 = byNum("9");
const p10 = byNum("10");
const out = {};
out.l9 = p9 ? !!(await put(p9, "SDA_TEST")) : "no pin9";
out.l10 = p10 ? !!(await put(p10, "SDA_TEST")) : "no pin10";

const raw = await eda.sch_Netlist.getNetlist();
const s = typeof raw === "string" ? raw : JSON.stringify(raw);
let parsed = null;
try {
  parsed = typeof raw === "string" ? JSON.parse(raw) : raw;
} catch (e) {}
out.topKeys = parsed ? Object.keys(parsed) : null;
out.length = s.length;

const idx = s.indexOf("SDA_TEST");
out.hit = idx >= 0 ? s.slice(Math.max(0, idx - 350), idx + 350) : null;
out.hitCount = idx >= 0 ? s.split("SDA_TEST").length - 1 : 0;
return out;
