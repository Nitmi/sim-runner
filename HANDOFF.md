# Handoff

## 2026-12-01 — local 0.18.0 PDM buffer and END interrupt regression

The native profile stages two fixed PCM files and binds them as run artifacts.
It requires matching paused register and guarded RAM snapshots plus one guest
IRQ29 sample containing the exception vector and the END latch before and after
clear. Short MAXCNT and channel swap retain failed nominal verdicts. Absent IRQ
or mismatched BUILD leave the effect unknown. Offline inspection reads relocated
reports and checks fixture bytes as well as captured evidence and verdicts.

The initial probe firmware had a 184-byte vector table and the native planner
rejected its Reset address. Padding the table to 256 bytes preserves IRQ29 and
the shared vector check. Renode 1.17 can keep writing after setting STOPPED.
The fixed model script sets MAXCNT to zero during teardown.
The package verifier's synthetic archive gained two entries. Update both
its member inventory and its explicit member count when adding a profile.
Local native and package evidence is in D:/Code/tmp/sim-pdm-0180-20261201.

## 2026-11-30 — local 0.17.0 CLOCK start/event/IRQ regression

The new native profile binds a fixed Renode 1.17.0 CLOCK model, 40 ms virtual
schedule, fixture identity, and five paused snapshots. A mailbox lets the
guest issue both start tasks before it enables IRQ service. The shared IRQ0
handler looks at each event and its own interrupt-enable bit. The fixed LFCLK
lost-event control clears the pending event before service. The fixed LFCLK
mask control leaves the event pending through service. Both fail the native
nominal regression while preserving the observed effect.

The model updates clock state synchronously. Acceptance covers the guest
register/IRQ handshake. Startup latency, frequency, clock propagation and
physical properties are outside the modeled scenario.

Evidence is in D:/Code/tmp/sim-clock-0170-20261130. The first offline plan
rejected two IRQ samples because the UART planner default floor was three.
CLOCK now selects its own internal minimum and retains two required samples.
Native nominal, event-missing, IRQ-mask, and guest IRQ-disabled runs completed
with the expected outcomes. Saved reports replayed offline. Both Python
3.11 and 3.13 passed 701 tests. See the external receipts for the final
package and installed-run checks.

## 2026-11-20 — local0.16.0 ECB AES128 known-answer regression

Branch feat/nrf52840-ecb starts at published0.15 source1d185ec695340410def3c5620c9d486d1625d644.
The fixed nrf52840-ecb-v1 uses NIST SP800-38A F.1.1 public vectors, eight guest
START/poll transactions and16 paused32-field observations in40virtualms. Two
guarded48-byte SRAM contexts separate intended versus redirected output; monitor
faults from transaction4 repeat plaintext4 or select the valid alternate context.
Both observed effects remain failed nominal regressions. Wrong BUILD preserves
model observations but no qualified guest samples/effect. No HIL/Trace/Toolkit,
station/PATH, publication or physical device changes are in scope.

Pinned infrastructure066a7f13 ECB is synchronous and ignores the START write's
bit value. STOP/ERROR lack defined registers. Do not qualify IRQ/PPI, abort/error,
other modes/decryption, physical timing/hardware crypto, key protection, power,
side-channel resistance or cryptographic certification. Public fixture key only;
known-answer evidence is not a recommendation to use ECB for application data.
SAADC/PWM are not in this pinned model tree; SPIM AMOUNT is not updated by its
transaction path. Do not fake those capabilities to add another profile.

Evidence D:/Code/tmp/sim-ecb-0160-20261120. First real native nominal passed;
descriptor/plaintext faults and seven wrong-firmware variants plus wrong BUILD
are individually captured with no retries. Source Python3.11/3.13 each681 tests
passed; lint/format/offline lock/diff pass. Initial auxiliary lint identified one
import block and one101-char fixture line, corrected before the full checks.
An auxiliary read guessed native.py (actual matrix.py); no execution used it.
Native matrix completion, dual reproducible packages, isolated installations,
moved saved-report inspection and warm costs are recorded externally; final
receipts there supersede this pre-commit checkpoint. No native result is erased.

## 2026-11-04 — local 0.15.0 UARTE1 EasyDMA RX

