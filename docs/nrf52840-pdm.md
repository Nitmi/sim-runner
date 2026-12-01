# nRF52840 PDM regression

The fixed **nrf52840-pdm-v1** profile uses Renode 1.17.0 and the
[pinned PDM implementation](https://github.com/renode/renode-infrastructure/blob/066a7f13c052215632d469c995c89aea37c573b1/src/Emulator/Peripherals/Peripherals/Sound/NRF52840_PDM.cs).
The model receives 64 synthetic signed PCM samples per channel. The two
128-byte PCM files are generated internally and bound to the plan and
movable report. Four DMA words begin at `0x20000104`, between two sentinel
words. The guest binds its build identity and emits one END interrupt
sample with vector 45, the latch before and after clearing, and six RAM words.

| Fault selection | Fixed observations | Native result |
| --- | --- | --- |
| `none` | `MAXCNT=8`, four words equal `0x2345CFC7` | `passed`, exit 0 |
| `pdm-short-maxcnt` | `MAXCNT=4`, two words written and two sentinels retained | `failed`, exit 1 |
| `pdm-channel-swap` | `MODE.EDGE=1`, four words equal `0xCFC72345` | `failed`, exit 1 |

The report binds three raw monitor snapshots and one guest sample. When
both evidence sources confirm the selected fault, `fault_effect_observed`
is true and the nominal verdict remains failed. Missing or malformed
observations, a mismatched BUILD, or missing IRQ evidence leave the effect
unknown. The run requests 2 ms of Renode virtual time under the bounded host
timeout and output capture. The model can continue writing after raising
`STOPPED`, so teardown sets `MAXCNT=0` after the final pause. The regression
covers buffer contents and END IRQ, with physical audio and timing unverified.

## Run and inspect

Build the fixture with the installed Rust `thumbv7em-none-eabihf` target
and LLVM tools. The builder generates `firmware.bin` and a manifest with
the firmware SHA-256 and UART markers.

~~~powershell
python examples/nrf52840-pdm/build.py --output D:/work/pdm-firmware
$fixture = Get-Content -Raw D:/work/pdm-firmware/manifest.json | ConvertFrom-Json
$lock = 'D:/tools/renode/runtime-lock.json'
$lockHash = (Get-FileHash -Algorithm SHA256 -LiteralPath $lock).Hash.ToLowerInvariant()
sim-runner plan --profile nrf52840-pdm-v1 --fault none --runtime-lock $lock --runtime-sha256 $lockHash --firmware D:/work/pdm-firmware/firmware.bin --firmware-sha256 $fixture.firmware_sha256 --ready-line $fixture.ready_line --build-line $fixture.build_line --heartbeat-prefix $fixture.sample_prefix --output D:/work/pdm-plan.json
$planHash = (Get-FileHash -Algorithm SHA256 -LiteralPath D:/work/pdm-plan.json).Hash.ToLowerInvariant()
sim-runner inspect-plan --plan D:/work/pdm-plan.json --sha256 $planHash
sim-runner run --plan D:/work/pdm-plan.json --sha256 $planHash --output-dir D:/work/pdm-run
$reportHash = (Get-FileHash -Algorithm SHA256 -LiteralPath D:/work/pdm-run/report.json).Hash.ToLowerInvariant()
sim-runner inspect-report --report D:/work/pdm-run/report.json --sha256 $reportHash
~~~

Use a separate plan and run directory for each fault. `inspect-report`
validates a relocated run directory for either nominal verdict. It
checks the fixed script, model and PCM against the saved evidence,
recomputes the UART and monitor assertions offline, and returns the
recorded run status. The PDM plan and report schemas are versioned independently.
