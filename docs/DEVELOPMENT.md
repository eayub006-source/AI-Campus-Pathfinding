# Development Guide

**Project:** AI Campus Pathfinding & Dynamic Route Optimizer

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

```json
{
  "meta": {
    "name": "Simulated Campus",
    "directed": false,
    "version": "1.0"
  },
  "locations": [
    {
      "id": "main_gate",
      "name": "Main Gate",
      "category": "entrance",
      "x": 0.0,
      "y": 0.0,
      "description": "Primary campus entrance."
    }
  ],
  "connections": [
    {
      "source": "main_gate",
      "destination": "academic_block",
      "base_cost": 10.0,
      "status": "open"
    }
  ]
}
```

### Validation rules

- Location `id` must be unique and non-empty.
- `x` and `y` must be numbers.
- Connection `source` and `destination` must reference existing location IDs.
- `base_cost` must be a finite, **non-negative** number.
- `status` must be `open` or `blocked`.
- The graph is **undirected** (`"directed": false`).

---

## 7. Adding a location

1. Append a new object to `locations` with a unique `id`.
2. Add at least one connection referencing the new `id`.
3. Run the app (or reload) and confirm the node appears.
4. Add a test if the change affects algorithm behavior.

## 8. Adding a connection

Append to `connections` with valid `source`, `destination`, `base_cost`, and
`status`. Both directions are available automatically (undirected graph).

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
docker build -t campus-pathfinding .
docker run --rm -p 8501:8501 campus-pathfinding
```

### Any Python host

```bash
pip install -r requirements.txt
streamlit run app.py --server.port=$PORT --server.address=0.0.0.0
```

See the README **Deployment** section for details.

---

## 13. Route history storage

The history backend is selected by `services/history_store.create_history_store()`:

1. If `ROUTE_HISTORY_DATABASE_URL` or `DATABASE_URL` is set (environment or
   Streamlit secret), a PostgreSQL store is used.
2. Otherwise a SQLite database is created at `ROUTE_HISTORY_DB_PATH`
   (default `data/route_history.db`; override with the environment variable of
   the same name).

No credentials are stored in source. The PostgreSQL driver is optional:

```bash
pip install psycopg2-binary   # only for the PostgreSQL backend
```

### Test isolation

`tests/conftest.py` sets `ROUTE_HISTORY_DB_PATH` to a temporary directory for
every test, so the test suite never writes to the repository's `data/`
directory. `AppTest` runs the real `app.py`, so this also keeps UI tests
isolated.
