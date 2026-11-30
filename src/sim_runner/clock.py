"""Fixed CLOCK HF/LF event and IRQ regression against Renode 1.17."""

from __future__ import annotations

import json
import re
from copy import deepcopy
from pathlib import Path

from .backend import check_logs
from .common import AssertionFailure, bound, decode, payload, require, sha
from .inspect import inspect_report as inspect_native
from .plan import ASSETS
from .plan import make_plan as uart_plan
from .run import run as run_native

PROFILE = "nrf52840-clock-v1"
PLAN_SCHEMA = "embedded-sim-runner.clock-plan.v1"
REPORT_SCHEMA = "embedded-sim-runner.clock-report.v1"
MODEL = ASSETS / "nrf52840-clock.repl"
VIRTUAL_MS = 40
FAULTS = ("none", "clock-lf-event-missing", "clock-lf-irq-mask")
READY = "SIM_NRF_CLOCK_READY v1"
PREFIX = "SIM_NRF_CLOCK_SAMPLE"
STOPPED = "SIM_NRF_CLOCK_STOPPED"
MAILBOX = 0x20001000
REGISTERS = {
    "hf_event": 0x100,
    "lf_event": 0x104,
    "hf_status": 0x40C,
    "lf_status": 0x418,
    "interrupt_mask": 0x304,
}
PHASES = ("ARMED", "STARTED", "PRE_SERVICE", "POST_SERVICE", "STOPPED")
MODEL_COVERAGE = {
    "model_coverage_complete": False,
    "physical_timing_verified": False,
    "physical_clock_verified": False,
    "clock_semantics": "Renode_1.17_CLOCK_tasks_events_status_and_IRQ0",
}
CLEANUP = dict(process_exited=True, job_active_processes=0, capture_threads_stopped=True)


