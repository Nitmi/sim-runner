# sim-runner

CLI for bounded firmware simulation and saved UART evidence. The published
[0.7.0 release](https://github.com/Nitmi/sim-runner/releases/tag/v0.7.0)
supports Windows x64 with fixed profiles: Renode 1.17.0 nRF52840
UART and [GPIO/TIMER0 IRQ](docs/nrf52840-gpio-timer.md), Espressif QEMU ESP32-C3
RAM/UART and actual ESP-IDF 5.5.2 C3 Flash boot, plus the separate Xtensa
[ESP32-S3 Flash/dual-core UART profile](docs/esp32s3-qemu.md).
None enumerates physical devices. The new
[Flash boot profile](docs/esp32c3-idf-flash.md) requires explicit selection and
retains reviewed QEMU limitations as `passed_with_model_limits`; it does not
establish complete chip, PMP, Flash command, security or physical compatibility.
The following Renode commands remain compatible; regenerate older plans with
the current runner because plans bind the runner version.

Published **0.8.0** adds a fixed
[TWI0/TMP103 sensor regression](docs/nrf52840-i2c-sensor.md): signed temperature
reads, four independent model snapshots, and frozen/offset fault stimuli.
It does not model electrical I2C or sensor accuracy. Published HIL/Trace 0.13.0
support this schema; Toolkit 0.36.1 selects sim 0.8.0 / HIL 0.13.0 / Trace 0.13.1.

Version **0.9.0** adds a separate
[SPI0/LM74 signed-fractional sensor profile](docs/nrf52840-spi-sensor.md), with
frozen-temperature and byte-frame-slip controls. Native model properties, guest
raw words, signed Q4 values and normal regression verdicts remain separate.
There is no SPI chip-select, clock-mode, electrical or accuracy qualification.
The new schemas require explicit HIL/Trace integration before Toolkit adoption.

Version **0.10.0** adds a fixed
[dual-channel watchdog regression](docs/nrf52840-watchdog.md). It checks both
reload requests, model running state, TIMER0 IRQ samples and watchdog-triggered
guest reboots. Fixed missed-feed and disabled-watchdog controls retain failed
nominal verdicts. CONFIG sleep/halt, physical reset and protection guarantees
remain outside coverage. Published HIL/Trace 0.15.0 support this schema;
Toolkit 0.38.0 selects this released combination.

Version **0.11.0** adds a separate
[RTC0 compare-interrupt regression](docs/nrf52840-rtc.md). Ten periodic IRQs,
prescaler/readback, compare rearming, event clearing and four paused snapshots
are checked in 162 virtual ms. Fixed RTC-stop and interrupt-mask controls keep
the nominal regression failed even when their model effects are observed.
LFCLK startup/drift, overflow/wrap and low-power/wakeup remain outside coverage.
Published HIL/Trace 0.16.0 and Toolkit 0.39.0 support this RTC schema.

Version **0.12.0** adds a fixed
[EGU task/event/IRQ regression](docs/nrf52840-egu.md). Nine software events on
channels 0/3/15 are checked against guest ISR samples and 18 paused model
snapshots. Channel masking and single-event misrouting remain failed nominal
regressions even when their effects are observed. PPI, guest task generation,
external signals and physical timing are outside coverage. New EGU schemas
are supported by published HIL/Trace 0.17.0 and Toolkit 0.40.0.

Version **0.13.0** adds a fixed
[GPIOTE input-event/IRQ regression](docs/nrf52840-gpiote.md). Rising, falling and
toggle inputs on three channels are checked against guest ISR samples, GPIO
input levels and 18 paused register snapshots. Masked IRQ and wrong-polarity
controls retain failed nominal verdicts even when their model effects are
observed. Output tasks, PORT/SENSE, PPI, electrical behavior and physical timing
are outside coverage. Published HIL/Trace 0.18.0 and Toolkit 0.41.0 support it.

Version **0.14.0** adds the fixed
[TIMER0 → PPI → GPIOTE functional regression](docs/nrf52840-ppi.md). Main and
forked output tasks are checked against 16 paused snapshots and guest GPIO
samples; channel-disable and fork-misroute faults remain failed nominal runs.
The pinned model defers tasks to a synchronized state: event alignment, precise
timing and broad PPI coverage remain unqualified. Published HIL/Trace 0.19.0
and Toolkit 0.42.0 support it.

Version **0.15.0** adds a fixed
[UARTE1 EasyDMA RX regression](docs/nrf52840-uarte-dma.md). Eight four-byte
frames are checked against guest reports and paused descriptor, event and SRAM
snapshots. Shortened MAXCNT and shifted PTR controls expose truncated data or
a changed guard word while retaining failed nominal verdicts. Model byte input
does not qualify UART lines, TX DMA, IRQ/PPI routing or physical DMA timing.
Published HIL/Trace0.20.0 and Toolkit0.43.0 support that RX schema.

Local candidate **0.16.0** adds the fixed
[ECB AES-128 known-answer regression](docs/nrf52840-ecb.md). Eight transactions
check NIST public vectors against guest ciphertext and32-field descriptor,
event and guarded-SRAM snapshots. Plaintext-repeat and context-redirect faults
retain failed nominal verdicts. This tests bounded buffer/peripheral behavior,
not hardware cryptography, secure key handling or security certification.
The independent ECB schemas require explicit HIL/Trace/Toolkit adoption.

Version **0.17.0** adds a fixed
[nRF52840 CLOCK regression](docs/nrf52840-clock.md). It checks guest HFCLK and
LFCLK start/stop, IRQ0 service, and paused event/status readback. Two fixed
controls remove the pending LFCLK startup event or mask LFCLK before service.

Local candidate **0.18.0** adds a fixed
[nRF52840 PDM regression](docs/nrf52840-pdm.md) with synthetic stereo PCM,
guarded DMA output, and guest END IRQ evidence. Reduced MAXCNT and swapped
channels produce distinct observations and retain failed nominal verdicts.

Release **0.7.0** adds an experimental
[ESP-EMU 0.50.0 WASM / ESP32-C3 Flash profile](docs/esp-emulator-wasm.md).
It uses the exact official WASM bundle and hash-bound Node 24.15.0 on Windows;
no browser, WSL, network proxy or hardware bridge is started. Its UART API returns
strings, and successful runs remain `passed_with_model_limits`. Existing native
profiles remain separate. Published HIL Runner 0.8.0 and Embedded Trace 0.8.0
support this schema; Toolkit 0.31.0 has an explicit local candidate route.
Published Toolkit 0.30.0 still selects the prior component combination.

Version **0.6.0** also adds fixed
[GPIO/TIMER0 fault inputs](docs/nrf52840-gpio-fault.md): stuck input low/high,
timer stop and masked timer IRQ, plus an explicit normal control. Independent
paused model snapshots distinguish requested stimuli from observed effects.
Fault injection never converts a failing normal regression to a passing result.
Published HIL Runner 0.7.0 and Embedded Trace 0.7.0 preserve these fault reports.
Published Toolkit 0.30.0 selects this combination independently of the new local candidate.

For QEMU setup, executable ELF constraints and reproducible smoke commands, see
[ESP32-C3 profile](docs/esp32c3-qemu.md). It is direct RAM ELF execution, not an
ESP-IDF flash-boot or ESP32-S3 profile. Use `--backend espressif-qemu` on doctor
and plan; run and inspectors route from the hash-bound saved schema.

The default Renode UART model includes Cortex-M4/NVIC, 1 MiB mapped flash, 256 KiB RAM and UART0.
Flash and RAM start zero-filled in each new process; the raw firmware image is
copied to address zero. This is not Nordic erased-flash behavior. There is no
SoftDevice, radio, GPIO, timer, UICR, flash-controller or board electrical model.
The explicitly selected GPIO/TIMER0 profile adds only its documented digital
subset, fixed input schedule and output loopback. Its 16 IRQ samples and four
model snapshots do not establish complete model coverage or physical timing.
Warnings, errors and unhandled MMIO fail acceptance. UART output is byte-order
evidence, not an electrical baud-rate or pin-routing measurement.

## Setup

Use the official Renode **v1.17.0 Windows portable ZIP**, whose GitHub release
SHA-256 is `18bcf145422039e8702c3e5f9864c7787561bfd5deb7a3ee6e168ecf19e2b9db`.
Extract to an absolute tools directory. `scripts/pin_runtime.py` verifies every
extracted file against that archive before producing a runtime lock. No driver,
system feature or persistent PATH changes are needed. Renode includes third
party licenses; keep the extracted distribution intact.

```powershell
python scripts/pin_runtime.py --archive D:/downloads/renode.zip --root D:/tools/renode --output D:/work/renode-lock.json
pip install .
sim-runner doctor --runtime-lock D:/work/renode-lock.json --runtime-sha256 <lock-sha256>
```

Doctor and plan/inspect hash files only; they never launch the backend.
Treat the pinned runtime and its dependencies as trusted host software. This
runner and the emulator are not a sandbox for hostile firmware/runtime files.

## Run a fixture

`examples/nrf52840-uart/build.py --output <new-directory>` uses an installed Rust
`thumbv7em-none-eabihf` target and LLVM tools to produce raw firmware, ELF and a
source/compiler-bound BUILD ID. Runtime users may instead provide their own raw
image with a Cortex-M vector table and code supported by this restricted model.
The example differs from the historical physical-DK HIL fixture.

```powershell
sim-runner plan --runtime-lock D:/work/renode-lock.json --runtime-sha256 <lock-sha256> --firmware D:/work/build/firmware.bin --firmware-sha256 <image-sha256> --ready-line 'SIM_NRF52840_READY v1' --build-line 'SIM_NRF52840_BUILD <build-id>' --heartbeat-prefix SIM_NRF52840_HEARTBEAT --output D:/work/plan.json
sim-runner inspect-plan --plan D:/work/plan.json --sha256 <plan-sha256>
sim-runner run --plan D:/work/plan.json --sha256 <plan-sha256> --output-dir D:/work/run-001
sim-runner inspect-report --report D:/work/run-001/report.json --sha256 <report-sha256>
```

No interactive confirmation is requested. A plan binds exact firmware/runtime/
model hashes and bounded settings. Each run requires a fresh directory, rechecks
inputs, stages private firmware/model/script/config and starts one headless
Renode process. No monitor TCP, Robot server or physical bridge is configured.

Assertions require READY and exact BUILD as the first two complete lines,
followed only by at least three HEARTBEAT lines with eight uppercase hexadecimal
digits, starting at 1 and incrementing without gaps. A partial final line fails.
The default virtual budget is 250 ms, host timeout 30 s, each output file 1 MiB
and the Windows Job memory cap 1024 MiB. Timeout, cancellation or output overflow
terminates the owned process tree. Windows Job limits contain lifecycle/resources;
they do not restrict filesystem/network permissions. The fixed model and script
have no downloaded resources, peripherals bridged to the host or arbitrary user
monitor commands. Runtime scripts and native libraries remain trusted inputs.
The child uses Renode's CI mode to disable shared cache/config writes and a
private config/temp directory. Renode can still initialize its per-user directory;
this is not a guarantee that a trusted runtime cannot access other host files.

Stdout/stderr capture is capped at the stated byte count. The UART file is
monitored every 20 ms; it can briefly exceed its threshold before termination.
A failed/oversized capture is preserved and cannot receive a passing result.

## Evidence

`report.json` records process status, cleanup, input hashes, UART assertions and
artifact hashes; raw UART/stdout/stderr and the exact script/model/image remain
in the run directory, including on a failed run. Renode may return exit 0 after
monitor errors, so the runner also checks logs, completion and UART assertions.
`inspect-report` rechecks the saved hashes and successful-run assertions without
the original firmware/runtime paths; a copied evidence directory remains usable.
This is an integrity check, not a signature or independent proof of origin.
Reports always say `execution_kind=simulation`, `hardware_access=false`, and
`physical_board_verified=false`. UTC timestamps describe host recording;
`virtual_ms` belongs to the emulator domain. Per-byte virtual timestamps are not
available in this first profile. A virtual pass never proves physical firmware
identity, peripheral timing, power, RF, temperature or actual board operation.

## Development

Run pytest and Ruff in an isolated Python environment. Unit/lifecycle tests use
explicit synthetic fixtures; `scripts/accept_local.py` runs actual pinned Renode
and archives separate positive/negative execution evidence. `scripts/accept_qemu.py`
does the same with the actual Espressif QEMU backend. No hardware is used.

Upstream documentation: [Renode installation](https://github.com/renode/renode),
[UART file backend](https://renode.readthedocs.io/en/latest/host-integration/uart.html),
[headless modes](https://renode.readthedocs.io/en/latest/basic/running.html).