Branch feat/nrf52840-uarte-dma starts at published0.14 source
7497744fa00975181441a76372b4d6fe23bc16c0. Fixed nrf52840-uarte-dma-v1
uses eight four-byte model inputs, guarded SRAM, polling guest reports and
16 paused PRE/POST snapshots with12 fields each in40 virtual ms. MAXCNT=3
and PTR+1 descriptor controls restart RX at frame index4; observed effects
remain failed nominal regressions. No TX DMA, IRQ/PPI, line/electrical,
physical DMA/timing or complete model qualification. See the profile doc.

Pinned UART source066a7f13 latches PTR/clears AMOUNT at STARTRX and writes
incoming model bytes to SRAM. Do not substitute unsupported SPI AMOUNT or
TX completion semantics, and do not describe WriteChar as physical UART.
The guard detects the modeled overwrite; it is not enforced memory protection.

Local evidence D:/Code/tmp/sim-uarte-dma-0150-20261104. Source nominal,
two descriptor faults, wrong pointer/length, stale buffer, wrong word order,
missing rearm, unsupported MMIO and wrong BUILD all produced expected
verdicts in10 native attempts, zero retries. All exited0 with full40 ms and
Job/process/capture-thread cleanup. Wrong BUILD retains16 observations with
no guest samples and unknown fault effect. Unmapped MMIO retains
MODEL_COVERAGE_FAILED with no assertion claims. Every result passed saved
inspection. Python3.11/3.13 each passed595 tests. The first313 wrapper imported a
stale installed wheel and stopped collection; retain that receipt, use -I
plus an explicit source path for source pytest, and reserve installed -I
checks for cold wheel qualification. The311 environment resolves current
source. No product/runtime fix or test weakening is warranted by that
wrapper error. Next qualification stages are dual reproducible packages,
isolated installation/native controls, denied-input offline replay and warm
host costs. Final receipts in that evidence directory supersede this source
checkpoint. No publication or HIL/Trace/Toolkit edits.

## 2026-11-04 — local 0.14.0 TIMER0/PPI/GPIOTE routing

Branch feat/nrf52840-ppi starts at published0.13 source6d67eb461dcd21f5fd9b17a096488cd1823d1598.
Adds fixed nrf52840-ppi-v1, TIMER0 compare0 -> channel0 TEP/FORK ->
GPIOTE OUT0 P0.11 / OUT1 P1.3; OUT2 P0.13 is a misroute sentinel. Forty
virtual ms, eight monitor-controlled timer intervals and16 PRE/POST snapshots
with14 registers each. Guest pins and model endpoints/events/config/IN/OUT
must agree. CHENCLR and fork-misroute effects remain failed nominal regressions.
No HIL/Trace/Toolkit/station/PATH changes or publication are included.

Audit fixed infrastructure066a7f13: PPI queues tasks in
ExecuteInNearestSyncedState; upstreamissue1016 describes delayed triggering.
Never claim event alignment, precise timing or broad PPI qualification. Timer
SHORTS/BITMODE are not implemented in the selected register definitions; the
fixed monitor explicitly STOP/CLEAR/STARTs intervals instead. First PPI write
lazily subscribes fixed channels to TIMER0/RTC/RADIO; map inactive RTC0/RADIO
providers so initialization succeeds without hiding errors. Fixed channels stay
disabled, RTC stays stopped, radio has no medium. This is not radio coverage.
GPIOTE task output changes do not update CONFIG.OUTINIT in this model; the
register oracle uses fixed task configurations and separately observes GPIO.

Evidence D:/Code/tmp/sim-ppi-0140-20261104: source nominal, two faults,
wrong EEP/TEP, missing fork, disabled channel, wrong polarity, unmapped write
and wrong BUILD all produced expected verdicts, ten native attempts, no retries.
All completed with exit0, full virtual budget and Job/thread cleanup. Unmapped
write is MODEL_COVERAGE_FAILED with no assertion claims. Wrong BUILD retains
16 observations but no guest samples and unknown fault effect. Exact logs,
snapshot spans, raw UART and hashes are retained. Fixture builds bind compiler,
all three LF source files and variant; binaries live outside Git.

