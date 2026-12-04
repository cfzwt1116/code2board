const CID = "e98210b44e04ac8e";
const pins = await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(CID);
if (!pins || !pins.length) return { err: "no pins" };
const pick = (n) => pins.find((p) => String(p.pinNumber) === String(n));
const p9 = pick("9");
const p10 = pick("10");
const out = { p9: p9 ? [p9.x, p9.y] : null, p10: p10 ? [p10.x, p10.y] : null };

const mk = async (pin, net, dx) => {
  try {
    const r = await eda.sch_PrimitiveAttribute.createNetLabel(pin.x + (dx || 0), pin.y, net);
    return !!r;
  } catch (e) {
    return "ERR:" + String((e && e.message) || e).slice(0, 120);
  }
};

out.label1 = await mk(p9, "SDA_TEST", 0);
out.label2 = await mk(p10, "SDA_TEST", 0);

try {
  const nl = await eda.sch_Netlist.getNetlist();
  out.netlistType = typeof nl;
  out.netlistPreview = JSON.stringify(nl === undefined ? null : nl).slice(0, 700);
} catch (e) {
  out.netErr = String((e && e.message) || e).slice(0, 160);
}
return out;
