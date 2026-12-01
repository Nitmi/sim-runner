from __future__ import annotations

import json
import shutil

import pytest

from sim_runner import pdm
from sim_runner.cli import main
from sim_runner.common import AssertionFailure, SimError, sha, write_json

READY = "SIM_NRF_PDM_READY v1"
BUILD = "SIM_NRF_PDM_BUILD " + "a" * 64
PREFIX = "SIM_NRF_PDM_SAMPLE"
ASSERTIONS = dict(ready=READY, build=BUILD, heartbeat_prefix=PREFIX, minimum=1)


def transcript(fault):
    buffer = 0x20000104
    guard = 0xD00DC0DE
    nominal = 0x2345CFC7
    mode, count, words = {
        "none": (0, 8, (nominal,) * 4),
        "pdm-short-maxcnt": (0, 4, (nominal, nominal, guard, guard)),
        "pdm-channel-swap": (2, 8, (0xCFC72345,) * 4),
    }[fault]
    data = (guard, *words, guard)
    rows = [
        ("ARMED", (0, 0, 0, 0, buffer, 8, *((guard,) * 6))),
        ("CONFIGURED", (0, 0, 0, mode, buffer, count, *((guard,) * 6))),
        ("AFTER", (1, 0, 1, mode, buffer, count, *data)),
    ]
    logs = []
    for phase, values in rows:
        if phase == "CONFIGURED" and fault != "none":
            logs.append("SIM_PDM_FAULT")
        logs.extend([f"SIM_PDM_OBS_{phase}", *map(str, values)])
    sample = " ".join([PREFIX, *(f"{value:08X}" for value in (45, 1, 0, *data))])
    return (
        "\r\n".join([READY, BUILD, sample, ""]).encode(),
        "\r\n".join([*logs, "SIM_RUNNER_COMPLETED_V1", ""]).encode(),
    )


@pytest.fixture
def inputs(tmp_path):
    root = tmp_path / "runtime"
    root.mkdir()
    executable = root / "renode.exe"
    executable.write_bytes(b"synthetic")
    lock = tmp_path / "runtime.json"
    write_json(
        lock,
        dict(
            schema_version="embedded-sim-runner.runtime-lock.v1",
            backend="renode",
            version="1.17.0",
            root=str(root),
            executable=executable.name,
            files={executable.name: sha(executable.read_bytes())},
        ),
    )
    image = tmp_path / "firmware.bin"
    image.write_bytes(bytes.fromhex("0000042001010000") + bytes(256))
    return lock, image


def command(lock, image, path):
    return [
        "plan",
        "--profile",
        pdm.PROFILE,
        "--runtime-lock",
        str(lock),
        "--runtime-sha256",
        sha(lock.read_bytes()),
        "--firmware",
        str(image),
        "--firmware-sha256",
        sha(image.read_bytes()),
        "--ready-line",
        READY,
        "--build-line",
        BUILD,
        "--heartbeat-prefix",
        PREFIX,
        "--output",
        str(path),
    ]


