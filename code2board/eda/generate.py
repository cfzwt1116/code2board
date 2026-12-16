"""Write a fresh schematic, import its nets and compare every terminal with the source design."""

import json

from code2board.eda.editor import Editor, EditorError
from code2board.eda.project import open_doc
from code2board.synth.f103 import Design, NAMES


def _parts(design: Design) -> str:
    return "const plan=" + json.dumps(design.as_dict(), ensure_ascii=True) + ";\n"


def check_terminals(design: Design, actual: dict, *, pcb=False):
    expected_refs = {p.ref for p in design.parts}
    if not isinstance(actual, dict) or set(actual) != expected_refs:
        raise EditorError(f"位号不一致：{sorted(expected_refs ^ set(actual or {}))}")
    issues = []
    for part in design.parts:
        item = actual[part.ref]
        if item["lcsc"] != part.lcsc:
            issues.append(f"{part.ref} 料号不符 {item['lcsc']}")
        pins = item["pins"]
        required = set(map(str, range(1, 49))) if part.ref == "U1" else set(part.pins)
        if set(pins) != required:
            issues.append(f"{part.ref} 端点不符 {sorted(required ^ set(pins))}")
        for pad, details in pins.items():
            if part.ref == "U1" and not pcb and pad in required:
                if details["name"].split("-")[0] != NAMES[int(pad) - 1]:
                    issues.append(f"U1.{pad} 封装脚与符号名称不符 {details['name']}")
            expected = part.pins.get(pad, "")
            found = details.get("net") or ""
            if found != expected:
                issues.append(f"{part.ref}.{pad} 应为 {expected or 'NC'}，读回 {found or 'NC'}")
    if issues:
        raise EditorError(("PCB" if pcb else "原理图") + " 逐针核验失败：" + " / ".join(issues[:10]))


def read_sheet(editor: Editor, design: Design) -> dict:
    actual = editor.invoke("""
const text=await eda.sch_Netlist.getNetlist();
const comp=Object.values((typeof text==='string'?JSON.parse(text):text).components);
const result={};
for(const c of comp) {
  const ref=c.props.Designator;
  if (result[ref]) throw Error("重复位号 "+ref);
  const pins=Object.fromEntries(Object.entries(c.pinInfoMap).map(([i,p])=>[i,{name:p.name,net:p.net}]));
  result[ref]={lcsc:c.props["Supplier Part"],pins};
}
return result;
""")
    check_terminals(design, actual)
    return actual


