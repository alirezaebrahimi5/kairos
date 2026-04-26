# Seeds

Ordered, repeatable scripts that load or apply data. **Prefer putting values in `data.json`** and keeping `run.py` small (read JSON, then call APIs or DB).

## Layout

```text
seeds/
  README.md
  manifest.toml
  <seed_name>/
    __init__.py
    data.json        ← payload / flags (edit this freely)
    run.py           ← async def run(ctx); use load_seed_json("<seed_name>")
```

## JSON payload

Each seed package may include **`data.json`** at the root of the package (next to `run.py`). It must be a single **JSON object** (`{}`), not a bare array.

In `run.py`:

```python
from app.seeding.json_loader import load_seed_json

data = load_seed_json("my_seed")  # same name as the directory under seeds/
```

The bundled **`example`** seed reads **`data.json`** only:

| Field | Meaning |
| --- | --- |
| `version` | Schema version (integer). |
| `label` / `description` | Shown in logs. |
| `slack.enabled` | Master switch for Slack steps in this seed. |
| `slack.auth_test.enabled` | If true (or legacy `slack.auth_test: true`), call Slack when a token exists. |
| `slack.auth_test.api_base` | Default `https://slack.com/api`. |
| `slack.auth_test.method` | Default `auth.test`. |
| `slack.auth_test.timeout_seconds` | HTTP client timeout. |

Set `slack.enabled` or `slack.auth_test.enabled` to `false` to skip the API call without editing Python.

## Commands

From `src/backend` (or repo root via `npm run seed` / `npm run seed:run`):

| Command | Description |
| --- | --- |
| `uv run seed run` | Run every seed in `manifest.toml` order |
| `uv run seed run <name>` | Run a single seed (must appear in `order`) |
| `uv run seed run-one <name>` | Same as `run <name>` |
| `uv run seed add "My feature"` | Scaffold `data.json` + `run.py` + manifest entry |
| `uv run python -m app.seeding run` | Same as `uv run seed run` if the console script is unavailable |

## Rules

- Prefer **idempotent** seeds when they write data.
- **Order matters** in `manifest.toml`.
- Put **config and lists in `data.json`**; use `run.py` only to interpret them and call Slack / DB.
