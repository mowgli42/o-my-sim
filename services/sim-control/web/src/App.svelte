<script>
  let status = $state({
    sim_minutes: 0,
    running: false,
    narrative: "",
    scenario_slug: "",
    scenario_name: "",
    scenario_id: "",
    feeds: [],
    components: [],
    bookmarks: [],
  });
  let catalog = $state({ current: "", scenarios: [] });
  let error = $state("");
  let loading = $state(false);

  function clockLabel(mins) {
    const m = Math.floor(mins ?? 0);
    const s = String(Math.round(((mins ?? 0) % 1) * 60)).padStart(2, "0");
    return `T+${m}:${s}`;
  }

  async function api(path, opts = {}) {
    const res = await fetch(path, {
      headers: { "Content-Type": "application/json" },
      ...opts,
    });
    if (!res.ok) throw new Error(`${res.status} ${path}`);
    return res.json();
  }

  async function refresh() {
    try {
      const [st, cat] = await Promise.all([
        api("/api/sim/status"),
        api("/api/scenarios"),
      ]);
      status = st;
      catalog = cat;
      error = "";
    } catch (e) {
      error = String(e.message || e);
    }
  }

  async function loadScenario(id) {
    await run(() =>
      api(`/api/scenarios/${encodeURIComponent(id)}/load`, { method: "POST" }).then(
        async (st) => {
          catalog = await api("/api/scenarios");
          return st;
        }
      )
    );
  }

  async function run(fn) {
    loading = true;
    try {
      status = await fn();
      error = "";
    } catch (e) {
      error = String(e.message || e);
    } finally {
      loading = false;
    }
  }

  async function reset() {
    await run(() => api("/api/demo/reset", { method: "POST" }).then(() => api("/api/sim/status")));
  }

  async function pause() {
    await run(() => api("/api/sim/pause", { method: "POST" }));
  }

  async function resume() {
    await run(() => api("/api/sim/resume", { method: "POST" }));
  }

  async function step() {
    await run(() => api("/api/sim/step", { method: "POST" }));
  }

  async function seek(offset) {
    await run(() =>
      api("/api/sim/seek", {
        method: "POST",
        body: JSON.stringify({ offset_minutes: offset }),
      })
    );
  }

  async function toggleFeed(feedId, enabled) {
    await run(() =>
      api(`/api/sim/feeds/${encodeURIComponent(feedId)}`, {
        method: "POST",
        body: JSON.stringify({ enabled: !enabled }),
      })
    );
  }

  async function toggleComponent(componentId, enabled) {
    await run(() =>
      api(`/api/sim/components/${encodeURIComponent(componentId)}`, {
        method: "POST",
        body: JSON.stringify({ enabled: !enabled }),
      })
    );
  }

  $effect(() => {
    refresh();
    const id = setInterval(refresh, 2000);
    return () => clearInterval(id);
  });
</script>