def make_sheet(editor: Editor, design: Design):
    open_doc(editor, pcb=False)
    editor.invoke_check(_parts(design) + """
const components = eda.sch_PrimitiveComponent;
const prior=await components.getAll();
if (prior.some(p=>p.designator)) throw Error("目标原理图非空");
const ids=[...new Set(plan.parts.map(p=>p.lcsc))];
const devices=await eda.lib_Device.getByLcscIds(ids);
const lib=Object.fromEntries(devices.map(d=>[d.otherProperty["Supplier Part"],d]));
for(const id of ids) {
  if (!lib[id]) {
    const one=await eda.lib_Device.getByLcscIds([id]);
    lib[id]=one.find(d=>d.otherProperty["Supplier Part"]===id);
  }
  if (!lib[id]) throw Error("器件库未返回 "+id);
}
const rows=[];
for(const p of plan.parts) {
  const c=await components.create(lib[p.lcsc],p.sx,p.sy);
  if(!c) throw Error("放置失败 "+p.ref);
  const updated=await components.modify(c.primitiveId,{designator:p.ref,name:p.value});
  if(updated.designator!==p.ref) throw Error("设置位号失败 "+p.ref);
  const pins=await components.getAllPinsByPrimitiveId(c.primitiveId);
  for(const [num,net] of Object.entries(p.pins)){
    const pin=pins.find(x=>x.pinNumber===num);
    if(!pin) throw Error("符号没有焊盘 "+p.ref+"."+num);
    const len=p.ref==="U1"?65:p.ref.startsWith("J")?58:33, r=pin.rotation*Math.PI/180;
    rows.push({net,line:[pin.x,pin.y,pin.x+Math.round(len*Math.cos(r)),pin.y+Math.round(len*Math.sin(r))]});
  }
}
// The editor serializes modifications. Use a single CLI call and await each mutation in order.
for(const row of rows){
  const w=await eda.sch_PrimitiveWire.create(row.line,row.net);
  if (!w || w.net!==row.net) throw Error("导线创建失败 "+row.net);
}
const heading=async(x,y,t,size=11)=>eda.sch_PrimitiveText.create(x,y,t,0,"#164754",null,size,true);
await heading(54,762,"CODE2BOARD    /    STM32F103C8",18);
await heading(54,710,"01    CORE     /     LQFP48");
await heading(54,348,"02    POWER    +    DEBUG     /     3V3 TTL");
await heading(437,748,"03    SUPPLY    /    DECOUPLING");
await heading(437,551,"04    RESET    +    BOOT    +    HSE 8 MHz");
await heading(437,420,"05    APPLICATION    /    MCU-SIDE SIGNAL NAMES");
await heading(54,63,"J1    EXTERNAL REGULATED 3.3 V ONLY",10);
return {ok:await eda.sch_Document.save(),terminals:rows.length};
""", expect="ok", timeout_ms=240000)
    return read_sheet(editor, design)


_READ_PCB = """
const cs=await eda.pcb_PrimitiveComponent.getAll();
const actual={};
for(const c of cs){
  const ref=c.designator;
  if(actual[ref]) throw Error("重复位号 "+ref);
  const pads=await eda.pcb_PrimitiveComponent.getAllPinsByPrimitiveId(c.primitiveId);
  const pins={};
  for(const p of pads) {
    const num=p.padNumber;
    if (pins[num]) throw Error("重复焊盘 "+ref+"."+num);
    pins[num]={net:p.net,x:p.x,y:-p.y,layer:p.layer,pad:p.pad,angle:p.rotation,hole:p.hole};
  }
  actual[ref]={lcsc:c.supplierId,x:c.x,y:-c.y,angle:c.rotation,pins};
}
"""


def read_board(editor: Editor, design: Design) -> dict:
    result = editor.invoke(_READ_PCB + """
const lines=await eda.pcb_PrimitiveLine.getAll();
const vias=await eda.pcb_PrimitiveVia.getAll();
const outlines=await eda.pcb_PrimitivePolyline.getAll(undefined,11);
const pads=await eda.pcb_PrimitivePad.getAll();
const holes=pads.filter(p=>p.hole && p.metallization===false).map(p=>[p.x,-p.y,p.hole[1]]);
return {parts:actual,outline:outlines.filter(o=>o.layer===11).map(o=>o.polygon.polygon),
  holes,
  lines:lines.filter(l=>l.layer===1 || l.layer===2).map(l=>[l.net,l.layer,l.startX,-l.startY,l.endX,-l.endY,l.lineWidth]),
  vias:vias.map(v=>[v.net,v.x,-v.y,v.diameter,v.holeDiameter])};
""")
    check_terminals(design, result["parts"], pcb=True)
    for part in design.parts:
        placed = result["parts"][part.ref]
        if abs(placed["x"] - part.x) > .1 or abs(placed["y"] - part.y) > .1:
            raise EditorError(f"{part.ref} 位置与布局不匹配")
    if not result["outline"]:
        raise EditorError("没有读回封闭板框")
    if sorted(result["holes"]) != sorted([[x, y, 100] for x, y in design.holes]):
        raise EditorError(f"安装孔与设计不匹配 {result['holes']}")
    return result


