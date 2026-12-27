# Development Guide

**Project:** PAF-IAST Campus Pathfinding & Dynamic Route Optimizer

Setup, development workflow, data schema, and testing.

---

## 1. Prerequisites

- Python **3.10+**
- Git
- A virtual environment tool (`venv` is sufficient)

---

## 2. Setup

```bash
git clone https://github.com/<your-organization>/AI-Campus-Pathfinding.git
cd AI-Campus-Pathfinding

python -m venv .venv
source .venv/bin/activate          # macOS/Linux
# .venv\Scripts\Activate.ps1       # Windows PowerShell

pip install --upgrade pip
pip install -r requirements.txt
```

---

## 3. Running the app

```bash
streamlit run app.py
```

The app creates `data/` and `docs/` automatically.

---

## 4. Running tests

```bash
pytest -v
```

Run a single module's tests:

```bash
pytest tests/test_dijkstra.py -v
```

---

## 5. Development workflow

1. Create a branch: `git checkout -b feature/<name>`
2. Make small, focused changes.
3. Run the relevant tests.
4. Update documentation when behavior changes.
5. Keep `requirements.txt` in sync with imports.
6. Commit with a meaningful message.
7. Open a pull request / merge when tests pass.

### Commit message style

```
<type>: <short summary>

[optional body]
```

Types: `feat`, `fix`, `docs`, `test`, `refactor`, `chore`.

---

## 6. Campus map data schema

`data/campus_map.json`:

The shipped dataset is **generated** — see `docs/CAMPUS_DATA.md`. Do not
hand-edit it for structural changes; edit `tools/build_campus_map.py` and
regenerate. Schema (abbreviated):

```json
{
  "meta": {
    "name": "PAF-IAST Haripur Campus (approximate)",
    "directed": false,
    "version": "2.0",
    "coordinate_units": "metres_local_tangent_plane"
  },
  "locations": [
    {
      "id": "main_gate",
      "name": "Main Gate",
      "category": "entrance",
      "x": -390.0,
      "y": -120.0,
      "description": "Primary entrance from Khanpur Road.",
      "latitude": 33.9076204,
      "longitude": 72.9133509,
      "confidence": "approximate",
      "source": "paf-iast.edu.pk address (Khanpur Road, Mang)",
      "walkable": true
    }
  ],
  "connections": [
    {
      "source": "main_gate",
      "destination": "admin_block",
      "base_cost": 136.9,
      "status": "open",
      "confidence": "approximate",
      "evidence": "inferred pedestrian path (no public path map)"
    }
  ]
}
```

### Validation rules

- Location `id` must be unique and non-empty.
- `x` and `y` must be numbers (metres in the local tangent plane for the
  shipped dataset).
- `confidence` must be `verified` or `approximate` (default `approximate`);
  reserve `verified` for independently evidenced positions.
- `latitude`/`longitude`, when present, must be finite and in range.
- `walkable`, when present, must be a boolean. Non-walkable locations are
  landmarks: drawn, but excluded from routing and from planner/simulator
  choices.
- Connection `source` and `destination` must reference existing location IDs.
- `base_cost` must be a finite, **non-negative** number.
- `status` must be `open` or `blocked`.
- The graph is **undirected** (`"directed": false`).

Regenerate and validate the shipped dataset with:

```bash
python tools/build_campus_map.py --check   # clearance + connectivity + admissibility
python tools/build_campus_map.py           # rewrite data/campus_map.json
```

---

## 7. Adding a location

1. Add the location to the `NODES` table in `tools/build_campus_map.py`
   with a unique `id`, a cited `source`, and an honest `confidence`.
2. Add at least one walkable connection referencing the new `id`; ensure it
   passes the 30 m building-clearance check.
3. Run `python tools/build_campus_map.py`, reload the app, and confirm the
   node appears.
4. Add a test if the change affects algorithm behavior.

## 8. Adding a connection

Add the link to the `EDGES` table in `tools/build_campus_map.py` (cost is
derived as straight-line distance × detour factor, keeping A\* admissible).
Both directions are available automatically (undirected graph). Re-run the
generator so the lake/building clearance checks pass.

---

## 9. Adding a new algorithm

