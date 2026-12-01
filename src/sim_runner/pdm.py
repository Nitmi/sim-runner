"""Fixed synthetic stereo PCM, guarded DMA buffer and END IRQ regression."""

from __future__ import annotations

import json
import re
import struct
from pathlib import Path

from .backend import check_logs
from .common import AssertionFailure, bound, decode, payload, require, sha
from .inspect import inspect_report as inspect_native
from .plan import ASSETS
from .plan import make_plan as uart_plan
from .run import run as run_native

PROFILE = "nrf52840-pdm-v1"
PLAN_SCHEMA = "embedded-sim-runner.pdm-plan.v1"
REPORT_SCHEMA = "embedded-sim-runner.pdm-report.v1"
MODEL = ASSETS / "nrf52840-pdm.repl"
VIRTUAL_MS = 2
FAULTS = ("none", "pdm-short-maxcnt", "pdm-channel-swap")
READY = "SIM_NRF_PDM_READY v1"
PREFIX = "SIM_NRF_PDM_SAMPLE"
BUFFER = 0x20000104
GUARD = 0xD00DC0DE
LEFT, RIGHT = -12345, 0x2345
FIXED_INPUTS = {
    "left.pcm": struct.pack("<h", LEFT) * 64,
    "right.pcm": struct.pack("<h", RIGHT) * 64,
}
REGISTERS = {
    "started": 0x100,
    "stopped": 0x104,
    "end": 0x108,
    "mode": 0x508,
    "sample_ptr": 0x560,
    "sample_maxcnt": 0x564,
}
BUFFER_FIELDS = ("guard_before", "word0", "word1", "word2", "word3", "guard_after")
PHASES = ("ARMED", "CONFIGURED", "AFTER")
CONFIGS = {"none": (0, 8), "pdm-short-maxcnt": (0, 4), "pdm-channel-swap": (2, 8)}
CLEANUP = dict(process_exited=True, job_active_processes=0, capture_threads_stopped=True)


