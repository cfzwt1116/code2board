from code2board.verify.pin_contract import compare


def test_identical_three_way_is_clean():
    fw = {"U1": {"1": "SDA", "2": "SCL"}}
    assert compare(fw, fw, fw) == []


def test_firmware_vs_schematic_mismatch():
    fw = {"U1": {"1": "SDA"}}
    sch = {"U1": {"1": "SCL"}}
    diffs = compare(fw, sch, sch)
    assert len(diffs) == 1
    assert diffs[0].reason == "固件与原理图不一致"


def test_schematic_vs_pcb_mismatch():
    fw = {"U1": {"1": "SDA"}}
    sch = {"U1": {"1": "SDA"}}
    pcb = {"U1": {"1": ""}}
    diffs = compare(fw, sch, pcb)
    assert [d.reason for d in diffs] == ["PCB 缺少该引脚的焊盘网络"]


def test_missing_pin_in_schematic():
    fw = {"U1": {"1": "SDA", "2": "SCL"}}
    sch = {"U1": {"2": "SCL"}}
    pcb = {"U1": {"1": "SDA", "2": "SCL"}}
    diffs = compare(fw, sch, pcb)
    assert len(diffs) == 1
    assert diffs[0].pin == "1"
    assert diffs[0].reason == "原理图缺少该引脚的网络"


def test_ignore_nets_skips_known_exceptions():
    fw = {"U1": {"1": ""}}
    sch = {"U1": {"1": "NC"}}
    pcb = {"U1": {"1": "NC"}}
    assert compare(fw, sch, pcb, ignore_nets={"NC"}) == []
    assert len(compare(fw, sch, pcb)) == 1


def test_extra_net_on_board_without_firmware_usage():
    fw = {"U1": {}}
    sch = {"U1": {"3": "TEST"}}
    pcb = {"U1": {"3": "TEST"}}
    diffs = compare(fw, sch, pcb)
    assert len(diffs) == 1
    assert diffs[0].reason == "固件未使用但图上有网络"
