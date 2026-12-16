"""Compile the three demo applications with the local STM32CubeF1 HAL and Arm GNU toolchain."""

import argparse
import hashlib
import json
import os
import shutil
import struct
import subprocess
from pathlib import Path

BASE = Path(__file__).resolve().parent
COMMON = BASE / "common"
HAL_MODULES = "hal hal_cortex hal_rcc hal_rcc_ex hal_gpio hal_gpio_ex hal_dma hal_flash hal_flash_ex " \
              "hal_pwr hal_i2c hal_uart hal_adc hal_adc_ex"


def discover():
    gcc = os.getenv("ARM_GCC") or shutil.which("arm-none-eabi-gcc")
    if not gcc:
        matches = sorted(Path("C:/ST").glob("STM32CubeIDE*/STM32CubeIDE/plugins/*gnu*/tools/bin/arm-none-eabi-gcc.exe"))
        if not matches:
            raise SystemExit("找不到 arm-none-eabi-gcc，请配置 ARM_GCC（完整可执行文件路径）")
        gcc = matches[-1]
    cube = os.getenv("STM32CUBE_F1")
    if not cube:
        repo = Path.home() / "STM32Cube" / "Repository"
        matches = sorted(p for p in repo.glob("STM32Cube_FW_F1_V*") if (p / "Drivers").is_dir())
        if not matches:
            raise SystemExit("找不到 STM32CubeF1，请配置 STM32CUBE_F1（包含 Drivers 的目录）")
        cube = matches[-1]
    return Path(gcc).resolve(strict=True), Path(cube).resolve(strict=True)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def compile_case(number: int, target: Path, gcc: Path, cube: Path) -> dict:
    out = target.resolve() / f"case{number}"
    out.mkdir(parents=True, exist_ok=True)
    source = BASE / f"case{number}_ioc" / "firmware"
    cmsis = cube / "Drivers" / "CMSIS"
    device = cmsis / "Device" / "ST" / "STM32F1xx"
    templates = device / "Source" / "Templates"
    hal = cube / "Drivers" / "STM32F1xx_HAL_Driver"
    # The vendor configuration is materialized in the ignored build directory only.
    shutil.copyfile(hal / "Inc" / "stm32f1xx_hal_conf_template.h", out / "stm32f1xx_hal_conf.h")
    application = sorted(source.rglob("*.c")) + [COMMON / "board.c"]
    sources = application + [templates / "system_stm32f1xx.c", templates / "gcc" / "startup_stm32f103xb.s"]
    sources.extend(hal / "Src" / f"stm32f1xx_{name}.c" for name in HAL_MODULES.split())
    includes = [out, COMMON, hal / "Inc", cmsis / "Include", device / "Include"]
    includes.extend(sorted({p.parent for p in source.rglob("*.h")}))
    elf, binary = out / "firmware.elf", out / "firmware.bin"
    command = [
        gcc, "-mcpu=cortex-m3", "-mthumb", "-mfloat-abi=soft", "-Os", "-ffunction-sections",
        "-fdata-sections", "-Wall", "-Wextra", "-Werror=implicit-function-declaration",
        "-DSTM32F103xB", "-DUSE_HAL_DRIVER", "-DHSE_VALUE=8000000U", "-std=gnu11",
        *(f"-I{p}" for p in includes), *sources,
        "-T", COMMON / "stm32f103c8.ld", "-nostartfiles", "--specs=nano.specs",
        "-Wl,--gc-sections,-Map=firmware.map", "-o", elf,
    ]
    subprocess.run(command, cwd=out, check=True)
    objcopy = gcc.with_name("arm-none-eabi-objcopy" + gcc.suffix)
    subprocess.run([objcopy, "-O", "binary", elf, binary], check=True)
    blob = binary.read_bytes()
    sp, reset = struct.unpack_from("<II", blob)
    if (sp != 0x20005000 or not (reset & 1) or not 0x08000000 <= reset < 0x08000000 + len(blob)
            or len(blob) > 65536):
        raise ValueError("固件向量表或 Flash 范围错误")
    info = {
        "target": "STM32F103C8", "case": number,
        "compiler": subprocess.check_output([gcc, "--version"], text=True).splitlines()[0],
        "cube": cube.name, "bytes": len(blob), "sha256": sha(binary),
        "reset": hex(reset), "initial_sp": hex(sp), "hardware_tested": False,
        "sources": {p.relative_to(BASE).as_posix(): sha(p) for p in sorted(
            [*application, *source.rglob("*.h"), COMMON / "board.h", COMMON / "stm32f103c8.ld"])},
    }
    (out / "build.json").write_text(json.dumps(info, indent=2), encoding="utf-8")
    return info


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case", choices=[1, 2, 3], type=int)
    parser.add_argument("--out", type=Path, default=BASE.parent / "runs" / "firmware")
    args = parser.parse_args()
    gcc, cube = discover()
    for i in [args.case] if args.case else [1, 2, 3]:
        info = compile_case(i, args.out, gcc, cube)
        print(f"Case {i} | {info['bytes']} / 65536 B | reset {info['reset']} | {info['sha256'][:12]}")


if __name__ == "__main__":
    main()