class PDMProfile:
    PROFILE = PROFILE
    PLAN_SCHEMA = PLAN_SCHEMA
    REPORT_SCHEMA = REPORT_SCHEMA
    MODEL = MODEL
    VIRTUAL_MS = VIRTUAL_MS
    FIXED_INPUTS = FIXED_INPUTS

    def __init__(self, fault):
        require(fault in FAULTS, "unsupported fixed PDM fault")
        self.fault = fault
        self.COVERAGE = {
            "model_coverage_complete": False,
            "physical_timing_verified": False,
            "physical_audio_verified": False,
            "pdm_semantics": "Renode_1.17_synthetic_PCM_stereo_DMA_and_END_IRQ29",
            "fault_scenario": fault,
        }
        self.SCENARIO = {
            "pcm": {
                name: {"sha256": sha(data), "bytes": len(data)}
                for name, data in FIXED_INPUTS.items()
            },
            "buffer_address": BUFFER,
            "guard": GUARD,
            "observations": list(PHASES),
            "irq_vector": 45,
            "fault": {"id": fault, "phase": None if fault == "none" else "pre_start"},
        }

    def make_plan(
        self,
        lock,
        lock_sha,
        image,
        image_sha,
        ready,
        build,
        prefix,
        minimum,
        virtual_ms,
        timeout,
        output_limit,
        memory_mib,
    ):
        validate_assertions(
            dict(ready=ready, build=build, heartbeat_prefix=prefix, minimum=minimum)
        )
        require(type(virtual_ms) is int and virtual_ms == VIRTUAL_MS, "PDM requires 2 ms")
        plan = uart_plan(
            lock,
            lock_sha,
            image,
            image_sha,
            ready,
            build,
            prefix,
            minimum,
            virtual_ms,
            timeout,
            output_limit,
            memory_mib,
            minimum_allowed_samples=1,
        )
        return {
            **plan,
            "schema_version": PLAN_SCHEMA,
            "profile": PROFILE,
            "model_sha256": sha(payload(MODEL, 16384)),
            "script_sha256": sha(self.script(virtual_ms).encode()),
            "scenario": self.SCENARIO,
            **self.COVERAGE,
        }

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
            "PDM plan differs from fixed scenario/current inputs",
            "INPUT_CHANGED",
        )
        return doc

    def script(self, virtual_ms):
        require(type(virtual_ms) is int and virtual_ms == VIRTUAL_MS, "PDM requires 2 ms")
        addresses = range(BUFFER - 4, BUFFER + 20, 4)
        lines = [
            'mach create "nrf52840-pdm"',
            "machine LoadPlatformDescription $ORIGIN/model.repl",
            "sysbus LoadBinary $ORIGIN/firmware.bin 0",
            "sysbus.uart0 CreateFileBackend $ORIGIN/uart.bin true",
            "sysbus.pdm SetInputFile $ORIGIN/left.pcm Left 1",
            "sysbus.pdm SetInputFile $ORIGIN/right.pcm Right 1",
            "sysbus.pdm WriteDoubleWord 1288 0",
            f"sysbus.pdm WriteDoubleWord 1376 {BUFFER}",
            "sysbus.pdm WriteDoubleWord 1380 8",
            *(f"sysbus WriteDoubleWord {address} {GUARD}" for address in addresses),
        ]

        def observe(phase):
            lines.append(f'console_log "SIM_PDM_OBS_{phase}"')
            lines.extend(
                f"console_log `sysbus.pdm ReadDoubleWord {offset}`" for offset in REGISTERS.values()
            )
            lines.extend(f"console_log `sysbus ReadDoubleWord {address}`" for address in addresses)

        observe("ARMED")
        if self.fault != "none":
            lines.append('console_log "SIM_PDM_FAULT"')
            offset, value = (1380, 4) if self.fault == FAULTS[1] else (1288, 2)
            lines.append(f"sysbus.pdm WriteDoubleWord {offset} {value}")
        observe("CONFIGURED")
        lines.append('emulation RunFor "0.002"')
        observe("AFTER")
        # STOPPED can be set while the pinned model continues to write samples.
        lines.extend(
            [
                "sysbus.pdm WriteDoubleWord 1380 0",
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
            lines = re.split(r"\r?\n", uart.decode("ascii"))
        except UnicodeError:
            fail("non-ASCII PDM UART")
        if lines[:2] != [assertions["ready"], assertions["build"]]:
            fail("PDM READY/BUILD differs")
        if len(lines) != 4 or lines[-1] != "":
            fail("PDM requires one complete END IRQ sample")
        sample_fields = ("irq_vector", "event_end_before", "event_end_after", *BUFFER_FIELDS)
        sample = re.fullmatch(re.escape(PREFIX) + r"( [0-9A-F]{8}){9}", lines[2])
        if sample is None:
            fail("malformed PDM END IRQ sample")
        values = [int(field, 16) for field in lines[2].split()[1:]]
        evidence["samples"].append(dict(zip(sample_fields, values, strict=True)))
        observed = [tuple(row["registers"].values()) for row in evidence["model_observations"]]

        def matches(fault):
            mode, count = CONFIGS[fault]
            word = ((LEFT & 0xFFFF) << 16) | RIGHT if mode else (RIGHT << 16) | (LEFT & 0xFFFF)
            data = (GUARD, *([word] * (count // 2)), *([GUARD] * (4 - count // 2)), GUARD)
            expected = [
                (0, 0, 0, 0, BUFFER, 8, *((GUARD,) * len(BUFFER_FIELDS))),
                (0, 0, 0, mode, BUFFER, count, *((GUARD,) * len(BUFFER_FIELDS))),
                (1, 0, 1, mode, BUFFER, count, *data),
            ]
            return observed == expected and tuple(values) == (45, 1, 0, *data)

        evidence["nominal_regression_passed"] = matches("none")
        if self.fault != "none":
            effect = matches(self.fault)
            evidence["fault"].update(
                effect_observed=effect, status="observed" if effect else "not_observed"
            )
            fail(
                "PDM fault observed; nominal regression failed"
                if effect
                else "requested PDM fault effect not established"
            )
        if not evidence["nominal_regression_passed"]:
            fail("PDM END IRQ, buffer or guard evidence differs")
        return evidence


def validate_assertions(assertions):
    require(
        assertions["ready"] == READY
        and assertions["heartbeat_prefix"] == PREFIX
        and type(assertions["minimum"]) is int
        and assertions["minimum"] == 1
        and re.fullmatch(r"SIM_NRF_PDM_BUILD [0-9a-f]{64}", assertions["build"]),
        "PDM requires fixed READY, BUILD and one END IRQ sample",
    )


def parse_observations(stdout, fault):
    lifecycle = (
        rb"\[[0-9]{2}:[0-9]{2}:[0-9]{2}\.[0-9]{4}\] \[INFO\] "
        rb"nrf52840-pdm: Machine (?:paused|resumed)\.\r?\n"
    )
    fields = (*REGISTERS, *BUFFER_FIELDS)
    value = rb"(?:" + lifecycle + rb"){0,4}([0-9]{1,10})\r?\n"
    matches = list(re.finditer(rb"(?m)^SIM_PDM_OBS_([A-Z_]+)\r?\n" + value * len(fields), stdout))
    markers = list(re.finditer(rb"(?m)^SIM_PDM_OBS_", stdout))
    if (
        len(markers) != len(matches)
        or [match[1].decode() for match in matches] != list(PHASES)
        or len(re.findall(rb"(?m)^[0-9]+\r?$", stdout)) != len(PHASES) * len(fields)
    ):
        raise AssertionFailure("PDM observation inventory/order differs", {})
    faults = list(re.finditer(rb"(?m)^SIM_PDM_FAULT([^\r\n]*)(?:\r?\n|$)", stdout))
    if [m[1] for m in faults] != ([] if fault == "none" else [b""]):
        raise AssertionFailure("PDM fault marker inventory differs", {})
    if faults and not matches[0].end() <= faults[0].start() < matches[1].start():
        raise AssertionFailure("PDM fault marker out of order", {})
    observations = []
    for match in matches:
        values = [int(value) for value in match.groups()[1:]]
        if any(value > 0xFFFFFFFF for value in values):
            raise AssertionFailure("PDM observation exceeds 32 bits", {})
        observations.append(
            dict(
                phase=match[1].decode(),
                registers=dict(zip(fields, values, strict=True)),
                stdout_offset=match.start(),
                stdout_bytes=len(match[0]),
                stdout_sha256=sha(match[0]),
            )
        )
    return observations


def profile_from_plan(doc):
    return PDMProfile(doc["scenario"]["fault"]["id"])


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
    validate_assertions(plan["assertions"])
    result = inspect_native(path, expected, profile=profile)
    saved = report["assertions"]
    if saved is None:
        require(
            report["ok"] is False
            and bool(report["errors"])
            and all(error["code"] != "ASSERTION_FAILED" for error in report["errors"]),
            "missing PDM assertion evidence cannot pass",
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
            "PDM assertions require complete execution, current inputs and cleanup",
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
                "failed PDM verdict or evidence differs",
            )
        else:
            require(False, "failed PDM report recomputes as passed")
    return {
        **result,
        "fault_requested": profile.fault,
        "fault_effect_observed": None if saved is None else saved["fault"]["effect_observed"],
        "nominal_regression_passed": None if saved is None else saved["nominal_regression_passed"],
    }
