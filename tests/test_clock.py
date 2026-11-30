from __future__ import annotations

import json
import shutil

import pytest

from sim_runner import clock
from sim_runner.cli import main
from sim_runner.common import AssertionFailure, SimError, sha, write_json

BUILD = "SIM_NRF_CLOCK_BUILD " + "a" * 64
ASSERTIONS = dict(ready=clock.READY, build=BUILD, heartbeat_prefix=clock.PREFIX, minimum=2)


def transcript(fault="none"):
    """Independent literal oracle for the paused snapshots and guest ISR."""
    middle = {
        "none": [(1, 1, 65537, 65537, 3), (0, 0, 65537, 65537, 3)],
        "clock-lf-event-missing": [(1, 0, 65537, 65537, 3), (0, 0, 65537, 65537, 3)],
        "clock-lf-irq-mask": [(1, 1, 65537, 65537, 1), (0, 1, 65537, 65537, 1)],
    }[fault]
    mask = 1 if fault == "clock-lf-irq-mask" else 3
    snapshots = [
        ("ARMED", (0, 0, 0, 1, 3)),
        ("STARTED", (1, 1, 65537, 65537, 3)),
        ("PRE_SERVICE", middle[0]),
        ("POST_SERVICE", middle[1]),
        ("STOPPED", (0, 0, 0, 1, mask)),
    ]
    stdout = b""
    for phase, values in snapshots:
        if phase == "PRE_SERVICE" and fault != "none":
            stdout += b"SIM_CLOCK_FAULT\r\n"
        stdout += (f"SIM_CLOCK_OBS_{phase}\r\n" + "\r\n".join(map(str, values)) + "\r\n").encode()
    samples = [
        f"SIM_NRF_CLOCK_SAMPLE {source} E=00000001 A=00000000 M={mask:08X} V=00000010"
        for source in ("HL" if fault == "none" else "H")
    ]
    uart = "\r\n".join(["SIM_NRF_CLOCK_READY v1", BUILD, *samples, "SIM_NRF_CLOCK_STOPPED", ""])
    return uart.encode(), stdout + b"SIM_RUNNER_COMPLETED_V1\r\n"


@pytest.fixture
def inputs(tmp_path):
    runtime = tmp_path / "runtime"
    runtime.mkdir()
    executable = runtime / "renode.exe"
    executable.write_bytes(b"synthetic, never execute")
    lock = tmp_path / "runtime.json"
    write_json(
        lock,
        {
            "schema_version": "embedded-sim-runner.runtime-lock.v1",
            "backend": "renode",
            "version": "1.17.0",
            "root": str(runtime),
            "executable": "renode.exe",
            "files": {"renode.exe": sha(executable.read_bytes())},
        },
    )
    image = tmp_path / "firmware.bin"
    image.write_bytes(bytes.fromhex("0000042001010000") + bytes(256))
    return lock, image


def command(lock, image):
    return [
        "plan",
        "--runtime-lock",
        str(lock),
        "--runtime-sha256",
        sha(lock.read_bytes()),
        "--firmware",
        str(image),
        "--firmware-sha256",
        sha(image.read_bytes()),
        "--ready-line",
        clock.READY,
        "--build-line",
        BUILD,
        "--heartbeat-prefix",
        clock.PREFIX,
    ]


@pytest.mark.parametrize("fault", clock.FAULTS)
def test_clock_readback_and_guest_irq_are_both_required(fault):
    uart, stdout = transcript(fault)
    profile = clock.ClockProfile(fault)
    if fault == "none":
        evidence = profile.evaluate(uart, ASSERTIONS, stdout)
    else:
        with pytest.raises(AssertionFailure) as failed:
            profile.evaluate(uart, ASSERTIONS, stdout)
        evidence = failed.value.evidence
    assert evidence["nominal_regression_passed"] is (fault == "none")
    assert evidence["fault"]["effect_observed"] is (None if fault == "none" else True)
    assert evidence["physical_clock_verified"] is False
    for observation in evidence["model_observations"]:
        start = observation["stdout_offset"]
        assert (
            sha(stdout[start : start + observation["stdout_bytes"]]) == observation["stdout_sha256"]
        )


@pytest.mark.parametrize("fault", clock.FAULTS[1:])
def test_fault_marker_alone_is_not_effect(fault):
    uart, stdout = transcript()
    stdout = stdout.replace(
        b"SIM_CLOCK_OBS_PRE_SERVICE", b"SIM_CLOCK_FAULT\nSIM_CLOCK_OBS_PRE_SERVICE"
    )
    with pytest.raises(AssertionFailure) as failed:
        clock.ClockProfile(fault).evaluate(uart, ASSERTIONS, stdout)
    assert failed.value.evidence["nominal_regression_passed"] is True
    assert failed.value.evidence["fault"]["effect_observed"] is False