Final Python3.11/3.13 each passed548 tests; Ruff/format and offline lock check
passed. Earlier host errors are preserved: one101-character CLI help line;
the harness assumed313 had Ruff (use existing311 Ruff instead); the independent
synthetic release inventory literals needed43/42 after two new package files.
Original partial test results were547 passed, then547 passed/1 failed before
the inventory literal correction. No backend attempt failed unexpectedly.
Next stages after this source commit: dual reproducible packages, isolated
installations/native controls, write/process/network-denied moved evidence
inspection and measured host costs. Preserve original receipts and use fresh labels.

The first dual builds at224eeff were reproducible, but cold311 stopped before
any native launch because package_smoke.py retained the previous36-file literal.
Its expected runtime inventory is now38 (24 modules +14 assets), matching the
independent release verifier/test inventory. Keep old dist/candidate/cold logs;
rebuild both packages from the corrected commit and use fresh v2 install roots.
No simulator runtime behavior changed in this packaging correction.

## 2026-11-03 — local 0.13.0 GPIOTE development

Branch feat/nrf52840-gpiote starts at published 0.12 source
d42d0f2f9a6c3cabe772b0cc5bc5ef411e7f0a5e. Adds only the fixed
nrf52840-gpiote-v1 input profile: channels 0/1/2 on P0.11 rising, P0.12 falling,
P1.3 toggle, seven nominal IRQs and 18 PRE/POST model snapshots in 40 virtual ms.
Faults mask channel 2 or change its polarity to falling. Keep observed fault
effects separate from the failed nominal regression. Do not route the new
schemas through old EGU/RTC evidence consumers. No HIL/Trace/Toolkit changes or
publication are included in this task.

Audit Renode 1.17 infrastructure 066a7f13: CONFIG.OUTINIT reads current channel
state, not its initial write value; EventPending is assigned on matching pin
changes rather than unconditionally latched. GPIO initial pin 12 high is set
before guest initialization. Restrict claims to the audited input/IRQ subset;
TASKS_OUT/SET/CLR, PORT/SENSE/LATCH/DETECTMODE, PPI and physical timing are excluded.

Local evidence root D:/Code/tmp/sim-gpiote-0130-20261103. The first full Python
3.11 test pass reached 506 passed / 3 failed because the copied saved-report test
lacked import json. That test harness import is fixed; original failure logs
remain, with subsequent checks assigned fresh labels. No native run had been
made at that checkpoint. Final Python3.11/3.13 each passed509 tests after the
six Ruff findings were corrected (long lines, explicit strict zip and explicit
loop snapshot parameters). Source native normal, two faults, five bad firmware
variants and wrong BUILD all produced the expected verdicts, nine attempts,
no retries and complete Job/thread cleanup. Wrong BUILD retains18 model
snapshots but no guest samples and unknown fault effect. Newline normalization
found zero CRLF files before any fixture build. Next: commit, reproducible
packages, two isolated installations/native controls, moved-report audit and
cost measurement. Never relabel captures made from old source bytes.

## 2026-11-03 — EGU joint qualification: private Renode history

The HIL/Trace0.17 dual-Python joint acceptance exposed concurrent Renode1.17
AntShell writes to the real Windows Roaming/renode/history. Child APPDATA and
RENODE_CI_MODE did not isolate this file: ShellProvider reads general/history-path
from the selected INI; Windows known-folder resolution bypasses the environment.
Keep the failed RTC report (BACKEND_FAILED, complete Job cleanup, next case not
run) in D:/Code/tmp/hil-trace-egu-0170-20261103/egu-311. Do not relabel it.

run.py now binds that documented source key to each unique output directory's
host/renode-history file via an absolute INI value. All Renode profiles share this launch path. No backend error is
suppressed and no retry/fallback is added. Tests parse the actual INI with spaces
and Unicode paths; fresh installed parallel qualification is recorded with the
HIL/Trace receipts. The previous0.12 candidate and sealed native evidence remain
immutable; create a new source-bound candidate for this unpublished version.
The first dual-Python check correctly caught25 legacy inspectors requiring an
empty INI. Saved inspection now accepts only the historical empty bytes or the
exact new fixed bytes; a rehashed arbitrary path is rejected. These failed
development checks remain preserved; they did not launch Renode.
The first installed parallel control showed Renode changes cwd to its install
directory: a relative history path wrote one extra host/renode-history file
there, triggering native INPUT_CHANGED and fail-stop. Preserve both failed
reports and move only that proven generated extra file into acceptance evidence
to restore the pinned inventory. Use absolute per-run paths; saved inspection
derives the expected bytes from the recorded original path using pure path
objects, never by reopening it. Requalify new candidates, not failed output dirs.
Source: renode-infrastructure066a7f13,
src/Emulator/Extensions/UserInterface/ShellProvider.cs (HistorySavePath).

