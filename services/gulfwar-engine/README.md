# Gulf War engine (battlespace API + sim)

Runs `scripts/run-gulfwar-redis.py`: scenario engine, Redis bus publish/subscribe (including external `uci.task` ingest), and battlespace REST/SSE on port **8004**.

Pair with `services/mission-advisor` on the same Redis URL for ISR auto-tasking and strike suggestions.

```bash
docker compose -f docker-compose.gulfwar.yml up gulfwar-engine mission-advisor redis
```