<div class="shell">
  <header>
    <div>
      <p class="eyebrow">o-my-sim</p>
      <h1>Sim control</h1>
      <p class="sub">
        {status.scenario_name || "Scenario orchestrator"} · turn pieces on/off · jump to key moments ·
        operator UI lives in <strong>o-my</strong>
      </p>
    </div>
    <div class="clock">
      <span class="zulu">{clockLabel(status.sim_minutes)}</span>
      <span class="state" class:live={status.running}>{status.running ? "RUNNING" : "PAUSED"}</span>
    </div>
  </header>

  {#if error}
    <p class="error" role="alert">{error} — start publishers stack / scenario-director</p>
  {/if}

  <section class="panel">
    <h2>Scenario</h2>
    <p class="narrative">
      Active: <code>{status.scenario_slug || catalog.current || "—"}</code>
      {#if status.scenario_id}
        · {status.scenario_id}
      {/if}
    </p>
    <div class="scenario-art" aria-label="Campaign art — click a panel to load that scenario">
      <img
        src="/scenarios-four-panel.jpg"
        alt="Four campaign panels: Doolittle Raid 1942, Neptune D-Day 1944, Linebacker II 1972, Desert Storm 1991"
        width="1536"
        height="1024"
      />
      <div class="scenario-hotspots">
        {#each [
          { id: "doolittle_raid_1942", label: "Load Doolittle Raid" },
          { id: "dday_neptune_1944", label: "Load Neptune / D-Day" },
          { id: "linebacker_1972", label: "Load Linebacker II" },
          { id: "gulf_war_1991", label: "Load Desert Storm" },
        ] as cell (cell.id)}
          <button
            type="button"
            class="hotspot"
            class:active={cell.id === (status.scenario_slug || catalog.current)}
            aria-label={cell.label}
            title={cell.label}
            disabled={loading}
            onclick={() => loadScenario(cell.id)}
          ></button>
        {/each}
      </div>
    </div>
    <div class="bookmark-grid">
      {#each (catalog.scenarios || []).filter((s) => s.status === "ready") as sc (sc.id)}
        <button
          type="button"
          class="bookmark"
          class:active={sc.id === (status.scenario_slug || catalog.current)}
          onclick={() => loadScenario(sc.id)}
          disabled={loading}
        >
          <em>{sc.era || sc.period}</em>
          <span>{sc.name}</span>
        </button>
      {/each}
    </div>
    {#if (catalog.scenarios || []).some((s) => s.status === "planned")}
      <p class="muted">
        Planned follow-ons:
        {(catalog.scenarios || [])
          .filter((s) => s.status === "planned")
          .map((s) => s.id)
          .join(", ")}
      </p>
    {/if}
  </section>

  <section class="panel">
    <h2>Transport</h2>
    <div class="btn-row">
      <button type="button" onclick={reset} disabled={loading}>Reset T+0</button>
      {#if status.running}
        <button type="button" onclick={pause} disabled={loading}>Pause</button>
      {:else}
        <button type="button" onclick={resume} disabled={loading}>Resume</button>
      {/if}
      <button type="button" onclick={step} disabled={loading}>Step 1 tick</button>
    </div>
    {#if status.narrative}
      <p class="narrative">{status.narrative}</p>
    {/if}
  </section>

  <section class="panel">
    <h2>Jump to scenario beat</h2>
    <div class="bookmark-grid">
      {#each status.bookmarks || [] as bm (bm.offset_minutes + bm.event_type)}
        <button type="button" class="bookmark" onclick={() => seek(bm.offset_minutes)} disabled={loading}>
          <em>T+{bm.offset_minutes}</em>
          <span>{bm.label}</span>
        </button>
      {:else}
        <p class="muted">No bookmarks loaded.</p>
      {/each}
    </div>
  </section>

  <div class="cols">
    <section class="panel">
      <h2>Components</h2>
      <ul class="toggle-list">
        {#each status.components || [] as c (c.id)}
          <li>
            <span>{c.label}</span>
            <button
              type="button"
              class="toggle"
              class:on={c.enabled}
              onclick={() => toggleComponent(c.id, c.enabled)}
              disabled={loading}
            >
              {c.enabled ? "ON" : "OFF"}
            </button>
          </li>
        {/each}
      </ul>
    </section>

    <section class="panel">
      <h2>Sensor feeds</h2>
      <ul class="toggle-list">
        {#each status.feeds || [] as f (f.id)}
          <li>
            <span title={f.label}>{f.id}</span>
            <button
              type="button"
              class="toggle"
              class:on={f.enabled}
              onclick={() => toggleFeed(f.id, f.enabled)}
              disabled={loading}
            >
              {f.enabled ? "ON" : "OFF"}
            </button>
          </li>
        {/each}
      </ul>
    </section>
  </div>

  <footer>
    <p>
      C2 operator display: <a href="http://localhost:8080" target="_blank" rel="noreferrer">o-my entity-display</a>
      · Full battlespace dev UI:
      <code>services/battlespace-display/web</code>
    </p>
  </footer>
</div>

<style>
  .shell {
    max-width: 960px;
    margin: 0 auto;
    padding: 20px;
    display: flex;
    flex-direction: column;
    gap: 16px;
  }
  header {
    display: flex;
    justify-content: space-between;
    align-items: flex-start;
    gap: 16px;
    border-bottom: 1px solid var(--border);
    padding-bottom: 16px;
  }
  .eyebrow {
    margin: 0;
    font-size: 11px;
    letter-spacing: 0.12em;
    text-transform: uppercase;
    color: var(--accent);
  }
  h1 {
    margin: 4px 0;
    font-size: 24px;
  }
  .sub {
    margin: 0;
    font-size: 13px;
    color: var(--muted);
    max-width: 520px;
    line-height: 1.45;
  }
  .clock {
    text-align: right;
  }
  .zulu {
    display: block;
    font-family: ui-monospace, monospace;
    font-size: 28px;
    color: var(--accent);
  }
  .state {
    font-size: 11px;
    letter-spacing: 0.1em;
    color: var(--warn);
  }
  .state.live {
    color: var(--ok);
  }
  .panel {
    background: var(--panel);
    border: 1px solid var(--border);
    border-radius: 10px;
    padding: 14px 16px;
  }
  h2 {
    margin: 0 0 10px;
    font-size: 12px;
    text-transform: uppercase;
    letter-spacing: 0.08em;
    color: var(--accent);
  }
  .btn-row {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
  }
  .btn-row button,
  .bookmark {
    border: 1px solid var(--border);
    background: rgba(0, 212, 255, 0.08);
    color: var(--text);
    border-radius: 8px;
    padding: 8px 12px;
  }
  .btn-row button:hover,
  .bookmark:hover {
    border-color: var(--accent);
  }
  .narrative {
    margin: 12px 0 0;
    font-size: 12px;
    color: var(--muted);
    line-height: 1.45;
  }
  .bookmark-grid {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(220px, 1fr));
    gap: 8px;
  }
  .scenario-art {
    position: relative;
    margin: 12px 0 16px;
    border-radius: 8px;
    overflow: hidden;
    border: 1px solid var(--border);
    background: #0b1220;
  }
  .scenario-art img {
    display: block;
    width: 100%;
    height: auto;
  }
  .scenario-hotspots {
    position: absolute;
    inset: 0;
    display: grid;
    grid-template-columns: 1fr 1fr;
    grid-template-rows: 1fr 1fr;
  }
  .hotspot {
    margin: 0;
    padding: 0;
    border: 0;
    border-radius: 0;
    background: transparent;
    cursor: pointer;
  }
  .hotspot:hover:not(:disabled),
  .hotspot:focus-visible {
    background: rgba(0, 212, 255, 0.12);
    outline: 2px solid var(--accent);
    outline-offset: -2px;
  }
  .hotspot.active {
    box-shadow: inset 0 0 0 3px var(--accent, #3d7ea6);
  }
  .bookmark {
    text-align: left;
    display: flex;
    flex-direction: column;
    gap: 4px;
  }
  .bookmark.active {
    outline: 2px solid var(--accent, #3d7ea6);
  }
  .bookmark em {
    font-style: normal;
    font-family: ui-monospace, monospace;
    color: var(--accent);
    font-size: 11px;
  }
  .bookmark span {
    font-size: 12px;
    line-height: 1.35;
  }
  .cols {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 16px;
  }
  @media (max-width: 720px) {
    .cols {
      grid-template-columns: 1fr;
    }
  }
  .toggle-list {
    list-style: none;
    margin: 0;
    padding: 0;
    display: flex;
    flex-direction: column;
    gap: 8px;
  }
  .toggle-list li {
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 12px;
    font-size: 13px;
  }
  .toggle {
    min-width: 52px;
    border-radius: 6px;
    border: 1px solid var(--border);
    background: rgba(255, 255, 255, 0.06);
    color: var(--muted);
    padding: 4px 10px;
    font-size: 11px;
    font-weight: 700;
  }
  .toggle.on {
    border-color: var(--ok);
    color: var(--ok);
    background: rgba(74, 222, 128, 0.12);
  }
  .error {
    margin: 0;
    padding: 10px 12px;
    border-radius: 8px;
    border: 1px solid #ef4444;
    background: rgba(239, 68, 68, 0.12);
    color: #fca5a5;
    font-size: 12px;
  }
  .muted {
    color: var(--muted);
    font-size: 12px;
  }
  footer {
    font-size: 11px;
    color: var(--muted);
    border-top: 1px solid var(--border);
    padding-top: 12px;
  }
  footer a {
    color: var(--accent);
  }
</style>
