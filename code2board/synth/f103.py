"""A compact, two-layer F103C8 reference design. Positions are in mil, measured from the top left."""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass, field

from code2board.agent.decisions import Decisions, ModuleDecision
from code2board.agent.intent import validate
from code2board.ir import BoardIR

WIDTH, HEIGHT = 2200, 1700
VCC, GND = "3V3", "GND"
MCU = "C8734"
R10K, R1K, R2K, R4K7 = "C25804", "C21190", "C22975", "C23162"
C100N, C4U7, C1U, C10N, C16P = "C14663", "C19666", "C15849", "C57112", "C170135"
HEADER = {2: "C124375", 3: "C124376", 4: "C124378", 5: "C124379"}
# Check these names against the actual symbol at placement time, including supply pins.
NAMES = (
    "VBAT PC13 PC14 PC15 PD0 PD1 NRST VSSA VDDA PA0 PA1 PA2 PA3 PA4 PA5 PA6 PA7 PB0 PB1 PB2 "
    "PB10 PB11 VSS_1 VDD_1 PB12 PB13 PB14 PB15 PA8 PA9 PA10 PA11 PA12 PA13 VSS_2 VDD_2 "
    "PA14 PA15 PB3 PB4 PB5 PB6 PB7 BOOT0 PB8 PB9 VSS_3 VDD_3"
).split()
PINS = {name: str(i) for i, name in enumerate(NAMES, 1)}


@dataclass
class Part:
    ref: str
    lcsc: str
    value: str
    pins: dict[str, str]
    x: int
    y: int
    angle: int = 0
    module: str | None = None
    silk: str = ""
    sx: int = 0
    sy: int = 0