@pytest.mark.parametrize("fault", pdm.FAULTS)
def test_fixed_run_and_relocated_report(tmp_path, inputs, monkeypatch, capsys, fault):
    plan = tmp_path / "plan.json"
    assert main([*command(*inputs, plan), "--fault", fault]) == 0
    capsys.readouterr()
    selector = ["--plan", str(plan), "--sha256", sha(plan.read_bytes())]
    assert main(["inspect-plan", *selector]) == 0
    assert not json.loads(capsys.readouterr().out)["executables_started"]
    values = json.loads(plan.read_bytes())
    assert values["virtual_ms"] == 2 and values["assertions"]["minimum"] == 1
    assert values["scenario"]["pcm"] == {
        name: dict(sha256=sha(raw), bytes=128) for name, raw in pdm.FIXED_INPUTS.items()
    }
    uart, stdout = transcript(fault)

    def execute_double(argv, directory, *args):
        for name, data in pdm.FIXED_INPUTS.items():
            assert (directory / name).read_bytes() == data
        (directory / "uart.bin").write_bytes(uart)
        (directory / "backend.stdout.bin").write_bytes(stdout)
        (directory / "backend.stderr.bin").write_bytes(b"")
        return dict(pid=1, exit_code=0, error=None, forced_termination=False, cleanup=pdm.CLEANUP)

    monkeypatch.setattr("sim_runner.run.execute", execute_double)
    destination = tmp_path / "run"
    assert main(["run", *selector, "--output-dir", str(destination)]) == int(fault != "none")
    verdict = json.loads(capsys.readouterr().out)
    for snap in verdict["assertions"]["model_observations"]:
        start = snap["stdout_offset"]
        assert sha(stdout[start : start + snap["stdout_bytes"]]) == snap["stdout_sha256"]
    moved = shutil.move(destination, tmp_path / "relocated run")
    saved = moved / "report.json"
    for original in inputs:
        original.unlink()
    assert (
        main(["inspect-report", "--report", str(saved), "--sha256", sha(saved.read_bytes())]) == 0
    )
    result = json.loads(capsys.readouterr().out)
    assert result["report_status"] == verdict["status"]
    assert result["fault_effect_observed"] is (True if fault != "none" else None)
    assert not result["executables_started"] and result["artifacts_verified"] == 11

    changed = json.loads(saved.read_bytes())
    changed["assertions"]["model_observations"][0]["stdout_offset"] += 1
    raw = json.dumps(changed).encode()
    saved.write_bytes(raw)
    with pytest.raises(SimError):
        pdm.inspect_report(saved, sha(raw))

    # Rehashing changed PCM cannot turn it into a member of the fixed scenario.
    raw = bytes(128)
    (moved / "left.pcm").write_bytes(raw)
    changed = verdict
    changed["artifacts"]["left.pcm"]["sha256"] = sha(raw)
    raw = json.dumps(changed).encode()
    saved.write_bytes(raw)
    with pytest.raises(SimError, match="fixture bytes differ"):
        pdm.inspect_report(saved, sha(raw))


FAULT = "pdm-short-maxcnt"


@pytest.mark.parametrize(
    "mutation", ("build", "missing-irq", "duplicate-marker", "overflow", "hex")
)
def test_partial_or_untrusted_evidence_leaves_fault_unknown(mutation):
    uart, log = transcript(FAULT)
    if mutation == "build":
        uart = uart.replace(b"a" * 64, b"b" * 64)
    elif mutation == "missing-irq":
        uart = b"\r\n".join(uart.splitlines()[:2]) + b"\r\n"
    elif mutation == "duplicate-marker":
        log = log.replace(b"SIM_PDM_FAULT\r\n", b"SIM_PDM_FAULT\r\n" * 2)
    elif mutation == "overflow":
        log = log.replace(b"3490562270", b"4294967296", 1)
    else:
        uart = uart.replace(b"D00DC0DE", b"FFFFFFFFF", 1)
    with pytest.raises(AssertionFailure) as failure:
        pdm.PDMProfile(FAULT).evaluate(uart, ASSERTIONS, log)
    assert failure.value.evidence["fault"]["effect_observed"] is None


def test_model_and_irq_must_agree():
    uart, log = transcript(FAULT)
    uart = uart.replace(b"2345CFC7", b"CFC72345", 1)
    with pytest.raises(AssertionFailure) as failure:
        pdm.PDMProfile(FAULT).evaluate(uart, ASSERTIONS, log)
    assert failure.value.evidence["fault"]["effect_observed"] is False


@pytest.mark.parametrize(
    "options",
    (
        [],
        ["--fault", "rtc-stop"],
        ["--fault", "none", "--virtual-ms", "3"],
        ["--fault", "none", "--min-heartbeats", "2"],
        ["--fault", "none", "--backend", "espressif-qemu"],
    ),
)
def test_cli_rejects_out_of_scope_controls(inputs, tmp_path, options):
    path = tmp_path / "plan.json"
    assert main([*command(*inputs, path), *options]) == 1
    assert not path.exists()
