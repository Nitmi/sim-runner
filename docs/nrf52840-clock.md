# nRF52840 CLOCK regression

Profile `nrf52840-clock-v1` uses Renode 1.17.0 and a fixed 40 ms virtual
budget. The Rust fixture starts HFCLK and LFCLK with interrupts globally
masked. The runner pauses the model before and after it releases guest IRQ
service. The guest checks each source's interrupt-enable bit, clears the
corresponding event from IRQ0, and emits the before/after flags, interrupt
mask, and active exception vector. The guest then stops both modeled clocks.

The model implements immediate task-driven state changes. This profile
measures only guest register and IRQ behavior.
[Pinned Renode CLOCK source](https://github.com/renode/renode-infrastructure/blob/066a7f13c052215632d469c995c89aea37c573b1/src/Emulator/Peripherals/Peripherals/Miscellaneous/NRF_CLOCK.cs)

| `--fault` | Paused LFCLK observation | Expected guest ISR records | Native verdict |
| --- | --- | --- | --- |
| `none` | Event pending before service, cleared afterward | HF and LF | Passed |
| `clock-lf-event-missing` | Pending event cleared immediately before guest service | HF only | Failed, effect observed |
| `clock-lf-irq-mask` | Event still pending after service, LF interrupt bit cleared | HF only | Failed, effect observed |

Five snapshots bind raw monitor spans to the firmware's IRQ samples.
The lost-event control clears a latched model event after START while LFCLK
remains running. The mask control leaves the event latched until LFCLK STOP.
When READY, BUILD, or required evidence is missing, the recorded fault effect
is unknown.

## Run

Build the fixture with an installed Rust Cortex-M target and LLVM objcopy.
Use the firmware SHA-256 and complete UART markers from the emitted manifest.
An explicit `--fault` is required. The profile defaults to its fixed 40 ms
budget and two nominal IRQ records.

```powershell
python examples/nrf52840-clock/build.py --output '<new-fixture-directory>'
sim-runner plan --profile nrf52840-clock-v1 --fault none `
  --runtime-lock '<Renode 1.17.0 runtime-lock.json>' --runtime-sha256 '<lock digest>' `
  --firmware '<fixture firmware.bin>' --firmware-sha256 '<firmware digest>' `
  --ready-line '<manifest ready_line>' --build-line '<manifest build_line>' `
  --heartbeat-prefix '<manifest sample_prefix>' --output '<new-plan.json>'
sim-runner run --plan '<new-plan.json>' --sha256 '<plan digest>' --output-dir '<new-run>'
sim-runner inspect-report --report '<new-run/report.json>' --sha256 '<report digest>'
```

Plans bind the model, fixed script, firmware, runtime and scenario. Saved
inspection verifies adjacent originals and reproduces recorded pass or fail
assertions using only saved bytes. A complete failed regression returns
`1` from `run` and can return `0` from `inspect-report` with
`report_status=failed`.