class ClockProfile:
    PROFILE = PROFILE
    PLAN_SCHEMA = PLAN_SCHEMA
    REPORT_SCHEMA = REPORT_SCHEMA
    MODEL = MODEL
    VIRTUAL_MS = VIRTUAL_MS

    def __init__(self, fault):
        require(fault in FAULTS, "unsupported fixed CLOCK fault")
        self.fault = fault
        self.COVERAGE = {**MODEL_COVERAGE, "fault_scenario": fault}
        self.SCENARIO = {
            "mailbox_address": MAILBOX,
            "observation_ms": [2, 6, 6, 10, 40],
            "observations": list(PHASES),
            "lf_source": 1,
            "interrupt_vector": 16,
            "fault": {"id": fault, "phase": None if fault == "none" else "PRE_SERVICE"},
        }

    def make_plan(
        self,
        lock,
        lock_sha,
        image,
        image_sha,
        ready,
        build,
        sample_prefix,
        minimum,
        virtual_ms,
        timeout,
        output_limit,
        memory_mib,
    ):
        require(type(virtual_ms) is int and virtual_ms == VIRTUAL_MS, "CLOCK requires 40 ms")
        require(type(minimum) is int and minimum == 2, "CLOCK requires two nominal IRQ samples")
        require(
            ready == READY
            and sample_prefix == PREFIX
            and re.fullmatch(r"SIM_NRF_CLOCK_BUILD [0-9a-f]{64}", build),
            "CLOCK requires fixed READY/sample markers and a full fixture BUILD",
        )
        plan = uart_plan(
            lock,
            lock_sha,
            image,
            image_sha,
            ready,
            build,
            sample_prefix,
            minimum,
            virtual_ms,
            timeout,
            output_limit,
            memory_mib,
            minimum_allowed_samples=2,
        )
        plan.update(
            schema_version=PLAN_SCHEMA,
            profile=PROFILE,
            model_sha256=sha(payload(MODEL, 16384)),
            script_sha256=sha(self.script(virtual_ms).encode()),
            scenario=deepcopy(self.SCENARIO),
            **self.COVERAGE,
        )
        return plan

    def load_plan(self, path, expected):
        doc = decode(bound(path, expected, 65536))
        assertions = doc["assertions"]
        wanted = self.make_plan(
            Path(doc["runtime_lock"]["path"]),
            doc["runtime_lock"]["sha256"],
            Path(doc["firmware"]["path"]),
            doc["firmware"]["sha256"],
            assertions["ready"],
            assertions["build"],
            assertions["heartbeat_prefix"],
            assertions["minimum"],
            doc["virtual_ms"],
            doc["host_timeout_seconds"],
            doc["output_limit_bytes_per_file"],
            doc["job_memory_limit_mib"],
        )
        require(
            json.dumps(doc, sort_keys=True) == json.dumps(wanted, sort_keys=True),
            "CLOCK plan differs from fixed scenario/current inputs",
            "INPUT_CHANGED",
        )
        return doc

    def script(self, virtual_ms):
        require(type(virtual_ms) is int and virtual_ms == VIRTUAL_MS, "CLOCK requires 40 ms")
        lines = [
            'mach create "nrf52840-clock"',
            "machine LoadPlatformDescription $ORIGIN/model.repl",
            "sysbus LoadBinary $ORIGIN/firmware.bin 0",
            "sysbus.uart0 CreateFileBackend $ORIGIN/uart.bin true",
            'emulation SetGlobalQuantum "0.0001"',
            'emulation RunFor "0.002"',
        ]

        def observe(phase):
            lines.append(f'console_log "SIM_CLOCK_OBS_{phase}"')
            lines.extend(
                f"console_log `sysbus.clock ReadDoubleWord {offset}`"
                for offset in REGISTERS.values()
            )

        def advance(stage, duration):
            lines.extend(
                [
                    f"sysbus WriteDoubleWord {MAILBOX} {stage}",
                    f'emulation RunFor "{duration}"',
                ]
            )

        observe("ARMED")
        advance(1, "0.004")
        observe("STARTED")
        if self.fault != "none":
            lines.append('console_log "SIM_CLOCK_FAULT"')
            offset, value = (0x104, 0) if self.fault == FAULTS[1] else (0x308, 2)
            lines.append(f"sysbus.clock WriteDoubleWord {offset} {value}")
        observe("PRE_SERVICE")
        advance(2, "0.004")
        observe("POST_SERVICE")
        advance(3, "0.030")
        observe("STOPPED")
        lines.extend(
            [
                "sysbus.uart0 CloseFileBackend $ORIGIN/uart.bin",
                'log "SIM_RUNNER_COMPLETED_V1"',
                "quit",
                "",
            ]
        )
        return "\n".join(lines)

    def evaluate(self, uart, assertions, stdout):
        evidence = {
            "nominal_regression_passed": False,
            "fault": {"id": self.fault, "effect_observed": None, "status": "not_evaluated"},
            "samples": [],
            "model_observations": [],
            **self.COVERAGE,
        }

        def fail(message):
            raise AssertionFailure(message, evidence)

        try:
            evidence["model_observations"] = parse_observations(stdout, self.fault)
        except AssertionFailure as error:
            fail(str(error))
        try:
            data = uart.decode("ascii")
        except UnicodeError:
            fail("non-ASCII CLOCK UART")
        lines = re.split(r"\r?\n", data)
        if lines[:2] != [assertions["ready"], assertions["build"]]:
            fail("CLOCK READY/BUILD differs")
        if lines[-2:] != [STOPPED, ""] or len(lines) > 6:
            fail("CLOCK UART framing or STOPPED marker differs")
        pattern = re.escape(assertions["heartbeat_prefix"]) + (
            r" ([HL]) E=([0-9A-F]{8}) A=([0-9A-F]{8}) M=([0-9A-F]{8}) V=([0-9A-F]{8})"
        )
        for line in lines[2:-2]:
            sample = re.fullmatch(pattern, line)
            if sample is None:
                fail("malformed CLOCK ISR sample")
            event, after, mask, vector = (int(value, 16) for value in sample.groups()[1:])
            evidence["samples"].append(
                dict(
                    source=sample[1],
                    event_before=event,
                    event_after=after,
                    interrupt_mask=mask,
                    irq_vector=vector,
                )
            )

        actual = [tuple(row["registers"].values()) for row in evidence["model_observations"]]

        def matches(fault):
            mask = 1 if fault == FAULTS[2] else 3
            lf_pending = int(fault != FAULTS[1])
            expected = [
                (0, 0, 0, 1, 3),
                (1, 1, 0x10001, 0x10001, 3),
                (1, lf_pending, 0x10001, 0x10001, mask),
                (0, int(fault == FAULTS[2]), 0x10001, 0x10001, mask),
                (0, 0, 0, 1, mask),
            ]
            expected_samples = [
                dict(
                    source=source, event_before=1, event_after=0, interrupt_mask=mask, irq_vector=16
                )
                for source in ("HL" if fault == "none" else "H")
            ]
            return expected == actual and expected_samples == evidence["samples"]

        evidence["nominal_regression_passed"] = matches("none")
        if self.fault != "none":
            effect = matches(self.fault)
            evidence["fault"].update(
                effect_observed=effect, status="observed" if effect else "not_observed"
            )
            fail(
                "CLOCK fault observed; nominal regression failed"
                if effect
                else "requested CLOCK fault effect not established"
            )
        if not evidence["nominal_regression_passed"]:
            fail("CLOCK task, event clear, ISR or stop state differs")
        return evidence


