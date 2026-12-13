# Doolittle Raid scenario data (`doolittle_raid_1942`)

Machine-readable pack for the o-my-sim Doolittle campaign.

## Files
- `aircraft.json` — 16 B-25B aircraft with NMUSAF crew serials, pilots, and city-level targets.
- `routes.geojson` — reconstructed **planned** routes (RFC 7946 LineStrings).
- `tracks.geojson` — reconstructed **sim tracks** sampled along those routes with `sim_offset_minutes`.
- `events.json` — sequenced historical / sim events with optional `sim_offset_minutes`.
- `provenance.json` — sources and data-quality rules.

## Coordinate and serialization conventions
- GeoJSON: RFC 7946 (longitude, latitude).
- CRS: WGS84 / OGC:CRS84.
- JSON: UTF-8, two-space indentation.
- Reconstructed geometry is always marked `is_reconstructed: true` and
  `is_observed_historical_track: false`.

## Rebuild
From repo root:

```bash
python3 scripts/build-doolittle-historical.py
```

This regenerates the pack **and** syncs `fixtures/scenarios/doolittle_raid_1942.json`
plus `fixtures/mission_plans/doolittle_raid_1942-routes.json`.

## Scope
Routes and tracks are for historical **simulation** (scale, planned corridors, executed
kinematics in the publishers stack). They are not claimed flight-recorder tracks.
