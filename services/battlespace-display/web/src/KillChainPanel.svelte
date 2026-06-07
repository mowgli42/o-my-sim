<script>
  import { onMount, onDestroy } from "svelte";
  import L from "leaflet";
  import DataGrid from "./DataGrid.svelte";

  let { picture = {}, selectedEntityId = $bindable(null) } = $props();

  let fkcmMap;
  let markers = new Map();
  let trackLayers = new Map();
  let selectedId = $derived(selectedEntityId);

  const F2T2EA = ["Find", "Fix", "Track", "Target", "Engage", "Assess"];

  let targets = $derived(picture.fkcm_targets || []);
  let history = $derived(picture.track_history || {});

  const columns = [
    { key: "target_name", label: "Target", width: "120px" },
    {
      key: "phase",
      label: "Phase",
      width: "80px",
      html: (r) =>
        `<span class="phase-pill" style="--phase-color:${r.phase_color}">${r.phase}</span>`,
    },
    { key: "classification", label: "Class", width: "70px" },
    {
      key: "latitude",
      label: "Position",
      width: "110px",
      render: (r) =>
        `${r.latitude?.toFixed(2)}°, ${r.longitude?.toFixed(2)}° · ${Math.round(r.altitude_feet || 0)} ft`,
    },
    { key: "last_updated_label", label: "Updated", width: "70px" },
    { key: "assigned_task", label: "Task" },
    { key: "task_status", label: "Status", width: "90px" },
    { key: "bda_status", label: "BDA", width: "80px" },
    {
      key: "flags",
      label: "Flags",
      width: "100px",
      render: (r) => (r.flags?.length ? r.flags.join(", ") : "—"),
    },
  ];

  function flagLabel(f) {
    const labels = {
      recent_update: "Recent",
      awaiting_tasking: "Awaiting tasking",
      bda_miss: "BDA miss",
      stale_track: "Stale",
    };
    return labels[f] || f;
  }

  function selectTarget(row) {
    selectedEntityId = row.target_id;
    updateFkcmMap();
  }

  function updateFkcmMap() {
    if (!fkcmMap) return;
    const seen = new Set();
    for (const row of targets) {
      seen.add(row.target_id);
      const color = row.phase_color || "#94a3b8";
      const isSel = selectedId === row.target_id;
      const radius = isSel ? 10 : 7;
      if (markers.has(row.target_id)) {
        const m = markers.get(row.target_id);
        m.setLatLng([row.latitude, row.longitude]);
        m.setStyle({
          fillColor: color,
          color: isSel ? "#fff" : color,
          weight: isSel ? 3 : 2,
          radius,
        });
      } else {
        const m = L.circleMarker([row.latitude, row.longitude], {
          radius,
          fillColor: color,
          color: isSel ? "#ffffff" : color,
          weight: isSel ? 3 : 2,
          fillOpacity: 0.9,
        });
        m.bindTooltip(
          `<strong>${row.target_name}</strong><br/>${row.phase} · ${row.task_status}`,
          { direction: "top" }
        );
        m.on("click", () => selectTarget(row));
        m.addTo(fkcmMap);
        markers.set(row.target_id, m);
      }
      const pts = history[row.target_id];
      if (pts && pts.length > 1) {
        if (trackLayers.has(row.target_id)) {
          trackLayers.get(row.target_id).setLatLngs(pts);
        } else {
          const line = L.polyline(pts, {
            color,
            weight: 2,
            opacity: 0.65,
            dashArray: row.phase === "Track" ? null : "4 6",
          });
          line.addTo(fkcmMap);
          trackLayers.set(row.target_id, line);
        }
      }
    }
    for (const [id, m] of markers) {
      if (!seen.has(id)) {
        fkcmMap.removeLayer(m);
        markers.delete(id);
      }
    }
    for (const [id, line] of trackLayers) {
      if (!seen.has(id)) {
        fkcmMap.removeLayer(line);
        trackLayers.delete(id);
      }
    }
    if (selectedId) {
      const row = targets.find((t) => t.target_id === selectedId);
      if (row) fkcmMap.panTo([row.latitude, row.longitude], { animate: true });
    }
  }

  onMount(() => {
    fkcmMap = L.map("fkcm-map", { zoomControl: true }).setView([29.75, 47.75], 7);
    L.tileLayer("https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png", {
      attribution: "CARTO",
      maxZoom: 12,
    }).addTo(fkcmMap);
    setTimeout(() => {
      fkcmMap.invalidateSize();
      updateFkcmMap();
    }, 200);
  });

  onDestroy(() => {
    fkcmMap?.remove();
  });

  $effect(() => {
    targets;
    history;
    selectedId;
    if (fkcmMap) updateFkcmMap();
  });

  let sel = $derived(targets.find((t) => t.target_id === selectedId));
</script>