## 2026-11-03 — local 0.12.0 EGU0 task/event/IRQ profile

Branch `feat/nrf52840-egu`, based on published 0.11.0 source
`7563db376699b6393788a3d1ad4d6e0cbcb1482e`. Adds a fixed Renode 1.17
EGU0 monitor-task/guest-ISR regression: channels 0/3/15, disabled channel-1
sentinel, nine stimuli and eighteen paused pre/post snapshots in 40 virtual ms.
The two faults mask channel 3 or misroute one task to channel 1. Observed fault
effects always retain failed nominal verdicts. See `docs/nrf52840-egu.md` for
the exact source, protocol, schedule, negative fixtures and excluded coverage.
No PPI, guest producer, physical timing or all-channel qualification is implied.
New EGU schemas need separate HIL/Trace integration. No public writes or changes
to Toolkit, active plugin, workstation choices or persistent PATH are in scope.

Python 3.11/3.13 each pass 456 tests, with no skips; Ruff/format/offline lock/diff
checks pass. Nine native source cases finish with expected verdicts and complete
cleanup: nominal, two observed faults, five bad fixtures and wrong BUILD.
Build/cold-install/movable-evidence/performance receipts are outside Git in
`D:/Code/tmp/sim-egu-0120-20261103`; use its final completed/sealed receipts for
those stages rather than treating this source note as a later-stage result.

Pitfalls:

- The source-audit scaffold initially read UTF-8 Chinese reports with Windows'
  default GBK decoder. Use explicit UTF-8. A controller launched with `-I`
  could not import its neighboring `work.py`; invoke that local controller with
  `-B`, while keeping actual tests/CLI/cold-installed commands isolated by `-I`.
  These wrapper failures occurred before emulator execution; evidence retained.
- The first unit suite passed all new EGU tests but failed the old release
  member-count assertion. Inventory is now 34 package payload files (22 modules,
  12 assets), 39 wheel members. The first lint caught import order and an overlong
  CLI message; both are fixed. Final full suites and checks pass.
- Marker inventory includes unterminated extra markers; do not silently ignore
  a partial appended snapshot/fault marker. Unit controls cover this case.
- GitHub content API base64 may wrap lines: decode the full content once before
  archiving source. Renode 1.17 has EGU but not audited SAADC/PWM models; PPI is
  deliberately absent, not replaced by a stub or newer-master implementation.
- One read tried a still-running command's stdout before capture completed;
  no file existed yet. Read the finalized receipt instead. No emulator retry.
- Source-bound build correctly refused CRLF working bytes that Git normalized
  to LF. Preserve the rejected build and original files, mechanically normalize
  tracked text to `.gitattributes` LF, and verify each result equals the committed
  blob. Rebuild the nominal fixture from those final bytes and qualify it plus
  both cold-installed native controls separately. Earlier nine source attempts
  used behavior-identical pre-normalization fixture bytes; retain their actual
  source/compiler/variant hashes rather than relabeling them as final builds.
- Python 3.13's first cold native control exposed asynchronous lifecycle INFO
  interleaving between Console.WriteLine snapshot fields. Its failed report is
  immutable history, not silently reclassified. The parser now retains and
  hashes bounded exact paused/resumed INFO lines between fields; warnings,
  unrelated INFO, excess lines and missing values still fail. Tests cover every
  field position and rejection cases. Build a new commit/candidate and perform
  fresh cold qualification; do not overwrite the failed environment/attempt.

## 2026-10-30 — local 0.11.0 RTC0 compare profile

Branch `feat/nrf52840-rtc`, based on published 0.10.0 source
`a6f960e8ec1e9f20918b7e6c347b6561ed25adf7`. Adds fixed Renode 1.17 RTC0
PRESCALER=31/CC0 IRQ/event-clear regression and RTC-stop/interrupt-mask controls.
See `docs/nrf52840-rtc.md` for audited source, protocol and exclusions. No LFCLK,
overflow/wrap, TICK/PPI, low-power or physical timing qualification. New distinct
RTC schemas require future HIL/Trace integration; published Toolkit 0.38.0 and
workstation choices are not changed. This development task has no public writes.

