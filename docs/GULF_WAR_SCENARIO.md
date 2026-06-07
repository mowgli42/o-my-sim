# Operation Southern Watch — The Hour Before the Storm

*A test scenario for the o-my Gulf War prototype. Narrative voice inspired by the techno-thriller tradition — all platforms, units, and timelines are simulated.*

---

## Prologue — 0347Z, 17 January 1991

The air over the Persian Gulf still smelled of diesel and distance. Six hundred miles of desert separated the armored divisions from the sea, but in the **CAOC** at Riyadh the war was already a geometry problem: vectors, ellipses, and track numbers scrolling across glass like rain on a windshield.

**Colonel Denton** studied the fused picture. It was not one sensor's truth. It never was.

> “MAGIC has the bandits. Link has the TNs. The Navy swears AIS picked up a Boghammar-class nuisance near Faylaka. And Washington wants the SCUD before it launches — *Find* it with SAT, *Fix* it with MTI, *Track* it until the strikers own the sky.”

That is **network-centric warfare** in one breath: no platform is the network; the **UCI messages on the bus** are.

---

## Act I — Sensors speak XML (T+0 to T+10)

| Time | Event | What the operator sees |
|------|-------|------------------------|
| **T+0** | AWACS **MAGIC01** on station | Mission thread + narrative: CAP north of the border |
| **T+3** | **Link-16** tactical picture live | Hundreds of air tracks; red TNs for bandits, blue for coalition |
| **T+5** | **AWACS** corroboration | Sources tab: MERGE events, confidence climbs |
| **T+8** | **AIS** surface picture | Feed strip LIVE; orange surface contacts in the Gulf |
| **T+10** | **MTI** (JSTARS-like) | Tracks tab: ground movers, SCUD drift, FAC patrol |

ADS-B still whispers from tankers far south — useful, but not how you find a Fulcrum at angels twenty.

---

## Act II — The hunt (T+12 to T+25)

**T+12 — SAT SIGINT.** A purple ellipse blooms over the **SA-6 Gainful** site. Kill chain for **HVT-SA6-01** moves to **Find**, then **Fix** when the cue associates with MTI. The **Attention** rail flags custody and tasking items.

**T+20 — CAOC tasking.** SEAD role enters the **Decisions** queue: lifecycle **NEW → ANALYZING → ASSIGNMENT**. The allocator publishes **`Task`** and **`TaskStatus`** on the ASB.

**T+22 — SCUD launch.** The desert flares. IMINT at **T+23** tightens the ellipse. Strike task follows. F2T2EA for **HVT-SCUD-01**: Find → Fix → Track → Target → Engage → Assess.

---

## Act III — Surface and air together (T+28 to T+50)

**T+28** — AIS and MTI agree: the **Osa-II** is not a fishing boat. Maritime strike queues on **HORNET01** (Decisions tab).

**T+40** — **BANDIT01** scrambles. CAP tasking ties air threat to **EAGLE** flights via Link-16 **HOSTILE** IFF.

**T+45–50** — BDA. TEL destroyed (sim). **Assess** tab shows outcome; mission thread dominant phase **Assess**.

---

## How to run the prototype

```bash
# Terminal 1 — engine + API (memory bus, all feeds on)
pip install -e packages/uci_common fastapi uvicorn
python3 scripts/run-gulfwar-local.py

# Terminal 2 — battlespace UI
cd services/battlespace-display/web
npm install && npm run dev
# http://localhost:5173  — or build + preview on :8080
```

**One-command demo + screenshots:**

```bash
./scripts/demo-presentation.sh
```

### Operator views (keyboard 1–6)

| Key | Tab | MITRE / MASG role |
|-----|-----|-------------------|
| 1 | **Battlespace** | Geospatial mission context |
| 2 | **Tracks** | Track-centric entity registry (custody) |
| 3 | **Sources** | Sensor feeds + fusion / correlation log |
| 4 | **Decisions** | CAOC tasking queue (lifecycle states) |
| 5 | **Assess** | BDA / post-engagement |
| 6 | **Kill chain** | F2T2EA FKCM grid + map sync |

Always visible: **F2T2EA mission thread** (phase bar + timeline) and **Attention** queue (left rail).

---

## What this proves about UCI / OMS

| Concept | Demo behavior |
|---------|----------------|
| **ASB pub/sub** | Redis topics stand in for OMS Abstract Service Bus |
| **UCI XML bodies** | Every message is UTF-8 XML with typed elements |
| **Location-transparent services** | Engine correlates, allocates, advances kill chain via topics only |
| **Multi-source fusion** | Link-16 + AWACS + AIS + MTI + SAT → one threat picture |
| **Platform status** | Coalition aircraft publish fuel, weapons, task load |
| **Kill chain** | Task lifecycle drives F2T2EA phases on `uci.killchain.state` |

UI design references: [UI_IMPROVEMENTS_IXDF.md](UI_IMPROVEMENTS_IXDF.md) (IxDF + [MITRE TCTF](https://www.mitre.org/sites/default/files/pdf/04_0962.pdf) + [DoD MASG](https://ac.cto.mil/wp-content/uploads/2025/01/U-Mission-Architecture-Style-Guide-Final_07Jan2025.pdf)).

---

## Screenshots (prototype)

| Battlespace | Tracks (registry) |
|-------------|-------------------|
| ![Battlespace](images/gulfwar-map.png) | ![Tracks](images/gulfwar-tracks.png) |

| Sources (feeds + fusion) | Decisions (tasking) |
|--------------------------|---------------------|
| ![Sources](images/gulfwar-sources.png) | ![Decisions](images/gulfwar-decisions.png) |

| Assess (BDA) | Kill chain (FKCM) |
|--------------|-------------------|
| ![Assess](images/gulfwar-assess.png) | ![Kill chain](images/gulfwar-killchain.png) |

**Staged presentation:** [images/presentation/](images/presentation/)

---

## References

- [FOLLOW_ON_GULF_WAR.md](FOLLOW_ON_GULF_WAR.md) — architecture and algorithms  
- [GULF_WAR_BUILD_SEQUENCE.md](GULF_WAR_BUILD_SEQUENCE.md) — implementation order  
- [fixtures/scenarios/gulf_war_1991.json](../fixtures/scenarios/gulf_war_1991.json) — machine-readable script

## Air Tasking Order (T+0)

On **reset**, the engine seeds `airTaskingOrder` from the fixture: ISR collection on known HVTs plus pre-planned SEAD/CAS/maritime strikes. The **Decisions** tab shows these at T+0 (`ACCEPTED`).

## Land vs water placement

- **AIS / naval HVTs** → `waterBbox` (Persian Gulf only)
- **MTI / ground HVTs** → `landBbox` (Kuwait / southern Iraq)
- Naval HVTs are **not** duplicated on MTI (avoids ships-on-land map artifacts)

## Pop-up threats (fog of war)

`POPUP_THREAT` timeline events spawn uncued OPFOR entities and surface them in the attention queue.