<div class="fkcm-layout">
  <div class="fkcm-grid-wrap">
    <div class="fkcm-toolbar">
      <h2>F2T2EA targets</h2>
      <span class="hint">UCI kill-chain · {targets.length} priority tracks · click row or map</span>
    </div>
    <div class="fkcm-dg">
      <DataGrid
        rows={targets}
        {columns}
        rowKey="target_id"
        bind:selectedId={selectedEntityId}
        onSelect={selectTarget}
        searchPlaceholder="Search targets, phases, tasks…"
        emptyMessage="No HVT kill-chain targets yet — advance scenario (T+15+)"
        detailTitle="Kill chain detail"
      >
        {#snippet children(row)}
          <p>{row.notes}</p>
          <div class="phase-bar">
            {#each F2T2EA as ph}
              <span class:on={ph === row.phase}>{ph}</span>
            {/each}
          </div>
          {#if row.flags?.length}
            <div class="flags">
              {#each row.flags as fl}
                <span class="flag flag-{fl}">{flagLabel(fl)}</span>
              {/each}
            </div>
          {/if}
        {/snippet}
      </DataGrid>
    </div>
  </div>
  <div class="fkcm-map-wrap">
    <div id="fkcm-map"></div>
    <div class="map-legend">
      {#each F2T2EA as ph}
        <span><i></i>{ph}</span>
      {/each}
    </div>
  </div>
</div>

<style>
  .fkcm-layout {
    display: grid;
    grid-template-columns: 1fr 1fr;
    height: 100%;
    min-height: 0;
  }
  .fkcm-grid-wrap {
    display: flex;
    flex-direction: column;
    min-height: 0;
    border-right: 1px solid var(--glass-border);
  }
  .fkcm-dg {
    flex: 1;
    min-height: 0;
  }
  .fkcm-toolbar {
    padding: 12px 14px;
    border-bottom: 1px solid var(--glass-border);
    background: rgba(6, 12, 24, 0.95);
  }
  .fkcm-toolbar h2 {
    margin: 0;
    font-size: 14px;
    color: var(--accent);
    text-transform: uppercase;
    letter-spacing: 0.05em;
  }
  .hint {
    font-size: 11px;
    color: #8899aa;
  }
  :global(.phase-pill) {
    display: inline-block;
    padding: 2px 8px;
    border-radius: 4px;
    background: color-mix(in srgb, var(--phase-color) 25%, transparent);
    border: 1px solid var(--phase-color);
    color: var(--phase-color);
    font-weight: 600;
    font-size: 11px;
  }
  .phase-bar {
    display: flex;
    gap: 4px;
    margin-top: 8px;
  }
  .phase-bar span {
    flex: 1;
    text-align: center;
    font-size: 9px;
    padding: 4px 2px;
    border-radius: 4px;
    background: rgba(255, 255, 255, 0.06);
    color: #8899aa;
  }
  .phase-bar span.on {
    background: rgba(0, 212, 255, 0.35);
    color: #fff;
    font-weight: 600;
  }
  .flags {
    display: flex;
    flex-wrap: wrap;
    gap: 4px;
    margin-top: 8px;
  }
  .flag {
    font-size: 9px;
    padding: 2px 5px;
    border-radius: 3px;
    font-weight: 600;
  }
  .flag-recent_update {
    background: rgba(34, 197, 94, 0.2);
    color: var(--ok);
  }
  .flag-awaiting_tasking {
    background: rgba(249, 115, 22, 0.25);
    color: var(--warn);
  }
  .flag-bda_miss {
    background: rgba(168, 85, 247, 0.3);
    color: #e9d5ff;
  }
  .flag-stale_track {
    background: rgba(148, 163, 184, 0.2);
    color: #94a3b8;
  }
  .fkcm-map-wrap {
    position: relative;
    min-height: 0;
  }
  #fkcm-map {
    width: 100%;
    height: 100%;
    background: #08142b;
  }
  .map-legend {
    position: absolute;
    bottom: 12px;
    right: 12px;
    background: var(--glass-bg);
    border: 1px solid var(--glass-border);
    border-radius: 8px;
    padding: 8px 10px;
    font-size: 10px;
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    z-index: 1000;
  }
  .map-legend i {
    display: inline-block;
    width: 8px;
    height: 8px;
    border-radius: 50%;
    margin-right: 4px;
  }
  .map-legend span:nth-child(1) i {
    background: #3b82f6;
  }
  .map-legend span:nth-child(2) i {
    background: #eab308;
  }
  .map-legend span:nth-child(3) i {
    background: #22c55e;
  }
  .map-legend span:nth-child(4) i {
    background: #f97316;
  }
  .map-legend span:nth-child(5) i {
    background: #ef4444;
  }
  .map-legend span:nth-child(6) i {
    background: #a855f7;
  }
</style>