Python 3.11/3.13 each pass 411 tests; Ruff/format/offline lock/diff checks pass.
Nine actual native cases (normal, two faults, five bad firmware variants and
wrong BUILD) finish once with complete cleanup. Both fault effects are observed
and remain failed nominal regressions. Build/cold-install/independent offline
qualification receipts belong in `D:/Code/tmp/sim-rtc-0110-20261030`; consult the
final receipt before treating those later stages as complete.

Pitfalls:

- The initial test wrapper embedded a Windows JUnit path in a Python string;
  backslash escapes corrupted it and JUnit writeout failed after test execution.
  Pass the path as a separate argv item. Raw failure is retained; both final
  full test runs succeeded. No emulator attempt was repeated for that error.
- Broad plan/runtime searches truncate output. Search specific sections or
  known roots. A read guessed `ci_package_smoke.py`/`qualify.py`; neither exists.
  The actual installed smoke is `scripts/package_smoke.py`. Use rg --files first.
- RTC uses its fixed model divider, not CLOCK/LFCLK startup or measured time.
  Do not access TRIGOVRFLW/overflow tags or import newer master semantics.
- Runtime package inventory adds rtc.py and its model: 32 package files,
  37 wheel members. Keep source imports and old installed versions distinct.

## 2026-10-30 — local 0.10.0 watchdog profile

Branch `feat/nrf52840-watchdog`, based on published 0.9.0
`dfb32653d44c40e6b43afa63bed2ed138cf416e6`. Adds a fixed Renode 1.17 running-state
dual-RR watchdog profile with timer-stop and model-disable controls. See
`docs/nrf52840-watchdog.md` for exact audited source, protocol and limitations.
The distinct watchdog schemas need subsequent HIL/Trace integration. No remote
writes, tags, releases, Toolkit/plugin/station/lock/PATH changes are in scope.

Python 3.11/3.13 each pass 374 source tests; Ruff check/format, offline lock and
diff checks pass. Final native nominal, two faults, wrong magic, missing RR1,
never started, unmapped access and wrong BUILD are captured without retries.
The two faults retain failed nominal verdicts and observed effects. Local
package, cold-install and performance results are recorded outside Git in
`D:/Code/tmp/sim-watchdog-0100-20261030`; use its final receipt for completion.

Pitfalls and limits:

- Renode's monitor warns on a machine reset if its reset macro is absent. The
  exploratory timer-stop run preserved the real reboot but correctly failed
  MODEL_COVERAGE_FAILED. Audit Monitor.ResetMachine and install a fixed macro
  that only emits a callback marker; never filter/allowlist the warning, reload
  firmware or request an extra reset. Preserve the original failed attempt.
- WDT CONFIG sleep/halt is tagged only in 1.17. Do not access it or imply low
  power qualification. This profile excludes timeout IRQ/two-cycle behavior.
- Reload writes can set Value=1024 even when the model is disabled. Check
  RUNSTATUS independently in both guest and paused model evidence.
- The raw Rust reset entry has no BSS runtime initialization. Explicitly reset
  sequence on every boot; do not infer clearing/retention of other RAM.
- Runtime payload inventory grows from 28 to 30 files (35 wheel members).
  Source tests explicitly select this checkout; old dev venvs contain copies of
  earlier versions. Cold tests must assert installed import paths.
- A multi-file apply_patch with one bad uv.lock context is atomic here: no
  earlier edits applied. Resolve root package name embedded-sim-runner, not the
  CLI name. Two exploratory relative reads used the workspace cwd by mistake;
  no processes or writes resulted. Use absolute paths for cross-repo reads.

Fixed reset callbacks and raw spans prove model consistency, not physical reset
or authenticity. Keep the first failed capture separate from final qualified
captures. Measure host startup/inventory cost separately from 82 virtual ms;
the Job memory cap is not measured RSS or real-time performance.

## 2026-10-30 — local 0.9.0 SPI sensor profile

Branch: `feat/nrf52840-spi-sensor`, based on published 0.8.0 source
`7f542e0a8b4423b08b7ee0729102d261bb36e2a8`. User chose peripheral/fault expansion.
Adds an independent fixed legacy SPI0/LM74 profile, signed Q4 Rust fixture,
frozen-temperature and model-byte frame-slip controls. See
`docs/nrf52840-spi-sensor.md` for the exact 1.17 Infrastructure revision, protocol,
limits and commands. No remote writes, tags, releases, HIL/Trace/Toolkit edits,
plugin activation or workstation/runtime-lock switches are authorized here.

