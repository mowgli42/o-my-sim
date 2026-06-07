# UCI compliance tiers — what “Lite” means vs full UCI

**Related:** [ROADMAP.md](ROADMAP.md) Phase 2–3, [o-my-uci-service-lifecycle-and-interop-spec.md](o-my-uci-service-lifecycle-and-interop-spec.md), branch `cursor/uci-lite-tier-b-384f`

o-my deliberately supports **three compliance tiers**. Demos and CI target **Tier B (UCI-Lite)**; full UCI 2.5 catalog validation is **Tier C** and not required for weekend presentations.

---

## Tier summary

| Tier | Name | Bus | Message shape | Validation | Use case |
|------|------|-----|---------------|------------|----------|
| **A** | MVP stub | In-memory or Redis | Minimal UCI wrapper + domain payload | Round-trip unit tests | ADS-B map demo |
| **B** | **UCI-Lite (OMY)** | Redis pub/sub (`uci.*`) | UCI header + program namespace bodies | Program XSD when merged; XML round-trip tests today | Gulf War F2T2EA, microservices |
| **C** | **UCI 2.5** | OMS ASB (production) | Full catalog elements, security, provenance | Official XSD + catalog version pin | Open Arsenal interop |

```text
Tier A  ──►  Tier B (this repo default for Gulf War)  ──►  Tier C (Phase 3)
```

---

## Tier A — ADS-B MVP stub

**Namespaces:** `urn:uci:standard:1.0` (header), entity/categorization payloads per [UCI_MESSAGE_MAPPING.md](UCI_MESSAGE_MAPPING.md).

**Required header fields (implemented in `messages.py`):**

| Field | Required | Notes |
|-------|----------|-------|
| `MessageID` | Yes | UUID-style id |
| `Timestamp` | Yes | UTC ISO-8601 |
| `Sender` | Yes | Service id (e.g. `ads-b-sensor`) |
| `MessageType` | Yes | e.g. `TrackReport`, `CategorizedEntity` |
| `ReferenceMessageID` | When replying | Links notification to source track |
| `CorrelationID` | No | Tier B+ |
| `SenderID` (URN) | No | Tier C |
| Security / classification tags | No | Tier C |

**Topics:** `uci.entity`, `uci.entity.notification` only.

---

## Tier B — UCI-Lite (OMY-GW-1) — **default for Gulf War**

**What “Lite” means**

1. **Semantic interoperability** — Stable topic names, documented pub/sub matrix, explicit task and F2T2EA lifecycles; services communicate only via the bus in Profile C (no hidden HTTP coupling between processing peers).
2. **Structural UCI habit** — XML messages with a **UCI-standard header wrapper** and **program-specific body** under `urn:omy:gulfwar:1.0` (Gulf War) or future `omy-adsb.xsd` (ADS-B program schema).
3. **Not full catalog compliance** — We do **not** ship every UCI 2.5 message type, XSD, or security binding in Tier B.

**Gulf War body types (Tier B):** `gw_messages.py`, `gulfwar_sim/messages.py`

- `RawTrackUpdate`, `SignalReport`, `CorrelatedEntity`, `Task`, `TaskStatus`, `KillChainState`, `ThreatPictureUpdate`, `ScenarioClock`, `ScenarioEvent`, `PlatformStatusReport`, `AgentSuggestion`, …

**Tier B header (today):**

| Field | Status | Location |
|-------|--------|----------|
| `MessageID` | Implemented | `gw_messages._header` |
| `Timestamp` | Implemented | |
| `Sender` | Implemented | Service name string |
| `MessageType` | Implemented | |
| `CorrelationID` | **Planned** | Same transaction chain across task + status + kill chain |
| `ReferenceMessageID` | Partial | ADS-B notifications; extend to Gulf War where applicable |

**Program schema (landing on `uci-lite-tier-b` branch):**

- Proposed: `schemas/uci-lite/omy-gulfwar.xsd`, namespace **OMY-GW-1**
- Design notes: [FOLLOW_ON_GULF_WAR.md](FOLLOW_ON_GULF_WAR.md) §7

**Tier B validation in CI today**

- XML build/parse round-trips (`test_gulfwar_sim_messages.py`, `test_gulfwar_feeds.py`)
- Golden F2T2EA bus sequence (`test_golden_bus_replay.py`)
- Redis integration smoke (`integration-redis` job)

**Tier B does not require (yet)**

- Service registry / heartbeat messages (roadmap Phase 2 backlog)
- Full `SenderID` URN, `SecurityClassification`, crypto wrappers
- OMS ASB wire protocol

---

## Tier C — Full UCI 2.5 + OMS ASB

**Target:** Interop with **Open Arsenal** reference implementations and enterprise GRA/AMS components.

| Requirement | Notes |
|-------------|-------|
| Catalog-aligned element names | Map OMY-GW-1 → UCI 2.5 where 1:1 exists |
| `CorrelationID` on all related messages | Mandatory for multi-hop kill chain |
| `SenderID` + provenance | Platform/system URNs |
| Security tags | Classification, releasability per deployment |
| XSD validation in CI | Pin catalog release (e.g. UCI 2.5.x) |
| Abstract Service Bus | Replace Redis; keep logical `uci.*` topic mapping |

**Status:** Phase 3 — see [ROADMAP.md](ROADMAP.md).

---

## Message fidelity checklist (Grok review)

Use this when adding or changing publishers:

- [ ] Header uses `urn:uci:standard:1.0` namespace prefix (`uci:` in XML)
- [ ] Unique `MessageID` per message
- [ ] UTC `Timestamp`
- [ ] `Sender` matches service id in Docker / `GET /health`
- [ ] `MessageType` matches body root element semantics
- [ ] `CorrelationID` links task → status → kill-chain updates (Tier B target)
- [ ] Body namespace matches program schema (`urn:omy:gulfwar:1.0` or catalog URI)
- [ ] No silent local state change without a corresponding bus message in Profile C

---

## Choosing a tier for new work

| If you are building… | Use tier |
|---------------------|----------|
| New ADS-B-only feature | A (upgrade header fields toward B as needed) |
| New Gulf War sensor/processing service | **B** |
| Interop with external Open Arsenal service | **C** (coordinate schema + ASB first) |

When in doubt, implement at **Tier B** and document gaps toward Tier C in [ROADMAP.md](ROADMAP.md).
