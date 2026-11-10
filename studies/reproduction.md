# Reproduction commands for `research/discovery-lab`

Commands for a new checkout of branch `research/discovery-lab`, run from the repository root. Checked on 2026-11-09 in `/Users/bradleyharaguchi/GridWorld-research` at `66934c2b824d9664ce196b1e6f9968151f23d896`. This file records commands and the checks below. It does not add a scientific result.

## Python

`pyproject.toml` says `requires-python = ">=3.10"`. That is a floor. The project metadata does not pin an exact Python version. The checks below used CPython 3.12.7 (`/Users/bradleyharaguchi/GridWorld/.venv/bin/python`, Anaconda build of 4 Oct 2024). This research worktree has no `.venv`. The interpreter above lives in `/Users/bradleyharaguchi/GridWorld/.venv`.

Create a virtualenv inside the checkout with a Python 3.10 or newer `python3`:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

## Install

There is no Python lockfile. Every specifier in `pyproject.toml` and `requirements.txt` is a bound, not an exact pin.

`pyproject.toml` `[project].dependencies`, installed by `pip install .` from the repository root:

- `grid2op>=1.12.0`
- `pandapower>=3.0.0`
- `lightsim2grid>=1.3.0`
- `fastapi>=0.110.0`
- `uvicorn[standard]>=0.29.0`
- `pydantic>=2.7.0`
- `numpy<3`
- `pandas<3`
- `scipy>=1.10.0`
- `pytest>=8.0.0`
- `python-dotenv>=1.0.0`
- `requests>=2.28.0`

The build backend in the same file is `setuptools>=61.0`, also a bound. `pip install .` is the install command that reads that project metadata.

`requirements.txt` repeats those twelve bounds and adds `httpx>=0.27.0`. That httpx line is also a bound, and it is absent from `pyproject.toml`. `backend/tests/test_api.py` and `backend/tests/test_lab_router.py` import `fastapi.testclient.TestClient`. In the verification environment, FastAPI 0.162.2 declares httpx only on its `standard` extra. A checkout that runs the pytest command needs the requirements file:

```bash
pip install -r requirements.txt
```

That is the declared install that covers every Python dependency in the repository. Do not add packages that are absent from `pyproject.toml` and `requirements.txt`. `numba` is one of those absent packages. Grid2Op prints a warning when it is missing. The pytest run below still passed with that warning.

`uvicorn[standard]>=0.29.0` pulls the standard extra (including httptools, uvloop, watchfiles, and websockets) at whatever versions the resolver chooses. Those extra versions are not pinned in this repository.

## Grid2Op case data

The case must already be on disk. These commands do not download Grid2Op data. On this machine `grid2op.get_current_local_dir()` is `/Users/bradleyharaguchi/data_grid2op`, and the only case directory there is `l2rpn_case14_sandbox`. Tests call `grid2op.make("l2rpn_case14_sandbox")` through `Grid2OpAdapter` and use that local directory.

## Pytest

From the repository root, using the virtualenv created above:

```bash
.venv/bin/pytest backend/tests -q --tb=line
```

`pyproject.toml` sets `testpaths = ["backend/tests"]` and `pythonpath = ["."]`.

## Frontend

README says Node.js 18 or newer. `frontend/package.json` has no `engines` field, so Node is not pinned. Dependencies and devDependencies there use caret ranges (`^`), so `package.json` itself does not exact-pin them. `frontend/package-lock.json` is lockfileVersion 3 and records the resolved tree, including `vite` 6.4.5. The install that follows that lockfile is:

```bash
cd frontend
npm ci
npm run build
```

`npm run build` is `tsc && vite build`. README's `npm install` follows the caret ranges and can resolve a different tree than the lockfile. The verification below did not run `npm ci` or `npm install`.

## Servers

Backend, from the repository root, with the virtualenv active or invoked by path:

```bash
.venv/bin/python -m uvicorn backend.app.main:app --reload --port 8000
```

`pyproject.toml` declares `uvicorn[standard]>=0.29.0`. That is a bound, not an exact uvicorn pin. The API docs URL in the README is `http://localhost:8000/docs`.

Frontend dev server, from `frontend/`:

```bash
npm run dev
```

That script runs `vite`. `frontend/vite.config.ts` sets port 5173 and proxies `/api` to `http://127.0.0.1:8000`.

## Checks actually run

These checks used the existing scientific stack. They did not create a new virtualenv, reinstall Python packages, or reinstall `frontend/node_modules`.

Pytest, from `/Users/bradleyharaguchi/GridWorld-research`:

```bash
/Users/bradleyharaguchi/GridWorld/.venv/bin/pytest backend/tests -q --tb=line
```

Result: `120 passed, 2 warnings in 36.10s`. Exit code 0. The warnings were Grid2Op's missing-numba warning and Starlette's deprecation warning that `httpx` with `starlette.testclient` is deprecated in favor of `httpx2`. `httpx2` is not declared in `pyproject.toml` or `requirements.txt`.

Frontend production build, in `frontend/`:

```bash
npm run build
```

`frontend/node_modules` was already present as a symlink to `/Users/bradleyharaguchi/GridWorld/frontend/node_modules`. Node was v22.23.2 and npm was 10.9.8. Result: exit code 0. `tsc && vite build` completed with vite v6.4.5, 1608 modules transformed, built in 3.35s. Output included `dist/index.html`, `dist/assets/index-l1ocritG.css` (36.40 kB), and `dist/assets/index-B7EMdTQZ.js` (385.36 kB). `frontend/dist/` is gitignored.

Versions observed in that existing virtualenv, satisfying the bounds above and not declared as pins: grid2op 1.12.6, pandapower 3.5.6, lightsim2grid 1.3.0, fastapi 0.162.2, uvicorn 0.54.0, pydantic 2.14.3, numpy 2.4.6, pandas 2.3.3, scipy 1.18.1, pytest 9.2.0, python-dotenv 1.2.4, requests 2.34.2, httpx 0.28.1.

## Left unrun by these commands

- The sealed grid episodes in `studies/study_sealed_chronics_10_11`.
- The traffic seal in `studies/study_sealed_traffic_routes_2_3`.
- The LLM comparison. `studies/comparisons/controller_comparison_preregistration.json` stays `preregistered_not_run`. These commands do not call Ollama.
- A second Grid2Op case. The data directory still contains only `l2rpn_case14_sandbox`.

The same commands leave M1 without an independent review, leave M2 live adaptive discovery undemonstrated, leave M4 unfinished, and leave M5 without a comparison result. The Studies browser pass of commit `66934c2b824d9664ce196b1e6f9968151f23d896` was already tested before this file. This check did not repeat that browser pass.
