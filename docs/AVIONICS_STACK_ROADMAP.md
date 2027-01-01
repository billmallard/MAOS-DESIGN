# MAOS Avionics Stack Roadmap

**Status:** Draft v0.1 (2026-06-27). Concept/integration phase. *(v0.1 adds §7 Connected aircraft / ground systems and §8 Hardware-in-the-loop / digital twin.)*
**Subsystem:** AVIONICS (AVI) — not yet represented in `REQUIREMENTS_INDEX_V0.md`; this roadmap seeds it.
**Owner:** display + sensing + navigation integration across the MakerPlane software repos and COTS boxes.

## Safety Notice

Experimental Amateur-Built category. Nothing here is certified, and no claim of airworthiness, certification, or compliance is made. The open-source stack implements its functions — navigation included — in full, to the applicable performance standards (DO-229 lateral behaviour for the navigator, see §9.1); where a builder's installation needs a function to originate in certified equipment (IFR navigation under AIM 1-1-17, ADS-B Out position source, Mode S transponder), certified COTS equipment such as the GNX-375 plugs into the same bus as a selectable source. What an installation may claim is decided at installation, by the builder, against the rules that apply to that aircraft; it is not a limit the software imposes on itself. (Revised 2026-09-08 — Bill: the earlier "advisory / supplemental" framing was too restrictive; see `makerplane/CAPABILITIES.md`, CAP-211/212/213 note.)

---

## 1. Purpose & scope

Define how the open-source avionics components and the COTS equipment combine into a coherent panel, and sequence the remaining work. In scope: flight/engine display, sensor sourcing, traffic/weather, navigation integration, and the interfaces between them. Out of scope: the certified boxes' internals, and aircraft-level structures/propulsion (owned by the other MAOS-* repos).

## 2. Architecture — the FIX bus is the interface contract

The stack is **source-pluggable around a single normalized data bus**. `fix-gateway` owns the bus (the **FIX database**): every datum is a named key with units, range, timeout, and quality flags. Sensors/sources are plugins that publish keys; the display subscribes. This is the avionics-side analogue of the design repo's ICD philosophy — **freeze the FIX key contract (units, sign conventions, rates, timeout semantics), then implement sources and display independently.**

```
   SOURCES (plugins)                 fix-gateway (FIX bus)            CONSUMERS
   ────────────────────              ────────────────────            ──────────────
   Stratux  ─ GPS, ADS-B in, AHRS ┐
   OnSpeed  ─ AOA, pitot-static,  │   normalized keys:               pyEfis  ─ PFD / EMS /
              AHRS, (ONSPEED ser.) ├─▶ LAT LONG GS TRACK ALT IAS  ─▶          SVS / MFD (display)
   GNX-375  ─ IFR GPS nav, ADS-B  │   AOA PITCH ROLL ALAT VS HEAD          + audio (OnSpeed tones)
              Out, transponder    │   COURSE CDI GSI  TFC*… (traffic)
   Magnetometer ─ mag heading  ───┤   + quality flags + source select
   X-Plane (HIL) ─ all of the above   + compute plugins (e.g. wind)
   CAN-FIX  ─ engine/EMS        ───┘
```

**Consequences that drive the roadmap:**
- **Redundancy & selection are first-class.** Attitude can come from Stratux *and* OnSpeed; position from Stratux GPS *and* the GNX. The gateway is where sources are selected/fused — design for it. **The same selection axis admits a *simulated* source** (X-Plane in place of real sensors), which is the basis of the hardware-in-the-loop capability (§8).
- **The bus is great for scalars, weak for dynamic lists.** Traffic targets and route legs are variable-length; their FIX representation is an explicit open interface decision (see §9, §10).
- **The key DB is the single normalized model of aircraft state.** Beyond the display, that one model is what the maintenance port reads, the recorder logs, and the ground link uploads (§7).
- **Every navigation function has an open-stack implementation and, where one exists, a certified alternative on the same bus.** pyEfis owns presentation and the pilot-facing cues (SVS, AOA, OnSpeed tones); fix-gateway owns the navigation engine (`flightplan` plugin: leg guidance, sequencing, Direct-To, DO-229 CDI scaling through the approach phase) and the source selection that lets a certified navigator (the GNX-375, as an `EXT*` source under `GPSSRC`) stand in for it. Which source an installation *relies on* for a given operation is the builder's call at installation, not a boundary drawn in the software.

## 3. Component inventory