def layout(editor: Editor, design: Design):
    info = open_doc(editor, pcb=True)
    editor.invoke_check(_parts(design) + "const schematic=" + json.dumps(info["schematic"]) + r""";
const comp=eda.pcb_PrimitiveComponent;
if ((await comp.getAll()).length) throw Error("目标 PCB 非空");
if (!await eda.pcb_Document.importChanges(schematic,true)) throw Error("原理图导入失败");
const parts=await comp.getAll();
if (parts.length!==plan.parts.length) throw Error("导入器件数量不符 "+parts.length);
const pending=[];
for(const p of plan.parts) {
  const c=parts.find(c=>c.designator===p.ref);
  if(!c || c.supplierId!==p.lcsc) throw Error("PCB 物料不符 "+p.ref);
  const pins=await comp.getAllPinsByPrimitiveId(c.primitiveId);
  for(const [num,net] of Object.entries(p.pins)){
    const pad=pins.find(pad=>pad.padNumber===num);
    if(!pad || (pad.net && pad.net!==net)) throw Error("导入网络冲突 "+p.ref+"."+num);
    if(!pad.net) pending.push([pad.primitiveId,net]);
  }
}
for(const [id,net] of pending) await eda.pcb_PrimitivePad.modify(id,{net});
for(const p of plan.parts){
  const c=parts.find(c=>c.designator===p.ref);
  await comp.modify(c.primitiveId,{x:p.x,y:-p.y,rotation:p.angle});
}
const w=plan.width,h=plan.height;
const polygon=await eda.pcb_MathPolygon.createPolygon([0,0,"L",w,0,w,-h,0,-h,0,0]);
const outline=await eda.pcb_PrimitivePolyline.create("",11,polygon,10,false);
if(!outline) throw Error("板框创建失败");
for (const [x,y] of plan.holes) {
  const pad=await eda.pcb_PrimitivePad.create(12,"",x,-y,0,["ELLIPSE",100,100],"",["ROUND",100],0,0,0,false);
  if (!pad || pad.metallization!==false) throw Error("安装孔创建失败");
}
const labels={
  C1:[1430,737],C2:[990,508],C3:[728,955],C4:[815,1040],C5:[1272,993],C6:[1425,1072],
  C7:[385,330],C8:[1339,1260],C9:[790,1160],C10:[1210,1251],Y1:[1055,1270],U1:[856,602],
  R1:[1470,1260],R2:[644,858],R3:[683,573],R4:[683,691],R5:[550,1225],D1:[392,1225],
  R6:[1560,411],SW1:[1860,385]
};
const attrs=await eda.pcb_PrimitiveAttribute.getAll();
for(const p of plan.parts) {
  const attr=attrs.find(a=>a.key==="Designator" && a.value===p.ref);
  if(!attr) throw Error("位号属性缺失 "+p.ref);
  const [x,y]=p.silk?[p.x-(p.value.length>4?97:82),p.y-100]:labels[p.ref]||[p.x,p.y-66];
  await eda.pcb_PrimitiveAttribute.modify(attr.primitiveId,{x,y:-y,rotation:0,fontSize:33,lineWidth:5,alignMode:5});
}
async function silk(x,y,txt,size=32) {
 const s=await eda.pcb_PrimitiveString.create(3,x,-y,txt,"default",size,5,5,0,false,0,false,false);
 if(!s) throw Error("丝印创建失败 "+txt);
}
for(const p of plan.parts.filter(p=>p.silk)) {
  const tags=p.silk.split(/\s+/);
  for(const [i,tag] of tags.entries()) await silk(p.x+100*(i-(tags.length-1)/2),p.y+90,tag);
  await silk(p.x+28,p.y-100,p.value,35);
}
await silk(602,1498,"CODE2BOARD",76);
await silk(610,1595,"F103  /  3V3    +    HSE 8M",31);
const model=plan.signals.PB6?"DISPLAY":plan.signals.PA1?"ANALOG":"CONTROL";
await silk(1810,165,model,42);
await silk(1810,230,"REV  01",29);
return {ok:await eda.pcb_Document.save(),filled:pending.length};
""", expect="ok", timeout_ms=180000)
    return read_board(editor, design)


