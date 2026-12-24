# GridWorld

> **Status: paused (December 2026).** Not being developed. Fixes are still welcome.

GridWorld tests controllers that try to keep a small simulated power grid running. Each controller faces the same scenario, and a separate evaluator records how long the grid survived, how hard the lines were loaded, and how many simulations and model calls the controller used.

It began at the SF × MIT Energy Hack. The grid is Grid2Op's IEEE 14-bus sandbox (`l2rpn_case14_sandbox`), solved with LightSim2Grid. Results are sandbox results. They say nothing about the safety of a real grid.

There are two parts:

- **Live demo**: pick a scenario and a controller, run it, step through the replay, or compare all five controllers.
- **Studies**: a read-only view of recorded experiments that search for line outages where the planner does worse than doing nothing.

## Run it

You need Python 3.10 or newer, and Node.js 18 or newer for the interface.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

The simulator needs the `l2rpn_case14_sandbox` data in Grid2Op's data folder (`~/data_grid2op` by default). Grid2Op downloads it the first time `grid2op.make("l2rpn_case14_sandbox")` runs without it.

Backend, from the repository root (API docs at http://localhost:8000/docs):

```bash
python -m uvicorn backend.app.main:app --reload --port 8000
```

Interface, in a second terminal (http://localhost:5173):

```bash
cd frontend
npm ci
npm run dev
```

## Test it

```bash
python -m pytest backend/tests
cd frontend && npm run build
```

On December 24, 2026: 128 passed, and the frontend build succeeded. There are no frontend tests and no CI.

## Controllers

| Controller | How it decides | Forecasts | Model calls |
| --- | --- | --- | --- |
| `noop` | Does nothing | No | No |
| `simple_heuristic` | A fixed rule for overloaded lines | No | No |
| `simulation_planner` | Simulates candidate actions and takes the best | Yes | No |
| `direct_llm` | Asks a model once per step | No | Yes |
| `refinement_llm` | Asks a model, simulates its choice, and lets it revise | Yes | Yes |

The two model controllers use OpenAI (`gpt-4o-mini`) when `OPENAI_API_KEY` is set, which costs money. Otherwise they use a local Ollama server (`OLLAMA_HOST`, `OLLAMA_MODEL`, default `llama3.2:latest`). If neither answers they fall back to a non-model choice, and the result is marked "Fallback". A fallback run is not a model result.

## Scenarios

Each file in `scenarios/` is one scenario. The file name is its id and the folder is its split. Held-out scenarios are for final comparison only, and the search and revision code refuses them.

| Scenario | Split | What happens |
| --- | --- | --- |
| `dev_chronic_0003_overload` | dev | Line 17 starts overloaded. Doing nothing leads to a blackout. |
| `dev_chronic_0001_congest` | dev | Heavy loading, up to 93%. |
| `heldout_chronic_0000_normal` | held out | Normal loading. Checks for needless switching. |
| `heldout_chronic_0002_corridor` | held out | Line 1 is forced out at step 4. |

A scenario can disconnect or reconnect lines at set steps. It cannot take a generator out.

## What is measured

Steps survived, blackout or not, peak and mean line loading, overloads (count and severity), actions taken, invalid actions, forecast error, simulations, model calls, tokens, time, and estimated cost. Simulations and tokens are never added together. Controllers are given different kinds of budget, so an equal forecast limit does not mean equal compute.

`python scripts/run_scientific_audit_matrix.py` runs every controller on every scenario and writes a new file in `experiments/`. The recorded runs, including the model controllers, are in `experiments/fixtures/`.

A 10-step run on December 24, 2026 gave these results for the three controllers that use no model:

| Scenario | `noop` | `simple_heuristic` | `simulation_planner` |
| --- | --- | --- | --- |
| `dev_chronic_0003_overload` | blackout at 3 | blackout at 1 | survived |
| `dev_chronic_0001_congest` | survived | survived | survived |
| `heldout_chronic_0000_normal` | survived | survived | survived |
| `heldout_chronic_0002_corridor` | survived | survived | survived |

## The studies

[studies/protocol.md](studies/protocol.md) sets the rules: the search space is written down before anything runs, and the evaluation scenarios are sealed with a hash. [studies/milestones/m1_m8_tracker.md](studies/milestones/m1_m8_tracker.md) lists what was finished.

So far the results are negative. In two searches of 20 line outages each, no outage made the planner fail where doing nothing survived.

Not done:

- No one outside the project has reviewed the studies. Where the documents say "auditor", they mean a review made as part of this project.
- The comparison of model controllers with the planner is planned but has not been run.
- Only one Grid2Op case has been tried. The traffic study is a small separate queue model, not a second power grid.
- The choice of what to test next has not been shown to beat going through the list in order.

The study documents are dated records. They mention commits, branches, and paths from the machine they were written on.

## Layout

```
backend/app/simulator/     Grid2Op wrapper and scenario loader
backend/app/controllers/   the five controllers
backend/app/evaluation/    runner, metrics, replay check
backend/app/lab/           discovery, sealed evaluation, study records
backend/app/scaffolding/   budget limits, adapters, and history tools; used only by their tests
backend/tests/             tests
frontend/                  React, TypeScript, and React Flow interface
scenarios/                 benchmark scenarios, one file each
experiments/fixtures/      recorded runs
studies/                   protocol and recorded studies
scripts/                   the benchmark matrix script
```

## License

[MIT](LICENSE)