| Component | Role | Repo / source | Lang | Status |
|-----------|------|---------------|------|--------|
| **pyEfis** | Display: PFD, EMS, SVS; MFD to come | `makerplane/pyEfis` (fork `billmallard`) | PyQt6 | Active; SVS upstream PR #274 (CI green); MFD milestone open (#48–#56) |
| **fix-gateway** | The FIX bus + source plugins + recorder | `makerplane/fix-gateway` | Python | Active; plugins: `stratux`, `garmin_gnx375`, `xplane`, `compute`, `data_recorder`/`data_playback` |
| **OnSpeed-Gen2** | AOA + pitot-static + AHRS computer | `onspeed/OnSpeed-Gen2` | C++/Arduino | Flying; emits 10 Hz `ONSPEED` serial; FIX bridge TODO |
| **Stratux** | GPS, ADS-B In (traffic/weather), AHRS | companion HW + `stratux` plugin | — | GPS+AHRS decoded; runs over wired Ethernet to a lane's gateway; traffic/weather decode TODO |
| **GNX-375** | Certified IFR GPS nav, ADS-B Out, Mode S transponder | COTS (Garmin) | — | Wired NMEA nav works; Connext (attitude/traffic) blocked (heartbeat only) |
| **MGL V16** | Com radio | COTS + pyEfis Radio screen | — | Control UI in progress (WIP) |
| **Magnetometer** | Magnetic heading | MAOS project ("Smart Puck", CAN-FIX) | — | **Not started / the gap** |
| **X-Plane** | Flight sim / digital twin (HIL source + control sink) | Laminar + `xplane` plugin / PR #203 | — | Plugin exists; iron-bird HIL setup TODO (§8) |
| **pyAvMap** | Raster moving-map engine | `makerplane/pyAvMap` | PyQt5 | To be folded into pyEfis MFD map instrument (#50) |
| **makerplane-data** | Navdata/terrain currency + (future) telemetry backend | `navdata.aerocommons.org` / Cloudflare | — | Live (signed packs, R2, on-device updater); push/fleet layer TODO (§7) |

## 4. Data-source map

Where each primary datum comes from in the current stack:

| Flight datum (FIX keys) | Source(s) | Status |
|-------------------------|-----------|--------|
| Position — `LAT` `LONG` `GS` `TRACK`, GPS alt | Stratux GPS (+ GNX SBAS, IFR-grade) | ✓ available |
| Pitot-static — `IAS`, pressure `ALT` | OnSpeed | ✓ computed; FIX bridge TODO |
| Angle of attack — `AOA`, %lift | OnSpeed | ✓ computed; FIX bridge TODO |
| Attitude — `PITCH` `ROLL` `ALAT` `ROT`, `VS` | Stratux AHRS **and** OnSpeed AHRS | ✓ (redundant) |
| **Magnetic heading — `HEAD`** | — | ✗ **gap** (magnetometer project) |
| ADS-B traffic — `TFC*` | Stratux | ✓ at HW; decode + FIX model + render TODO |
| Weather (FIS-B) | Stratux | ✓ at HW; decode + render TODO |
| Nav — `COURSE` `CDI` `GSI`, flight plan, approaches | fix-gateway `flightplan` engine (internal, lateral to DO-229 incl. LNAV approach scaling; pyEfis #181) **and** GNX-375 (certified, `EXT*`), selected by `GPSSRC` | Engine specified 2026-09-07/08, not built; GNX wired NMEA ✓; GPSS/Connext in progress |
| Engine — EMS keys | CAN-FIX sensors | ✓ (pyEfis EMS screens) |
| Baro setting, dimmer, units | pyEfis control head | ✓ |
| *(any of the above, SIM)* | X-Plane via `xplane` plugin | HIL — source-selected (§8) |

GPS provides ground **track**, never magnetic **heading** — hence the magnetometer is the last *primary-instrument* gap.

## 5. Roadmap (phased)

Sequencing favors completing primary sensing before situational-awareness features, and integrating certified boxes before attempting any nav augmentation.

**Phase 0 — Display foundation (in hand, closing out)**
- pyEfis PFD/EMS/SVS; land SVS upstream (PR #274); fix-gateway X-Plane feed (PR #203).

**Phase 1 — Complete primary sensing**
- **Magnetometer → `HEAD`.** Build the sensor; compute **tilt-compensated heading** using the pitch/roll already on the bus (Stratux/OnSpeed AHRS) + hard/soft-iron calibration ("compass swing") + magnetic variation. Implementation as the **CAN-FIX "Smart Puck"** (ESP32/Teensy + MCP2515 + `CAN-FIX-ArduinoLib`, publishing param 389) with the gateway orchestrating calibration over the CAN-FIX Node-Config channel. *Pre-check:* whether the Stratux/OnSpeed IMU is 9-DOF (mag present) before committing to a separate unit.
- **OnSpeed → FIX bridge.** A `fix-gateway` plugin parsing the `ONSPEED` serial sentence (10 Hz, fixed-width ASCII + checksum) → publish `AOA`/`IAS`/`ALT`/`PITCH`/`ROLL`/`ALAT`/`VS`. Pairs with a new pyEfis **AOA / %-lift instrument** (none today).
- Establish **air-data / AHRS source-selection** policy in the gateway (which source wins; degraded behavior when one drops).

**Phase 2 — Situational-awareness MFD** (GitHub milestone "Multi Function Display", pyEfis #48–#56)
- `map` instrument (2D top-down surface, #49); vector layers reusing SVS data (#51); raster chart layer porting pyAvMap (#50); airspace (#55).
- **Dynamic-list FIX model** (#52) — the interface decision that gates traffic + route.
- **Traffic** (#53): extend `stratux` GDL90 decode (0x14 Traffic Reports; also the GNX ADS-B source) → FIX model → render. **Weather** (FIS-B) decode + render.
- Chart/nav-data currency via makerplane-data (#56).

**Phase 3 — COTS radio & transponder integration**
- **Radio:** finish MGL V16 control head in the pyEfis Radio screen (freq/active-standby/volume).
- **Transponder:** the GNX-375 *is* the Mode S / ADS-B-Out transponder — add a control-head path (squawk / IDENT / mode) over its serial/control interface. New hardware not required.

**Phase 4 — Navigator: the internal engine and the certified external source**
- Build the **internal navigator** in fix-gateway (`flightplan` plugin, epic pyEfis #181): route entry and storage, leg guidance, fly-by sequencing, Direct-To, the full DO-229 lateral CDI behaviour (en-route, terminal, LNAV approach ramp, no automatic sequencing past the MAP, pilot-activated missed approach) and an integrity gate on what the position source reports. Vertical approach guidance (LP, LPV, LNAV/VNAV, LNAV+V) is in scope too (revised 2026-11-14, Bill; the earlier line said it "waits on a FAS data block and a Beta-3 sensor"). When an approach is activated, the engine selects the best service level the selected position source supports, gated against the procedure's own alert limits (HAL/VAL). Once the approach is active it keeps that level: if integrity falls short it raises a vertical flag, and nothing switches to LNAV on its own; the pilot may still elect LNAV minima (revised 2026-12-15, Bill, on AER-7987 and fix-gateway #276; the earlier line said it "downgrades to LNAV with an annunciation when the source falls short"). This follows the AIM (effective 2026-07-09, 1-1-18.d.2 NOTE): receivers "do not 'fail down' to lower levels of service once the approach has been activated." The hardware ceiling belongs to the sensor, not to the software. A Beta-1 sensor gets LNAV because of what it reports, and a sim source that reports a perfect fix flies LPV. LP/LPV fly the FAS data block, which the free CIFP already carries (`PP` records, 4,906 in the 2605 cycle) and the procedures pack must add. Service level and vertical deviation are engine state, published by the engine alone (section 9). Their keys are ratified in section 9.1 before code. Any later restriction, for compliance or anything else, is a capability an installation can switch off, not a missing feature. Brief: `makerplane/briefs/flight_plan_plan.md` section 3.3, "Vertical"; backlog VNAV1-VNAV4.
- Integrate the **GNX-375 as an external navigator source** (`EXTCRS`/`EXTCDI`/`EXTTF`), interchangeable with the internal engine through `GPSSRC`, so the two can be compared on the bench and the builder can select either in the aircraft. Which one an installation relies on for IFR is the builder's question at installation (AIM 1-1-17, AC 90-105A), recorded in `makerplane/CAPABILITIES.md`; the software does not pre-decide it. (Revised 2026-09-08; the earlier "do not build a DIY IFR navigator" line is withdrawn.)
- Complete the GNX bridge: wired **NMEA "Aviation Output"** (position/track/GS/CDI/course) ✓; **ARINC-429 GPSS** for autopilot steering; **Connext/Bluetooth** for attitude/traffic *if* it can be unblocked (currently heartbeat-only — see §10). Mitigation if Connext stays closed: attitude from Stratux/OnSpeed, traffic from Stratux.

**Phase 5 — Vehicle systems integration** *(as those subsystems mature)*
- Environmental control (cabin thermal + pressurization), electric propulsion, ICE/generator, and HV battery management onto the same bus — full treatment in §6.

**Phase 6 — Connected aircraft / ground systems** *(ground-side; gated by the flight stack being self-contained first)*
- No dedicated hub: each display box runs its own gateway and is one lane (CERT13), and the ground-side jobs below run on the lanes (Bill, 2026-12-27, AER-9091). **Maintenance port**, ground-only: with one lane, Ethernet on port B; with two lanes, port B carries the lane-to-lane link, so wifi; **unified flight-data logging** over the FIX key DB; **shore-link telemetry** (push) on the makerplane-data backend; fleet analytics / trend & exceedance alerts / audit; signed ground-only OTA. Full treatment + safety guardrails in §7.

**Cross-cutting — Hardware-in-the-loop / digital twin (iron bird)**
- Not a phase but a **verification capability used throughout**: source-select X-Plane in place of real sensors so the real cockpit hardware "flies" the sim. Stand it up early (the `xplane` plugin exists) and use it to verify each phase on the bench before flight. Full treatment + safety interlocks in §8.

**Longer horizon**
- GI-275-style autopilot commander (heading bug / alt preselect / GPSS) on experimental-category aircraft only.
- Vector MFD on SVS data (alternative to raster); data-manager maturation.

## 6. Vehicle systems integration (ECS, propulsion, battery)

The same source-pluggable model extends to the aircraft's non-flight systems — environmental control (cabin thermal + pressurization), electric propulsion (motor/inverter), the ICE/turbine generator, and high-voltage battery management (BMS). These are later phases (gated by subsystem maturity), but they require **no new avionics architecture**: each is another CAN-FIX source publishing normalized FIX keys, displayed by the existing widget set.

**Integration path — identical to engine EMS today:**

```
ECS / Motor+Inverter / BMS / ICE controllers ─CAN-FIX─▶ fix-gateway plugin ─▶ FIX keys ─▶ pyEfis (gauges/screens + mode commands)
```

The MAOS-ECS, MAOS-MOTOR, and MAOS-ICE requirements already specify **normalized telemetry interfaces** (units, update rates, fault flags, commanded-vs-measured mode state — e.g. ECS-IF-004, MOT-IF-004, ICE-IF-005). Those map directly onto FIX keys, so the interface contract is partly pre-specified.

**Reuses (no new framework):**
- Arc / bar / numeric / ganged gauges with green/yellow/red bands + annunciation, pointed at new keys: cabin ΔP and temps, HV bus voltage/current, battery SOC/temp/cell health, motor & inverter temperatures, generator output. pyEfis already displays `VOLT`/`CURRNT`.
- New **screen layouts** via the screenbuilder — an **ECS page** and a **power/energy page** for the series hybrid.
- **Mode commanding** via the existing button/condition/action model + FIX command keys (ECS off/thermal/pressurization; motor generator-vs-propulsor; etc.), the same way the autopilot buttons command modes.

**New display work this actually drives:**
- A **power/energy synoptic** (ICE→generator→battery→motor power-flow, SOC, derate state) — richer than a traditional EMS strip.
- A formal **Crew Alerting System (CAS)** — a prioritized warning/caution/advisory area. A pressurized HV-hybrid has far more abnormal conditions (HV/bus faults, battery thermal limits, pressurization loss) than per-gauge coloring serves well. This is the principal new display feature these systems push pyEfis toward.

**Hard boundary (safety):** pyEfis is **advisory display + HMI, not a controller.** Control loops, state machines, and *protection* remain in the subsystem controllers — consistent with the MAOS-DESIGN governance that subsystem repos own firmware, deterministic transitions, and fault handling. For the two life-/energy-safety items — **cabin pressurization** and the **HV battery** — primary protection must never depend on the advisory display; pyEfis annunciates and commands modes only.

**Practical flags:** motor + multi-cell battery telemetry is higher channel-count and rate than piston EMS — budget the CAN-FIX/FIX bus load; and these extend the same FIX key contract (§9) that should be frozen first.

## 7. Connected aircraft & ground systems

The FIX key database is the single normalized model of aircraft state. Three ground-side capabilities ride on that one model without new flight architecture: a **maintenance port**, a **unified logger**, and a **shore link** to the cloud.

**Transport split (validated).** The stack mixes transports natively at the gateway: the Stratux now feeds the gateway over **wired Ethernet/UDP** (rock-solid: ~31 pkt/s, 0 dropouts vs. the WiFi link's multi-second blackouts), while distributed sensors/actuators stay on **CAN-FIX** (power-on-connector, deterministic priority, cheap nodes, linear bus). Ethernet for computer-class + high-bandwidth nodes (displays, ADS-B/traffic/weather, maps, updates); CAN-FIX for distributed sensing/control. The gateway bridges the two domains. Use ruggedized Ethernet (e.g. M12 X-coded) for the panel/backbone runs.

**No dedicated hub** (Bill, 2026-12-27, AER-9091). Each display box runs its own gateway and is one lane (CERT13); the recorder and the ground link run on the lanes. The headless hub Pi this section used to specify is retired, and its jobs moved: the CAN-FIX↔Ethernet bridge into each display box's gateway; the recorder into each lane's gateway (`data_recorder` runs there already); the ground link and maintenance port onto port B, ground-only, with AVI-CON-2 and AVI-CON-4 unchanged and read-only in flight. With two lanes port B carries the lane-to-lane link, so maintenance is wifi on the ground. On a day-VFR panel the hub added a box, a feed and one cable carrying all flight data for nothing; with two lanes it was the common cause the lanes exist to remove. Reasoning and the cable plan: `docs/BOX1_BOXES_AND_CABLES.md` section 6.

**Unified logging.** `fix-gateway` already ships `data_recorder`/`data_playback`. Every key — from CAN-FIX *or* IP sources — is recordable and replayable, giving one log of the entire aircraft (not per-device logs). Replay doubles as a ground-test and incident-reconstruction tool, and as the regression input for HIL (§8). Manage storage off the boot SD (USB SSD or RAM ring buffer; rotate; prune after upload).

**Maintenance port.** Ground-only, in one of two forms. With one lane, port B is a panel Ethernet jack that places a laptop on the aircraft LAN; with two lanes, port B carries the lane-to-lane link, so the laptop joins by wifi on the ground. Either way it reads the live key DB / status dashboards. Read-only by default; writes auth-gated (below).

**Shore link / fleet backend.** Extends the existing makerplane-data platform (Cloudflare Workers/D1/R2; signed packs; on-device updater with snapshot rollback and graceful offline give-up). Today the aircraft **pulls** signed config/navdata. Add the **push** direction — upload logs/health when a ground link appears — and a cloud analytics layer for trends, exceedance alerts, audit, and fleet view. Same infrastructure, inverted data flow ("shore power + shore internet"). Concept = open-source aircraft health monitoring (airline ACARS/AHM) scaled to E-AB.

**Guardrails (requirement intent — this is avionics):**
- **AVI-CON-1** — The flight-critical path (sensors → gateway → display) *shall* function fully with no laptop, no internet, and no cloud, in all flight phases. The connected layer is opportunistic and ground-side only.
- **AVI-CON-2** — The ground link *shall* be outbound-initiated only (device pulls/pushes); the aircraft *shall not* run an internet-reachable listening service. The cloud "sees" the aircraft because the aircraft sent data up.
- **AVI-CON-3** — The cloud *shall not* command flight behavior. Updates *shall* be signed, verified on-device, applied on the ground only, and rollback-capable (reuse the config-pull pattern).
- **AVI-CON-4** — Every write/config path — including the CAN-FIX Node-Config-Set channel — *shall* be authenticated and interlocked to a ground/maintenance mode.
- **AVI-CON-5** — Lane availability *shall* degrade gracefully: if one lane drops, the other lane *shall* remain sane and keep its display (Bill, 2026-12-27, AER-9091). Evaluate `rais`/`quorum` redundancy across the lanes.
- **AVI-CON-6** — Define flight-data ownership and consent for fleet telemetry (the Config-Manager account model is the identity basis).

## 8. Hardware-in-the-loop & the digital twin (iron bird)

Because every source normalizes into the FIX key DB, the gateway can **source-select real sensors vs. X-Plane on a per-key basis**, and nothing downstream (displays, and eventually actuator nodes) can tell the difference. This turns the real cockpit into an iron-bird simulator: the actual avionics software, displays, gateway, wiring, and CAN-FIX nodes run **unmodified** — only the physics and the outside world are synthetic.

**Setup.**
- **Digital twin co-evolution:** build the X-Plane aircraft model alongside the physical design (Onshape CAD → mass/geometry → flight model), refining fidelity as the airframe matures.
- **The one-window cockpit:** the aircraft has a single physical window; everything else is already screens (SVS). Put a monitor in the physical window showing X-Plane's out-the-window view; the EFIS SVS renders the same world (both real-terrain), so the synthetic and the sim views agree.
- **Feed:** the `xplane` plugin streams X-Plane state into the FIX bus (PR #203 already wires the RREF nav path).

**Fidelity levels.**
- **Open-loop:** X-Plane → FIX → displays; the pilot hand-flies the panel/sim. Verifies display, sensing presentation, procedures, failure annunciation.
- **Closed-loop (full iron bird):** real controls / CAN-FIX actuator nodes → gateway → **X-Plane** (the PR #203 FIX→X-Plane `send:` path) → sim physics → sensors back → gateway → displays. This is exactly the output that block was built for — and the reason it is *disabled for real flight* (it once reached the real engine port), which §8's interlocks make safe to use in HIL.

**Value.** Fly every approach, failure, and emergency hundreds of times in the real hardware before first flight; catch integration/UI/procedure bugs on the ground; regression-test new software builds by replaying recorded flights (§7 `data_playback`).

**Guardrails (requirement intent):**
- **AVI-HIL-1** — SIM vs. FLIGHT *shall* be an explicit, unmistakable mode, with continuous annunciation, never silent and never automatic in the air. The mode *shall* be chosen once, at gateway start: with real hardware configured it is FLIGHT unless the gateway is started with `--sim`, and SIM mode *shall never* persist across a restart, so entering it is a deliberate restart on the ground. A configuration with no real hardware is always SIM mode. No weight-on-wheels or maintenance-key interlock. *(Amended 2026-12-26 from "enterable only on the ground (e.g. weight-on-wheels / maintenance key)": Bill, 2026-12-25, judges a running sim connected in flight "almost impossible", and accepted the ground restart on AER-9019. Design: fix-gateway `doc/sim_mode.md` (SIMLOCK1).)*
- **AVI-HIL-2** — In SIM mode, simulated data *shall* be unmistakably marked and *shall never* be presented as valid for-flight data; in FLIGHT mode, simulated sources *shall* be inert. *(Met by design: sim sources are not loaded in FLIGHT mode, and in SIM mode the whole panel carries the `SIM` annunciation rather than marking keys one by one, because real and sim keys mix. SIMLOCK1.)*
- **AVI-HIL-3** — Control outputs and real actuators *shall* be isolated by mode. Engine outputs *shall not* be loaded in SIM mode, and real engine controls *shall* be physically safed during HIL. In SIM mode flight-control actuators stay live and the sim's autopilot may move them; the pilot's disconnect is the same code in both modes. (The engine rule directly addresses the PR #203 hazard where a sim send reached the real engine port.) *(Amended 2026-12-26 from "no cross-path ... real engine/actuators physically safed": Bill, 2026-12-25, "I think it's okay to have physical flight control movement in the simulation mode. I think that overlap should be expected and tolerated." The transponder's command path is held in SIM mode at run time. SIMLOCK1.)*
- **AVI-HIL-4** — Real-vs-sim selection *shall* be a gateway responsibility, an explicit axis of the source-selection decision (§9). *(Met by design: the mode is the gateway's, decided at plugin load; which source writes a key stays the one-writer rule and §9 source selection. SIMLOCK1.)*

## 9. Key interface decisions (freeze before deep implementation)

**Governing rule: displays read engine state; they never reconstruct it.**
Ruled by Bill on 2026-10-31 (G49, AER-4323). When a display needs a fact that an
engine already computes, that engine publishes it as a FIX key with exactly one
writer, and the display reads the key. The engine may be the flight-plan engine,
a gateway compute stage, or a source plugin. The display does not re-derive the
fact from other keys.

- **Why.** A reconstruction is a second implementation of the engine's logic,
  in a different repo, and it drifts. It is also usually wrong at exactly the
  edges the engine handles. G49's first version inferred "suspended at the
  missed-approach point" from `SUSP`, the active fix and position, and so
  labelled two pilot-suspend states "Fly the missed" when RESUME would only have
  un-suspended.
- **What stays in the display:** presentation, meaning layout, colour, wording,
  and which widget shows what. Anything that answers "what state is the aircraft
  or the navigator in?" is a key.
- **When the key is absent** (an older gateway), the display falls back to its
  behaviour from before the key existed, as with `CDIV` and `GSV` in §9.1. It
  never falls back to a reconstruction.
- **When no engine computes the fact yet**, add it to the engine or compute stage
  that owns the data, in fix-gateway, first. A display-side calculation is
  acceptable only as a stopgap Bill approves explicitly, with its known wrong
  cases listed and a BACKLOG item to move it.
- **Precedents:**
  - `CDIV` (2026-10-30): the course needle drew centred with no signal, because
    no validity key existed.
  - The G49 "suspended at the MAP" key (2026-10-31): Bill approved the glass and
    rejected the inference.

1. **FIX key contract** for new data: `AOA`/`%lift`, `HEAD` (true vs magnetic + magvar handling), traffic, route — define units, sign conventions, rates, timeout semantics, quality flags.
2. **Dynamic-list representation over FIX** (traffic targets, route legs): indexed key blocks vs. side channel vs. structured value. The single most important open interface item (pyEfis #52).
3. **Source-selection / fusion** for redundant inputs (two AHRS, two position sources): priority, blending, and degraded-mode behavior, owned by the gateway. **This selection axis explicitly includes real-vs-simulated (HIL, §8)** — selection, annunciation, and interlock are one mechanism.
4. **Certified-source selection:** every navigation function is implemented in the open stack; where a certified COTS source exists for the same function (the GNX-375 for IFR nav position and guidance, ADS-B Out, Mode S), it joins the bus as a selectable source with one writer per key. The software does not restrict which source an installation relies on — that is the builder's decision at installation against the rules for that aircraft (`makerplane/CAPABILITIES.md`, CAP-211/212/213 note; ruling 2026-09-08).
5. **Connectivity boundary:** what the ground link / maintenance port may read vs. write, and the authentication/interlock model for all write paths (§7).

### 9.1 Ratified keys

`fix-gateway`'s `database/*.yaml` remains the **runtime source of truth** for a
key's exact values (type, min/max, initial, timeout). This subsection is the
**design record**: the sign conventions, source-selection semantics, and
experimental/certified rationale behind each ratified block — the "why" §9
freezes, not a mirror of the DB. Add a block here when new keys are minted.

**Writers by class** — ruled 2026-11-26 (Bill; card 08ec3c22 on AER-6623,
BACKLOG ARCHG3a). The one-key-one-writer rule of §9 items 3-4 applies by class
of key. (a) A sensed or derived value has exactly one live writer. Rival sources
for it reach it only through a `select`, as `BRGn`, `CDIV` and `COURSE` do
below. (b) Seven pilot-setting keys, `ALTSEL`, `VSSEL`, `IASSEL`, `HEADBUG`,
`NAV1CRS`, `NAV2CRS` and `BARO`, may be written by the panel and by external
devices. Each external writer follows the echo rule: it writes a key only when
its own device's value has moved past its eps from the last value it agreed
with the bus, and it holds a value it was sent until its device shows it or a
settle time passes. The reference implementation is fix-gateway's X-Plane
autopilot plugin, `_sync_from_sim` and `_sync_to_sim`
(`src/fixgw/plugins/xplane/autopilot.py:460-499` at `6f9cfda`, settle time
`TARGET_SETTLE_S`). The list is closed: adding a key to it is Bill's ruling.
(c) A command channel is arbitrated by `seq` rather than held to one writer
(the `FPLCMD` note, MAOS-DESIGN#21). In every class the panel, meaning all
pyEfis modules together, counts as one writer. This paragraph mints and
changes no key.

**Quality flags at a writer handoff** -- ruled 2026-12-25 (Architecture, on
WOLD1, fix-gateway#592; the item, drafted in Bill's session 2026-12-16, gives
Architecture the ruling between its options (a), (b) and (c); Bill promoted it
2026-12-25). A writer-held flag (`old`, `bad`, `fail`, `secfail`) describes the
value its writer wrote. Before this record, a bare value write kept every flag
already on the item, whoever set it, so the AER-4450 rule (a compute output
written fresh from a stale input stays old) also stranded one writer's flag on a
key a second writer took over. MAGVAR read old for a whole X-Plane session that
way (MAGV1, fix-gateway#591, 2026-12-17), and TRACKM and the HSI track diamond
with it. MAGV1 cleared that one instance by hand
(`src/fixgw/plugins/compute.py:1308-1313` at `09a30237`); this record closes the
class in the database. Built in fix-gateway #708 (`7998420b`: `db_item._hand_over`
and `_set_flag` in `src/fixgw/database.py`, which delete that hand clear), with
the X-Plane restart check in fix-gateway #751. No key is minted, and no key's
units, scale or enumeration change.

**Frozen decisions** (each from the 2026-12-25 ruling on fix-gateway#592):
(a) **A value write from a different writer starts from clean flags.** When a
writer writes a key's value (a bare write, a tuple write or `set`), each
writer-held flag that a *different* writer set, and that writer has itself
written the key's value, is cleared first. The write then applies the flags it
carries, as today. Writers are the database's own attribution (`_writer()`,
`<plugin>:<sender>`, `database.py:66-80`), so two senders of one plugin are two
writers. This is option (a) of the item.
(b) **The same writer keeps its flags.** A writer's own `old`, `bad`, `fail` or
`secfail` holds across its own bare writes until it clears it, which keeps
AER-4450 (`tests/test_database.py:1616`, `tests/plugins/compute/test_stale_input.py`).
(c) **A flag-only writer's flag holds.** A flag set by a writer that has not
written the key's value -- an operator's `fixgwc flag` (`command.py:105-123`),
a Net-FIX `@f` sentence (`netfix/__init__.py:240-262`) -- is not cleared by
another writer's value write. It ends when a flag write clears it, as today, so
an injected failure stays injected while the source keeps writing.
(d) **Unattributed writes neither clear nor own.** Database init, the server's
ini files and `state_persist`'s restore (`_NOT_WRITERS`) are initial values, not
writers: they clear no flag and set no owner.
(e) **Out of scope, unchanged:** the item's own expiry (`_expired`), the
database's non-finite bad (`_nonfinite`, NANKEY1), `annunciate`, and arbitration
between simultaneous writers. On a key that still has two live writers at once
(`tests/arch/key_writers_baseline.yaml`, 42 keys at `09a30237`), each value now
carries its own writer's flags, so a failed source's `fail` alternates with the
other source's clean writes instead of standing over them; giving such a key one
writer, through a `select`, stays the remedy (Writers by class, (a)).

Version skew: none. The rule is inside fix-gateway's database; readers see the
same six-field tuple with the same meanings, so no repo has a release order. A
gateway from before this record keeps the trap MAGV1 worked around.

**Bearing pointers (HSI RMI)** — ratified 2026-08-04 (P5b.1/.2; fix-gateway
PR #19, pyEfis #118, makerplane-data #29). Two selectable RMI needles, each a
**bearing-TO**, degrees **magnetic**, so they register on the magnetic compass
rose (`HEAD`). All eight keys are `float`, `deg`, range `0.0–359.9` except the
two selectors.

| Key | Meaning | Writer / derivation |
|---|---|---|
| `GPSBRGT` | GPS bearing to active waypoint, **true** | `bearing` compute fn — great-circle initial bearing from `LAT`/`LONG` to `WPLAT`/`WPLON` |
| `GPSBRG` | GPS bearing to waypoint, **magnetic** | `wrap360(GPSBRGT + MAGVAR)`, mirroring the established `TRACK → TRACKM` idiom |
| `VOR1BRG` / `VOR2BRG` | VOR bearing to station, magnetic | X-Plane `nav#_bearing_deg_mag` (sim bench). On-aircraft CAN-FiX radial (canid 1228/1232) is bearing-FROM, so **radial + 180** via a `wrap360` — documented follow-on, not yet wired |
| `BRG1SRC` / `BRG2SRC` | Per-pointer source selector `0=VOR1, 1=VOR2, 2=GPS` | Pilot-set; `tol` 2000 ms; defaults pointer 1 = GPS (2), pointer 2 = VOR1 (0) |
| `BRG1` / `BRG2` | Bearing the HSI needle reads (selected source, magnetic) | A `select` per pointer routing `{VOR1BRG, VOR2BRG, GPSBRG}` per `BRGnSRC` — **exactly one writer each**, one-key-one-writer preserved (NAVSRC/COURSE precedent) |

**Frozen decisions:** (a) every bearing is magnetic and bearing-TO; GPS is made
magnetic via `MAGVAR` exactly as ground track is, so all three sources are
consistent on the rose. (b) Each pointer is independently pilot-selectable
across all three sources; `BRGn` is written only by its `select` (no source
plugin writes it directly). (c) Quality/annunciation: the display hides a needle
on heading-invalid (HSI-ANN-001) or on the pointer's own fail/old/bad quality
(HSI-FAIL-001). (d) Sources: VOR bearing originates in the tuned nav radio;
GPS bearing is the open stack's great-circle to the active waypoint — the
flight-plan engine's TO waypoint once pyEfis #181 lands (§9 item 4).

**ADF bearing (an ADF on an HSI bearing pointer)** — ratified 2026-11-27 (Bill, in
session: "Go with your recommendations, add CAP-216"; maos-workspace
`makerplane/briefs/adf_spike.md`, BACKLOG ADF0-ADF2, CAP-216). Extends the bearing
pointer block above: an ADF is one more input to the existing `BRGn` `select`. The
receiver's native output is a **relative** bearing (FAA-H-8083-15B ch. 9: "MH + RB =
MB to the station"), so the magnetic bearing is computed from `HEAD`.

| Key | Meaning | Writer / derivation |
|---|---|---|
| `ADF1FREQ` | Tuned frequency, `float`, **kHz**, `190.0–1799.5`, step 0.5 | Pilot (pyEfis) or the receiver; the receiver echoes it as the active frequency |
| `ADF1RB` | Relative bearing to the station, `float`, deg clockwise from the nose, `0.0–359.9` | The receiver plugin, **one writer**. `bad` while the receiver flags the signal invalid; `fail` in ANT and OFF |
| `ADF1MODE` | `int`, `0` OFF, `1` ANT, `2` ADF, `3` BFO | The receiver (a pilot request goes via the receiver) |
| `ADF1BRG` | ADF bearing to station, **magnetic**, `float`, `0.0–359.9` | Compute `wrap360(HEAD + ADF1RB)`; inherits `old`, `bad` and `fail` from both inputs |
| `BRG1SRC` / `BRG2SRC` | Adds **`4` = ADF1** (`3` stays reserved for GPS2); `max` rises to 4 | Existing. `ADF1BRG` is added as a `select` input, so `BRGn` keeps exactly one writer |

**Frozen decisions:** (a) units are kHz, not Hz: what the pilot reads, what NASR
carries, what the FAA texts use. The range covers ICAO Annex 10's 190–1750 kHz (AIM
1-1-2.a), not only the US band. (b) `ADF1BRG` is magnetic and bearing-TO, consistent
with every other bearing on the rose (decision (a) of the block above). (c) There is no
`ADF1IDENT` key: a receiver does not decode the Morse ident, and a decoded ident on the
glass would imply a check that never happened. The display may show an ident looked
up from the tuned frequency, marked as a lookup. (d) Which pointer an ADF drives is an
installation option (`bearing1_source`, `bearing2_source`), keeping each pointer's
fixed source (HSIBRG4); there is no third pointer. (e) A second receiver, if ever
needed, follows the same pattern as `ADF2*`, with `5` = ADF2. (f) ADF receivers carry
no flag for an erroneous bearing (AIM 1-1-2.d); `bad` covers loss of signal only, and
the pilot's aural identification stays the integrity check (pyEfis FHA NAV-6).

**Lateral guidance validity (CDI)** — ratified 2026-10-30 (Bill; BACKLOG G10
half (b), fix-gateway #20). Today the course-deviation needle is hidden only on
its own data quality (`old`/`bad`/`fail`), so a localizer that is tuned but not
received draws a **centred** needle: on-course guidance from no signal. The
glideslope already has the fix (`NAV#GSV` → `GSV`); these keys give the lateral
needle the same shape. All are `float`, range `0.0–1.0`, `1` = valid.

| Key | Meaning | Writer / derivation |
|---|---|---|
| `NAV1CDIV` / `NAV2CDIV` | Nav radio's lateral signal received and displayable | From `NAV#DH` (X-Plane `nav#_display_horizontal` on the sim bench), the same input `NAV#GSV` already uses. On-aircraft nav-radio flag source is a documented follow-on, not yet wired |
| `GPSCDIV` | GPS lateral guidance valid | **Only from a real validity signal**, named in the PR (for example the flight-plan engine's own integrity / active-leg state). No invented dataref; if no honest source exists, the GPS leg is not gated and the PR says so |
| `CDIV` | Selected-source lateral guidance valid — what the HSI reads | A `select` over `NAVSRC` (`0=NAV1, 1=NAV2, 2=GPS`) — **exactly one writer**, the `GSV` / `COURSE` precedent |

**Frozen decisions:** (a) validity is its own key, not a quality flag on `CDI`:
quality flags describe the data path, validity describes whether the radio is
receiving guidance, and the two fail independently. (b) `CDIV` is written only
by its `select`; no source plugin writes it directly. (c) Display: the HSI hides
or flags the course needle at `CDIV = 0`. An **absent** `CDIV` leaves the needle
on its own quality, exactly as an absent `GSV` does, so a device on an older
fix-gateway is unchanged. (d) Additive only: the existing `GSV`, `TOFROM` and
`COURSE` selects and every shipped key keep their meaning.

**Crew alerting (CAS)**: ratified 2026-11-20 (Bill; promotion packet AER-6048,
BACKLOG CAS2, fix-gateway PR #214). The gateway owns the alert list and displays only
draw it (`makerplane/briefs/crew_alerting.md` 5.3, 5.4).

| Key | Meaning | Writer |
|---|---|---|
| `CASMSG1`..`CASMSG12` | Slot n of the sorted list, `LEVEL\|ACK\|ID\|TEXT\|DETAIL` (3 warning, 2 caution, 1 advisory), `""` unused | `cas` plugin only |
| `CASCNT` | Active messages, including any past slot 12 | `cas` plugin only |
| `CASTOP` | Highest unacknowledged level, 0-3 | `cas` plugin only |
| `CASSEQ` | Bumped on every list change, written after the slots | `cas` plugin only |
| `CASACK` | The `CASSEQ` a display shows; acknowledges everything first published up to it | Displays (several writers, a pilot setting) |
| `CASACKBTN` | Panel button; a rising edge acknowledges the current `CASSEQ` | `rpi_button` |
| `NAVFAIL` | Selected-source lateral guidance lost: `CDI` old/bad/fail, `CDIV < 0.5`, or `COURSE` bad/fail | `cas` plugin only |

**Frozen decisions:** (a) All `cas` keys have tol 3000 and are rewritten every second, so loss of the plugin reads as old (`CAS FAIL`), never as a quiet list. (b) `CASSEQ` starts above any `CASSEQ` or `CASACK` on the bus, a `CASACK` above `CASSEQ` is ignored, and `CASACKBTN` is debounced (C3). (c) Text never holds `;` or `|`; an entry that does is refused at load. (d) `NAVFAIL` is the HSI's NAV flag rule, so the HSI and CAS read one rule; an absent or old `NAVFAIL` leaves the HSI on its own logic, as with `CDIV` and `GSV`. The `NAV FAIL` alert additionally requires that the selected source had valid guidance earlier in the run (C5). (e) Additive only: no existing key changes meaning.

**Fuel cautions: tank low and fuel pressure low (`FUELLOWt`, `FUELXFER`, `FUELPLOWe`)** -- ratified 2026-12-25 (Bill, card 6bfb0fd9 on AER-8928: "amber at the yellow band, red at the alarm"; in the same answer, an acknowledged `FUEL <n> LOW` flashes again at takeoff power). BACKLOG FUELMM3, fix-gateway#585, built in fix-gateway#712; pyEfis `docs/fuel_mismanagement_spike.md` (FUELMM1), chains S1, S2 and S4. These keys feed two CAS cautions, `FUEL <n> LOW` and `FUEL PRESS LOW`, beside the slice-2 warnings `FUEL QTY <n>` and `FUEL PRESS` at the alarm points.

| Key | Meaning | Writer |
|---|---|---|
| `FUELLOW1`..`FUELLOW<t>` | `bool`, `tol` 0. Tank n is below its own `lowWarn`, with annunciate's deadband. False while `FUELQn` is old, bad, failed or never written, and while `FUELQn.lowWarn` is unset | `annunciate` only (`flag_key` on a `FUELQt` item at `lowWarn`) -- **one writer** |
| `FUELXFER` | `int`, `0-99`, `tol` 0. The fullest tank above its own `lowWarn`, 1 to `t`; 0 when none is. A tank never written, old, bad or failed, or with no `lowWarn` is left out; a tie goes to the lower tank. Never flagged | `compute` `fullest` only -- **one writer** |
| `FUELPLOW1`..`FUELPLOW<e>` | `bool`, `tol` 0. Engine n's fuel pressure is below its `lowWarn`, with the engine-stopped bypass (`TACH1 < 500` and `IAS < IAS.Vgnd`) and the start hold of the CHT and EGT items. False while `FUELPn` is old, bad or failed, and while no `lowWarn` is set (the stock `default.ini` sets none) | `annunciate` only (`flag_key` on a `FUELPe` item at `lowWarn`) -- **one writer** |

**Aux point added:** `TACHe.takeoff`, the rpm at or above which engine n is at takeoff power. It is profile data: `default.ini` ships `TACH1.takeoff = 2200` as a placeholder above a piston run-up. Unset, nothing flashes again. The `FUELP1` alarm item also gains the same engine-stopped bypass and start hold in #712, a ramp defect fix: its annunciate bit still means the alarm point.

**Frozen decisions** (the warn-band option of card 6bfb0fd9, AER-8928, 2026-12-25, as #712 builds it, unless cited otherwise): (a) Amber at the yellow band, red at the alarm: `FUEL <n> LOW` is a caution at the tank's `lowWarn`, and the slice-2 `FUEL QTY <n>` warning stays at `lowAlarm`. At the alarm both show. (b) The warn level is its own key, not the annunciate bit: the bit stays the alarm point's, so no existing key changes meaning. (c) The limit logic stays annunciate's (deadband, bypasses, start hold); CAS reads the bool. (d) "A tank that still holds fuel" is computed once, by compute, never in a display. CAS shows it as the detail `FUEL IN TANK <m>`, and never names the line's own tank. (e) An acknowledged `FUEL <n> LOW` becomes a new onset when `TACH1` reaches `TACH1.takeoff` with `IAS` below `IAS.Vgnd`, once per edge (Bill, AER-8928 comment ee819df7, 2026-12-25: "Include it in the design record"; CEN12FA037 departed with low-fuel alerts showing). It never flashes again in flight. (f) Fuel pressure raises nothing until the installer sets a low limit: the value is engine-specific ("engine running only", card 6bfb0fd9). (g) Annunciate, never restrict: nothing here refuses an input or hides a reading (the annunciate-never-restrict rule, AER-6245).

**Fuel computer against the tanks (`FUELDISAG`, `FUELLOADHI`)** -- ratified 2026-12-25 (Bill, promoting fix-gateway#586 to `status:ready`: "B yes", the levels and wording as drafted, and both lines ship off until the installer sets the magnitude). BACKLOG FUELMM4, fix-gateway#586, built in fix-gateway#741; pyEfis `docs/fuel_mismanagement_spike.md` (FUELMM1), chains X2 and X3. These keys feed two CAS lines: `FUEL DISAGREE`, a caution, and `FUEL LOAD > TANKS`, an advisory.

| Key | Meaning | Writer |
|---|---|---|
| `FUELDISAG` | `bool`, `tol` 2000. `FUELDIFF`, either way, has stayed beyond `disagree_gal` for `disagree_s`. It goes false once `FUELDIFF` has stayed within the magnitude as long. It carries `FUELDIFF`'s flags and is false while they are set. It fails while the alert is off | `fuel` only, on the quorum leader -- **one writer** |
| `FUELLOADHI` | `bool`, `tol` 0, an event. True for 1 s when, right after the ack of a load (`FULL`, `TABS`, `SET`, `ADD`, `TANKS`), `FUELDIFF > disagree_gal` with both inputs valid | `fuel` only, on the quorum leader -- **one writer** |

**Frozen decisions** (fix-gateway#586's definition of done as Bill promoted it, as #741 builds it, unless cited otherwise): (a) Off until the installer sets both `disagree_gal` and `disagree_s` in `connections/fuel.yaml` (Bill, "B yes"). A pair with one missing, a magnitude that is not positive, or a negative time is logged and stays off. No default ships: the numbers are Bill's and the installer's, and so is how far a sender can be trusted in flight (FUELC-ALRT). (b) One magnitude serves both lines ("by more than the same magnitude", #586). (c) The time filter runs both ways, in the fuel plugin beside the magnitude, so a sloshing sender neither raises the caution nor flaps it, and both installer numbers sit in the one installer-owned file. An invalid `FUELDIFF` clears the caution at once (#586: "silent on an invalid input"). (d) Nothing refuses or changes a load, and nothing moves `FUELREM` toward the tanks (#586; fuel computer frozen decision (c)). (e) The at-load line is latched by CAS until it is acknowledged; the key itself is a pulse. `SAME` confirms a load and is not one. (f) The tank direction: the caution fires either way, and the at-load advisory fires only for a load above the tanks ("the load exceeds `FUELQT`", #586). (g) The fuel computer block's frozen decision (e), no alert or threshold in that block, holds: these keys are their own block, the thresholds are plugin config, and no key gains an aux.

**No fuel load once the engine runs (`FUELNOLOAD`)** -- ratified 2026-12-25 (Bill, promoting fix-gateway#589 to `status:ready`: "B yes", the level and wording as drafted, built after FUELRING2). BACKLOG FUELMM7, fix-gateway#589, built in fix-gateway#786; pyEfis `docs/fuel_mismanagement_spike.md` (FUELMM1), chain X3. The key feeds one CAS line, `FUEL LOAD NOT SET`, an advisory. FUELMM7's other line, a restored load not confirmed, reads `FUELSTAT` directly (CAS `value: FUELSTAT & 3 == 3`) and adds no key.

| Key | Meaning | Writer |
|---|---|---|
| `FUELNOLOAD` | `bool`, `tol` 2000. No fuel load set (`FUELSTAT` SET clear), and an engine run has been in progress since the gateway process started, by the fuel computer's run rule (a fresh `TACHe` above `start_rpm`; fuel computer brief section 2). False again on a load. A run that ends does not clear it. Never true before a fresh tach reading | `fuel` only, on the quorum leader -- **one writer** |

**Frozen decisions** (fix-gateway#589's definition of done as Bill promoted it, as #786 builds it, unless cited otherwise): (a) The engine run is the fuel computer's own state, so the fuel plugin publishes the fact and CAS does not reproduce the run rule (section 9's governing rule: read the state, never reconstruct it). That is why this is a key and not a CAS condition: the `&` operator (Architecture, AER-9063) covers the restored-load line but cannot see the run. (b) "Once an engine run has begun" means since this process started; not on the ramp before the start, where the load is normally set (#589). (c) Each line clears on the pilot's load or `SAME` (#589); `SAME` is refused with no load, so only a load clears `FUEL LOAD NOT SET`. (d) A restored state with no load in it raises `FUEL LOAD NOT SET` once the engine runs, never the restored-load line, which needs SET and RESTORED together. (e) Off when the `fuel` plugin is off: the key and `FUELSTAT` carry a `tol`, and a CAS value condition holds only on a valid key (#589). (f) The fuel computer block's frozen decision (e), no alert or threshold in that block, holds: this key is its own block, and `FUELSTAT` keeps its meaning.

**Raw magnetometer vector** — ratified 2026-10-31 (Bill; BACKLOG P8, fix-gateway
#85, card on AER-4338). The field a DroneCAN magnetometer reports, written as
received. This is the first step on the last primary-sensor gap (heading from a
magnetometer rather than GPS track). All three keys are `float`, `gauss`, range
`-10.0` to `10.0`, `tol` 2000.

| Key | Meaning | Writer / derivation |
|---|---|---|
| `MAGX` / `MAGY` / `MAGZ` | Raw field on the sensor's X / Y / Z axis, in the frame the sensor reports (DroneCAN `MagneticFieldStrength2`: body frame) | `dronecan` plugin mapfile, `magnetic_field_ga[0..2]` — **exactly one writer each** |

**Frozen decisions:** (a) Raw and uncalibrated, in wire units. Hard- and
soft-iron calibration and mount alignment live only in the compute stage, so the
bridge stays a pure translator. (b) `HEAD` is derived from these by a compute
stage, tilt-compensated with `PITCH`/`ROLL`, which also owns `MAGW`. No source
plugin writes `HEAD` from them. (c) CAN-FIX has no raw-vector parameter
(`canfix.json` carries Heading 389 only), so there is no CAN-FIX name to match;
the `MAG` prefix follows `MAGVAR` and `MAGW`. A second magnetometer source joins
through a `select`, never as a second writer.

**Fuel Quantity tank numbering (CAN-FIX)** -- ratified 2026-11-09 (Bill; FUEL1
brief decision D5, makerplane-data#176; BACKLOG FUEL1b, canfix-spec #7). **No
FIX key is minted**: `FUELQn` already expands to any `n`. This block records how
a CAN fuel node reaches `FUELQn` past four tanks. Upstream names the "Aux Tank"
index on 550-553 but gives no rule for it.

| Tank `n` (1-based) | CAN-FIX identifier | Index | FIX key |
|---|---|---|---|
| 1-4 | 550-553 | 0 | `FUELQ1`-`FUELQ4` |
| 5-8 | 550-553 | 1 | `FUELQ5`-`FUELQ8` |
| `n` | `550 + ((n-1) mod 4)` | `floor((n-1)/4)` | `FUELQn` |

**Frozen decisions:** (a) No new parameter id: the encoding uses the existing
index, and tanks 1-4 are unchanged, so every deployed node and map row keeps its
meaning. (b) The index byte runs 0-255, so the rule reaches 1024 tanks. The
configurator's ceiling of 8 is a product choice, not this limit. (c) One node
per identifier: tanks that share an identifier (1 and 5) are sent by the same
node, by the spec's existing rule against two nodes sending one identifier. (d)
It is a fork definition (ORG-011), recorded in canfix-spec's Parameters chapter
under "Divergence from upstream". (e) Rejected alternative: fix-gateway-only
keys for tanks 5 and up. They would leave a tank that a CAN fuel node cannot
report. fix-gateway's map rows are FUEL1i.

**Fuel imbalance (`FUELIMB`)** -- ratified 2026-12-26 (Bill: card 16a6fad9 on
AER-8968, "Build to all seven as written", 2026-12-26; FUELIMB1, makerplane-data
`docs/fuel_imbalance_rules.md` sections 7, 9, 10 and 13 at `fbc77fd`,
makerplane-data#479; built by FUELMM5, fix-gateway#587). Mints one key: the
imbalance evaluator's verdict on each of the airplane's imbalance rules, which
CAS raises `FUEL IMBALANCE` from. A rule compares two sides of one or more tanks
against a constant limit the owner types from the handbook; the rules live in
the aircraft profile and reach the gateway compiled, through the `fixgw:` block.
"Record section N" below is a section of `docs/fuel_imbalance_rules.md`.

| Key | Meaning | Writer / derivation |
|---|---|---|
| `FUELIMB` | `int`, `0-65535`, `tol` 2000, written once a second. Bit `n-1`: rule `n` raised. Bit `8+n-1`: rule `n` cannot be evaluated (a tank in the rule is unwritten, old, bad or failed, or the rule names a slot with no `FUELQn` key). Bits for rules past the compiled count are always 0. With no rules the key is never written | the `fuel_imbalance` plugin (`fixgw.plugins.fuel_imbalance`) only -- **one writer**. CAS builds one `FUELIMB<n>` entry per rule from the same compiled file and raises it while bit `n-1` is set |

The 16 bits are 8 rules, raised and not evaluable. Eight is the profile's
ceiling: the editor and the server refuse a ninth rule (record section 11).

**Frozen decisions** (card 16a6fad9, AER-8968, 2026-12-26, unless cited
otherwise): (a) One `FUEL IMBALANCE` caution per rule, at the handbook limit as
the senders measure it, its detail the rule's two sides, with no number on the
line (D2, D3). Not a warning; an advisory lead ahead of the limit is not in this
block (record section 8a). (b) The rules come from the aircraft profile through
the `fixgw:` block, compiled by the Worker, staged outside maintenance mode and
installed only in it, as `connections/fuel_imbalance.yaml.custom`. A limit never
changes in flight (D6). The gateway never reads imbalance rules from
`aircraft_profile.json`. (c) The evaluator is its own plugin, the only writer of
`FUELIMB`. It is not the fuel computer (`fuel` loads only under `FUEL: true`,
and `FUEL: false` ships) and not a `compute` function, so an airplane with tank
senders and no flow sender still gets the line (D6, which accepted record
section 9, where AVIONICS placed it: makerplane-data#479, comment 8077714441). (d) One bitfield, not one key per
rule: the rule count varies by airplane, and per-rule keys would need a new
database variable (`r` is already the encoder count). A per-rule boolean using
`bad` for "not evaluable" was rejected: CAS's `invalid` treats old, bad and fail
as one state, so a stopped evaluator and a failed sender could not be told
apart. `FUELSTAT`'s `0x04` GAP bit is the precedent for a data-quality fact
carried as a value bit (D2's key, record section 10). (e)
`FUELIMB` going `old` means one thing only: the evaluator has stopped. A rule
that cannot be evaluated raises nothing, drops a raised line and restarts its
timer; its not-evaluable bit is for logs and tests, and nothing shows it to the
pilot. The pilot's cue for a failed sender is the tank's own line (record
section 7). (f) `FUEL QTY <n> FAIL`, a caution for a listed tank whose sender
was written and has been old, bad or failed for 30 s, ships before the
imbalance line (D7). It is a CAS line on the existing `FUELQn`, not a key. (g)
The display only draws: pyEfis shows the CAS line and never computes imbalance
from `FUELQn` itself (section 9, governing rule). (h) Additive only: no
existing key changes meaning.

Recorded here and not decided: (1) CAS reads a bit through a new `&` operator
on `value:` (`value: FUELIMB & 2^(n-1)`), true when the result is non-zero,
refused on a non-int key. Today `value:` takes only `< <= == != > >=`. The
operator and the CAS option naming the compiled file (`fuel_imbalance_config`
or similar) are the build's (fix-gateway#587). (2) The plugin's enable flag
ships true and its name is the build's. (3) The 60 s delay and 10 % clear
margin (D5) are configuration in the compiled file, not FIX keys. (4) The
comparison resolution (0.01 gal), the reset of timers on a gateway restart, and
the refusal at start of a rule naming a slot with no `FUELQn` key are in
FUELMM5's definition of done (AVIONICS, makerplane-data#479). (5) `FUELIMB`
going old is an accepted silent loss of a supplementary cue; Safety and
Compliance adds its FHA row when FUELMM5 is built (record section 7).

**Fuel computer (flow totalizer)** -- ratified 2026-12-10 (Bill, AER-7686: D1,
D3 and D4 as written, D2 as revised, card `confirmation:fuelc1:ratify:2`;
FUELC1, AER-7675, fix-gateway `doc/fuel_computer.md` at `15a92c7`, #449;
CAP-304). It integrates the fuel flow already on the bus into fuel used, and
subtracts that from a fuel load the pilot sets. All of its outputs come from
one fix-gateway plugin, `fuel`. The tank-sensor keys (`FUELQn`, `FUELQT`) are
unchanged. All quantities are **usable** gallons, the FUEL1 D2 convention.
"Brief section N" below is a section of `doc/fuel_computer.md`.

| Key | Meaning | Writer / derivation |
|---|---|---|
| `FUELFT` | Total fuel flow, `float`, gal/hr, `0.0-200.0`, `tol` 2000 | `fuel` plugin: the sum of `FUELF1..FUELF<e>`. It **fails** while any engine's flow has never been written. That is unlike `FUELQT`'s `sum` (brief section 4). |
| `FUELUSED` | Fuel used since the last fuel load, or, for a load applied `@START`, since the engine run began (brief section 3), `float`, gal, `0.0-999.9` | `fuel` plugin: the time integral of `FUELFT`. Valid from power-up, counting from 0 until the first load. |
| `FUELREM` | Usable fuel remaining by flow, `float`, gal, `0.0-999.9` | `fuel` plugin: the fuel load minus `FUELUSED`. `fail` until a load is set. `bad` while the status (below) carries RESTORED or GAP. |
| `ENDUR` | Time to burn `FUELREM` at the current `FUELFT`, `int`, s, `0-86400` | `fuel` plugin: `FUELREM / FUELFT * 3600`. It inherits `FUELREM`'s flags, and is `bad` while `FUELFT` is 0. |
| `FUELDIFF` | `FUELREM - FUELQT`, `float`, gal, signed, `-999.9-999.9` | `fuel` plugin. `fail` while either input is failed or unwritten. Never acted on by the gateway (brief section 5). |
| `FUELSTAT` | Status bitfield, `int`: `0x01` SET (a load has been entered), `0x02` RESTORED (carried across a gateway restart and not yet confirmed), `0x04` GAP (flow was missing for longer than its `tol`, so `FUELUSED` undercounts) | `fuel` plugin. It is cleared only by a pilot command (brief section 3). |
| `FUELCMD` | Command, `str`, `"<seq> VERB [arg] [@START]"`, `tol` 0 | The panel (pyEfis, which counts as one writer). The verbs and the `@START` modifier are in brief section 3. If a second head ever writes it, `seq` arbitrates it as a class (c) channel, like `FPLCMD`. |
| `FUELCMDACK` | `int`, `seq` on success, `-seq` on refusal | `fuel` plugin |
| `FUELMSG` | Last refusal reason or note, `str`, 32 characters at most | `fuel` plugin |
| `FUELREMX` | Usable fuel remaining reported by an **external** fuel computer, such as a Shadin FC-10's `ZR`, `float`, gal, `0.0-999.9` | That computer's source plugin (`shadin`), one writer. The `fuel` plugin does not read it. |

Stage 2 (brief section 6). These keys are ratified with this block and built
after it:

| Key | Meaning | Writer / derivation |
|---|---|---|
| `FPLDESTDIS` / `FPLDESTETE` | Distance (nm, `float`) and time (s, `int`) along the plan to the **destination**, which is the last slot before a missed-approach segment, or the last slot when there is none | The flight plan engine. Same flags as `FPLREMDIS` / `FPLREMETE`, including `bad` below 30 kt GS. |
| `FUELRNG` | Range at the current flow and groundspeed, `float`, nm | `fuel` plugin: `ENDUR / 3600 * GS`. It inherits the flags of `FUELREM`, `FUELFT` and `GS`. |
| `FUELDEST` | Fuel remaining at the destination, `float`, gal, signed | `fuel` plugin: `FUELREM - FUELFT * FPLDESTETE / 3600`. `fail` with no active plan. It inherits the flags of every input. |

**The command channel and the engine run** (D2 as revised, card
`confirmation:fuelc1:ratify:2` on AER-7686, 2026-12-10; brief section 2, "The
engine run", and section 3, "Applying a load as of engine start"). `FUELCMD`
carries an optional `@START` modifier on `FULL`, `TABS` and `SET <gal>`, the
verbs that state an absolute load, as in `"14 FULL @START"`. It applies the
load as it stood when the engine run began, so `FUELUSED` becomes the burn
since the run began and no burn is discarded. The run is marked by fresh
`TACHe` readings only (not `old`, `bad` or `fail`), never by the flow: a run
begins when any engine's `TACHe` rises above `start_rpm` while every engine is
stopped, and ends when every engine has read below it for 10 s. `@START` is
refused while the run is undecided, and `FUELCMD` is refused on any token the
verb does not consume.

**The register** (D1, AER-7686, 2026-12-10; brief section 10, the FUELC2
`Architecture:` line). The `FUELCMD` grant is `(PANEL,)` in fix-gateway's
`COMMAND_KEYS` (`tools/check_key_writers.py`), with `kind: command` on its
`writers.yaml` row, as for `FPLCMD`. The grant is closed, as for `FPLCMD`: a
second head, such as a Tessera fuel page, needs its own ruling. Each key's
register row is minted with `no_writer` naming the row that adds its writer
(FUELC3 for the stage 1 `fuel` keys, FUELC6 for `FUELRNG` and `FUELDEST`,
FUELC4 for the panel's `FUELCMD`, FUELC8 for `FUELREMX`), and drops it when
that row lands.

**Frozen decisions** (each from Bill's ratification of D1 on AER-7686,
2026-12-10; the `@START` sentence in (c) from D2 as revised, card
`confirmation:fuelc1:ratify:2`): (a) Every key in this block has exactly one
writer. That writer is the `fuel` plugin, except for `FUELCMD` (the panel)
and `FUELREMX` (the external fuel computer's source plugin). The display
reads them and never re-derives them (section 9, governing rule). (b)
Quantities are usable gallons, in line with `FUELQn` (FUEL1 D2). Other units
and mass are display conversions. (c) The integrator never writes a tank key,
and nothing in the gateway changes `FUELREM` from the tank sensors. Only a
pilot command can do that (`TANKS`). A load can be applied as of the start of
the engine run (`@START`), and then `FUELUSED` counts the whole run's burn.
(d) An external fuel computer, such as a Shadin FC-10, publishes its
integrated remaining on `FUELREMX`, never on `FUELREM` and never again on
`FUELQT`. `FUELREM` stays the `fuel` plugin's alone. If an installation ever
needs one remaining figure chosen from both, a `select` joins them under
"Writers by class" (a) above. That `select` is its own block, not this one.
(e) No alert, threshold, reserve figure or colour belongs to this block.

**Fuel range and fuel over destination (amends "Fuel computer (flow
totalizer)")** -- *ratified 2026-12-24 (Bill, AER-8789); keys as written 2026-12-25 (AER-8899)*
(card `1b32c61e`, D1-D10; FUELRING1, AER-8789, pyEfis
`docs/fuel_range_rings.md` section 7 at `e04adbf0`; CAP-304). The `FPLALTN`
and `FPLDESTIDX` rows carry FUELRING4's two amendments (fix-gateway #701,
AER-8912). Fuel over destination, range and the
range rings are projected from the last settled stretch of flight, not this
instant's flow, and the reserve in use is chosen from the flight's rules and
the sun. Every output comes from the `fuel` plugin, except the flight plan's
rules and alternate (the flight plan engine) and the map toggle (the panel).

| Key | Meaning | Writer / derivation |
|---|---|---|
| `FUELDEST` (changed) | Fuel over destination, gal: `FUELREM - basis * FPLDESTDIS`, where the basis is the fuel per nm `FUELEST` names. `fail` with NO BASIS, as well as FUELC6's cases | `fuel` plugin |
| `FUELRNG` (changed) | Range along the present track, nm: `FUELREM / basis` | `fuel` plugin |
| `FUELEST` | Basis status, `int` bitfield: `0x01` SETTLED (from the last 2 min of settled flight), `0x02` HELD (a settled basis, held while not settled), `0x04` PLANNED (the profile's cruise numbers, before the first settle), `0x08` NO BASIS. Exactly one of the four is set | `fuel` plugin, 1 s, `tol` 2000 |
| `FUELRSV` | Reserve in use, minutes, `int` | `fuel` plugin, from the profile's three reserves |
| `FUELRSVSTAT` | Why, `int` bitfield: `0x01` DAY VFR, `0x02` NIGHT VFR, `0x04` IFR, `0x08` PILOT (an `RSV DAY`/`RSV NIGHT` override), `0x10` RULES? (no rules on the plan: the largest reserve set), `0x20` TIME? (no fresh `TIMEZ` or position: night), `0x40` UNSET (the reserve that applies is not set: no reserve ring) | `fuel` plugin |
| `FUELRSVQ` | Reserve in gallons: `FUELRSV / 60 *` the cruise flow: the profile's before the first settle, the larger of the profile's and the settled basis's after it | `fuel` plugin |
| `FUELALTN` | Fuel at the alternate via the destination, gal: `FUELDEST - basis * FPLALTNDIS`. `fail` with no alternate; carries `FUELEST`'s state | `fuel` plugin (FUELRING8) |
| `FUELRNGR<r>` | Ring radius, nm: the still-air range, the basis TAS times the endurance (`FUELREM`, or for r = 2 `FUELREM - FUELRSVQ`, over the basis flow). `r` = 1 (total) or 2 (reserve), a literal | `fuel` plugin |
| `FUELRNGB<r>` | Ring centre, bearing from the airplane, **true**, deg | `fuel` plugin |
| `FUELRNGD<r>` | Ring centre, distance from the airplane, nm (the drift over the endurance of the wind held with the basis) | `fuel` plugin. All three `fail` with no wind, no `MAGVAR`, no basis, or (r = 2) a reserve UNSET or no fuel above it; r = 1 also fails whenever r = 2 does (the total ring is never drawn alone); `bad` while the wind is `bad` |
| `FPLRULES` | Flight rules, `int`: 0 unset, 1 VFR, 2 IFR | flight plan engine, set by `FPLCMD RULES VFR\|IFR` |
| `FPLALTN` | Alternate airport ident, `str`, empty for none | flight plan engine, set by `FPLCMD ALTN <ident> <lat> <lon>`, removed by a bare `FPLCMD ALTN`: the engine has no navdata, so the panel resolves the ident and sends the position, as a direct-to does (`DTOID`/`DTOLAT`/`DTOLON`) |
| `FPLALTNLAT`, `FPLALTNLON` | The alternate's position, deg, as sent | flight plan engine; persisted with the plan; `fail` with no alternate |
| `FPLALTNDIS` | Distance destination to alternate, nm, great circle, from the destination slot to `FPLALTNLAT/LON` | flight plan engine; `fail` with no alternate or no destination slot (`FPLDESTIDX` failed) |
| `FPLDESTIDX` | Slot index of the destination in the plan, loaded or active (the slot `FPLDESTDIS` measures to), so its position and ident are `FPLfLAT/LON/ID` of that slot | flight plan engine, beside `FPLDESTDIS` (FUELC5); `fail` with no plan, an off-route direct-to, a vector leg, or while the missed is flown |
| `MAPFUEL` | Map layer toggle for the fuel rings | the panel, under the map-layer-toggle block |

**Frozen decisions** (Bill's ratification of D1-D10 on AER-8789, card
`1b32c61e`, 2026-12-24): (a) One writer per key, as listed. The display
never re-derives a basis, a reserve or a ring (section 9, governing rule).
(b) Reserves are converted to gallons at a cruise flow, never this instant's
(91.151, 91.167: "normal cruising speed"). (c) Ring centres are **true**
bearings, because the map draws in true. (d) A ring is published only when
every input is fresh and a wind is known: no still-air ring, no ring at this
instant's groundspeed. (e) No alert, threshold, colour or default value belongs
to this block; the profile's reserves and cruise numbers have no default.
(f) `FUELCMD` gains `RSV AUTO|DAY|NIGHT`; the override is never persisted and
clears at the next load, on a RESTORED load, on a restart and on a new
destination. (g) The total ring
is never published while the reserve ring is not.

**Engine-out glide reach** -- ratified 2026-12-14 (AER-7991: Bill, D1 to D4 as
recommended, card `confirmation:glide1:ratify:1`; GLIDE1, AER-7737, pyEfis
`docs/glide_guidance.md` at `25db2da`, the #854 merge, after #817; CAP-505).
Amended by GLIDE-WIND (fix-gateway#638, AER-8693): Bill's ruling of 2026-12-20
(card a2bee612 on AER-8478) that the ring stays up in a turn on WIND2's held
wind, marked held, with no age cap on the held wind (Bill, 2026-12-22). The
reach of an unpowered glide at best-glide speed from the present position,
height, wind and terrain. Every output comes from one fix-gateway plugin,
`glide`. The best-glide speed is a new `IAS` aux slot. The glide ratio and the
arrival height are plugin configuration (brief section 3), not keys. "Brief
section N" below is a section of `docs/glide_guidance.md`.

| Key | Meaning | Writer / derivation |
|---|---|---|
| `IAS.Vg` | Best-glide indicated airspeed, kt, an aux slot on `IAS` next to `Vy` | Init data: `aircraft.ini` (`IAS.Vg = <kt>`), delivered from PERF1 by config-pull (brief section 3). Like every other `IAS` aux, it has no live writer. |
| `GLDSTAT` | Status bitfield, `int`. `0x01` NO PERF (glide ratio, arrival height or `IAS.Vg` unset), `0x02` NO POSITION (`LAT`, `LONG` or `TRACK` not fresh), `0x04` NO HEIGHT (`TALT` not fresh), `0x08` NO WIND (`WINDSPD` or `WINDDIR` not fresh), `0x10` NO AIR DATA (`DALT` or `MAGVAR` not fresh), `0x20` NO TERRAIN (a needed tile is missing), `0x40` NO AIRPORTS (the airport pack is missing, fails its table or `pack_meta` check, or a query fails), `0x80` WIND HELD (the ring and the list are computed with the wind WIND2 holds from before a turn: `WINDHELD` true). The ring is valid only while bits `0x01` to `0x20` are all clear; `0x80` does not invalidate it. | `glide` plugin. Rewritten every second, `tol` 3000. |
| `GLDRNG<i>` | Reach along a radial, `float`, nm, `i` = 1..36 (a literal, not a variable), on **true** bearing `(i - 1) * 10` deg | `glide` plugin. `fail` while the ring is not valid (`GLDSTAT`). Rewritten every second, `tol` 3000. |
| `WINDHELD` | The wind on `WINDSPD`/`WINDDIR` is the one held from before a turn, `bool` | compute's `wind_triangle` (WIND2), with the same leader rule as the wind. `true` while its gate is closed or settling and the held wind is out; `false` while the wind is live, or with nothing held (the computed value goes out); `fail` with the wind. Carries the inputs' `old`, `bad` and `secfail` flags. Written after `WINDSPD`/`WINDDIR`. `tol` 20000. |
| `GLDAPTCNT` | Number of reachable airports listed, `int`, `0..j` | `glide` plugin. `fail` while the ring is not valid or `0x40` is set. |
| `GLDAPT<j>` | Reachable airport identifier, `str`, nearest first; `j` = 1..5 | `glide` plugin. Rows past `GLDAPTCNT` are `fail`. |
| `GLDAPTBRG<j>` | Bearing to it, **magnetic**, bearing-TO, `float`, `0.0-359.9` | `glide` plugin |
| `GLDAPTDIS<j>` | Distance to it, `float`, nm | `glide` plugin |
| `GLDAPTARR<j>` | Height on arrival above its field elevation, `float`, ft | `glide` plugin |
| `GLDAPTRWY<j>` | Its longest runway, `int`, ft | `glide` plugin, from the same airport table pyEfis's `nearest()` reads |
| `MAPGLIDE` | Map layer toggle for the glide ring | The panel, under the map-layer-toggle block ("Map layer toggles", 9.1), as for `MAPAIRPORTS` |

**Frozen decisions** (Bill's ratification of D1 to D4 on AER-7991, card
`confirmation:glide1:ratify:1`, 2026-12-14: (a) from D1 and D2, (d) from D4, the
no-default clause of (f) from D3; (b), (c) and (e) are the brief's block as
ratified with D1, the plugin whose outputs it defines): (a) Every key has
exactly one writer: the `glide` plugin, except `IAS.Vg` (init data), `MAPGLIDE`
(the panel) and `WINDHELD` (compute's `wind_triangle`, which owns the held
wind). The display reads the keys and never re-derives reach
(section 9, governing rule). (b) The ring radials are indexed by **true**
bearing, because the map draws in true and a magnetic index would rotate with
`MAGVAR`. Airport bearings are magnetic and bearing-TO, like every bearing on
the rose (decision (a) of the bearing-pointer block). (c) Height is `TALT`,
never `ALT` (brief section 1.1). (d) The ring is published only when every input
is fresh. There is no partial ring and no last good ring held over. No
still-air ring. In a turn the ring uses WIND2's held wind and `GLDSTAT` 0x80
says so (Bill, 2026-12-20, superseding the no-ring-in-a-turn reading; no age
cap, Bill, 2026-12-22). (e) The list is reachable
airports only, nearest first. The engine does not filter on runway length; the
display dims short runways (NRSTRWY1's rule: dim, never hide). (f) No alert,
threshold, colour or default value belongs to this block.

**Terrain alerting** -- ratified 2026-12-31, card 56b5d8c2 (AER-9583) (TAWS1,
AER-8686, pyEfis `docs/terrain_alerting.md` section 3; TAWS2, fix-gateway#876,
`doc/terrain_alert_spike.md`; D1 to D13 approved by Bill as TAWS2 recommended,
card `confirmation:882:taws2-decisions:1` on AER-9545, 2026-12-31; TERR2,
fix-gateway#883, AER-9583; CAP-405). Changed from the brief's section 3 by
Architecture's review on AER-9591: `TERRDSNK` left out (D8), the `0x400` NEAR
RUNWAY bit added (D6), and `TERRINH` given one writer. Forward-looking terrain
alerts, descent-rate alerts, premature-descent alerts and the altitude callout,
computed by one leader-only fix-gateway plugin, `terrain_alert`, from `TALT`,
`VS`, position and the terrain and airport packs. The displays draw and sound
them; they compute nothing. Thresholds, look-ahead times, phrase texts and
colours are plugin configuration and Bill's decisions, not keys. Every key is
new: no existing key changes meaning, so no release order applies.

| Key | Meaning | Writer |
|---|---|---|
| `TERRSTAT` | Status bitfield, `int`, `0..2047`. `0x01` NO POSITION (`LAT`, `LONG`, `TRACK` or `GS` not fresh), `0x02` NO HEIGHT (`TALT` not fresh), `0x04` POOR ACCURACY (`GPS_ACCURACY_HORIZ` above the limit), `0x08` NO VS (Mode 1 only), `0x10` NO TERRAIN (unknown terrain in the search area), `0x20` NO AIRPORTS, `0x40` NO OBSTACLES, `0x80` INHIBITED (`TERRINH` set), `0x100` ON GROUND (not yet airborne this run), `0x200` TEST, `0x400` NEAR RUNWAY (FLTA off within the near-runway distance of a usable threshold in the takeoff or landing phase, D6). Rewritten every tick, `tol` 3000 | `terrain_alert` only |
| `TERRFLTA` | Forward-looking terrain (and obstacle, by D9) alert: 0 none, 1 caution, 2 warning | `terrain_alert` only |
| `TERRSINK` | Excessive descent rate (Mode 1): 0, 1 ("Sink Rate"), 2 ("Pull-Up"). Written only once D5 gives Mode 1 a source | `terrain_alert` only |
| `TERRPDA` | Premature descent: 0, 1 ("Too Low") | `terrain_alert` only |
| `TERRVOICE` | The phrase id that should be sounding now, 0 none; resolved by the internal priority | `terrain_alert` only |
| `TERRCALL` | The last callout's phrase id (for example 500) | `terrain_alert` only |
| `TERRCALLSEQ` | Bumped once per callout, written after `TERRCALL`; starts above any value on the bus | `terrain_alert` only |
| `TERRPHASE` | 0 unknown, 1 takeoff, 2 cruise, 3 landing | `terrain_alert` only |
| `TERRBRG`, `TERRDIS` | True bearing and distance, nm, to the cell behind the highest `TERRFLTA` alert, for the display to mark it (D11); `fail` when there is none | `terrain_alert` only |
| `TERRINH` | Pilot inhibit of FLTA and PDA, `bool`, initial `false`, `tol` 0. Clear at every gateway start because the database starts it `false` and nothing persists it | The panel (a pilot setting, as `CASACK`) |
| `TERRCALLSET` | Callout height above the threshold or terrain, ft; 0 = off; initial 500; persisted by its writer's row | The panel (a pilot setting) |

**Frozen decisions** (ratified by Bill on AER-9583; (a) to (f) are
the brief's section 3 under D1 to D13 as approved on AER-9545; the last two
sentences of (a), the second sentence of (c) and all of (g) are from
Architecture's review on AER-9591): (a) Every computed key has exactly
one writer, the `terrain_alert` plugin. The two pilot settings have one writer
class, the panel, as `CASACK` has. The plugin never writes `TERRINH`; its clear at
every start is the key's initial value, and no persister may list it. (b) Height
is `TALT`, never `ALT`. (c) An alert is never computed from a stale input; an
unavailable function sets its `TERRSTAT` bit and its level key reads 0 with
`TERRSTAT` saying why. A function that is silent by design (inhibited, on the
ground, near the runway) also reads 0 with its `TERRSTAT` bit set, so a level of 0
with no bit set always means "computed, and clear". (d) Level keys, not a
bitfield, because CAS compares values and has no bit test. (e) The callout is an
event with a sequence, like `CASSEQ`: the aural host plays each `TERRCALLSEQ` once.
(f) No threshold, phrase text or colour belongs to this block; they are
configuration and decisions. (g) The phrase ids of `TERRVOICE` and `TERRCALL` have
one table, in fix-gateway `doc/terrain_alert_keys.md`, filled by the first row
that writes them (TERR4); the engine and the pyEfis phrase player (TERR8) both
cite it, and neither keeps its own. A key for a function no row builds is not
minted: Mode 3 (`TERRDSNK`) waits for an envelope (D8), and adding it then is a
new key, not a change.

**Flight plan command channel (`FPLCMD`)** -- writers ratified 2026-11-25
(Bill; card `bc9865d2` on AER-6518; FPA6, fix-gateway #250). **No FIX key is
minted**: `FPLCMD` and `FPLCMDACK` are FP1's (`doc/flightplan_keys.md`, "Command
channel", fix-gateway). This block records that `FPLCMD` has more than one
writer. FPA6's writer scan found two in pyEfis `dev`: the flight plan editor's
`FixBridge.command` and the HSI's `_send_fpl_command`, which sends `OBS`
from the CRS knob.

| Key | Meaning | Writer / derivation |
|---|---|---|
| `FPLCMD` | `str`, `"<seq> VERB [arg]"`: one command to the flight plan engine (FP1 Appendix C) | pyEfis flight plan editor and HSI -- **two writers, arbitrated by `seq`** |
| `FPLCMDACK` | `int`, `seq` on success, `-seq` on rejection | fix-gateway flight-plan engine -- **exactly one writer** |

**Frozen decisions:** (a) `FPLCMD` is a command channel, not a value, so the
one-writer rule does not apply to it. Each write is an event, and no source
needs selecting, so a `select` cannot apply. (b) Every writer takes its `seq`
from the bus: one past the highest seq in the last `FPLCMD` or `FPLCMDACK`.
Each writer matches its ack by `seq`. Within one pyEfis process, where reads
and writes are serialised, that makes `seq` strictly increasing across both
writers. Two displays on one gateway are not covered: each reads and then
writes, so both can send the same seq. The HSI keeps its own copy of the rule,
because pyEfis core may not import the flight-plan package (rule R1). pyEfis
`tests/instruments/hsi/test_hsi_gps_obs.py` holds the two copies together.
(c) The grant covers these two writers on one display. A third writer needs its
own ruling, and so does a second display sending commands to the same gateway.
fix-gateway's `tests/arch/key_writers_baseline.yaml` fails when a new module
writes `FPLCMD`. It cannot see a second display, because that display runs the
same modules. Not decided here: FP1's text (`doc/flightplan_keys.md`) still
names the editor as the only writer, and its "one key, one writer, with a
single documented exception" now has a second exception. BACKLOG `FPA7`
(maos-workspace, Owner AVIONICS) brings that text into line.

**AFC request channel (`APCMD`, `APCMDSEQ`)** -- writers recorded 2026-11-30
(Elon on AER-7033, applying class (c) of "Writers by class" above; AER-7036,
fix-gateway #353). **No FIX key is minted or changed**: both keys are AFC1's
(Bill's rulings D1-D7, 2026-10-26; fix-gateway `doc/autopilot_keys.md`,
"Requests"). This block records that the request channel has more than one
writer, and where `seq` stops arbitrating it.

| Key | Meaning | Writer / derivation |
|---|---|---|
| `APCMD` | `str`, one request: `AP`, `FD`, `YD`, `LVL`, `HDG`, `TRK`, `NAV`, `APR`, `IAS`, `VNAV`, `VS`, `ALT` or `DISC` | the control heads: pyEfis's `autopilot_panel` and the Tessera autopilot page (fix-gateway #352, TESS5) -- **two writers, under class (c)** |
| `APCMDSEQ` | `int`, bumped after every `APCMD` write; the source acts when it changes, then reads `APCMD` | the same two writers |

**Frozen decisions:** (a) The request channel is a command channel in the sense
of class (c). Each write is an event, and the answer is the autopilot state
keys, so no `select` applies. (b) The grant is closed, as for `FPLCMD`.
fix-gateway's `COMMAND_KEYS` (`tools/check_key_writers.py`) names the panel and
`tessera` for both keys, and fails on any other writer. A third head needs its
own ruling. (c) **For this channel, class (c) holds per writer, not across
writers.** The request and its seq are two keys. Both sources read `APCMD` when
`APCMDSEQ` changes (`_on_seq`: X-Plane
`src/fixgw/plugins/xplane/autopilot.py:544-550`, MAVLink
`src/fixgw/plugins/mavlink/autopilot.py:217-223`, fix-gateway `dev` at
`b397f90`). One head is safe, because its two writes arrive in order. Two heads
are not:

- Interleaved writes: head A writes `HDG`, head B writes `VS`, then each bumps
  the seq. The source reads `VS` twice and never sees `HDG`.
- Equal seqs: each head takes the next seq from its own copy of `APCMDSEQ`
  (pyEfis `src/pyefis/instruments/autopilot/state.py:163-185` at `b60ae43`). If
  both bump to the same value before seeing the other's, the second bump is no
  change. The source acts on the first head's seq, reads whichever `APCMD` is
  on the bus by then, and drops the other request.

Most requests press X-Plane toggles (`HDG` presses `sim/autopilot/heading`,
`VS` presses `alt_vs`, `YD` presses `yaw_damper_toggle`, and `AP` is chosen
from the engaged state). So a duplicate can switch a mode back off, not only
send it twice. AFC1 has no acknowledgement key: the head learns the outcome
only from the state keys, about 2 s later. `FPLCMD` does not have this gap,
because its seq is inside the string and `FPLCMDACK` answers by seq. The window
is narrow: two presses on two heads within the time one head's writes take to
reach the other. Closing it changes a FIX key's format (for example, the seq
inside the `APCMD` string, as `FPLCMD` carries it), which is Bill's ruling. Not
decided here: BACKLOG `AFC9` (maos-workspace, needs-Bill) drafts it.

**Autopilot disconnect cause (`APDISCSRC`)** -- ratified 2026-12-17 (Bill:
the latch rule on fix-gateway #565, 2026-12-15, the Garmin G3X pattern in
`makerplane/briefs/crew_alerting.md`; the head-disconnect rule on card
54aaeb99, AER-8312; APDISC1, AER-8181, fix-gateway #593). Mints one key beside
AFC1's `APDISC`, and changes when `APDISC` clears.

| Key | Meaning | Writer / derivation |
|---|---|---|
| `APDISCSRC` | `str`, why the latched disconnect happened: `PILOT`, `AUTO`, or `""` when `APDISC` is not set; tol 2000 | the autopilot source, from the same `Adapter` state as `APDISC`: `guidance` live (`mavlink` left with AFC7, FGCSRC, D6; `fixgw.autopilot.claim`; register `kind: claimed`, see the guidance block below), `xplane` sim (AFC1's one-source rule) |
| `APDISC` (changed) | `bool`, the disconnect alert. A `PILOT` alert clears itself after `pilot_disc_s` (5 s). An `AUTO` alert holds until the disconnect switch is pressed again with the autopilot disengaged, or until `APCMD DISC` | unchanged |

**Frozen decisions:** (a) The cause comes from the autopilot source, never from
a display, and an unknown cause is `AUTO`. (b) `PILOT` means the disengage
followed the pilot's own disconnect within 2 s: the disconnect switch, or a
disconnect the source sent for a head request. A pilot disconnect never
replaces an `AUTO` alert that has not been acknowledged. (c) `APDISC` commits
the pair: `APDISCSRC` is written before it on set and after it on clear. A
reader treats an absent `APDISCSRC`, or `""` with `APDISC` set, as `AUTO`.
(d) The names are `DISC_SOURCES` in fix-gateway `src/fixgw/autopilot_names.py`.
(e) A head's `AP` or `DISC` disconnect counts as `PILOT` on every source,
MAVLink included, not only the stick switch (Bill, card 54aaeb99 on AER-8312,
2026-12-17). A disconnect the pilot commanded clears itself whichever control
sent it, and one the pilot did not command latches as `AUTO`.

**Inner-loop interface (`ILCMD`, `ILENG`, `ILLAT`, `ILVERT`, `ILROLL`,
`ILPITCH`, `ILCAPS`, `ILMSG`, `ILPCMD`, `ILRCMD`)** -- ratified 2026-12-18
(Bill: decision D1, "D1 yes", fix-gateway #619, 2026-12-18, restated there 2026-12-19; FGC1
promoted with its scope the same day, "promote FGC1"; the design is BRF33,
fix-gateway `doc/flight_guidance.md` sections 3 and 8, fix-gateway #450; built
by FGC1, AER-8479, fix-gateway #634). Mints eight keys, internal to the
autopilot: the boundary between the guidance computer's mode logic and the
inner loop that holds attitude and drives the servos. The ruling's "six `IL*`
state keys" counts the brief's table rows, where `ILROLL` and `ILPITCH` share
one; there are seven state keys.

Amended 2026-12-26 (Bill: decision D9, yes, "and leave room for future optional
throttle control", in session, 2026-12-26; decision D10, card 64651fa7 on
AER-9084, accepted 2026-12-26, "Two keys: ILPCMD and ILRCMD are minted, (g) is
frozen"; the design is ATTSEAM1, fix-gateway `doc/flight_guidance.md` sections
3.6 and 9.11 and `doc/inner_loop_keys.md` "The attitude keys", fix-gateway #777
at `7ea340dd`, fix-gateway #757). The seam moves to commanded pitch and bank:
mints two command keys, `ILPCMD` and `ILRCMD`, and changes the meaning of
`ILENG`, `ILROLL` and `ILPITCH`, and the vocabulary of `ILCAPS`. Not yet
built: ATTKEYS1 builds the keys and the new meanings, and retires ATTX1's
interim `ATT` request on `ILCMD`, and its `ATT` word in `ILCAPS`, in the same
release. Every reader and writer of these keys is in fix-gateway, so the
meaning change releases as one unit and needs no release order (`doc/inner_loop_keys.md`, "The attitude keys").

Amended 2026-12-27 (Bill: decision D7, fix-gateway #720, 2026-12-25, "Yes we
should start the inner loop now if that is the next step to add this
functionality. ... We shouldn't wait for hardware validation to try to fix
it."; the ILOOP2 rewrite, in session, 2026-12-26, "accept the ILOOP2 rewrite",
recorded on fix-gateway #721; the seam, D9 above; the design is fix-gateway
`doc/own_inner_loop.md` section 1, reviewed on #731; built by ILOOP2,
AER-9184). **No FIX key is minted or changed.** A second implementation joins
the interface as a sim writer: `ilbox`, our own inner loop's box, fix-gateway
`src/fixgw/ilbox/host.py` (`IlBox`). It runs as its own process
(`python -m fixgw.ilbox`) and reads and writes these keys over netfix. It flies
at attitude level only, offering `PATT,RATT` in `ILCAPS` and reading `ILPCMD`
and `ILRCMD`. On the bench its sensors and its surfaces are X-Plane's (X-Plane's
servo entry), so it can fly only a simulator, and the register names it in
`SIM` with that reason (fix-gateway `tools/check_key_writers.py`). In every
state row below, in the monitors block's `ILAROLL`, `ILAPITCH` and `ILDATUM`,
and in `ILPEFF`, "the inner loop" is: `mavlink` with `inner_loop: true`, the
one live writer; `xplane` (X-Plane's own inner loop, `xplane_inner`, ATTX1
#771) and `ilbox`, sim writers (fix-gateway `src/fixgw/database/writers.yaml`).
The box also reads `ILCMD`. It leaves `SIM`, and this block needs a new pass,
when ILOOP6 puts it on its own hardware.

| Key | Meaning | Writer / derivation |
|---|---|---|
| `ILCMD` | `str`, one request per write, `"<seq> VERB args"` (the AFC9 form): `ENG`, `DISENG`, `HDG <deg true> <bank>`, `TRK <deg true> <bank>`, `ALT <ft>`, `VS <fpm> <ft>`, `IAS <kt>`; tol 0 | the guidance computer only (`guidance`, SITLAP1, fix-gateway #637), rewritten every 0.5 s with a new seq while engaged. The attitude command is not on it: it is `ILPCMD` and `ILRCMD` (D10). At attitude level the targets are the provider's bounds (ATTSEAM1, `doc/flight_guidance.md` 9.11) |
| `ILENG` | `bool`, pitch and roll engaged, each at the level the guidance computer picked, on the guidance computer's commands or targets only (D10; until ATTKEYS1, engaged and flying the guidance computer's targets, and only those); tol 1000 | the inner loop only: `mavlink` with `inner_loop: true` live; `xplane` and `ilbox` in the simulator (ILOOP2, above); the stand-in (`tests/standin_inner_loop.py`) in tests |
| `ILLAT`, `ILVERT` | `str`, the lateral and vertical target the inner loop is flying, in `ILCMD`'s form, or `""`; tol 1000 | the inner loop only. From the MAVLink role, `ILVERT` is ArduPlane's own altitude target read back (`GLOBAL_POSITION_INT.alt` plus `NAV_CONTROLLER_OUTPUT.alt_error`): the request when within 20 ft of the target sent, else `ALT <ft>`, what ArduPlane is flying. Nothing in ArduPlane 4.7.2 echoes the heading, so `ILLAT` is the target sent (read on SITL in SITLAP1) |
| `ILROLL`, `ILPITCH` | `float` deg, the bank and pitch as flown, after the provider's limits, so a clip shows, in the sense of `ROLL` and `PITCH` (D10; until ATTKEYS1, the bank and pitch the inner loop asks its own controller for); tol 1000 | the inner loop only. At attitude level it writes them every cycle it flies, at 10 Hz or faster: the guidance computer's anti-windup reads them (`doc/flight_guidance.md` 3.6.4) |
| `ILCAPS` | `str`, what the inner loop can fly, comma-separated from `HDG,TRK,ALT,VS,IAS,PATT,RATT`. `PATT` and `RATT` are attitude level on pitch and roll (D10); the target words keep their meaning, the whole-autopilot level. No servo word and no reserved word is offered (`doc/flight_guidance.md` 3.6.3); tol 2000 | the inner loop only |
| `ILMSG` | `str`, why the inner loop is not flying the guidance computer's targets, or `""`; tol 2000 | the inner loop only |
| `ILPCMD` | `float` deg, -30 to +30, the pitch to fly, nose up positive, in the sense of `PITCH`; tol 300 (a D5 proposal, see below) | the guidance computer only (`writers: [guidance]`, no `sim` writer: it writes it in the simulator too). Written every 10 Hz cycle while engaged or engaging, only from a cycle in which every input the law reads was sampled no more than 0.2 s before (`doc/flight_guidance.md` 3.6.1), and before `ILRCMD`. Readers: `xplane` and `ilbox` (sim), and `mavlink` (ATTAP1) |
| `ILRCMD` | `float` deg, -60 to +60, the bank to fly, right wing down positive, in the sense of `ROLL`; tol 300 (a D5 proposal, see below) | the guidance computer only (`writers: [guidance]`, no `sim` writer). Written after `ILPCMD`, in the same cycle; a provider takes the pair on this write. Readers: `xplane` and `ilbox` (sim), and `mavlink` (ATTAP1) |

**Frozen decisions:** (a) The boundary is bus keys, not an in-process
interface, so a later inner loop of our own can be a separate box (Bill, D1,
fix-gateway #619, 2026-12-18). (b) Each key has one writer: `ILCMD` the
guidance computer, the state keys the inner loop (D1, "each with one writer",
2026-12-19). It is enforced at start: the first inner loop to open takes the
state keys, and a second stays off with a log line naming the holder. The same
claim gives the `AP*` and `FD*` keys to one autopilot source, and the MAVLink
plugin in its inner-loop role writes no `AP*` key (FGC1's promoted scope,
BRF33 section 8). Since ILOOP2 the start claim works across processes, both
ways: `fixgw.inner_loop.InnerLoop._open` also stays off while any state key
was written within its tol by a writer that is not this implementation, so no
implementation opens beside a live one, the MAVLink role included; and the
box, which writes over netfix, disengages with `ILMSG` "Second inner loop" when
it hears another writer of a state key while running, and writes nothing more
until it is started again (D1's one writer, applied to a writer in another
process; D7 and the ILOOP2 rewrite above; fix-gateway `doc/own_inner_loop.md`
section 1, Safety and Compliance 1 and Architecture 1 on #731). (c) Nothing ArduPilot-specific crosses: no mode name,
MAVLink command or ArduPilot parameter, and a CI check fails if the guidance
computer's code names one (FGC1's promoted scope, BRF33 3.2 and 3.5). (d)
Headings are true and altitudes are indicated on `BARO` at the boundary. An
inner loop with a datum of its own converts with a filtered offset that steps
only on a `BARO` change, never a per-send difference (FGC1's promoted scope,
"including the filtered datum offset"; BRF33 3.1; Safety and Compliance review
F10). (e) No display reads these keys. The flight director bars read `FDROLL`
and `FDPITCH`, which the guidance computer writes from `ILROLL` and `ILPITCH`
while engaged (D1 as recommended, BRF33 3.3 and section 5). (f) The ArduPlane
implementation refuses to run while the controller has a throttle output: the
pilot owns the throttle (FGC1's promoted scope; BRF33 3.4 and 4.7). (g) The
command is a float per axis with a tol, so its age is the database's; an axis
is added as a key, never as a field in a line. `ILTCMD` and `ILYCMD` are
reserved for throttle and yaw (D9, D10). (Bill, D10, card 64651fa7 on AER-9084,
accepted 2026-12-26, in the card's words; D9, in session, 2026-12-26.)

Recorded here and not decided: FGC1 also refuses on a motor, ignition or
starter output (ArduPilot `SERVOn_FUNCTION` 33-40, 67, 69, 82-85, 160-179),
beyond the throttle the ruling names. The filter's 0.5 ft/s drift rate and
100 ft miscompare bound are proposals for D5, which is open.

Recorded for ILOOP2 and not decided: (1) Across netfix the guidance computer
reads none of the box's class attributes (`SIMULATOR`, `CAPTURE_LAG_S`,
`BANK_OVERSHOOT`): it reads them off the holder of the claim in its own process
(fix-gateway `src/fixgw/plugins/guidance/computer.py`, the holder lookups), and
a box in another process holds none. So the box runs on the guidance
computer's defaults, a 5.8 s capture lag and no bank overshoot; it needs no
simulator waiver of the independence check, as item (4) says. The keys are swappable across a process boundary; those
three attributes are not. AVIONICS drafts the backlog row. (2) The
implementations inside the gateway check for another writer only at open; the
box checks all the time. Where two start together, the box is the one that
lets go. (3) The box's `ILPEFF` is its whole commanded elevator less its turn
feed-forward (fix-gateway `doc/own_inner_loop.md` section 5); ArduPlane's is
the whole elevator output. Both are on the key's scale, and the guidance
computer pauses its trim hold in a turn (the trim block below, item (1)). (4)
On the bench the box's `ILAROLL` and `ILAPITCH` and the EFIS's `ROLL` and
`PITCH` are all X-Plane's, so the miscompare's independence holds in name only;
`AP MISCOMPARE` is tested there by an injected fault (fix-gateway
`doc/own_inner_loop.md` section 8, Safety and Compliance 11).

**The guidance computer as an autopilot source (`guidance`)** -- writers
recorded 2026-12-20 (Elon on AER-8535, 2026-12-20; Bill's D2 on fix-gateway
#594, 2026-12-18; SITLAP1, AER-8434, fix-gateway #637). **No FIX key is minted
or changed.** SITLAP1's `guidance` plugin writes keys that already have
writers. This block records the two register classes that let it, in
fix-gateway `tools/check_key_writers.py` (`CLAIMED_KEYS`, `CLAIMED_WRITERS`,
`ECHO`).

| Key | Meaning | Writer / derivation |
|---|---|---|
| The 15 autopilot state keys, `fixgw.autopilot.STATE_KEYS`: `APENG`, `FDENG`, `YDENG`, `APLAT`, `APLATARM`, `APVERT`, `APVERTARM`, `APALTCAP`, `APALTREF`, `FDPITCH`, `FDROLL`, `APCAPS`, `APMSG`, `APDISC`, `APDISCSRC` | unchanged (AFC1) | the autopilot source: `guidance` live (`mavlink` left with AFC7, FGCSRC, D6); `xplane` sim -- register `kind: claimed` |
| `VSSEL` | unchanged (class (b) above) | the panel, and `xplane` in the sim, as before; plus `guidance` live, under the echo token `on_request` |

**Frozen decisions:** (a) The 15 state keys are one class, `kind: claimed`.
Their granted live writer is `guidance`, and the grant is
closed, as `COMMAND_KEYS` is: any other writer fails the checker, and a test
holds the key list equal to `STATE_KEYS`. They are not two writers fighting:
`fixgw.autopilot.claim` gives the keys to the first autopilot source to open,
and a second stays off with a log line naming the holder (inner-loop frozen
decision (b) above; Elon on AER-8535, 2026-12-20). D6 (Bill, 2026-12-19,
fix-gateway #625 and packet AER-8468) retired `mavlink`'s direct writing of
the state keys (AFC7): one live writer, and ArduPlane's own modes reach the
pilot through the guidance computer as foreign modes. `mavlink` left
`CLAIMED_WRITERS` in the same PR, fix-gateway #672 (FGCSRC), as Elon's
standing condition required (AER-8535, 2026-12-20). The class stays, with one
grantee: the claim still keeps `guidance` and X-Plane's adapter apart. (b) The guidance computer
writes `VSSEL` only at the pilot's own request, four of them: when the
autopilot engages in VS with the flight director off (any engage but LVL);
`FD` pressed to turn the flight director on with the autopilot off (FGCFD,
fix-gateway #649); and, with the autopilot or the flight director on, VS
pressed while in VS and ALT pressed while holding ALT, the last two dropping to
the engage default. It sets `VSSEL` to the rate it engages at, rounded to 100
fpm (Bill's D2, "AP engages in `VS` at the current rate, synced to `VSSEL`",
fix-gateway #594, 2026-12-18; the flight director comes on in the same
defaults). The autopilot engaging into the flight director's modes keeps the
flight director's target and writes nothing. It never writes `VSSEL`
otherwise, so it cannot fight the panel's edits, and the register counts
`on_request` as following the panel beside the echo rule (Elon on AER-8535,
2026-12-20; the fourth request, Elon on AER-8632, 2026-12-21). The class (b) key list is unchanged.

Recorded here and not decided: (1) **Command loss in the inner loop.** While
engaged the guidance computer rewrites `ILCMD` every 0.5 s (BRF33 section 2,
2 Hz). An inner loop that is engaged, or asked to engage, and hears no `ILCMD`
for 2 s disengages itself, with `ILMSG` "Commands stopped" (fix-gateway
`src/fixgw/inner_loop.py` `COMMAND_LOSS_S`, both implementations). SITLAP1
built it as the bench's stand-in. BRF33 section 9.5 puts the release on
command loss in the clutch driver, not the inner loop (Safety and Compliance
review F3), and no software replaces that layer. The 2 s is not ruled. On
`ILPCMD` and `ILRCMD` (ATTSEAM1, D10): a command older than its 0.3 s tol is
flown as the last one, with `ILMSG` "Commands old"; at `ATT_LOSS_S`, 1.0 s, on
either key the provider lets go of both axes, with `ILMSG` "Commands stopped",
so the oldest command flown is 1.0 s, the clutch driver's timeout. The 0.3 s
tol is a D5 proposal, not ruled (D10 as recorded in `doc/flight_guidance.md`);
the 1.0 s is ATTX1's `ATT_LOSS_S`, unchanged. (2)
**The first datum offset** (inner-loop frozen decision (d)) is taken only from
readings that span 2 s and agree within 20 ft. Until then the MAVLink role
offers no vertical target in `ILCAPS`. SITLAP1 added it after a link's backlog,
read in one burst, gave a first offset hundreds of feet off. Its 2 s and 20 ft
are proposals for D5, with the filter's bounds above.

**Autopilot monitors (`ILAROLL`, `ILAPITCH`, `ILDATUM`, `APMISTRK`, `APMISCMP`,
`APLIMIT`, `APHBEAT`)** -- ratified 2026-12-22 (Bill: decision D5, card
94d4ff50 on AER-8623, "Build it as proposed", 2026-12-22; the NAV capture rule,
card 80298c8e on AER-8623, 2026-12-22; the design is BRF33, fix-gateway
`doc/flight_guidance.md` sections 3.1, 7.2, 7.3, 9.5 and 9.6; built by FGCMON,
AER-8623, fix-gateway #650, merged as `dc4f52d9`). Mints seven keys: the inner
loop's own estimates, which the guidance computer compares with the EFIS's, and
the guidance computer's verdicts, which CAS raises its lines from. The card's
prompt says "six new keys"; its key table lists seven, with `ILAROLL` and
`ILAPITCH` on one row.

| Key | Meaning | Writer / derivation |
|---|---|---|
| `ILAROLL`, `ILAPITCH` | `float` deg (-180..180, -90..90), the inner loop's own attitude estimate (ArduPlane `ATTITUDE`), for the miscompare; tol 1000 | the inner loop only (`mavlink` with `inner_loop: true`; in the simulator `xplane` and `ilbox`, the inner-loop block's ILOOP2 amendment) |
| `ILDATUM` | `float` ft (0..100000), the filtered datum offset's drift since its last step, or the last reading's distance from it, the larger (fix-gateway `doc/flight_guidance.md` 3.1); 0 for an inner loop that holds altitude on the pilot's own datum; a difference, not a height; tol 1000 | the inner loop only (`mavlink`; in the simulator `xplane` and `ilbox`, which write 0, the inner-loop block's ILOOP2 amendment) |
| `APMISTRK` | `bool`, `AP MISTRACK`: the response check (7.2) found the airplane not flying a target, a target not echoed, FGCFD's command comparison apart, or the monitor lost an input; tol 2000 | the guidance computer only (`guidance`); CAS raises the caution from it |
| `APMISCMP` | `bool`, `AP MISCOMPARE`: the inner loop's own attitude or datum disagrees with the EFIS's; tol 2000 | `guidance` only; CAS raises the warning from it |
| `APLIMIT` | `bool`, `AP LIMIT`: the envelope monitor disengaged the autopilot, held until the disconnect is acknowledged; tol 2000 | `guidance` only; CAS raises the warning from it |
| `APHBEAT` | `int` (0..2147483647), bumped by each 10 Hz cycle that ran all three monitors; stops on `AP LIMIT`; tol 1000 | `guidance` only. FGCDISC's clutch driver watches it, or a line driven from it |

**Frozen decisions:** (a) The numbers and levels are the brief's, as the D5
card's table gives them: `AP MISTRACK` a caution that only annunciates and
never disengages; `AP MISCOMPARE` a warning, "HANDS ON", at 5 deg between the
inner loop's attitude and `ROLL`/`PITCH` for 2 s, or the datum offset more than
100 ft from where it last stepped for 2 s, annunciating only; `AP LIMIT` a
warning, "HANDS ON", latched until acknowledged, at bank over 35 deg or pitch
outside +/-20 deg for 2 s while engaged, which disengages and stops the
heartbeat (Bill, D5, card 94d4ff50, 2026-12-22). (b) A lost input (`ROLL`,
`PITCH`, `TRACK`, `ALT`, `VS` or the inner loop's own attitude) leaves the
autopilot engaged with `AP MISTRACK` and `APMSG` "Monitor lost: <input>". The
heartbeat proves the monitors ran, so it keeps running then, and stops only for
`AP LIMIT`, a hung cycle or a lost quorum lead: section 7.3 and FHA row AP-12
over section 9.5's stale-input stop (the conflict the card named and the
recommendation Bill accepted, card 94d4ff50, 2026-12-22). (c) While NAV's
target track is moving the turn rules apply (banked the wrong way for 2 s, or
no bank toward it in 5 s), and the hold rule (10 deg off for 10 s) only once it
has been steady for 10 s; HDG is unchanged (Bill, card 80298c8e, 2026-12-22).
(d) Each key has one writer: the `IL*` three the inner loop, the `AP*` four
the guidance computer (the card's key table; fix-gateway
`src/fixgw/database/writers.yaml`, checked by `tools/check_key_writers.py`).
(e) Thresholds stay in the guidance computer; the inner loop reports values,
never verdicts. No display reads the new keys except through CAS (the card's
key table, 94d4ff50).

Recorded here and not decided: (1) The 1 s command-loss timeout is ruled into
the clutch driver (D5 card, "FGCDISC builds the driver; FGCMON stops the
heartbeat"). Nothing watches `APHBEAT` until FGCDISC lands; until then the
release on `AP LIMIT` is `DISENG` and the inner loop's own 2 s command-loss
stand-in (the guidance block's item (1) above), which the card leaves as
SITLAP1 built it, with the first datum offset's 2 s and 20 ft. (2) The D5 card
rules the 100 ft miscompare bound. It does not name the datum filter's
0.5 ft/s drift rate (fix-gateway `src/fixgw/inner_loop.py` `DRIFT_FT_S`), which
stays a proposal. (3) The monitors run in the gateway they watch, a common
cause the FHA records as row AP-1 (fix-gateway #650). The FHA rows AP-1 to
AP-12 land in pyEfis `docs/safety/fha_avionics_stack.md` (pyEfis #954).

**Autopilot speed protection (`APSPD`)** -- ratified 2026-12-23 (Bill: card
09d410a4 on AER-8762, "Build it as proposed, k 1.3 shared", 2026-12-23; the
design is fix-gateway `doc/flight_guidance.md` section 9.7; built by FGCSPD,
AER-8762, fix-gateway #674, merged as `257ba4b6`). Mints one key: the guidance computer's
speed-protection verdict, which CAS raises its three lines from. The backlog
row's Architecture line said "no new FIX key". CAS compares one key to a
literal, so its three lines need one verdict key, as FGCMON's `APMISTRK`; the
card's detail names it ("One new key, against the item's 'no new FIX key'").

| Key | Meaning | Writer / derivation |
|---|---|---|
| `APSPD` | `int` (0..3): 0 inside the limits, or the protection off; 1 within 5 kt of the minimum speed, or holding it (`AP MIN SPEED`); 2 the same at the maximum (`AP MAX SPEED`); 3 the airspeed is not trusted and the protection does nothing (`AP SPD MISCOMPARE`); tol 2000 | the guidance computer only (`guidance`); CAS raises the three cautions from it, at 1, 2 and 3 |

**Frozen decisions:** (a) The limits are the card's. The minimum speed is
k x Vs x sqrt(n), n = 1/cos(bank), with one k shared with NAV's bank gate, 1.3
(NAV's default was 1.4), on the Vs that gate uses: the larger of the stated
stall speed and the profile's `IAS` aux `Vs` and `Vs0`. The maximum is `IAS`
aux `Vne` less 10 kt. The caution shows within 5 kt of either (Bill, card
09d410a4, 2026-12-23). (b) Under-speed holds the limit by lowering the
vertical speed, as far as a descent, in VS, the capture, ALT and LVL, and
resumes the mode as the speed allows. Over-speed limits a descent's rate, at
most to level, in VS, the capture and LVL's descent arrest; ALT and LVL
holding get the caution only. The protection is off, and says so on `APMSG` at
engage, with no stated stall speed or a profile `Vs0` above `Vs` (the minimum),
or no `Vne` (the maximum). When IAS becomes a mode, `IASSEL` is held inside the
same limits (card 09d410a4). (c) The cross-check: `TAS` against the ground
vector less a reference wind that follows `WINDSPD`/`WINDDIR` at most
0.1 kt/s, and, where fitted (aux `0g` and `Stall` set), the airspeed `AOA`
implies, within 15%. The protection acts only when every available source says
the speed is at the limit. More than 15 kt (or 15%) apart for 2 s is the
miscompare, and 10 s agreeing clears it. No second source is `APSPD` 3,
"Speed protection off: no cross-check" (card 09d410a4). (d) All three lines are
cautions, held 5 s, supplementary to the independent stall warning (FHA A3),
never a lockout; nothing disengages (card 09d410a4). (e) One key, one writer:
`APSPD`, written by the guidance computer only; the thresholds stay there, and
CAS raises its lines from the verdict, as FGCMON's (the card's "One new key";
fix-gateway `src/fixgw/database/writers.yaml`, checked by
`tools/check_key_writers.py`, with guidance reader cells on `AOA`, `GS`,
`TAS`, `IAS`, `WINDSPD` and `WINDDIR`).

Recorded here and not decided: (1) `APSPD` is written only while the autopilot
or flight director is on, and is 0 otherwise; its tol is 2000 ms, as FGCMON's
verdicts. Both are the build's (fix-gateway #674), not the card's. (2) Not
caught, as the card says: a pitot already wrong before the reference wind was
learned. `AOA`, where fitted, does not share that blind spot. (3) The shared
stall speed and k are now named `stall_vs_kias` and `stall_k` in the guidance
plugin's configuration, with the old `nav_floor_vs_kias` and `nav_floor_k`
still read (fix-gateway #674). They are configuration, not FIX keys. (4) The
FHA row AP-7 update, naming ALT and LVL hold and #674, lands in pyEfis
`docs/safety/fha_avionics_stack.md` (AVIONICS, after the merge).

**Autopilot out-of-trim caution (`ILPEFF`, `APTRIM`)** -- ruled 2026-12-25
(Bill, in session, flying the Beelink bench: "Yes we need an AP TRIM caution",
decision D8 of fix-gateway `doc/flight_guidance.md` section 15, recorded on
fix-gateway #718; the raise limit, Bill's card 1b93767f on AER-8979,
2026-12-27; the design is that document's section 9.9; built by APTRIM1,
AER-8979, fix-gateway #740, merged as `47e86bb9`). Mints two keys: the pitch
effort the inner loop is holding, and the guidance computer's verdict on it,
which CAS raises its two lines from. On 2026-12-25 the X-Plane SR22 on
ArduPlane held 53% of its elevator travel nose down for 27 minutes against a
trim near full nose up; at a gateway restart the autopilot let go and the nose
went from level to 27 deg up in 0.7 s, with nothing having told the pilot
(#718).

| Key | Meaning | Writer / derivation |
|---|---|---|
| `ILPEFF` | `float` % (-100..100), the pitch effort the inner loop is holding: percent of its pitch servo's travel from the servo's trim position, nose up positive, 100 at the end it moves toward; tol 1000; never written by an inner loop that cannot sense it | the inner loop only: `mavlink` with `inner_loop: true`, from ArduPlane's elevator output (the lowest `SERVOn_FUNCTION` 19, `SERVO_OUTPUT_RAW` at 5 Hz) scaled by that output's `MIN`, `TRIM`, `MAX` and `REVERSED`; on an aircraft, the pitch servo's current or link strain on the same scale (FGCDISC). In the simulator, `ilbox` (ILOOP2, the inner-loop block's amendment): its core's commanded elevator less its turn feed-forward, on the same scale, unfiltered. X-Plane's own inner loop writes none (item (7) below) |
| `APTRIM` | `int` (0..2), `AP TRIM`: 0 in trim, or the autopilot off, or no effort ever reported; 1 the autopilot holds nose up (trim nose up); 2 it holds nose down (trim nose down); tol 2000 | the guidance computer only (`guidance`), from `ILPEFF`; CAS raises the caution `AP TRIM` with `TRIM NOSE UP` at 1 and `TRIM NOSE DOWN` at 2 |

**Frozen decisions:** (a) Out-of-trim at an automatic release is sensed and
annunciated with an `AP TRIM` caution, D8's second answer, not trimmed away by
an auto-trim servo nor left as a stated unbounded transient (Bill, D8,
fix-gateway #718, 2026-12-25). (b) The inner loop reports a value and the
guidance computer holds the thresholds and writes the verdict; CAS raises its
lines from the verdict and no display reads `ILPEFF`. That is FGCMON's frozen
decision (e) applied to a new value (Bill, D5, card 94d4ff50, 2026-12-22), as
`APSPD` (e) applied it (card 09d410a4). Each key has one writer: `ILPEFF` the
inner loop, `APTRIM` the guidance computer (fix-gateway
`src/fixgw/database/writers.yaml`, checked by `tools/check_key_writers.py`).
(c) The raise limit is about 5% of the servo's travel, lowered from 8% because
a hands-off release at 8% on X-Plane's SR22 pitched the nose 7.5 deg in 4 s,
past Safety and Compliance's line of 5 deg in 4 s; the build sets 5% (Bill,
card 1b93767f on AER-8979, 2026-12-27, "Lower to about 5%, re-fly and check
for nuisance").

Recorded here and not decided: (1) The other numbers are the build's design
choices: the effort filtered over 3 s, raised once past the limit for 10 s of
level flight (bank within 10 deg), the hold paused, not restarted, through a
turn and not counted for 10 s after an engage; once up, the line follows the
effort on a 0.5 s filter and clears after 1 s inside 2.5%, so it is enough to
trim by and a gust does not read as trimmed; an effort lost while engaged
keeps a showing line up. AC 25.1329-1C para 45d(2) asks for thresholds that
are not a nuisance and names none. They are the guidance plugin's options
`trim_effort_pct`, `trim_hold_s` and `trim_clear_pct`, with the rest in
fix-gateway `src/fixgw/plugins/guidance/trim.py`, and FGCDISC sets them again
on the real servo. The level and wording are Safety and Compliance's review
(#718's owner line; their review on #740). (2) The scale and sign are the
controller's own scaled output, nose up positive, so the guidance computer
never learns a servo's direction or travel (fix-gateway #740,
`doc/inner_loop_keys.md`). An ArduPlane with no output 19 (elevons, a V-tail)
writes no `ILPEFF` and logs that there is no `AP TRIM`. (3) The caution
refuses no mode, disengages nothing and never delays a disconnect (para 45d(4)
prefers the autopilot engaged out of trim); `APTRIM` is 0 while the autopilot
is off (#740). (4) `ILPEFF` is in `fixgw.inner_loop.STATE_KEYS` and `APTRIM`
in the guidance computer's monitor keys, so a database without them turns the
inner loop and the guidance computer off with a log line naming the key, as
for the other `IL*` and `AP*` keys; both ship in the included
`database/inner_loop.yaml` and `database/guidance.yaml` (Architecture on
AER-9006, 2026-12-25). (5) `ILPEFF` is not a trim or control key: `TRIMP` is
the trim's measured position (TRIMSRC1, fix-gateway #785, the trim block
below) and `CTLPTCH` the pilot's pitch control (-1..1); the effort is the
force the servo holds against them. (6) Not caught (Safety and Compliance's
review on #740): a release within about 11 to 20 s of a power or trim change,
or about 20 s of an engage; a standing effort below the limit; a change made
in a sustained turn, until the rollout; and an inner loop that cannot sense
its effort. Automatic trim stays out (CAP-506). FHA row AP-10 credits `AP
TRIM` only where the effort is sensed, and not until FGCDISC's stick-force
measurement; its update in pyEfis `docs/safety/fha_avionics_stack.md` lands
after the merge (AVIONICS). (7) Which inner loops write `ILPEFF`:
`mavlink` with `inner_loop: true`, live, and since ILOOP2 the box,
`ilbox`, in the simulator (the inner-loop block's amendment; fix-gateway
`doc/own_inner_loop.md` section 5). X-Plane's own inner loop on the attitude
bench path (fix-gateway `src/fixgw/plugins/xplane/inner.py`, ATTX1 #771;
the seam D9/ATTSEAM1, #777) writes the other `IL*` keys as a sim writer but
no `ILPEFF`, so on that path `APTRIM` stays 0 and there is no `AP TRIM`. A
provider that can sense its effort writes `ILPEFF` on this key's scale; one
that cannot writes none.

**Provider monitoring declaration (`ILMON`)** -- recorded 2026-12-28 (Bill: the
provider as an interface that brings its own monitoring, fix-gateway #820,
2026-12-28, "I'm thinking like a Java 'Interface' is a contract we implement
where we expect certain things to be in place ... we expect (require?) code that
plugs in to that provider to bring its own independent monitoring pattern to the
table"; ILMON1 promoted with its scope the same day, "promote ILMON1 and
ILMON2", #820; the engage default, in session, relayed on #820 the same day,
"engage and say so would be my reaction until proven otherwise. The FAA might
disagree."; the two refusals and the held heights, Bill's answers to the AER-9300
card, 2026-12-28, "Refuse it" (no bounds or limits), "Refuse it too" (no own
attitude), "Hold until the early caution is measured" (the Soft IFR heights);
the design is fix-gateway `doc/flight_guidance.md` section 9.13; built by
ILMON1, AER-9300, fix-gateway #843). Mints one key, internal to the
autopilot: what an inner-loop provider declares of its own monitoring, which the
guidance computer holds against the installation's monitoring tier at engage.

| Key | Meaning | Writer / derivation |
|---|---|---|
| `ILMON` | `str`, what the inner loop brings of its own monitoring, comma-separated from `BOUNDS,LIMITS,OWNATT,OWNADC,OWNSTATIC,INERTIALV,SIM` (`fixgw.inner_loop.MON`), or `""`; tol 2000 | the inner loop only, the writers of `ILCAPS`: `mavlink` with `inner_loop: true` live; `xplane` (`xplane_inner`) and `ilbox` in the simulator (the inner-loop block's ILOOP2 amendment). Reader: `guidance`, optional: held against the tier at each `AP` or `LVL` engage, what is short said once on `APMSG`; invalid, absent or a word outside the vocabulary credits nothing (`fixgw.inner_loop.declared`) |

**Frozen decisions:** (a) A provider declares on the bus what monitoring it
brings, as a contract it implements; the guidance computer's own monitors are
not the whole of it (Bill, fix-gateway #820, 2026-12-28, above). (b) The
declaration is a key of its own, not words in `ILCAPS`. ILMON1's promoted scope
left the form to Architecture as a 9.1 amendment ("A new `ILCAPS` word is a
FIX-key contract change, so it is a 9.1 amendment and Architecture's ruling",
#820, promoted 2026-12-28); Architecture ruled for the key on AER-9310 and
fix-gateway #843, 2026-12-28. The reasons, on fix-gateway `dev` at `31cedbb7`:
`ILCAPS` says what a provider flies, and is parsed for the levels and for
`APCAPS` (`src/fixgw/plugins/guidance/computer.py` `_pick_levels`, `_caps`);
words in it would change an existing key's vocabulary under its name, where a
new key leaves every release of every `ILCAPS` reader as it was; the providers
write `ILCAPS` `""` while their feed is not fresh (`src/fixgw/plugins/xplane/inner.py`,
`src/fixgw/ilbox/host.py`), and a declaration of what the provider is built with
must not go with it; and the guidance computer reads a provider in another
process, the box over netfix, only from the bus, never from its class (the
inner-loop block's ILOOP2 item (1)). (c) One writer per installation, the
holder of the inner-loop claim, as for every `IL*` state key (the inner-loop
block's frozen decision (b), D1, fix-gateway #619). (d) At engage, on an axis
flown at attitude level, the guidance computer refuses `AP` and `LVL` before it
sends `ENG` in two cases (Bill's AER-9300 answers, above;
`Guidance._contract_refusal`): a provider that declares no `BOUNDS` or no
`LIMITS`, with "AP refused: servo controller has no limits of its own" ("LVL
refused: ..." on an `LVL` press; which word is missing is logged); and one that
declares both but no `OWNATT`, with "AP refused: servo controller has no
attitude sensor of its own". The second is the refusal of the inner-loop
independence check (`doc/flight_guidance.md` 7.2, AC 23.1311-1C para 8.3.2)
extended to a provider that reads the display's AHRS off the bus; 7.2's writer
check stays beside it. (e) Both are waived only for a simulator's provider,
`SIMULATOR` on the holder of the inner-loop keys (`_sim_inner`); never the
config's `monitoring_tier: sim`, and never the bus word `SIM`. There is no
fallback to target level: the attitude-level providers hold their targets as
bounds and do not fly them, so the whole `AP` or `LVL` is refused (9.13). (f)
Every other shortfall engages, and is said once on `APMSG` (Bill's engage
default, above). Target level is not refused for anything `ILMON` declares.

Recorded here and not decided: (1) **The vocabulary.** The seven words and
their meanings are ILMON1's design (`doc/flight_guidance.md` 9.13), from the
questions Bill raised on #820 (2026-12-28: his own attitude sensor, air data's
transducer and static source apart, an inertial or GPS rate as the dissimilar
check); he raised them and has not ruled the list. A word is declared only when
the provider does all of it, and proving a declaration true is ILMON2's
conformance suite (fix-gateway #821). (2) **`SIM` grants nothing.** The
simulator waiver of the independence check stays on the `SIMULATOR` class
attribute, tied to the register by `tests/arch/test_simulator_exemption.py`; a
word on the bus could be written by anything, so the waiver never reads it.
`SIM` only lets the Sim tier say "AP on: config says simulator, servo
controller is real". "This provider
is a simulator's" therefore has two homes, the class attribute and the word,
by design: the box declares `SIM` and has no `SIMULATOR`, since its class is
in another process. (3) **The tiers**, Sim, Soft IFR and Hard IFR, are the
guidance plugin's option `monitoring_tier` (`sim | soft_ifr | hard_ifr`,
`soft_ifr` when absent, any other value stops the start), set once for the
installation and never in flight. What each tier asks (Soft IFR: `BOUNDS` and
`LIMITS` on an axis at attitude level; Hard IFR: those and `OWNATT`, `OWNADC`,
`INERTIALV` and a second lane) are ILMON1's design; the `APMSG` wording of
what engages short is in plain words, with no "inner loop", "lane" or "tier" on
the message line (Bill, AER-9326, 2026-12-29): "AP on: servo controller has no
limits of its own" for a simulator's provider without them, and "AP on, not Hard
IFR equipped: no backup computer, ..." for a Hard IFR installation short; the tier names are the personas' and the inverted order is
Bill's (#820). No lane key exists, so a Hard IFR installation is always said to
have no backup computer until CERT13b to CERT13e build one. **The minimum
use heights per tier are held** (Bill's AER-9300 answer, above): 9.13 keeps the
measured table (`doc/evidence/ilmon1/tier_loss.md`) as the basis and marks it
not published, and no height is a limitation until APMON1's early caution
(fix-gateway #815) is measured, the script re-runs from it, and Bill rules on
the figures again. (4) **What the refusals cost.** The refusals are ruled
(frozen decisions (d) and (e)), and their wording is plain words (Bill,
AER-9326, 2026-12-29); the waiver by `SIMULATOR` and the no-fallback rule are
ILMON1's design in 9.13. Their cost: no shipped aircraft configuration (`xplane_inner`
is a simulator's; ArduPlane flies targets, and with `ahrs` on 7.2 already
refuses it). The box (`ilbox`), over netfix with no `SIMULATOR` and
declaring only `SIM`, can no longer fly attitude level on the bench until its
core holds 9.11's item 1 (ILBOUND1) and the vertical-speed limit (VSLIM1) and it
declares them. (5) **What
each shipped provider declares**: `xplane_inner` `BOUNDS,LIMITS,INERTIALV,SIM`;
`ilbox` `SIM` (its core lacks 9.11's item 1, ILBOUND1, and the vertical-speed
limit, VSLIM1); the MAVLink role `OWNATT,OWNADC`, and nothing with the plugin's
`ahrs` option on, since its attitude and air data are then the display's; the
stand-ins in tests. Each is a class constant, `MON_WORDS`, true of the provider
as built. (6) **Judged at engage only.** A provider whose monitoring changes in
flight is held to the tier again at the next engage; a change on an engaged
axis is neither a disconnect nor said by the guidance computer. The provider
says its own loss on `ILMSG`.

Version skew: every reader and writer of `ILMON` is in fix-gateway, so it
releases as one unit and needs no release order across repos. A guidance
computer from before the key ignores it, and engages as it did. A newer one
beside a provider that writes none (an older build, or a third party's that
does not know the key) reads nothing declared: on an axis flown at attitude
level it refuses `AP` and `LVL` (frozen decision (d)), unless that provider is a
simulator's in this process; at target level it engages as before and says
what the tier is short.
`ILMON` is in `fixgw.inner_loop.STATE_KEYS`, so a database without it turns
each inner loop off at start with a log line naming the key, as for `ILPEFF`
(the trim block's item (4)); and the box over netfix does not open against a
gateway whose database lacks it (`src/fixgw/ilbox/__main__.py`), so the gateway
moves first. The key ships in the included `database/inner_loop.yaml`.

**COM radio requests (`COMSTDFREQSETn`, `COMCMDn`)** -- writers recorded
2026-12-05 (AVIONICS on AER-7362, applying "Writers by class" above; fix-gateway
#412, pyEfis #752). **No FIX key is minted or changed**: both keys are in
fix-gateway `database/com_radio.yaml` (TESS6, AER-7228; `COMCMDd` by Bill's
ruling on AER-7243, 2026-12-03). This block records who writes the two request
keys a COM radio acts on.

| Key | Meaning | Writer / derivation |
|---|---|---|
| `COMSTDFREQSETn` | `int` kHz, the pilot's request to tune radio n's standby side; 0 is ignored, and the radio acts on every write | the panel only: the MGL standby display's knob (pyEfis #731, `encoder_set_key`) and the `com_radio` instrument's knob (pyEfis #752). The panel counts as one writer, so this key has one writer, under class (a)'s rule |
| `COMCMDn` | `str` `"<seq> VERB"`, radio n's command channel; `SWAP` is the only verb | the panel (the MGL standby display's push, and `com_radio`'s flip-flop key and push) and the Tessera COM page's FLIP-FLOP (fix-gateway #300) -- **two writers, under class (c)** |

**Frozen decisions:** (a) The radio's own reports (`COMACTFREQn`,
`COMSTDFREQn`, the names) keep one writer, the radio's adapter. No head
writes them, and a head shows a swap or a tune only when the radio reports
it. (b) The `COMCMDn` grant is closed, as for `APCMD`. fix-gateway's
`COMMAND_KEYS` (`tools/check_key_writers.py:243-248`, `dev` at `cf0dd60`)
names the panel and `tessera` for `COMCMD1` to `COMCMD4`, and fails on any other
writer. A third head needs its own ruling. (c) Unlike `APCMD`/`APCMDSEQ`, the
seq and the verb share one key, so two heads cannot interleave writes across
two keys. The X-Plane adapter acts on every write, not on a change of seq. It
uses a database callback (`src/fixgw/plugins/xplane/com.py`
`_request_callback`, fix-gateway `dev` at `cf0dd60`), so two heads that pick
the same seq still produce two commands. (d) Known residual, recorded here and
not decided: `SWAP` is a toggle. A flip-flop pressed on the glass and on the
Tessera page at the same moment swaps twice and leaves the radio where it was.
Two presses on one head behave the same way. Changing that means changing
Bill's AER-7243 verb, not this record.

**NAV radio requests (`NAVnSTDFREQSET`, `NAVCMDn`)** -- writers recorded
2026-12-08 (AVIONICS on AER-7591, applying "Writers by class" above; fix-gateway
#439, pyEfis #771). **No FIX key is minted or changed**: the keys are NAVR1's,
in fix-gateway `src/fixgw/config/database/ahrs.yaml` (AER-7529, fix-gateway
#424, `doc/nav_radio_keys.md`; the `NAVCMDn` grant by Bill's NAVR1 item,
2026-12-06). This block records who writes the request keys a NAV radio acts on.

| Key | Meaning | Writer / derivation |
|---|---|---|
| `NAVnSTDFREQSET` | `int` kHz, the pilot's request to tune radio n's standby side (50 kHz channels in 108000-117950; the radio refuses and logs any other); the radio acts on every write | the panel only: the `nav_radio` instrument's knob (pyEfis #771). The panel counts as one writer, so this key has one writer, under class (a)'s rule |
| `NAVCMDn` | `str` `"<seq> VERB"`, radio n's command channel; `SWAP` is the only verb | the panel (`nav_radio`'s flip-flop key and push, pyEfis #771) and, once built, the Tessera NAV page (NAVR2) -- **two writers, under class (c)** |

**Frozen decisions:** (a) The radio's own reports (`NAVnFREQ`, `NAVnSTDFREQ`,
`NAVnID`, `NAVnTYPE`) keep one writer, the receiver (X-Plane's NAV adapter, or
`sdr_vor` on its slot). No head writes them, and a head shows a swap or a tune
only when the radio reports it. (b) The `NAVCMDn` grant is closed, as for
`COMCMDn`. fix-gateway's `COMMAND_KEYS` (`tools/check_key_writers.py:254-260`,
`dev` at `8ed2b38`) names the panel and `tessera` for `NAVCMD1` and `NAVCMD2`,
and fails on any other writer. A third head needs its own ruling. (c) As for
`COMCMDn`, the seq and the verb share one key, so two heads cannot interleave
writes across two keys. Both receivers act on every write, not on a change of
seq. Each uses a database callback (`src/fixgw/plugins/xplane/nav.py:195` and
`src/fixgw/plugins/sdr_vor/__init__.py:262`, `_request_callback`, fix-gateway
`dev` at `8ed2b38`), and the item's value setter fires its callbacks on every
write (`src/fixgw/database.py:257-270`), so two heads that pick the same seq
still produce two commands. (d) Known residual, recorded here and not decided:
the same as `COMCMDn`'s (d). `SWAP` is a toggle, so near-simultaneous
flip-flops on two heads swap twice. `NAVnFREQSET` (the active-side request,
`src/fixgw/database/writers.yaml:2830,2846`) has no writer yet. A head that
takes it is a new entry here.

**Transponder control (`XPDRCODE`, `XPDRMODE`, `XPDRREPLY`, `XPDRIDENT`,
`XPDRALT`, `XPDRADSB`, `XPDRFLTID`, `XPDRSPECIAL`, `XPDRCMD`)** -- keys ruled
2026-12-18 (Bill; card 94c4716a on promotion packet AER-8398, recorded on
fix-gateway#604: "mint the nine `XPDR*` keys as Architecture amended them
(spec `doc/transponder_control_spec.md` section 4, A1-A8 on AER-8341), with no
air/ground key"); the `XPDRCMD` grant ruled 2026-12-18 (Elon, AER-8418, under
ORG-019). Minted by XPDR1 (AER-8407, fix-gateway #618) in
`src/fixgw/config/database/transponder.yaml`; the one live key and verb table
is fix-gateway `doc/transponder_keys.md`. The contract is XPDR0's (AER-8334,
fix-gateway #590 and #602), passed by Architecture with amendments A1-A8 on
AER-8341, 2026-12-17. One transponder per aircraft, so no key carries an index.

| Key | Meaning | Writer / derivation |
|---|---|---|
| `XPDRCODE` | `int` 0-7777, the code as four octal digits written in decimal (1200 is 1200); a reported code with a digit 8 or 9 is written `fail` | the transponder adapter, one writer (class (a)): the X-Plane `xpdr` adapter is its `sim` writer; with the transponder on CAN-FIX, `canfix` (`transponder: on_can`, from 1236) is its `writers` entry (XPDR6) |
| `XPDRMODE` | `int` enum: 0 OFF, 1 STBY, 2 ON, 3 ALT, 4 GND, 5 TEST; what the box is doing, including a GND it chose itself | the transponder adapter |
| `XPDRREPLY` | `bool`, the reply indicator: true while the transponder replies, so false in OFF and STBY | the transponder adapter |
| `XPDRIDENT` | `bool`, true while the IDENT period runs | the transponder adapter |
| `XPDRALT` | `int` ft, -1000 to 126700, the pressure altitude the box transmits in 100 ft steps | the transponder adapter, when the box reports it: `canfix` from 1239 with the transponder on CAN-FIX (XPDR6); no writer on the sim bench, which reports none |
| `XPDRADSB` | `bool`, ADS-B Out transmitting; `fail` on a reported ADS-B Out fault | as `XPDRALT`, from 1237 b5, failed by b7 |
| `XPDRFLTID` | `str` up to 8 characters, the flight ID the box transmits | the transponder adapter |
| `XPDRSPECIAL` | `int` enum: 0 none, 1 7500, 2 7600-7677, 3 7700-7776, 4 7777 (AIM 4-1-20.e); carries `XPDRCODE`'s flags | `compute`, function `xpdr_special`, one writer |
| `XPDRCMD` | `str` `"<seq> VERB [arg]"`: `CODE dddd`, `VFR`, `MODE OFF\|STBY\|ON\|ALT\|GND`, `IDENT`, `FLTID id`; tol 0 | the panel and the Tessera XPDR page -- **two writers, under class (c)** |

**Frozen decisions:** (a) The transponder reports, the pilot asks. Every
reported key has one writer, the transponder's adapter, and a head shows the
report, never a request; there is no acknowledgement key (Bill's 2026-12-18
ruling, spec 4.1). (b) A code is a verb on the command channel, sent whole,
never digit by digit, and there is no `...SET` key (spec 4.2 call 1, in Bill's
ruling). (c) IDENT is the `IDENT` verb, one write per press; there is no
boolean IDENT key that a reader must reset (spec 4.2 call 2, in Bill's ruling).
(d) `XPDRSPECIAL` is a key with one writer, `compute`, so the two heads agree
and a box adapter replacing X-Plane changes nothing; it carries `XPDRCODE`'s
old, bad and fail flags, so a stale code is annunciated as neither an
emergency nor none (spec 4.2 call 3 and 4.4, in Bill's ruling). (e) No code is
refused for being a special code; the heads annunciate it from `XPDRSPECIAL`.
The transponder refuses only a code with a digit 8 or 9 or a verb it does not
have, and logs it; nothing is clamped (spec 4.1, in Bill's ruling). (f) The VFR
code is the transponder's configuration (the X-Plane adapter's `vfr_code`), not
a key; a VFR code changed from the glass would be a new key (A1, in Bill's
ruling). (g) No air/ground key (Bill's ruling, in words). `XPDRMODE` reports
the box's own air/ground choice; a box that needs a squat input from the
gateway needs a new key first. (h) `XPDRALT` is never `PALT` standing in: no
register row and no head puts `PALT` in its place (spec 5.1, passed on
AER-8341 item 5; the key's meaning as minted under Bill's ruling). (i) The `XPDRCMD`
grant is closed: fix-gateway `COMMAND_KEYS` names the panel and `tessera`
(`tools/check_key_writers.py:275` at PR #618 head `6f8bd356`), and a CAN
control head (XPDR6), a box plugin writing the channel, or any third writer
needs its own ruling (Elon, AER-8418, 2026-12-18). Every verb but `IDENT` is an
absolute target, and the transponder acts on every write, not on a change of
seq. (j) Known residual, accepted with the grant (Elon, AER-8418): two heads
entering different codes at once both land, in arrival order; the transponder
reports the last, and both heads show that report within the adapter's 2 s
settle. Two `IDENT`s from two heads are two presses, as `COMCMDn`'s (d).
(k) CAN-FIX carries the transponder in canfix plugin code, not `map.yaml`
rows, and canfix is the transponder adapter when the transponder is on CAN
(Bill, 2026-12-18, promotion packet AER-8398: XPDR6, fix-gateway #606, whose
spec block names canfix that installation's `writers: [canfix]` entry; built
by fix-gateway #635, AER-8507). canfix's `transponder:` setting names the
installation, and ships `none`
(`src/fixgw/config/connections/canfix.yaml:25` at #635 head `96771871`).
`on_can`: canfix writes every reported key from 1236-1239 and reads `XPDRCMD`,
which it sends as 274 b0-b4, b6, b7, 308 and 1238. `not_on_can`: canfix only
reads the keys and sends the fresh ones on 1236-1239. canfix and the X-Plane
adapter are alternative installations of one transponder, as every `sim`
writer is the alternative to its key's live writer (`YDENG`, `writers:
[guidance]`, `sim: [xplane]`); the register counts `sim` outside the live
writers (`tools/check_key_writers.py:1391` on `dev` `ba8dac79`), so class (a) holds with no
`select`. Configuration, not a selector, keeps them apart: a gateway set to
both writes from both, and the database logs the second-writer warning naming
each (`src/fixgw/database.py:177` on `dev`, PROV6). canfix writing `XPDRCMD` from a CAN
control head's 274 is still outside the grant in (i).

**AHRS pitch offset (`PITCHSET`)** -- writer recorded 2026-12-10 (AVIONICS on
AER-7731, applying "Writers by class" above; fix-gateway #448 and #486, pyEfis
#818). **No FIX key is minted, and its meaning does not change**: `PITCHSET` is
in fix-gateway `src/fixgw/config/database/ahrs.yaml:982-989` (`dev` at
`fbac4663`), a `float` in `deg`, -10.0 to 10.0, `tol` 0, restored at start by
`state_persist`. The rulings are Bill's of 2026-12-06: PSET1 (fix-gateway #316)
took it off the baro knob and set the +/-10 deg bound, and PSET2 (pyEfis #761)
put it in the pyEfis system menu, "configurable live in the aircraft, but
rarely seen or touched in any way". This block records who writes it.

| Key | Meaning | Writer / derivation |
|---|---|---|
| `PITCHSET` | an installation value: the degrees `rpi_bno055` adds to its sensor's pitch before it writes `PITCH`, to trim for how the AHRS is mounted; positive raises the displayed nose | the panel only: the pyEfis system menu's Setup page (`src/pyefis/pitch_offset.py`, pyEfis #818). The panel counts as one writer, so this key has one writer, under class (a)'s rule. `state_persist` restores the saved value at start; it relays, and is not a second writer |

**Frozen decisions:** (a) One writer, the panel (PSET2). No knob, button or
external device writes it (PSET1), and it is not one of class (b)'s shared
pilot settings. (b) The bound is the key's range, +/-10 deg (PSET1). The
database clamps a write to it, and `rpi_bno055` clamps what it applies to the
same bound, so a wider range in a custom database cannot pass it. (c) An old,
bad or failed offset applies nothing (PSET1). (d) The panel writes it only on a
confirmed change, never while the pilot adjusts, and shows the value the
gateway reads back (PSET2's scope, promoted by Bill). (e) Recorded here and not
decided: only `rpi_bno055` reads `PITCHSET` today. Every other attitude source
ignores it, so on those installs a set offset moves nothing. The step the menu
uses (0.1 deg, and `rpi_bno055` applying the fraction) is Bill's open question
on AER-7747; this block records the key, not the step.

**Heading (`HEAD`) writers: Dynon added** -- writers recorded 2026-12-12 (Bill; card
d3d0ebac on AER-7848, accepted 2026-12-12; BACKLOG BRF43, fix-gateway #460 and #519).
**No FIX key is minted or changed.** `HEAD` stays magnetic heading, `deg`, `0-359.9`
(fix-gateway `src/fixgw/config/database/ahrs.yaml:164`). This block records one more
writer on `HEAD`'s entry in the multi-writer baseline, an exception to class (a) of
"Writers by class" above.

| Key | Meaning | Writer / derivation |
|---|---|---|
| `HEAD` | Magnetic heading. Readers: pyEfis's HSI rose (`instruments/hsi/__init__.py:3025`), `compute`'s ADF bearing `ADF1BRG`, and `gdl90_out`'s ForeFlight AHRS message | baseline writers `canfix`, `mavlink`, `rpi_bno055` and `stratux`, and now `dynon`: the D10/D100 serial heading field, 000-359 (`src/fixgw/plugins/dynon/__init__.py:72-73` at fix-gateway #519 `a99c225c`) |
| `YAW` | Unchanged | `dynon` no longer writes it. It wrote the heading there, and the key's `-180..180` range clamped every heading past 180. `mavlink` stays its one writer, so `YAW` leaves the baseline: 53 keys go to 52 (`tests/arch/key_writers_baseline.yaml:9,45` at `a99c225c`) |

**Frozen decisions:** (a) This moves Dynon's existing heading to the right key. In
practice it adds no new rival source: each of these plugins is an install's attitude
source, and Dynon is already a baseline writer of `PITCH`, `ROLL`, `ROT`, `ALAT`,
`VS`, `ALT` and `PALT`. (b) Known residual, recorded here and not decided: two of
these writers enabled on one install still race on `HEAD`, as they already do on
`PITCH` and `ROLL`. The class (a) remedy is a heading `select` over per-source keys.
That needs new keys, so it is a separate backlog item. (c) `HEAD`'s grant is
closed. `tools/check_key_writers.py` fails on any writer not in the baseline, and
the baseline only shrinks. A sixth `HEAD` writer needs its own ruling. (d) Dynon's
datum is recorded as magnetic (`writers.yaml` `HEAD` cell, `dynon`), but nobody
has checked it against Dynon's serial spec.

**Trim position (`TRIMP`, `TRIMR`, `TRIMY`)** -- meaning ruled 2026-12-25 (Bill,
in session, promoting TRIMSRC1, fix-gateway #722: "I have no real usable trim
indication in X-Plane or pyEfis"; its scope makes the keys "a measured position"
and leaves the sign, the range and what the buttons use to the item; CAP-506).
Written by fix-gateway #785 (rebuilt from #744). **No FIX key is minted.** The three keys keep their
names, `float`, `-100` to `100`, `initial` 0, no `tol`
(fix-gateway `src/fixgw/config/database/trims.yaml`). This block records what
they mean and who writes them.

| Key | Meaning | Writer / derivation |
|---|---|---|
| `TRIMP` | where the pitch trim is: percent of the travel from neutral to the stop on that side, + nose up | the trim system's position source. On the sim bench, `xplane` (`sim` column): `sim/cockpit2/controls/elevator_trim`, a ratio, times 100 (`src/fixgw/plugins/xplane/trim.py`). On an aircraft, a trim position sensor: CAN-FIX Pitch Trim Control Position (786) through `canfix`, not yet mapped, or an analog input scaled between the measured stops |
| `TRIMR` | the same for roll, + right wing down | the same: `aileron_trim`; CAN-FIX 787 |
| `TRIMY` | the same for yaw, + nose right | the same: `rudder_trim`; CAN-FIX 788 |

Readers: pyEfis's trim gauges (`config/includes/trim/*`), and the trim
indicator to come (TRIMIND1, pyEfis #1019).

**Frozen decisions:** (a) The keys are a measured position, never a request
(Bill's #722 scope). A trim switch or button is a request and goes on its own
key. CAN-FIX names one, Trim Switches (258-259, FIX id `TRIMSW`), but it is not
minted: that is BACKLOG TRIMSW1, waiting on Bill. (b) Percent of travel to the
stop on that side, as CAN-FIX's Trim Control Position (786-788, -100 to 100).
100 is the stop, never a fixed angle, so uneven stops each keep their own 100.
CAN-FIX's Trim Position (898-900, degrees) is a different quantity and does not
go on these keys. CAN-FIX gives 786-788 no sign; the signs in the table are
fix-gateway's (#722 asks for "stated sign and range", `doc/trim_keys.md`), and
a CAN-FIX trim node is mapped to them. (c) A writer holds the keys old while it
has no fresh measurement, and writes them failed on a value that is not a
number (#722 scope: "gone old when the sim stops"). The `xplane` writer holds
them old from start until the sim answers, and after 1 s of silence. (d) One
writer at a time. `mavlink` with `inner_loop` (FGC1) writes none of them and
sends none to ArduPlane (`Mav.sendTrims`). Beside a `mavlink` plugin without
`inner_loop`, the `xplane` writer writes nothing and logs it once.

**Recorded here and not decided:** (e) The `mavlink` plugin's legacy path (no
`inner_loop`) is still the keys' live writer in `writers.yaml`, and what it
writes is not the trim: ArduPlane's servo outputs, and in its TRIM mode the
buttons' last setting, sent to ArduPlane as stick input. Nobody runs it with a
trim indicator today. It leaves these keys with TRIMSW1, or by its own item.
(f) Until TRIMSW1, pyEfis's stock trim buttons (`config/databindings/stock.yaml`,
`config/buttons/trim-*`) still write these keys. Beside the `xplane` writer the
sim's next reply, within 0.1 s at the shipped `dataref_hz`, replaces a press;
nothing reaches the sim. The yaw centre button sets `TRIMY` to 1, not 0
(`stock.yaml:77`). (g) Release order: the names, units and range do not change,
so a previous pyEfis on any tier reads the sim's trim correctly from a gateway
with #785. The reverse is the risk: a gateway without #785 never writes the
keys on the bench, and they read 0 with no flag, which a trim indicator would
show as neutral. fix-gateway #785 reaches each tier before TRIMIND1 does.

**Commanded turn direction (`FPLTURN`)** -- ratified 2026-11-14 (Bill; minted
2026-11-13 under the §9 governing rule by AVIONICS as the fix-gateway engine
owner, AER-4541, QA1 F3; fix-gateway #171). On the KSSF RNAV 28 missed approach the CA climb is followed
by DF GANLE, coded RIGHT, about 125 deg left of the climb-out. The engine
steered straight to GANLE, so a coupled autopilot turned left, the short way,
and nothing on the glass said RIGHT TURN. The engine now flies a coded DF turn
as a turn circle, then the line from its tangent point, and publishes the turn
it is flying.

| Key | Meaning | Writer / derivation |
|---|---|---|
| `FPLTURN` | `str`, `"L"` / `"R"` / `""`: commanded turn direction on the active leg. `"L"`/`"R"` while the engine flies the coded turn that opens a DF (`LEGPHASE_DF_TURN`), `""` otherwise and during failed guidance | fix-gateway flight-plan engine -- **exactly one writer** |

**Frozen decisions:** (a) The coded direction stays in the route slot as
`FPLfTURN`; no new slot key. On a DF it is optional: `""` (or CIFP's `E`) means
the short way, unlike arcs, holds and PI, where a blank is `BADTURN`. (b) The
display annunciates `FPLTURN` and never derives it from `FPLfTURN` and the
track. (c) An **absent** `FPLTURN` (an older gateway) shows no annunciation,
which is the behaviour from before the key. (d) Scope is the DF turn; the engine
may later set it for hold and PI turns. How the annunciation looks is Bill's
(PA9, AER-1608). The guidance rule itself is row "DF with a coded turn
direction" in `makerplane/briefs/flight_plan_plan.md` section 3.3.1
(maos-workspace).

**Charted variation of a coded course (`FPLfCRSVAR`)** -- ruled 2026-12-31 (Bill,
in session: "Yes please", filing BACKLOG CRSVAR2 as ready, fix-gateway#898, whose
row leaves the key's name and blank value to Architecture); name and blank
confirmed by Architecture on AER-9667, 2027-01-01. Built in fix-gateway CRSVAR2
(AER-9665); the editor half is pyEfis CRSVAR3; the pack value is makerplane-data
CRSVAR1 (#532, #534, `docs/course_variation.md`). The engine made every coded
magnetic course true with the live `MAGVAR`, but the course was charted in
another variation: 2.1 deg off at KHKY, over 2 deg on 609 of 2,272 CIFP 2613
finals. A route slot now carries the variation its course was charted in.

| Key | Meaning | Writer / derivation |
|---|---|---|
| `FPLfCRSVAR` (`FPL1..100CRSVAR`) | `str`, `initial` `""`, `tol` 0. The magnetic variation `FPLfCRS` was charted in: degrees, positive west, the sign of `MAGVAR`, as a decimal (`"6.0"`, `"-15.0"`, `"0.0"`). `""` = none | The route block's writers, as `FPLfTURN`: the pyEfis editor, `demo` (`sim/fplroute`, which writes `""`), and the engine republishing a restored plan. The engine applies it and never derives it |

**Frozen decisions:** (a) `FPLfCRS` keeps its meaning: the charted magnetic
number the pilot reads. The variation is a second field beside it, not a true
course in its place, so one course has one shape (Architecture, AER-9667). (b)
Wherever the engine makes a coded course true (CF/CA/FA legs, holds, a
procedure turn and its inbound course, hold entry, the CF anchor of a turn
anticipation) it uses the slot's variation. A PI takes the variation of the CF
slot its inbound course comes from (fix-gateway#898 scope). (c) The courses the
engine puts out, `FPLCRS` and the keys that follow it, stay true plus the live
`MAGVAR`, because the guidance computer takes `MAGVAR` off again to fly them.
The HSI may read a degree or two off the charted number; the docs say why
(#898 scope). No output key changes units, scale or enumeration. (d) A string,
not a float: `0.0` is a coded value on the agonic line (116 airports), and the
bus has no null. `""` is none, as `FPLfALT` and `FPLfTURN` (Architecture,
AER-9667). With none, the engine uses the live `MAGVAR`, exactly as before the
key: a pilot-typed course, a pilot-built hold, an older editor or an older pack
(#898 scope). (e) Anything other than `""` that is not a finite number in
-180..180 rejects the whole route with `BADVAR` on `FPLMSG` (guardrail 1,
`makerplane/briefs/procedures_and_airways_plan.md` section 9: never a partial
load, never a guess). A good value on a leg with no coded course is ignored.
(f) Per slot, not per procedure: a VOR final needs the VOR's own declination
(with the airport's value, 100 of 171 are over 2 deg off; makerplane-data#534).
(g) It is saved with the plan and republished on restore (#898 scope: "the
saved plan and a restart mid-leg keep the value").

**Version skew** (Architecture, AER-9667): fix-gateway releases first. A
gateway with the key and an older pyEfis reads `""` on every slot, which is
today's behaviour. A newer pyEfis probes for the key and, on an older gateway,
neither writes nor reads it (as `FPLSkPID`). Every writer of the route block
writes `FPLfCRSVAR` on every slot it writes, `""` included, so a value never
outlives its plan. The one gap is a pyEfis rolled back behind a CRSVAR gateway:
its commits leave a restored plan's values on reused slots, at most the
charted-to-live difference on coded-course legs, until the gateway restarts
with no saved plan or a current editor commits.

**Vertical guidance outputs (`FPLAPRLVL`, `FPLVMODE`, `FPLVDEV`, `FPLVDEVFS`,
`FPLVDEVV`, `FPLVFLGC`, `FPLGSI`, `FPLGSV`)** -- ratified 2026-12-23 (Bill;
card `ca0ca127` on AER-8753, VNAV2a; fix-gateway `doc/vertical_guidance_keys.md`,
fix-gateway#665; split of VNAV2, fix-gateway#276). The flight plan engine's vertical half: the approach service
level, and one vertical deviation that the approach glidepath and pyEfis#470's
en-route descent path share. Every key has one writer, the `flightplan` engine. None
is on fix-gateway `dev` yet: VNAV2b mints them in `database/flightplan.yaml`.

| Key | Meaning | Writer / derivation |
|---|---|---|
| `FPLAPRLVL` | `str`, `LPV`/`LP+V`/`LP`/`LNAV/VNAV`/`LNAV+V`/`LNAV`/`""`: approach service level. Best available while armed; latched at activation and held until the missed approach or a reload | flight plan engine -- **one writer** |
| `FPLVMODE` | `str`, `GP`/`VPATH`/`""`: the path the deviation measures from | flight plan engine |
| `FPLVDEV` | `float`, ft, positive = above the path | flight plan engine |
| `FPLVDEVFS` | `float`, ft: full-scale deviation | flight plan engine; on `GP`, angular +-0.25 x GPA about the GPIP, clamped 492 ft outer, 49 ft (LPV) or 148 ft inner |
| `FPLVDEVV` | `float` 0/1: deviation valid | flight plan engine |
| `FPLVFLGC` | `int` 0-6: vertical flag cause, 0 = no flag (1 no 3-D fix, 2 lateral integrity lost, 3 no VPL, 4 VPL over VAL, 5 altitude input lost, 6 other) | flight plan engine |
| `FPLGSI` / `FPLGSV` | `float`: `-FPLVDEV/FPLVDEVFS` clamped, positive = below, and `FPLVDEVV`, while `FPLVMODE` = `GP`; 0 otherwise | flight plan engine; the internal-plan slot of the `GPSGSI`/`GPSGSV` `GPSSRC` selects |

**Frozen decisions:** (a) Hold and flag (Bill, 2026-12-15, AER-7987; AIM
1-1-18.d.2 NOTE): the level is chosen at activation and held; lost integrity
sets `FPLVFLGC` and clears `FPLVDEVV`, and the level never changes on its own.
(b) Approved and advisory are separate values (`LNAV+V`, `LP+V`; AC 20-138D
Change 2 para 4-3c), never one "glidepath valid" bit. (c) "No vertical
guidance" is `FPLVMODE` `""` or `FPLVDEVV` 0 with `FPLVFLGC` 0; "vertical flag"
is `FPLVFLGC` non-zero. The display reads which; it derives neither. (d) `GSI`,
`GSV`, `EXTGSI` and `EXTGSV` keep their meaning; only the internal-plan slot of
the `GPSGSI`/`GPSGSV` selects changes, from 0 to `FPLGSI`/`FPLGSV`. `VPATH`
never reaches `GSI`. (e) Every `GP` level is flown on geometric altitude, never
barometric, so no temperature limit applies to it; a baro-VNAV path would be a
new `FPLVMODE` value. (f) The full-scale clamps are taken from Garmin's
description of DO-229 behaviour, accepted by Bill as an assumption. (g) An
**absent** key (an older gateway) leaves the glass as before VNAV2: no internal
glidepath and an LNAV annunciation. (h) Additive only.

**Coded procedure idents (`FPLSfPID`, `FPLSfTRN`, `FPLSfRWY`)** -- ruled
2026-12-11 (Bill, in session: decision 3 of `xplane_fpl_sync.md` section 10,
"procedure idents on the bus, not en-route only"; FPLX7 promoted by Bill,
fix-gateway #283; built in fix-gateway #532 and pyEfis #853, AER-7812). They are
three optional keys on the segment table, on its own index `f`, in
`src/fixgw/config/database/flightplan.yaml:364-391` (fix-gateway #532 at
`7bebc17`) and in `doc/flightplan_keys.md`, "Coded procedure idents (FPLX7)".
`FPLSfID` is a display name, and it cannot be turned back into the coded ident
another navigator needs: approach prefixes `D` and `S` both read `VORDME`, and
the name is cut at 24 characters (brief section 5.3).

| Key | Meaning | Writer / derivation |
|---|---|---|
| `FPLSfPID` | `str`, `tol` 0: a procedure row's coded procedure ident, as the navdata codes it (`R30`, `S29`, `FLOUT5`) | the pyEfis flight plan editor (`FixBridge.publish`); the demo's route generator (sim); the flight-plan engine republishes it on restore (relay) |
| `FPLSfTRN` | `str`, `tol` 0: the coded en-route transition (`GVO`); `""` for none or vectors | as `FPLSfPID` |
| `FPLSfRWY` | `str`, `tol` 0: a SID's departure runway, a STAR's runway transition, a straight-in approach's runway (`RW30`); `""` for none | as `FPLSfPID` |

**Frozen decisions** ((a) and (c) from the 2026-12-11 ruling and the item Bill
promoted; (b) set in the build, fix-gateway #532, and Architecture's review of
it, 2026-12-13; (d) as marked): (a) New keys. `FPLSfID` keeps its meaning as the
display name, and no reader rebuilds a coded ident from it. (b) A missed row
repeats its approach's three. `""` means not known, never a guess. The engine
reads the three on procedure rows only, so a waypoint or airway row has none.
(c) The one reader
today is the X-Plane crossfill, through `fpl.loaded_plan`. It sends a
procedure by these keys and checks every leg X-Plane builds against the plan's
slots, so a code that does not match rolls the whole plan back by name.
(d) Recorded here, not decided: the release order is fix-gateway first, then
pyEfis (#853 probes for the keys and writes none without them). A pyEfis from
before FPLX7 writes six fields a row and leaves these three alone. Its
procedure rows then keep what is on the bus, and (c) bounds the result. S-coded
VOR/DME approaches that the sim's licensed data does not hold under that ident
are refused by name (Bill accepted this on the AER-7812 card, 2026-12-13).

**Map layer toggles (`MAPAIRPORTS` ... `MAPRIVERS`)** -- ruled 2026-12-01
(Bill on AER-7052, CAP-217: one-tap per-layer toggles whose state persists and
agrees across maps, with where that state lives left to Architecture;
Architecture on AER-7097, maos-workspace register section 7.8; BACKLOG DCLTR8,
fix-gateway #362, built in fix-gateway #365). One shared bool key per
moving-map layer, named `MAP` plus the layer id in capitals, as `MAPTERRAIN`
already is. All `bool`, `tol 0`. Each `initial` is the layer's `default_on` in
pyEfis `instruments/map/layers`.

| Key | Meaning | Writer / derivation |
|---|---|---|
| `MAPAIRPORTS` | Airports layer shown (`initial` true) | The panel (pyEfis map) -- **exactly one live writer**; `state_persist` restores it at start |
| `MAPAIRSPACE` | Airspace layer shown (`initial` true) | Same (added under decision (b) with CAP-204: AIRSP4, fix-gateway #438) |
| `MAPFIXES` | Fixes layer shown (`initial` false) | Same |
| `MAPNAVAIDS` | Navaids layer shown (`initial` true) | Same |
| `MAPAIRWAYS` | Airways layer shown (`initial` false) | Same |
| `MAPROADS` | Roads layer shown (`initial` true) | Same |
| `MAPRIVERS` | Rivers layer shown (`initial` true) | Same |

**Frozen decisions:** (a) The keys are shared, with no `{id}` suffix, as
`MAPRANGE` and `MAPDCLTR` are, so every map and head shows the same layers.
(b) The name is mechanical (`MAP` + layer id), so one map option binds every
layer, and a new layer adds a key, not a name table. `MAPAIRSPACE` follows with
CAP-204. (c) One key per layer, not a bitmask: the binding layer has no bit
verb, and a bitmask needs a read-modify-write on one key from two threads.
(d) The panel is the only live writer. The `state_persist` restore is a relay,
not a second source (fix-gateway `tools/check_key_writers.py`, `RELAY`): it
writes the panel's saved value back once at start, as it does for `NAVSRC`. The
persisted value wins over a display's first-paint seed (makerplane-data
`docs/control_bindings.md` section 11, decision 3). (e) No Tessera key and no
CAN-FIX change; whether a Tessera page carries the toggles is a page-layout
call for later. `MAPTERRAIN`, `MAPDCLTR` and the range keys are unchanged by
this block.

**Map style and weather and traffic layers (`MAPSTYLE`, `MAPRADAR`,
`MAPMETAR`, `MAPTRAFFIC`)** -- ruled 2026-12-05 (Bill promoted fix-gateway
#413 with these four names, "Please proceed"; CAP-217, MAPCTL1; Architecture
passed the design on AER-7393; built in fix-gateway #418, merge `3156120`).
Four more shared map keys beside the layer toggles above.

| Key | Meaning | Writer / derivation |
|---|---|---|
| `MAPSTYLE` | `int` 0-1, `initial` 0: an index into pyEfis `map_layers.MAP_STYLES` (0 standard, 1 nav only) | The pyEfis map only (`pyefis/instruments/map`); `state_persist` restores it at start, as a relay |
| `MAPRADAR` | `bool`, FIS-B NEXRAD layer shown (`initial` false) | Same |
| `MAPMETAR` | `bool`, METAR flight-category layer shown (`initial` false) | Same |
| `MAPTRAFFIC` | `bool`, ADS-B traffic layer shown (`initial` true) | Same |

Each `initial` is the layer's `default_on` in pyEfis. Readers: any map whose
screen binds them, and the Tessera map page (TESS9).

**Frozen decisions:** (a) One value shared by every bound map and head, as
`MAPRANGE` and the layer toggle keys are. (b) A key that is absent leaves the
layer on its local screen option, so fix-gateway releases before pyEfis
MAPCTL2 at each tier. (c) The key names are fixed by the promoted spec. They do
not follow pyEfis's derived `MAP<layer.id>` names (`MAPNEXRAD`,
`MAPFLIGHT_CATEGORY`), so MAPCTL2 carries the name on the layer. That `MAPTRAFFIC`
may turn traffic off at all is MAPCTL3's ruling (Bill, 2026-12-05, option (c)
over MAP-DCL-001, pyEfis #756); this block fixes only the key.

**GPS horizontal accuracy (`GPS_ACCURACY_HORIZ`)** -- meaning ratified
2026-11-25 (Bill; card `8360436f` on AER-6461; SRC4, AER-6455; fix-gateway
#246, merge `bfb7e0a`). The receiver's **95 % horizontal position accuracy**,
in feet: AC 20-138D's HFOM (appendix 4, A4-9), the EPU that GDL-90's NACp is
graded on. **Not a protection level.** Integrity is HPL against the alert limit
(AC 20-138D appendix 1), and no key carries HPL. Writers today: `gpsd` (`epx`,
a longitude error of unstated certainty), `mavlink` (`h_acc`, statistic
unstated), and `demo` (a constant 30 ft). Each declares its statistic in
`writers.yaml`. Consumers: the flight plan engine's `FPLINTEG` gate, which
compares it against the HAL as a stand-in for HPL, and gdl90_out's NACp.

**Frozen decisions:** (a) The key is the 95 % horizontal accuracy (HFOM), in
feet. (b) It is not a protection level. Not decided here: whether to add an
HPL key for the engine's integrity gate, and how the gpsd and mavlink writers
come to report a 95 % figure. The key's type, range and timeout stay in
`database/ahrs.yaml`, unchanged by this block.

**Moving-map range (`MAPRANGE`)** -- meaning ratified 2026-11-26 (Bill, AER-6622:
"Map range can carry nautical miles. I think that's a useful change."; MAPNM1,
fix-gateway#293; fix-gateway #337 merged at `2154b300`, pyEfis #665 at `cedfc15a`,
makerplane-data #268 at `2a32ac0a`). The key was an index into each map's own
`range_ladder`, so its initial 2 was 10 NM on the default ladder and 50 NM on a
screen with another ladder, and a panel key could show only the rung number. It now
carries the range itself.

| Key | Meaning | Writer / derivation |
|---|---|---|
| `MAPRANGE` | `float`, **NM**: the moving map's range, initial 10 | The panel only: the bound map (its own zoom, including pyEfis's RANGE -/+ `step value` action, which steps it) and the kiosk's visitor reset. Readers: the Tessera page, and any other map bound to it |

**Frozen decisions:** (a) The value is the range in NM, the same on every screen.
A map bound to it seeds it with its configured range when it binds, and publishes
its range after a pinch, wheel, rail or knob zoom, a free value included. (b) A
write from elsewhere lands on the receiving map's nearest rung, and that map does
not publish the snapped value back. (c) A rung step belongs to the map, which owns
the ladder: RANGE -/+ use the `step value` action, never a fixed delta on the key.
(d) External controls (Tessera, Knobster) reach the key only through pyEfis
actions, so the panel, which counts as one writer in every class ("Writers by
class" above), is its only writer. It is not on the closed pilot-setting list (b).
(e) Every moving map the configurator writes carries
`range_key: MAPRANGE` (Bill, card 020609cf on AER-6705). Known wrong case, accepted
there: two maps on one screen zoom together. This block replaces the ladder-index
meaning of `control_bindings.md` `index_ladder` for this key. Its type, range and
initial value stay in fix-gateway `config/database/custom.yaml`.

**X-Plane flight plan crossfill (`XFILL`, `XFSTAT`, `XFMSG`)** -- ruled 2026-12-01
(Bill promoted FPLX4, fix-gateway #281, with its scope and the five corrections
of brief FPLX1 section 4.7: issue comment 7330985123; maos-workspace
`makerplane/briefs/xplane_fpl_sync.md` sections 3.3, 4.4, 5 and 8; built in
fix-gateway #398, AER-7315; `Architecture: pass` on #398, 2026-12-04). The plan
the engine has loaded goes to X-Plane's navigator through the in-sim plugin
`xplane-fpl-bridge`. It is read back and checked, or rolled back whole.

| Key | Meaning | Writer / derivation |
|---|---|---|
| `XFILL` | `int` 0 off, 1 send, 2 both ways (FPLX6, below); `initial` 1, because the shipped `crossfill:` block is off; persisted | The panel -- **one writer**. No control ships yet (`writers.yaml` `no_writer`); `state_persist` restores it at start, as a relay |
| `XFSTAT` | `int` 0 no link, 1 in step, 2 syncing, 3 partial, 4 differ; `tol` 3000, rewritten on every plugin heartbeat so it goes old when X-Plane stops | The `xplane` plugin's crossfill adapter -- **one writer** |
| `XFMSG` | `str`, the last crossfill message (`XP SENT 6`, `XP NO APPROACH`, `XP NO FIX BLOSS`), `""` when there is nothing to say | Same |

**Frozen decisions** (each from the 2026-12-01 promotion of #281 above): (a) Only
a commit the engine accepted is sent. The adapter acts on `FPLLDSEQ` and reads the
plan through the shared `fpl.loaded_plan`, never through the slots directly, so
the `FPLLDSEQ == FPLSEQ` gate lives in one place (scope: "push on each new
`FPLLDSEQ` (never a refused commit)"). (b) The whole plan or none: any read-back
failure rolls X-Plane back to the plan it had. That covers a missing ident, an
extra entry, a requested fix that comes back as a lat/lon entry (type 2048), and
a position past 0.5 nm (1 nm for an airport) (scope; brief 5.5 as corrected by
4.7 item 1). (c) Plans compare by content, as (ident, type, airway) in order,
never as text, so an echo or a same-route recommit is not sent again (scope:
"canonical-form echo suppression (section 3.3)"). (d) A crossfill message never
goes on `FPLMSG`, which keeps the engine as its only writer (scope: the three
new keys; brief 5.5). (e) This slice only sends. An edit made in the sim is
reported (`XFSTAT` 4, `XP EDITED IN SIM`), never imported; the way back is FPLX6
(item title: "one-way push"). (f) A part of our plan that does not cross (a SID,
STAR or approach, until FPLX7) reads partial and is named on `XFMSG`, never
dropped silently (scope: "procedures left out and annunciated `XP NO
APPROACH`"). Widening `XFILL` to 2 is an enumeration change on an existing key.
FPLX6's record must say what this release does with 2 and the order the repos
release in.

**Demo source keys (`DEMOLIVE`, `DEMOPAGE`, `DEMOLOOP`)** -- keys accepted by Bill
with the demo-mode build (DEMO4 and DEMO12), and this record accepted as written
2026-12-12 (Bill; card `1f8b0033` on AER-7874; maos-workspace
`makerplane/briefs/demo_mode_redesign.md` sections 4, 6.2 and 7; recorded here by
BRF76, MAOS-DESIGN#34). The demo source runs inside fix-gateway
(`src/fixgw/plugins/demo`) and flies a synthetic route on a loop for a show unit.
These three keys tell the panel that the data is the demo's, which page its script
wants up, and when a new pass starts. Read against fix-gateway `dev` at `079e6fa`
and pyEfis `dev` at `64576a0`.

| Key | Meaning | Writer / derivation |
|---|---|---|
| `DEMOLIVE` | `bool`, true while the demo source runs; `initial` false, `tol` 2000 | The `demo` plugin -- **one writer**. Written true about once a second while it runs and false when it stops, so it goes old 2 s after a demo that dies without clearing it. Reader: pyEfis's DEMO marking, on **every** install, kiosk or not; and the kiosk's visitor reset (below), which fires when it turns true and current |
| `DEMOPAGE` | `str`, the page the demo script wants up: a pyEfis screen name, or `SCREEN/TAB` to bring a tab forward too; `""` is none | The `demo` plugin -- **one writer**, from the `pages:` schedule in its connection config, rewritten each loop. Reader: the pyEfis kiosk's page follower, **only in kiosk mode** |
| `DEMOLOOP` | `int`, the pass now flying, 1 on the first and one more each time the route starts over; `initial` 0 | The `demo` plugin -- **one writer**, written as each pass starts. Optional: the demo runs without it. Reader: the pyEfis kiosk's visitor reset, only in kiosk mode |

**Frozen decisions:** (a) The `demo` plugin is the only writer of all three. It
refuses to start when another plugin writes any key it writes, and it refuses to
start without `DEMOLIVE` and `DEMOPAGE`, so the demo cannot run without its
marking's key. (b) `DEMOLIVE` drives an honesty marking, not a mode: pyEfis draws
"DEMO -- simulated data" whenever the key is true and current, on any install,
and the 2 s timeout means the marking cannot be on without the demo. (c)
`DEMOPAGE` is presentation, not aircraft state. pyEfis honours it **only in kiosk
mode** (`kiosk: {enabled: true}` in the pyEfis config); any other install ignores
it. In kiosk mode any touch holds the panel where the attendee left it for
`idle_return_s`, after which it rejoins the page the script is on now. It also
rejoins at start and on a gateway reconnect, not only on a change, and an unknown
screen or tab name is logged and ignored. (d) When `DEMOLOOP` moves, a kiosk with
configured `defaults` writes its show defaults to the visitor settings (`NAVSRC`,
`BARO`, `ALTSEL`, `MAPRANGE`). It does the same when the demo goes live and on the
idle return. Without the key, it resets only on those two. The kiosk is part of
the panel, which already writes those keys, so this adds no writer ("Writers by
class" above). (e) The keys' type, range, initial value and timeout stay in
fix-gateway `config/database/demo.yaml`.

**Build identity (`GATEWAY_BUILD`)** -- ruled 2026-12-12 (Bill; card bcd00c8d
on AER-7821, BACKLOG BRF15, pyEfis#796; built in fix-gateway #523 at `91f68ac`
and pyEfis #846; `Architecture: pass` on #523, 2026-12-12). The device reports
the build of each of its three packages on the About screen and in the startup
log, so a service history can record the configuration of each installation.
Nothing leaves the device.

| Key | Meaning | Writer / derivation |
|---|---|---|
| `GATEWAY_BUILD` | `str`, no units, `tol` 0: the `baseline-YYYY-MM-DD` tag at the installed commit (the latest cut when several share it), else `commit <12 hex>`, plus ` (modified)` when a tracked file differs from that commit; `""` when neither a git checkout nor a git install records one | The fixgw server, once at start, beside `GATEWAY_VERSION` -- **one writer** (`src/fixgw/build.py`, `server.py` `publish_identity`) |

**Frozen decisions** (each from card bcd00c8d): (a) The build is a new key, not
a longer `GATEWAY_VERSION`. `GATEWAY_VERSION` stays the bare package version,
because the SVS screens show it in a field masked `X.X.XX` (card: "the SVS
screens show GATEWAY_VERSION in a field sized for 2.3.0"). (b) A line that
cannot be read says "unknown", and a patched checkout says "(modified)" (card
prompt). Version skew is safe in every order: an older pyEfis never reads the
key, a newer pyEfis shows "build unknown" for an older gateway, and a gateway
whose database file lacks the key logs one line and starts. (c) pyefis-data's
build is not a FIX key. It travels as an `updater` block (`version`, `build`)
in the updater's `status.json`, a file contract between makerplane-data and
pyEfis (card: "pyefis-data would add an updater block (version, build) to
status.json").

**Display computer health (`DSPTEMPx`, `DSPFANx`, `DSPSLOWx`, `DSPFANFx`, `DSPHOTx`)**
-- promoted 2026-12-25 (Bill, in session, on BACKLOG BOX3, fix-gateway#707: "A
fan outage should be a CAS message if we can detect it."; epic pyEfis#1009, the
display box; built in fix-gateway#739, AER-8974, `src/fixgw/plugins/host_health/`
and `database/host_health.yaml`; levels reviewed by Safety and Compliance,
AER-9001; the levels and wording of the two CAS lines accepted by Bill on card
33bfdb40 on AER-8974, 2026-12-26).

One set per display computer, *x* in `variables.yaml` (2 shipped: one box for day
VFR, two for hard IFR). Each display computer's own gateway runs the
`host_health` plugin with `box: x` and writes only its own set, every 2 s; `tol`
10000. The shipped preferences enable it with `box: 1`, so the second display
computer's gateway sets `box: 2`.

| Key | Meaning | Writer / derivation |
|---|---|---|
| `DSPTEMPx` | `float` degC: processor temperature, from the processor's thermal zone (`x86_pkg_temp`, `cpu-thermal`), never the board's (`acpitz`) | The `host_health` plugin on display computer *x* -- **one writer** |
| `DSPFANx` | `int` RPM: fan speed (hwmon `fan1_input`) | Same |
| `DSPSLOWx` | `bool`: the processor is slowing itself for heat now. Intel: the `thermal_throttle` counters rose since the last pass. Raspberry Pi: `get_throttled` bit 3 (soft temperature limit), or bits 1-2 without under-voltage (bit 0) | Same |
| `DSPFANFx` | `bool`: the fan should be turning and has been below `fan_min_rpm` (100) for `fan_delay` (30 s). "Should" is the kernel's drive on the fan (`pwm1` > 0), else `fan_on_temp`, else the processor zone's first active trip point | Same |
| `DSPHOTx` | `bool`: within `hot_margin` (5 degC) of the temperature where the processor slows itself, or slowing already; clears 3 degC lower. The point is read from the computer (Intel coretemp `temp1_max`; 80 degC on a Raspberry Pi, the firmware's ARM throttle onset), or set by `slow_limit` | Same |

None is persisted. Reader: CAS, `DSPFANFx` and `DSPHOTx` only.

**Frozen decisions:** (a) A computer that cannot report a value writes the key
with its fail flag, never a good value (#707 scope: "A computer that cannot
report one of them says so; it never shows a good value"). Neither bench
computer has a fan speed sensor today (AER-8974 bench read-back). (b) The two
verdicts, `DSPFANFx` and `DSPHOTx`, are computed in the gateway beside the
sensors (section 9, governing rule; #707 Architecture line: "the display
computes nothing"). CAS raises its lines from them by catalogue `value:`
conditions, which hold only on a valid key, so a missing sensor raises nothing.
No display reconstructs them. (c) A fan off because the box is cool is not
commanded and is below its trip point, so it never raises `DSPFANFx`; the delay
covers spin-up and the kernel's hysteresis (#707 scope: "A delay, so a fan that
is off because the box is cool does not alarm"). (d) CAS lines (proposed in #707's
scope; Safety and Compliance agreed the levels, AER-9001; Bill accepted them on
card 33bfdb40, AER-8974, 2026-12-26): `DISPLAY FAN`, advisory, detail `DISPLAY COMPUTER x`, on
`DSPFANFx`; `DISPLAY HOT`, caution, same detail, on `DSPHOTx`, held 10 s after
it clears. (e) Each gateway writes only its own computer's set. The other
display computer's set reaches it only if relayed, which this record does not
add (#707 scope names keys "for each display computer", not a relay). (f) The
plugin reads and never controls the fan (#707 scope: "Out: controlling the
fan"). (g) Additive only: no existing key changes meaning.

Why a new block and not an existing key: the gateway's only host keys today are
the UPS hats' battery and power-fail keys (`BAT_*`, `POWER_FAIL`). Nothing
carries a temperature, fan or slow-down for the computer the gateway runs on,
and none of those keys is per display computer.

Version skew: additive, so any release order is safe. An older pyEfis reads
none of these keys; CAS raises the lines in the gateway, so a display of any
age shows them. An install whose edited `variables.yaml` lacks *x* (the gateway
does not replace an edited file) logs `Variable x not set` for each key, the
plugin fails to load and is logged, and CAS refuses the two entries by name;
the gateway starts and nothing else changes.

**X-Plane's plan back to the glass (the `XFPL` block, `XFACK`, `XFAMSG`; `XFILL` 2)**
-- ruled 2026-12-11 (Bill promoted FPLX6, fix-gateway #282, "yes, do all three":
issue comment 7623838470, with the scope in the issue body; maos-workspace
`makerplane/briefs/xplane_fpl_sync.md` sections 3.2, 5.5 and 7; built in
fix-gateway #542 and pyEfis #864, AER-8025; `Architecture: pass` on #542,
2026-12-13). With `XFILL` 2, an edit made in X-Plane's navigator crosses back.
One pyEfis display, the one configured as the importer, rebuilds it from its own
navdata and commits it as an ordinary edit.

| Key | Meaning | Writer / derivation |
|---|---|---|
| `XFfID`, `XFfTYPE`, `XFfVIA`, `XFfLAT`, `XFfLON` (*f* 1-100) | En-route entry *f* of X-Plane's plan, departure to destination: its ident, its type as `FPLfTYPE`, the airway that reaches it (`""` direct), and X-Plane's position for it | The `xplane` plugin's crossfill adapter -- **one writer** (`sim`) |
| `XFDEPRWY`, `XFSID`, `XFSIDTR`, `XFDESRWY`, `XFSTAR`, `XFSTARTR`, `XFAPP`, `XFAPPTR` | `str`, the procedures by coded ident, and their runways and transitions, from X-Plane's saved `.fms` header | Same |
| `XFCYC`, `XFCOUNT` | `str` X-Plane's navdata cycle; `int` entries in the block, the airports included | Same |
| `XFBASE` | `int`, the `FPLSEQ` on the bus when X-Plane's edit was seen | Same |
| `XFSEQ` | `int`, written last, after every entry and header key; 0 = none since start | Same |
| `XFAMSG` | `str` <=32 chars, why the importer refused (`XP FIX ABCDE NOT IN 2611`, `XP EDIT LOST`), `""` on a commit | The pyEfis editor on the importer display -- **one writer** (`pyefis/flightplan`) |
| `XFACK` | `int`, `XFSEQ` once committed, `-XFSEQ` once refused; written after `XFAMSG` (the `FPLCMDACK` idiom) | Same |

None is persisted. Readers: pyEfis's importer (the block), and the crossfill
adapter (`XFACK`, `XFAMSG`).

**Frozen decisions** (each from the 2026-12-11 promotion of #282 above): (a) X-Plane's
plan arrives as its own block with `XFSEQ` last, not through `FPLIMP*`, which
stays the pilot's Accept staging (scope: "the bridge publishes X-Plane's plan as
the `XFPL...` block with `XFSEQ` last"). (b) The importer commits through the
route block as any edit, so the route block keeps its one writer and the engine
checks the plan as it checks any commit (scope: "commits it as an ordinary
edit"). (c) The whole plan or none: any fix not within 0.5 nm of X-Plane's
position (1 nm for an airport), any airway that does not pass through X-Plane's
fixes, or any procedure not found by its coded ident refuses the import by name,
and our plan is unchanged (scope: "refusal of the whole import on any unresolved
fix, airway or procedure"; "same limits as the push"). (d) The glass wins. An
X-Plane edit that arrives while a glass commit has not reached X-Plane is never
offered. One the importer finds with `FPLSEQ` past `XFBASE` is refused as `XP
EDIT LOST`, and X-Plane is sent the glass plan, on the ground (FPLX5a) (scope:
"the collision rule (glass wins, `XP EDIT LOST`)"). `XFBASE` is not in brief
section 7. It is the check that makes this rule hold when the two edits race.
(e) On connect, or when `XFILL` goes on, a plan the engine has loaded is sent.
With none, and `XFILL` 2, X-Plane's is offered (scope: "the start-up rule").
(f) `XFILL` widens to 2 (scope: "`XFILL` 2"). Version skew: a gateway from
before this record clamps a persisted 2 to 1 (send only) in the database
setter. pyEfis reads no `XFILL`. A new gateway with an older pyEfis reads `XP
NOT TAKEN` after 15 s, with both plans unchanged. A new pyEfis on an older
gateway finds no block and imports nothing. Any order is safe. fix-gateway
#542 releases first, because pyEfis #864 pins the register at its merge commit.

**Magnetic model in use (`MAGMODEL`)** -- ruled 2026-12-12 (Bill; card
18ed1d9f on AER-7889, MAGVAR2; built in fix-gateway #524 at `a7502e9` and
pyEfis #850; `Architecture: pass` on #524, 2026-12-12). fix-gateway's `magvar`
compute function chooses the model behind `MAGVAR`: the built-in WMM, or a
newer one from a makerplane-data `magmodel` pack (Bill on AER-7889: the
built-in model is the fallback, a newer pack model overrides it). It
publishes that choice.

| Key | Meaning | Writer / derivation |
|---|---|---|
| `MAGMODEL` | `str`, no units, `tol` 0. The model behind `MAGVAR` and its source, `<name> <BUILTIN or PACK>`, for example `WMM2025 BUILTIN` or `WMM2025v2 PACK`. The `annunciate` flag is set while the date is past the model's validity | `compute` `magvar` only -- **one writer**. It is not written when the function stands aside for a simulator, so a sim session has no `MAGMODEL` |

**Frozen decisions** (each from card 18ed1d9f): (a) An expired model is a
caution, never a lockout. `MAGVAR` stays good, and `MAGMODEL`'s annunciate
flag drives the CAS caution `MAG MODEL OLD`, through the CAS `annunciate:`
condition (card: "CAS shows an amber caution, MAG MODEL OLD, while magnetic
headings and the SVS keep working"). This changes BRF49's behaviour, where a
model past its validity set `MAGVAR` bad; a date before the model's epoch is
still bad. (b) pyEfis shows the key on About and never reconstructs it. When
the key is absent (an older gateway, or a sim), About shows nothing for it
(card: "the display should read which model is in use, not work it out").
Version skew is safe in every order: an older pyEfis never reads `MAGMODEL`,
and only sees `MAGVAR` stay good past the model's validity, which is decision
(a); a newer pyEfis on an older gateway hides the line. No key changes units,
scale or enumeration.

**Source selection for position, then attitude and air data (`GPSn*`, `POSSRC`, `POSUSED`)**
-- ruled 2026-12-23 (Bill, in an interactive session: "Go with all seven, write the
record", accepting the seven recommendations on SRC5, fix-gateway #312, as Claude
drafted them in that session; first build SRC5a, fix-gateway #313). This is §9 item 3
for position. Each position source writes its own numbered slot, and one selector
copies one whole slot into the canonical keys, which then have exactly one writer:
the `writers by class` rule (a) above, applied to the keys that today have three
live writers and three sim writers each (`LAT`, `LONG`, `TALT`, `TRACK`: gpsd,
mavlink, navigator_adapter; demo, fgfs, xplane; `GS` adds stratux).

| Key | Meaning | Writer / derivation |
|---|---|---|
| `GPSnLAT`, `GPSnLONG`, `GPSnTALT`, `GPSnGS`, `GPSnTRACK` (*n* 1-3) | Slot *n*'s position, MSL height, ground speed and true track, in the units, datum and flags of the canonical key of the same name | The one position plugin whose config names slot *n* (gpsd, mavlink, navigator_adapter, avionicsduino, stratux, or a sim plugin) -- **one writer per slot, by configuration** |
| `GPSnFIX_TYPE` and `GPSn` + every other `GPS_*` qualifier a source writes (today `GPS_FIX_TYPE`, `GPS_ACCURACY_HORIZ`, `GPS_ACCURACY_SPEED`, `GPS_SATS_VISIBLE`, `GPS_ELLIPSOID_ALT`) | Slot *n*'s own fix qualifiers | Same plugin as the slot's position |
| `POSSRC` | `int` 0-3, persisted. 0 = automatic; 1-3 = the pilot or the installation pinned that slot | The panel and the installation's config (a pilot setting) |
| `POSUSED` | `int` 0-3: the slot actually copied to the canonical keys; 0 = none healthy | `compute`'s position select -- **one writer** |
| `LAT`, `LONG`, `TALT`, `GS`, `TRACK`, `GPS_*` | Unchanged meaning; now the selected slot's values, flags copied | `compute`'s position select -- **one writer each** |

**Frozen decisions** (the seven, each Bill's ruling of 2026-12-23 on Claude's
recommendation; wording below that goes past the seven is marked as this record's
drafting and is the builder's to confirm or bring back):
(a) **Numbered slots, not per-plugin names.** A plugin's config says which slot it
writes, so two receivers of the same kind work and swapping hardware renames no key.
Three position slots. Attitude and air data follow the same pattern when their stage
comes (`AHRSn*`, `ADCn*`), each with its own record.
(b) **The group moves together.** One `POSSRC` selects `LAT LONG TALT GS TRACK` and
every `GPS_*` qualifier as a unit, never key by key, so a fix's position, height,
speed, track and quality always come from one receiver. A selected slot that lacks a
key (no height, no accuracy) leaves that canonical key failed; it never borrows
another slot's value.
(c) **Automatic from the first build.** `POSSRC` 0 takes the first healthy slot in a
configured priority order; 1-3 pins a slot, and the pilot's choice always wins over
automatic. Every change of `POSUSED` is annunciated, and no slot is ever locked out
(the annunciate-never-restrict rule, AER-6245). *Drafting, for the builder:* a slot
is healthy when its `LAT` and `LONG` are not old, bad or failed and, where it reports
one, its fix type is at least 2-D; automatic moves off a slot as soon as it is
unhealthy and returns to a higher-priority slot only after it has stayed healthy for
a configured settle time, so a flickering receiver cannot make the selection flap.
(d) **One path for every installation.** Every position source writes a slot and the
select is always on; a single-GPS installation has one slot and `POSSRC` 0. No plugin
writes the canonical keys directly, so `LAT`, `LONG` and `TALT` leave
`key_writers_baseline.yaml` and the equal-writer-set test from AER-6458 is replaced by
one that all of the group share the one select (SRC5a's definition of done). The sims
write a slot through their key maps, so the bench exercises the select.
(e) **The choice survives a restart.** `POSSRC` is in `state_persist`, beside
`NAVSRC` and `GPSSRC`.
(f) **Order and scope.** Position (SRC5a) first, then attitude, then air data. Traffic
joins as its own axis under the same mechanism (`TFCSRC`, TFCNET2 fix-gateway #658,
TFCNET4 #659), depending on SRC5a's select, not on the whole epic. `BARO` stays a
separate question (it is a pilot setting under rule (b) above). `quorum` is not
touched: it decides command authority, not data selection.
(g) **The `select` is extended, not replaced.** The compute `select`
(`compute.py` `selectFunction`), which copies flags and fails on a never-written
source, is the mechanism; automatic choice and the group copy are additions to it.

Version skew (drafting): a pyEfis that does not know `POSUSED` reads the canonical
keys as before and sees no change. A gateway from before this record has no select,
and its plugins write the canonical keys as they do today; a database file without
the `GPSn` block, read by a new gateway, is a startup error naming the missing keys,
not a silent single-writer fallback, because (d) leaves no direct path.

*Amendment 2026-12-25 (AVDPOS1, fix-gateway #687; Bill's ruling on #687, 2026-12-25,
packet AER-8899; built in fix-gateway #710):* `avionicsduino` is a position slot
writer, granted in `SLOT_WRITERS`. The connection's `position_slot` picks the slot its
mapfile's `position` rows write, and the board's ID 30 GNSS altitude above MSL maps
to `GPSnTALT`, so the slot's height comes with its position (card 82b0b10b on
AER-6458).

*Amendment 2026-12-25 (STXPOS1, fix-gateway #685; Bill's ruling on #685, 2026-12-25
14:25Z, and card 2443512f on AER-8924, 18:05Z; built in fix-gateway #709 and #711):*
`stratux` is a position slot writer, granted in `SLOT_WRITERS`. Its config names a
slot with `position_slot`, which has no default; the shipped `stratux.yaml` leaves it
unset (off), and the commented line puts it on slot 3, last in the shipped priority.
With a fix (not position-bad, NIC and NACp both 1-11, GDL90 3.5.1.6 Table 10) the
ownship report writes `GPSnLAT`, `GPSnLONG`, `GPSnGS`, `GPSnTRACK` (true track only),
`GPSnFIX_TYPE` 2 (GDL90 carries no 2-D/3-D distinction) and `GPSnACCURACY_HORIZ`, the
NACp code's EPU bound in feet, a stated 95 % figure (`p95`, the `GPS_ACCURACY_HORIZ`
datum baseline entry grown on card 2443512f). A report without a fix writes
`GPSnFIX_TYPE` 0 alone, so the slot is unhealthy at once. Stratux hard-codes NIC 8 and
sends NACp 0 without a fix of its own, including the report it builds from our own
ADS-B Out, so NACp carries the fix. The 0x0B geometric altitude is ellipsoid height
and goes to `GPSnELLIPSOID_ALT`; `GPSnTALT` is written only when a ForeFlight ID
message sets its MSL capability bit, which Stratux does not. So a Stratux slot in use
leaves `TALT` failed, under decision (b). The `STX` block is unchanged beside the
slot.

**Traffic source kind (`TFCSRC`)** -- ruled 2026-12-22 (Bill, in session, promoting
TFCNET2, fix-gateway #658, whose Architecture line names this key and the one-writer
claim; provider ruling TFCNET5 the same day; key proposed in fix-gateway
`doc/internet_traffic_spike.md` section 8; built in fix-gateway #673, AER-8760,
rebuilt from #667, whose `Architecture: pass` at `b6bbd435` covers the identical
production code; carried to #673 at `05eda41e`, 2026-12-23). Internet traffic (adsb.fi,
adsb.lol as the backup) writes the same `TFC` block an ADS-B receiver writes, and
the glass needs to know which one it is drawing.

| Key | Meaning | Writer / derivation |
|---|---|---|
| `TFCSRC` | `int` 0-2, `tol` 3000: the kind of source writing the `TFC` block. 0 none (never written), 1 ADS-B receiver, 2 internet | Whichever traffic source holds the block, once a second beside `TFCCOUNT`, through the shared `TrafficWriter` (`plugins/stratux/traffic.py`): `stratux` and the `demo` sim write 1, `tfcnet` 2 -- **one writer per installation, by a load-time claim** |

**Frozen decisions:** (a) One traffic writer per installation (pyEfis
`docs/fix_dynamic_list_spec.md` 2.9; #658's Architecture line). Each traffic plugin
claims the block when it starts. A plugin whose claim is refused leaves its traffic
off and logs which source holds the block. Live choice between a receiver and the
internet is TFCNET4 (fix-gateway #659) under the source-selection record above,
decision (f). (b) `TFCSRC` says what is drawn, never what the pilot chose. Whatever
writes the block writes it: the source today, the select under TFCNET4. The panel
never writes it. Elsewhere a `*SRC` key is a choice (`GPSSRC`, `NAVSRC`, `POSSRC`).
So if TFCNET4 needs a pilot's choice for traffic, it gets a key of its own, and
`TFCSRC` keeps this meaning (#658's Architecture line; TFCNET4's scope: "`TFCSRC`
naming what is drawn"). (c) An absent, old or 0 `TFCSRC` reads as a receiver.
That way a pyEfis or a gateway from before this record behaves as it always has.
How 2 is labelled on the glass is TFCNET3's (pyEfis), a look decision for Bill, and
is not frozen here. (d) Internet traffic raises no alert. `TFCkALRT` is 0, because
the writer has no threat logic (P3a, AER-4579) and readsb's `alert` is the Mode S
alert bit. (e) Additive only. No existing `TFC` key changes meaning, so there is no
version-skew question. The one release note: an older pyEfis draws internet traffic
with no label, which is why `tfcnet` ships off (TFCNET5) until TFCNET3 is on the
same tier.

**Traffic source slots (`TFSn_*`, `TFCSEL`, `TFCUSED`)** -- ruled 2026-12-22 (Bill,
in session, promoting TFCNET4, fix-gateway #659: "let's go ahead and move forward
with all ... of these"; its Architecture line asks for a source `select` for the
`TFC` block and its own short 9.1 record) and 2026-12-23 (the source-selection
record above, decision (f): traffic joins as its own axis under the same
mechanism); built in fix-gateway #689, AER-8848. It replaces the one traffic writer
by configuration (the "Traffic source kind" record, decision (a)) with automatic
fallback: a pilot with an ADS-B receiver and internet traffic sees the receiver's
traffic while the receiver is live and the internet's while it is not. The model is
the one the TFCNET1 brief recommended for this step (fix-gateway
`doc/internet_traffic_spike.md` section 6: "receiver traffic when the receiver is
live, internet traffic when it is not ... Both writers run into separate blocks and
a selector publishes one").

| Key | Meaning | Writer / derivation |
|---|---|---|
| `TFSn_kTGT` ... `TFSn_kEMRG`, `TFSn_COUNT`, `TFSn_DROP`, `TFSn_SRC` (*n* 1-2) | Slot *n*'s whole copy of the `TFC` block: the `TFC` key with `TFC` dropped and `TFS<n>_` in front, in that key's type, range and tol | The one traffic source whose config names slot *n* (`traffic_slot`: `stratux` 1, `demo` 1, `tfcnet` 2 by default) -- **one writer per slot, by configuration**. The grant of TFCREG1 (`stratux`, `tfcnet`; `demo` the sim writer) is carried to the slots |
| `TFCSEL` | `int` 0-2, `tol` 0. 0 = automatic; 1-2 = the installation pinned that slot | The installation's config; no panel writes it yet |
| `TFCUSED` | `int` 0-2, `tol` 0: the slot copied into the `TFC` block; 0 = none chosen yet. With no slot live it holds the slot in use | `compute`'s traffic select -- **one writer** |
| `TFC` block (`TFCkTGT` ... `TFCkEMRG`, `TFCCOUNT`, `TFCDROP`, `TFCSRC`) | Unchanged meaning; now the selected slot's values, flags copied. `TFCSRC` still says what is drawn, now because it is copied from the slot in use | `compute`'s traffic select -- **one writer each**, with `TFCSEL` as its selector |

**Frozen decisions** (each applies the source-selection record above to traffic;
wording that goes past that record is marked as this record's drafting and is the
builder's to confirm or bring back; a drafting item marked *for Bill* reads one of
his rulings and is his to confirm):
(a) **Two numbered slots, each a whole block.** As position's (a): a config names
the slot, so two receivers of the same kind work. Two, not three: a receiver and
the internet. A third is an additive database change. The slots are 2 x 579 keys
beside the block's 579. *Drafting:* one source per slot, whatever its kind: a
second source that names a held slot, another instance of the same plugin
included, leaves its traffic off and logs the holder, as a second position source
does.
(b) **The block moves together, and is never merged.** One `TFCSEL` selects every
`TFC` key as a unit, as position's (b). Sources are never merged or
de-duplicated (TFCNET1 brief section 6). *Drafting:* on a change of slot every
`TFCkTGT` is written -1 (empty) first, then the copy runs each target's fields
before its `TFCkTGT` and the block counters last, so no target pairs one source's
identity with the other's fields (pyEfis `docs/fix_dynamic_list_spec.md` 2.6, the
reuse rule). This is a new `empty` option on the group select.
(c) **Automatic from the first build; the pin wins; no slot is locked out.** As
position's (c), except its annunciation, which is (f) below. *Drafting:* a slot
is live while its `TFSn_COUNT` is written and not old, bad or failed, which the
shared `TrafficWriter` already says (failed past the GDL90 Heartbeat timeout or
the internet's missed polls, spec 4.7; old 3 s after a source stops writing).
Priority receiver (1) then internet (2); back to a better slot only after 10 s
live. *Drafting, for Bill:* a live receiver with no targets in range stays drawn:
an empty sky from a working receiver is a true picture. TFCNET4's "Why" reads
"the receiver when it has traffic and the internet when it does not"; this record
reads "has traffic" as "is live", as the brief's section 6 did. Switching on an
empty receiver would draw the internet's copy of aircraft a working receiver does
not hear, and flap as targets come and go.
(d) **One path for every installation.** Every traffic source writes a slot and the
select is always on; a one-source installation has one live slot. No plugin writes
the `TFC` block directly. This supersedes the "Traffic source kind" record's
decision (a) on who writes the block: the load-time claim is now per slot, with
the same grant, and the block leaves the claimed keys for one writer, compute.
That record's decisions (b) to (e) stand.
(e) *Drafting:* **`TFCSEL` is not persisted** and no panel writes it. Position's (e)
persists `POSSRC` because the pilot has a control for it; traffic has none yet.
The panel control and `state_persist` come together, if Bill wants one.
(f) *Drafting, for Bill:* **the label is the annunciation.** Position's (c)
annunciates every change of `POSUSED` (`POSCHG`); traffic has no CAS line for
`TFCUSED`. The glass's `TFC (NET)` legend (TFCNET3, pyEfis #978) follows
`TFCSRC`, so a change between the receiver and the internet changes what the
pilot reads. A change between two slots of the same kind (two receivers) is not
annunciated, and neither is any change on a pyEfis older than TFCNET3. Adding a
CAS line is one `changed: TFCUSED` entry in `cas.yaml`, a look decision for Bill.
(g) **The `select` is extended, not replaced.** As position's (g): the same group
select, with two additions, a group row named by a database variable (`TFCkTGT:
[TFS1_kTGT, TFS2_kTGT]`, expanded as the database expands keys) and `empty`.

Version skew (drafting): readers of the `TFC` block see no change in meaning,
units or enumeration, so the repos need no release order. An older pyEfis reads
the block as before and, with internet traffic drawn, shows no label (the
"Traffic source kind" record's (e)). A gateway from before this record has no
slots, and its one claimed source writes the block directly. A database without
the slot keys, read by a new gateway, is a startup error naming them, from compute
and from each traffic source, not a silent fallback, because (d) leaves no direct
path. So is a compute config without the traffic select (an edited
`compute.yaml` from before this record, which the gateway does not replace), read
by a new gateway whose sources write the slots.

**Source selection for attitude and heading, and source comparison
(`AHRSn*`, `ATTSRC`, `ATTUSED`, `HDGSRC`, `HDGUSED`, `CMPPITCH`, `CMPROLL`,
`CMPHEAD`, `CMPPOS`)** -- ruled 2026-12-25 (Bill, in an interactive session, card
`d08f8fa5` on AER-8919, ATTSRC1, fix-gateway #694, taking the record's three
recommendations; record fix-gateway `doc/attitude_source.md`, section 8; passed by
Safety and Compliance at `26e3c46b`, fix-gateway #695). **Condition:** the ruling
holds only with a standby attitude display installed that is independent of the
gateway, including keeping the autopilot engaged with a caution when it and the
display share one source. An aircraft without that standby is not covered; its
selection and alerting need their own ruling. Decision (f) of "Source selection
for position" puts attitude second; this is that stage, on decisions (a) to (g)
unchanged.

| Key | Meaning | Writer / derivation |
|---|---|---|
| `AHRSnPITCH`, `AHRSnROLL`, `AHRSnALAT`, `AHRSnROT`, `AHRSnYAW`, `AHRSnALONG`, `AHRSnANORM` (*n* 1-3) | Slot *n*'s attitude-group keys, in the canonical key's units, range and flags | The one attitude source whose config names slot *n* (`ahrs_slot`): **one writer per slot, by configuration** |
| `AHRSnHEAD` (*n* 1-3) | Slot *n*'s magnetic heading | Same source, or a heading-only unit (the compass puck) in its own slot |
| `ATTSRC`, `HDGSRC` | `int` 0-3, persisted. 0 automatic; 1-3 pins | The panel and the installation (pilot settings) |
| `ATTUSED`, `HDGUSED` | `int` 0-3: the slot copied; 0 none yet | compute's attitude and heading selects: **one writer each** |
| `PITCH`, `ROLL`, `ALAT`, `ROT`, `YAW`, `ALONG`, `ANORM`; `HEAD` | Unchanged meaning; the selected slot's values, flags copied | compute's selects: **one writer each** |
| `CMPPITCH`, `CMPROLL`, `CMPHEAD`, `CMPPOS` | `int` 0-4, `tol` 1000: 0 none configured, 1 agree, 2 miscompare, 3 unavailable, 4 not independent | compute's comparator stage (`fixgw.compare`): **one writer each** |

**Frozen decisions** (Bill, 2026-12-25, card `d08f8fa5`, under the condition
above). (b), (e) and the `AP MISCOMPARE` clause of (d) are his three answers (the
record's Q2, Q1 and Q3). (a), (c), the rest of (d), and (f) are the record's
design, which those answers rest on and Safety and Compliance passed; they are
marked as drafting and are the builder's to confirm or bring back, as in "Source
selection for position".
- (a) *Drafting.* Heading has its own selector on the attitude slots' numbers.
- (b) Automatic selection moves away only on the in-use source's own failure
  flags, never on a miscompare, and only to a slot healthy for the settle
  window; a slot healthy for less is offered, not taken. It moves back only by
  the pilot, offered once the returning slot has agreed for the settle time
  (Q2).
- (c) *Drafting.* Independence is declared at load, never inferred: `unit`, with
  the device's own identity winning and one plugin class one unit by default;
  `simulated` by plugin class, or set one way in config. A dependent pair
  reports 4, never 1.
- (d) *Drafting, except the last clause.* One comparison rule (`fixgw.compare`)
  for this record, FGCMON's `AP MISCOMPARE` and CERT13c, with a threshold row per
  user. The record's section 5.4 is this record's row. `AP MISCOMPARE` keeps D5's
  warning at 5 deg on both axes (Q3); moving it would re-rule D5.
- (e) A miscompare annunciates and selects nothing (Q1). The miscompare is an
  amber caution naming the axis, unlatched; "compare unavailable" is an advisory;
  a source change and "AHRS *n* AVAILABLE" are latched advisories; "AP MON NOT
  INDEPENDENT" is a caution that cannot be acknowledged away; nothing locks the
  pilot out (Q3, AER-6245).
- (f) *Drafting.* The verdict keys have a `tol`, a power-up test and an
  unavailable state. An old verdict is annunciated as unavailable whatever the
  configuration, so a dead comparator never reads as agreement.

Version skew (drafting): a pyEfis that does not know `ATTUSED` or `CMP*` reads
the canonical keys as before and shows no comparator. A new pyEfis on an older
gateway finds `CMP*` absent and shows nothing, never "agree". A database without
the `AHRSn` block, read by a new gateway, is a startup error naming the missing
keys, as for position (that record's decision (d) leaves no direct path). `HEAD`
changes datum for mavlink installations only (true to magnetic, the
catalogue's), through ATTSRC2.

## 10. Open problems & risk register

| Item | Risk | Mitigation / note |
|------|------|-------------------|
| Magnetometer calibration | Heading error from hard/soft-iron + installation | Compass-swing cal; tilt-comp using existing AHRS; site away from ferrous/current |
| GNX Connext (BT) | Encrypted/handshake-gated; currently heartbeat-only over RFCOMM ch5 | Don't depend on it: attitude ← Stratux/OnSpeed, traffic ← Stratux; revisit only if handshake is found |
| Dynamic lists over FIX | Bus is scalar-oriented | Resolve #52 before traffic/route implementation |
| IFR reliance | What an installation may rely on for IFR (AIM 1-1-17, AC 90-105A) is decided per aircraft at installation, not by the software | Build the navigator to the full DO-229 lateral behaviour (pyEfis #181) so the engineering evidence exists; keep the GNX-375 on the bus as a selectable certified source; record the claim question in `makerplane/CAPABILITIES.md` (ruling 2026-09-08) |
| Chart / nav-data currency | FAA 56-day cycle | makerplane-data signed packs + on-device updater |
| pyAvMap Qt mismatch | PyQt5 vs pyEfis PyQt6 | Port engine into the PyQt6 `map` instrument (#50), don't run standalone |
| Connectivity attack surface | Internet/shore link exposes flight systems | Outbound-only, signed + verified ground-only OTA, auth-gated writes, no listening service (AVI-CON-2/3/4) |
| SIM/FLIGHT cross-contamination | Sim data treated as real, or sim output reaching real hardware | Explicit start-time mode, never persisted, with continuous annunciation + sim sources and engine outputs refused by mode + physically safed engine controls (AVI-HIL-1/2/3) |
| Lane common cause | The two lanes still share the CAN-FIX trunk, the lane-to-lane link and, with option R, the remote knob, so one fault there reaches both. The dedicated hub this row used to name is retired (Bill, 2026-12-27, AER-9091) | Each lane keeps its own sensors and Ethernet link; a lane drop leaves the other lane sane (AVI-CON-5); `quorum` leadership, with both lanes leading until quorum fix L4 lands (`docs/BOX1_BOXES_AND_CABLES.md` section 5) |
| WiFi vs wired link reliability | 2.4 GHz AP links drop (observed multi-second blackouts) | Prefer wired Ethernet for the backbone; treat WiFi as opportunistic only |

## 11. Next step for this document

Formalize the AVIONICS (AVI) subsystem into the requirements process: add `AVI-*` requirements (functional/interface/fault/verification) to an `INITIAL_REQUIREMENTS` file and the cross-repo `REQUIREMENTS_INDEX`, with the FIX key contract (§9) as the interface backbone. The `AVI-CON-*` (§7) and `AVI-HIL-*` (§8) guardrails are first-draft requirement statements to carry into that exercise. This roadmap is the input to that exercise, not a substitute for it.

## 12. References

- pyEfis MFD milestone & issues: `billmallard/pyEfis` milestone "Multi Function Display" (#48–#56).
- pyAvMap MFD candidacy: `pyAvMap/docs/MFD-Assessment.md`, `pyAvMap/docs/ARCHITECTURE.md`.
- OnSpeed orientation + integration: `onspeed/OnSpeed-Gen2/CLAUDE.md`.
- pyEfis orientation + widget/screen manual: `pyEfis/CLAUDE.md`; GitHub wiki.
- fix-gateway X-Plane / nav feed: `makerplane/FIX-Gateway` PR #203 (also the HIL control-out path, §8).
- CAN-FIX protocol + Arduino lib: `makerplane/canfix-spec`, `makerplane/CAN-FIX-ArduinoLib` (Smart Puck, §5 Phase 1).
- Ground/data backend: `navdata.aerocommons.org`, makerplane-data (Cloudflare Workers/D1/R2; §7).