def parse_observations(stdout, fault):
    # Renode's asynchronous lifecycle logger may interleave with monitor fields.
    lifecycle = (
        rb"\[[0-9]{2}:[0-9]{2}:[0-9]{2}\.[0-9]{4}\] \[INFO\] "
        rb"nrf52840-clock: Machine (?:paused|resumed)\.\r?\n"
    )
    field = rb"(?:" + lifecycle + rb"){0,4}([0-9]{1,10})\r?\n"
    pattern = rb"(?m)^SIM_CLOCK_OBS_([A-Z_]+)\r?\n" + field * len(REGISTERS)
    matches = list(re.finditer(pattern, stdout))
    markers = list(re.finditer(rb"(?m)^SIM_CLOCK_OBS_", stdout))
    values = re.findall(rb"(?m)^[0-9]+\r?$", stdout)
    if (
        len(markers) != len(matches)
        or [match[1].decode() for match in matches] != list(PHASES)
        or len(values) != len(PHASES) * len(REGISTERS)
    ):
        raise AssertionFailure("CLOCK observation inventory/order differs", {})
    faults = list(re.finditer(rb"(?m)^SIM_CLOCK_FAULT([^\r\n]*)(?:\r?\n|$)", stdout))
    if [m[1] for m in faults] != ([] if fault == "none" else [b""]):
        raise AssertionFailure("CLOCK fault marker inventory differs", {})
    if faults and not matches[1].end() <= faults[0].start() < matches[2].start():
        raise AssertionFailure("CLOCK fault marker out of order", {})

    observations = []
    for match in matches:
        values = [int(value) for value in match.groups()[1:]]
        if any(value > 0xFFFFFFFF for value in values):
            raise AssertionFailure("CLOCK register evidence exceeds 32 bits", {})
        observations.append(
            dict(
                phase=match[1].decode(),
                registers=dict(zip(REGISTERS, values, strict=True)),
                stdout_offset=match.start(),
                stdout_bytes=len(match[0]),
                stdout_sha256=sha(match[0]),
            )
        )
    return observations


def profile_from_plan(doc):
    return ClockProfile(doc["scenario"]["fault"]["id"])


def load_plan(path, expected):
    return profile_from_plan(decode(bound(path, expected, 65536))).load_plan(path, expected)


def run(path, expected, directory):
    return run_native(
        path, expected, directory, profile=profile_from_plan(decode(bound(path, expected, 65536)))
    )


def inspect_report(path, expected):
    report = decode(bound(path, expected, 1024 * 1024))
    records = report["artifacts"]
    plan = decode(bound(path.parent / "plan.json", records["plan.json"]["sha256"], 65536))
    profile = profile_from_plan(plan)
    result = inspect_native(path, expected, profile=profile)
    saved = report["assertions"]
    if saved is None:
        require(
            report["ok"] is False
            and bool(report["errors"])
            and all(error["code"] != "ASSERTION_FAILED" for error in report["errors"]),
            "missing CLOCK assertion evidence cannot pass",
        )
    elif not report["ok"]:
        process = report["process"]
        require(
            process["error"] is None
            and type(process["exit_code"]) is int
            and process["exit_code"] == 0
            and process["forced_termination"] is False
            and process["cleanup"] == CLEANUP
            and report["virtual_time"]["completed"] is True
            and report["input_hashes_current"] is True
            and report["executables_started"] is True
            and report["evidence_origin"] == "renode_execution_attempt",
            "CLOCK analysis requires complete execution, current inputs and cleanup",
        )
        data = {
            name: bound(path.parent / name, records[name]["sha256"], 16 * 1024 * 1024)
            for name in ("backend.stdout.bin", "backend.stderr.bin", "uart.bin")
        }
        check_logs(data["backend.stdout.bin"], data["backend.stderr.bin"])
        try:
            profile.evaluate(data["uart.bin"], plan["assertions"], data["backend.stdout.bin"])
        except AssertionFailure as error:
            require(
                json.dumps(error.evidence, sort_keys=True) == json.dumps(saved, sort_keys=True)
                and report["errors"] == [dict(code=error.code, message=str(error))],
                "failed CLOCK verdict or evidence differs",
            )
        else:
            require(False, "failed CLOCK report recomputes as passed")
    return {
        **result,
        "fault_requested": profile.fault,
        "fault_effect_observed": None if saved is None else saved["fault"]["effect_observed"],
        "nominal_regression_passed": None if saved is None else saved["nominal_regression_passed"],
    }
