### Changed (comparison benchmarking)
- `ComparisonEngine` now performs one untimed warm-up run per algorithm,
  then collects the requested timed repeats and reports the **median**
  execution time as the primary metric (`Median time (ms)`), with the mean
  retained as `Avg time (ms)` for backward compatibility. All algorithms
  use identical inputs; visualization overhead is never measured.

### Added (compact map labels)
- Optional compact label mode for small screens, controlled by the sidebar
  "Compact map labels" toggle (user-selected; Streamlit exposes no reliable
  viewport width). The Plotly campus map then labels only start, destination,
  route nodes and landmarks; the Matplotlib visualizer numbers only
  explored/current/path nodes. Markers, hover details and the default
  full-label desktop rendering are unchanged.

### Added (deployment readiness)
- Deployed-commit identification: the app footer now shows
  `Commit: <short-sha>` via `config.runtime_commit_label` (`APP_GIT_SHA`
  secret/env or Docker `--build-arg`, provider env vars, then local
  `.git/HEAD`; honestly `unknown` otherwise).
- CI smoke gate (`.github/workflows/ci.yml`) runs the full pytest/AppTest
  suite on push/PR. README/DEVELOPMENT deployment docs now list the
  configured methods, smoke checks, and verification status. No live
  deployment is claimed: no deployment URL/provider access is in the repo.