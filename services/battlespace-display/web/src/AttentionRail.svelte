<script>
  let { items = [], selectedEntityId = null, onSelect = () => {} } = $props();
</script>

<aside class="attention-rail" aria-label="Operator attention queue">
  <h2>Attention</h2>
  <p class="hint">MITRE ACWA — items needing action now</p>
  <ul>
    {#each items as item (item.id)}
      <li>
        <button
          type="button"
          class:selected={selectedEntityId === item.entity_id}
          class:urgent={item.urgency <= 1}
          class:agent={item.kind === "AGENT"}
          onclick={() => onSelect(item)}
        >
          <span class="kind" class:agent-kind={item.kind === "AGENT"}>{item.kind}</span>
          <strong>{item.title}</strong>
          <span class="detail">{item.detail}</span>
        </button>
      </li>
    {:else}
      <li class="empty">No urgent items — monitoring battlespace</li>
    {/each}
  </ul>
</aside>

<style>
  .attention-rail {
    width: 240px;
    flex-shrink: 0;
    border-right: 1px solid var(--glass-border);
    background: rgba(6, 12, 24, 0.98);
    padding: 12px;
    overflow-y: auto;
    min-height: 0;
  }
  h2 {
    margin: 0 0 4px;
    font-size: 11px;
    text-transform: uppercase;
    letter-spacing: 0.08em;
    color: var(--accent);
  }
  .hint {
    margin: 0 0 10px;
    font-size: 10px;
    color: var(--text-muted);
  }
  ul {
    list-style: none;
    margin: 0;
    padding: 0;
  }
  li button {
    width: 100%;
    text-align: left;
    padding: 8px;
    margin-bottom: 6px;
    border-radius: 8px;
    border: 1px solid var(--glass-border);
    background: var(--glass-bg);
    color: var(--text-primary);
    cursor: pointer;
    display: flex;
    flex-direction: column;
    gap: 2px;
  }
  li button:hover {
    border-color: var(--accent);
  }
  li button.selected {
    outline: 1px solid var(--accent);
    background: rgba(0, 212, 255, 0.1);
  }
  li button.urgent {
    border-color: var(--warn);
  }
  li button.agent {
    border-color: #a78bfa;
    background: rgba(88, 28, 135, 0.2);
  }
  .kind.agent-kind {
    color: #c4b5fd;
  }
  .kind {
    font-size: 9px;
    font-weight: 700;
    color: var(--warn);
    letter-spacing: 0.05em;
  }
  strong {
    font-size: 12px;
  }
  .detail {
    font-size: 10px;
    color: var(--text-muted);
  }
  .empty {
    font-size: 11px;
    color: var(--text-muted);
    padding: 8px;
  }
</style>