@pytest.mark.parametrize(
    "mutation", ("build", "stopped", "snapshot", "duplicate", "range", "extra")
)
def test_incomplete_or_malformed_evidence_is_not_scored(mutation):
    fault = "clock-lf-irq-mask"
    uart, stdout = transcript(fault)
    if mutation == "build":
        uart = uart.replace(b"a" * 64, b"b" * 64)
    if mutation == "stopped":
        uart = uart.removesuffix(b"SIM_NRF_CLOCK_STOPPED\r\n")
    if mutation == "snapshot":
        stdout = stdout.replace(b"OBS_PRE_SERVICE", b"OBS_WRONG")
    if mutation == "duplicate":
        stdout = stdout.replace(b"SIM_CLOCK_FAULT\r\n", b"SIM_CLOCK_FAULT\r\n" * 2)
    if mutation == "range":
        stdout = stdout.replace(b"65537\r\n", b"4294967296\r\n", 1)
    if mutation == "extra":
        stdout = stdout.replace(b"SIM_CLOCK_OBS_STOPPED", b"3\r\nSIM_CLOCK_OBS_STOPPED")
    with pytest.raises(AssertionFailure) as failed:
        clock.ClockProfile(fault).evaluate(uart, ASSERTIONS, stdout)
    assert failed.value.evidence["fault"] == {
        "id": fault,
        "effect_observed": None,
        "status": "not_evaluated",
    }


@pytest.mark.parametrize(
    "args",
    (
        ["--profile", clock.PROFILE],
        ["--profile", clock.PROFILE, "--fault", "rtc-stop"],
        ["--profile", clock.PROFILE, "--fault", "none", "--virtual-ms", "41"],
        ["--profile", clock.PROFILE, "--fault", "none", "--min-heartbeats", "3"],
        ["--profile", clock.PROFILE, "--fault", "none", "--backend", "espressif-qemu"],
        ["--min-heartbeats", "2"],
    ),
)
def test_cli_rejects_out_of_scope_controls(inputs, tmp_path, args):
    output = tmp_path / "plan.json"
    assert main([*command(*inputs), *args, "--output", str(output)]) == 1
    assert not output.exists()


@pytest.mark.parametrize("fault", clock.FAULTS)
def test_native_cli_and_movable_report_integrity(inputs, tmp_path, monkeypatch, capsys, fault):
    lock, image = inputs
    plan_path = tmp_path / "plan.json"
    assert (
        main(
            [
                *command(lock, image),
                "--profile",
                clock.PROFILE,
                "--fault",
                fault,
                "--output",
                str(plan_path),
            ]
        )
        == 0
    )
    capsys.readouterr()
    selector = ["--plan", str(plan_path), "--sha256", sha(plan_path.read_bytes())]
    assert main(["inspect-plan", *selector]) == 0
    assert json.loads(capsys.readouterr().out)["profile"] == clock.PROFILE

    def execute_double(argv, directory, *args):
        uart, stdout = transcript(fault)
        (directory / "uart.bin").write_bytes(uart)
        (directory / "backend.stdout.bin").write_bytes(stdout)
        (directory / "backend.stderr.bin").write_bytes(b"")
        return dict(
            pid=1,
            exit_code=0,
            error=None,
            forced_termination=False,
            cleanup=dict(process_exited=True, job_active_processes=0, capture_threads_stopped=True),
        )

    monkeypatch.setattr("sim_runner.run.execute", execute_double)
    destination = tmp_path / "run"
    assert main(["run", *selector, "--output-dir", str(destination)]) == (
        0 if fault == "none" else 1
    )
    verdict = json.loads(capsys.readouterr().out)
    moved = shutil.move(destination, tmp_path / "moved")
    saved = moved / "report.json"
    image.unlink()
    lock.unlink()
    assert (
        main(["inspect-report", "--report", str(saved), "--sha256", sha(saved.read_bytes())]) == 0
    )
    result = json.loads(capsys.readouterr().out)
    assert result["report_status"] == verdict["status"]
    assert result["executables_started"] is False

    for mutation in ("sample", "span", "effect", "verdict", "cleanup"):
        changed = json.loads(json.dumps(verdict))
        if mutation == "sample":
            changed["assertions"]["samples"][0]["irq_vector"] = 17
        if mutation == "span":
            changed["assertions"]["model_observations"][0]["stdout_offset"] += 1
        if mutation == "effect":
            changed["assertions"]["fault"]["effect_observed"] = "observed"
        if mutation == "cleanup":
            changed["process"]["cleanup"]["job_active_processes"] = 1
        if mutation == "verdict":
            changed.update(
                ok=not verdict["ok"],
                status="failed" if verdict["ok"] else "passed",
                errors=[{"code": "FAKE", "message": "fake"}] if verdict["ok"] else [],
            )
        saved.write_text(json.dumps(changed), encoding="utf-8")
        with pytest.raises(SimError):
            clock.inspect_report(saved, sha(saved.read_bytes()))