1. Create `algorithms/<name>.py` with a class extending `Pathfinder`.
2. Implement `find_path(start, goal) -> RouteResult`.
3. Register it in the algorithm factory used by `RouteService`.
4. Add `tests/test_<name>.py`.
5. Update `docs/ALGORITHMS.md`.

---

## 10. Code style

- Type hints on public functions.
- Docstrings on modules, classes, and public methods.
- No logic in `app.py` beyond navigation/dispatch.
- Keep algorithms free of Streamlit imports.

---

## 11. Testing the user interface

The UI is tested end-to-end with Streamlit's `AppTest` framework
(`tests/test_app_ui.py`):

```bash
pytest tests/test_app_ui.py -v
```

`AppTest` runs the real `app.py` headlessly, so navigation, widget interaction,
route calculation, and environment changes are exercised for real.

For a manual browser check:

```bash
streamlit run app.py
# then open http://localhost:8501
```

Note: `AppTest` does not persist in-place mutations of mutable session-state
objects between runs. The app therefore stores environment changes as plain
serializable data (`env_blocked`, `env_costs`) and rebuilds the graph from
`data/campus_map.json` on every run.

---

## 12. Deployment

### Streamlit Community Cloud

1. Push to GitHub.
2. Create a new app at <https://streamlit.io/cloud> pointing at `app.py`.
3. Dependencies install from `requirements.txt` automatically.

### Docker

```bash
docker build --build-arg APP_GIT_SHA=$(git rev-parse HEAD) -t campus-pathfinding .
docker run --rm -p 8501:8501 -v campus_history:/app/data campus-pathfinding
```

The image healthchecks `/_stcore/health`; the volume keeps SQLite history
across restarts.

### Any Python host

```bash
pip install -r requirements.txt
streamlit run app.py --server.port=$PORT --server.address=0.0.0.0
```

### Deployed-commit identification & verification

The footer shows `Commit: <short-sha>` resolved from the `APP_GIT_SHA`
secret/environment variable (or Docker build arg), common provider
variables, or a local `.git/HEAD`; otherwise it displays `unknown`
(`config.runtime_commit_label`). After deploying, run the smoke checks in
the README **Deployment** section (boot + Approximate notice, Main
Gate → FITP Dijkstra = 1189.30 / 6 edges, footer commit matches `main`).
CI (`.github/workflows/ci.yml`) runs the full test suite on push/PR but
deploys nothing. No live deployment URL is committed in this repository,
so hosted health/up-to-dateness must be verified by the project owner
against the actual deployment.

See the README **Deployment** section for details.

---

## 13. Route history storage

The history backend is selected by `services/history_store.create_history_store()`:

1. If `ROUTE_HISTORY_DATABASE_URL` or `DATABASE_URL` is set (environment or
   Streamlit secret), a PostgreSQL store is used.
2. Otherwise a SQLite database is created at `ROUTE_HISTORY_DB_PATH`
   (default `data/route_history.db`; override with the environment variable of
   the same name).

All backends share replace semantics: recording a record whose `search_id`
already exists updates the stored row (SQLite `INSERT OR REPLACE`, PostgreSQL
`ON CONFLICT ... DO UPDATE` over every column, in-memory replacement), so
retries never create duplicates. PostgreSQL connections use a 10-second
`connect_timeout` and `sslmode=require` unless the URL sets its own
parameters (managed providers such as Neon reject non-TLS connections;
use the pooled connection string in production — see
`docs/NEON_SETUP.md`). If a configured database is
unavailable, startup falls back to in-memory storage, route calculation keeps
working (recording failures are swallowed by the routing service), and the
Route History / Analytics pages show a clear error instead of crashing.

No credentials are stored in source. The PostgreSQL driver
(`psycopg2-binary`) is a declared dependency in `requirements.txt`; the
import itself stays lazy, so SQLite-only deployments are unaffected if
the wheel is unavailable. Production operator setup (Neon project,
pooled connection string, Streamlit Cloud secrets, verification) is in
`docs/NEON_SETUP.md`.

### Test isolation

`tests/conftest.py` sets `ROUTE_HISTORY_DB_PATH` to a temporary directory for
every test, so the test suite never writes to the repository's `data/`
directory. `AppTest` runs the real `app.py`, so this also keeps UI tests
isolated.