@dataclass
class Design:
    parts: list[Part] = field(default_factory=list)
    signals: dict[str, str] = field(default_factory=dict)
    width: int = WIDTH
    height: int = HEIGHT
    holes: tuple = ((110, 110), (2090, 110), (110, 1590), (2090, 1590))

    @property
    def nets(self) -> dict[str, list[str]]:
        result = {}
        for part in self.parts:
            for pad, net in part.pins.items():
                result.setdefault(net, []).append(f"{part.ref}.{pad}")
        return {k: sorted(v) for k, v in sorted(result.items())}

    def digest(self) -> str:
        return hashlib.sha256(json.dumps(self.nets, sort_keys=True).encode()).hexdigest()

    def as_dict(self) -> dict:
        return {**asdict(self), "nets": self.nets, "netlist_sha256": self.digest()}

    def add(self, ref, lcsc, value, pins, x, y, angle=0, module=None, silk=""):
        if any(p.ref == ref for p in self.parts):
            raise ValueError(f"模板仅有一个 {ref} 位置，请复核重复的器件类型")
        if not isinstance(pins, dict):
            pins = {str(i): net for i, net in enumerate(pins, 1)}
        self.parts.append(Part(ref, lcsc, value, pins, x, y, angle, module, silk))

    def header(self, ref, name, nets, x, y, silk, owner=None):
        self.add(ref, HEADER[len(nets)], name, nets, x, y, module=owner, silk=silk)

    def arrange_sheet(self):
        # The A4 title block occupies x >= 460 and y <= 190, in sheet coordinates.
        fixed = {"U1": (218, 543), "J1": (132, 272), "J2": (329, 272),
                 "J3": (132, 143), "J7": (329, 143)}
        fixed.update({f"C{i+1}": (490 + (i % 4) * 181, 680 - 77 * (i // 4)) for i in range(8)})
        fixed.update({ref: (469 + i * 150, 486) for i, ref in enumerate(("R1", "R2", "Y1", "C9", "C10"))})
        slots = iter((x, y) for y in (362, 257) for x in (488, 675, 863, 1050))
        for part in self.parts:
            pos = fixed.get(part.ref) or next(slots, None)
            if pos is None:
                raise ValueError("模板原理图已满")
            part.sx, part.sy = pos


def _core(d: Design):
    d.signals.update({
        "VBAT": VCC, "VDDA": VCC, "VDD_1": VCC, "VDD_2": VCC, "VDD_3": VCC,
        "VSSA": GND, "VSS_1": GND, "VSS_2": GND, "VSS_3": GND, "BOOT0": "BOOT0",
        "PA13": "SWDIO", "PA14": "SWCLK", "PD0": "OSC_IN", "PD1": "OSC_OUT", "NRST": "NRST",
    })
    d.add("U1", MCU, "STM32F103C8T6", {}, 1080, 835)
    d.header("J1", "3V3 IN", [GND, VCC], 285, 165, "GND  3V3")
    d.header("J2", "SWD", [VCC, "SWCLK", GND, "SWDIO", "NRST"], 840, 165, "3V3  CLK  GND  DIO  RST")
    d.add("C1", C100N, "100n", [VCC, GND], 1345, 737, 270)
    d.add("C2", C100N, "100n", [VCC, GND], 990, 570)
    d.add("C3", C100N, "100n", [VCC, GND], 811, 955, 90)
    d.add("C4", C100N, "100n", [VCC, GND], 921, 1040, 180)
    d.add("C5", C10N, "10n", [VCC, GND], 1180, 1072, 180)
    d.add("C6", C1U, "1u", [VCC, GND], 1325, 1072, 180)
    d.add("C7", C4U7, "4.7u", [VCC, GND], 281, 330, 180)
    d.add("R1", R10K, "10k", [VCC, "NRST"], 1470, 1195, 180)
    d.add("C8", C100N, "100n", ["NRST", GND], 1325, 1195)
    d.add("R2", R10K, "10k", [GND, "BOOT0"], 750, 858)
    d.add("Y1", "C42448903", "8MHz", ["OSC_IN", "OSC_OUT"], 1055, 1150)
    d.add("C9", C16P, "16p", [GND, "OSC_IN"], 887, 1160)
    d.add("C10", C16P, "16p", ["OSC_OUT", GND], 1220, 1160)


def _module(d: Design, m: ModuleDecision):
    """Map a validated module to a supported physical interface. Directions are MCU-side."""
    k, owner = m.module_type, m.id
    if k in ("ssd1306_oled_i2c", "sht30_i2c"):
        if m.bus != "I2C1" or m.pins != {"SCL": "PB6", "SDA": "PB7"}:
            raise ValueError("本版 I2C 载板仅支持 PB6 / PB7")
        if "PB6" not in d.signals:
            d.add("R3", R2K, "2k", [VCC, "SCL"], 683, 640)
            d.add("R4", R2K, "2k", [VCC, "SDA"], 683, 748)
        d.signals.update(PB6="SCL", PB7="SDA")
        oled = k == "ssd1306_oled_i2c"
        d.header("J4" if oled else "J5", "OLED" if oled else "SHT30",
                 [GND, VCC, "SCL", "SDA"], 335, 568 if oled else 888, "GND  3V3  SCL  SDA", owner)
    elif k == "usb_uart_debug" and m.pins == {"TX": "PA9", "RX": "PA10"}:
        d.signals.update(PA9="TX1", PA10="RX1")
        d.header("J3", "UART1", [GND, "RX1", "TX1"], 1410, 165, "GND  RX   TX", owner)
    elif k == "uart_tx_debug" and m.pins == {"TX": "PA2"}:
        d.signals["PA2"] = "TX2"
        d.header("J7", "LOG", [GND, "TX2"], 1930, 1170, "GND  TX2", owner)
    elif k == "led":
        d.signals[m.pins["GPIO"]] = "LED_K"
        d.add("R5", R1K, "1k", ["LED_A", VCC], 550, 1290, module=owner)
        d.add("D1", "C72038", "LED Y", ["LED_K", "LED_A"], 392, 1290, module=owner)
    elif k == "button":
        d.signals[m.pins["GPIO"]] = "KEY"
        d.add("SW1", "C318884", "KEY", ["KEY", "KEY", GND, GND], 1860, 544, module=owner)
        d.add("R6", R10K, "10k", ["KEY", VCC], 1560, 478, module=owner)
    elif k in ("relay", "buzzer_active"):
        is_relay = k == "relay"
        name, y = ("RELAY", 560) if is_relay else ("BEEP", 890)
        d.signals[m.pins["GPIO"]] = name
        d.header("J5" if is_relay else "J6", name, [GND, name], 1880, y, "GND  SIG", owner)
        d.add("R7" if is_relay else "R8", R10K, "10k", [name, GND], 1630, y, module=owner)
    elif k in ("potentiometer", "dht11"):
        pot = k == "potentiometer"
        pin, name = (m.pins["ADC"], "POT") if pot else (m.pins["GPIO"], "DHT")
        if pot and pin != "PA1":
            raise ValueError("本版模拟输入只支持 PA1")
        d.signals[pin] = name
        d.header("J4", name, [GND, name, VCC], 1590, 1495, "GND  SIG  3V3", owner)
        if not pot:
            d.add("R9", R4K7, "4.7k", ["DHT", VCC], 1770, 1305, module=owner)
    else:
        raise ValueError(f"暂未验证 {k} {m.pins} 的实物接口，停止建板")


def synthesize(ir: BoardIR, decisions: Decisions) -> Design:
    if (ir.mcu.part.upper() not in {"STM32F103C8TX", "STM32F103C8T6"} or ir.mcu.package != "LQFP48"
            or ir.clock.hse_hz != 8000000):
        raise ValueError("当前参考设计限定 STM32F103C8 LQFP48、8 MHz HSE")
    issues = validate(ir, decisions.intent)
    if issues:
        raise ValueError("\n".join(issues))
    design = Design()
    _core(design)
    for m in sorted(decisions.intent, key=lambda m: (m.module_type, m.id)):
        if not set(m.pins.values()) <= PINS.keys() or set(m.pins.values()) & {
            "PA13", "PA14", "PD0", "PD1", "PC14", "PC15"
        }:
            raise ValueError(f"{m.id} 引脚与最小系统冲突或不属于该封装")
        _module(design, m)
    design.parts[0].pins = {PINS[k]: net for k, net in design.signals.items()}
    design.arrange_sheet()
    if any(len(nodes) < 2 for nodes in design.nets.values()):
        raise ValueError("存在只有一个端点的网络")
    return design