Source qualification: both Python 3.11/3.13 pass 339 tests; Ruff check/format
pass. Native nominal, two model faults, unsigned/stale/swapped/fraction-truncated
firmware, unmapped access and wrong BUILD were each captured once with complete
cleanup. Faults remain failed nominal regressions with observed effects. Package
and cold-install evidence belongs outside Git at
`D:/Code/tmp/sim-spi-090-20261030`; consult its final receipt for completion.

Pitfalls:

- Fixed 1.17 SPI chooses legacy/EasyDMA at construction, unlike newer master.
  It has no PSEL/FREQUENCY/CONFIG or CS routing, and does not call the sensor's
  `FinishTransmission`. LM74 alternates cached high/low bytes; after a slip the
  first sample following a temperature change contains the prior cached low
  byte. The independent literal test oracle must include those transition words.
- The slip is one fixed monitor `Transmit(0)`, not an electrical fault. Its
  marker/return alone is insufficient; model snapshots and guest words must
  establish effect separately from the nominal failure verdict.
- The initial native matrix helper expected a nonexistent BACKEND_DIAGNOSTIC
  code for unmapped MMIO; the real, correct code is MODEL_COVERAGE_FAILED. Only
  this host assertion was corrected; completed native outputs were preserved
  and no emulator case was replayed to hide the wrapper failure.
- Fixture source is directly `examples/.../main.rs`, not `src/main.rs`.
  Broad combined reads may truncate tool output; use bounded source regions.
  Updating wheel inventories adds one module and one model asset: 28 runtime
  payload files, 33 wheel members. Never confuse source or old installed imports.

Native startup/runtime inventory costs dominate 82 virtual ms. Record host
wall time and output bytes separately; the 1 GiB Job cap is not measured RSS or
a real-time/physical SPI throughput claim. Existing saved profiles remain
separate, and new schemas require explicit future HIL/Trace integration.

## 2026-10-29 — local 0.8.0 sensor profile

Branch: `feat/nrf52840-i2c-sensor`; based on published 0.7.0 plus its documentation
commit `8415a0a`. No remote writes, tags, releases, Toolkit/plugin edits or
workstation/runtime-lock switches are part of this change.

Adds the fixed Renode 1.17.0 TWI0/TMP103 sensor profile, signed-temperature Rust
fixture and two model faults. Review `docs/nrf52840-i2c-sensor.md` for protocol,
exact upstream source revision, limits and commands. New native schemas need
explicit HIL/Trace integration in a subsequent task. Do not route them through
old UART/GPIO validators or silently fall back to synthetic evidence.

Pitfalls:

- Renode master has newer NRF52840_I2C behavior. Audit the 1.17.0 Infrastructure
  gitlink, not master. This version lacks PSEL/FREQUENCY handling; TMP103's
  pointer must be consumed before STOP. TMP108 is a stub, not a separate
  validated sensor.
- A requested fault is not observed effect. Keep complete raw model snapshots,
  guest samples and the nominal failure verdict separate. Recompute saved
  assertion-failed reports as well as passed reports; hashes alone do not
  establish semantic consistency or authenticity.
- The reused Python 3.13 development venv contains an older copied sim-runner.
  Source tests must insert this checkout's `src` explicitly under `-I`, and cold
  installation must confirm installed import paths. Do not mistake old package
  tests for current source validation.
- Run Ruff formatting before checking E501 on newly authored files. Keep every
  attempt's raw output; formatting failures are development findings, not
  emulator or hardware failures.
- Host startup/inventory hashing dominates this 82 ms virtual scenario. Record
  actual wall time and memory/output cost; it is not real-time performance or
  an I2C/thermal timing measurement.
- Update `uv.lock`, release/test inventories and the independent package-smoke
  file count when adding modules/assets. The first development test run caught
  a stale expected count and a typo in a negative CLI test's GPIO profile name;
  both were corrected before cold installation.

Evidence is outside Git under `D:/Code/tmp/sim-sensor-080-20261029`. Published
Toolkit 0.35.0 and its selected component/environment locks remain unchanged.