def drc(editor: Editor) -> dict:
    check = editor.invoke("""
const ok=await eda.pcb_Drc.check(true,false,false);
const result=await eda.pcb_Drc.getDrcResult();
return {ok,result};
""")
    if not isinstance(check, dict) or not isinstance(check.get("result"), dict):
        raise EditorError("缺少 DRC 结果")
    report = check["result"]
    if (check.get("ok") is not True or report.get("state") != "passed" or report.get("totalCount") != 0
            or report.get("violations") or report.get("failedItems") != 0):
        raise EditorError(f"DRC 未通过：{json.dumps(check, ensure_ascii=False)[:1000]}")
    return report


def route(editor: Editor, design: Design) -> dict:
    # Keep both clock paths short on layer 1. Avoid sub-mil doglegs produced by the
    # general router, which can disappear when the editor rebuilds the plane.
    response = editor.invoke(_READ_PCB + """
const copper=eda.pcb_PrimitiveLine;
for(const [net,num,leg,cap,cpad] of [["OSC_IN","5","1","C9","2"],["OSC_OUT","6","2","C10","1"]]){
  const a=actual.U1.pins[num],b=actual.Y1.pins[leg],c=actual[cap].pins[cpad];
  if([a,b,c].some(p=>p.net!==net || p.layer!==1)) throw Error("晶振焊盘不符");
  const knee=a.y+66;
  const points=[[a.x,a.y],[a.x,knee],[b.x,knee+Math.abs(a.x-b.x)],[b.x,b.y],
                [b.x+Math.sign(c.x-b.x)*Math.abs(c.y-b.y),c.y],[c.x,c.y]];
  for(let i=1;i<points.length;i++){
    const [x1,y1]=points[i-1],[x2,y2]=points[i];
    if(x1===x2 && y1===y2) continue;
    const line=await copper.create(net,1,x1,-y1,x2,-y2,9,true);
    if(!line) throw Error("晶振走线创建失败");
  }
}
const result=await eda.pcb_Document.autoRouting({existingPrimitiveMode:"keep",optimization:1});
if(!await eda.pcb_Document.save()) throw Error("布线保存失败");
return result;
""", timeout_ms=240000)
    if (not isinstance(response, dict) or response.get("success") is not True
            or response.get("totalNetsCount") not in (len(design.nets), len(design.nets) - 2)
            or response.get("successNetsCount") != response.get("totalNetsCount")
            or response.get("failedNets") != []):
        raise EditorError(f"布线不完整，期望 {len(design.nets)} 个网络，实际 {response}")
    return {**response, "pre_routed": ["OSC_IN", "OSC_OUT"]}


def add_ground_plane(editor: Editor, design: Design):
    editor.invoke_check(_parts(design) + """
const w=plan.width-20,h=plan.height-20;
const region=await eda.pcb_MathPolygon.createPolygon([20,-20,"L",w,-20,w,-h,20,-h,20,-20]);
const ground=await eda.pcb_PrimitivePour.create("GND",2,region,"solid",false,"GND",1,10,false);
const rebuilt=await eda.pcb_PrimitivePour.rebuildAllCopperRegions();
return {ok:ground?.net==="GND" && !!rebuilt?.length && await eda.pcb_Document.save()};
""", expect="ok")


def check_ground_plane(editor: Editor):
    return editor.invoke_check("""
const planes=await eda.pcb_PrimitivePour.getAll(), poured=await eda.pcb_PrimitivePoured.getAll();
const gnd=planes.find(p=>p.net==="GND" && p.layer===2);
return {ok:!!gnd && poured.some(p=>p.layer===2 && p.pourPrimitiveId===gnd.primitiveId)};
""", expect="ok")
