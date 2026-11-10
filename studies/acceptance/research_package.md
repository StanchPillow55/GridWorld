# Research acceptance package

Assembled on 2026-11-09 from `/Users/bradleyharaguchi/GridWorld-research`, branch `research/discovery-lab`, at `0dd199a04db25fabca807273e6c9166c06b75ba2`. That commit is the blocker note on the controller comparison. Its parent is `56e86d1c347d20d3466bbbbba9d227cd55925b3e`. This file is a fixed-SHA package of what is recorded at that parent-plus-blocker. It names the gaps. It is not scientific closure.

This package is not autonomous discovery over the whole space. It is not real-grid safety. Simulator rows are sandbox results on the installed case and, where recorded, on the traffic corridor.

## Milestone record

| Milestone | Status in this package | SHA this package cites |
| --- | --- | --- |
| M1 Independent Level 1 sign-off | BLOCKED | Handoff pins `4583b7a0c558de2c47b3c151097d5eb57c8ca2c4`. Handoff commit `5b655f1c62c733742b2b585df81e80069883f253`. |
| M2 Level 2 experimenter | Two-episode chronic-4 development trace only | Trace `56e86d1c347d20d3466bbbbba9d227cd55925b3e`. Registration `ae41bc5e448f9a87480c2bfc19bb61250e3a4333`. |
| M3 Traffic sealed evaluation | Same-author record, not independent | `b81d280bdf76ffb0d3a86acd4961e3c30b212884` (gate `9c0c4c95533b526ea0db3964334c85731d0a5d5c`) |
| M4 Second electrical domain | BLOCKED | `808ccd2c1774480d4fe72aa941267dd54ce201b9` |
| M5 Controller comparison | Preregistered and not run | Pre-registration `52d0cc3b802dbc8504ff2314839a70e700676bf2`. Blocker `0dd199a04db25fabca807273e6c9166c06b75ba2`. |
| M6 Studies view and reproduction | Recorded checks | Studies chain `66934c2b824d9664ce196b1e6f9968151f23d896`. Reproduction file `20e3765b732c4325529e60e27b0965555ac0b44b`. |
| M7 This package | Package of recorded evidence, with the gaps below | Evidence HEAD `0dd199a04db25fabca807273e6c9166c06b75ba2` |
| M8 Publication | Not published. See `studies/release/readiness.md`. | No release commit before this package. |

## M1 — handoff pinned, independent sign-off blocked

`studies/audit/independent_review_handoff.md` pins the read-only review target `4583b7a0c558de2c47b3c151097d5eb57c8ca2c4` (`docs(lab): record the orchestrator review of Level 1`). The handoff commit is `5b655f1c62c733742b2b585df81e80069883f253`. The orchestrator note at that target was written on the same research line that built the laboratory. Its verdict, ACCEPT WITH GAPS, is an internal review. Independent sign-off is absent. This package does not self-certify M1.

## M2 — chronic-4 two-episode negative trace, chronic-1 not demonstrated

`studies/study_level2_chronic4/note.json` records `outcome` `negative_result` for the two-episode development trace. The trace commit is `56e86d1c347d20d3466bbbbba9d227cd55925b3e`. The note's `git_commit` is the registration SHA `ae41bc5e448f9a87480c2bfc19bb61250e3a4333`, because the runner code was not changed before the episodes. The pool was `studies/development/discovery_space.json` only. Both rows are `planner_survived` (line 0, then line 1), with planner steps 10 and noop steps 10. Memory is `empty`. Lines 2 through 19 were not run.

The original chronic-1 live discovery remains `not_demonstrated`. `studies/study_level2_section6/note.json` still says `nothing_left_to_test` and `live_adaptive_discovery` `not_demonstrated`. That note was not edited by the chronic-4 trace. Two episodes are not a claim of sample efficiency. This trace is not autonomous discovery over the whole space. It is not independent validation.

## M3 — same-author traffic seal

`studies/study_sealed_traffic_routes_2_3/note.json` records `validation_closed`, `negative_result`, `administration` `same_author_preregistered`, `blinded` false, `independently_administered` false, and `feeds_policy_selection` false. The note hash is `78b9ccfbd2bd7d882f4728585af3f000e207b461f050053071f06804daaa5a89`. The record commit is `b81d280bdf76ffb0d3a86acd4961e3c30b212884`. The gate commit is `9c0c4c95533b526ea0db3964334c85731d0a5d5c`. The same commit `33bbebf21db858bfa18696a0a2d537a92d886c87` authored the discovery space and the seal. This is a same-author pre-registered evaluation. It is not independent validation.

The sentence in `studies/audit/independent_review_handoff.md` that calls the traffic seal unexecuted is older than `b81d280bdf76ffb0d3a86acd4961e3c30b212884`. The traffic note is the later record. This package does not edit that handoff.

## M4 — one installed Grid2Op case

`studies/domains/second_electrical_environment.md`, recorded at `808ccd2c1774480d4fe72aa941267dd54ce201b9`, says the data directory was inspected on 2026-11-09 and the only installed case is `l2rpn_case14_sandbox`. No WCCI or ICAPS case was installed, and no second electrical experiment was run. A second chronic of the same case is not a second domain. This package does not download a Grid2Op case.

## M5 — preregistered and not run

`studies/comparisons/controller_comparison_preregistration.json` keeps `status` `preregistered_not_run`. The pre-registration commit is `52d0cc3b802dbc8504ff2314839a70e700676bf2`. The scenario is `dev_chronic_0003_overload`, chronic 3, seed 42, `max_steps` 10, `catalog_cap` 8, and no disturbances. The arms are noop (forecast 0), simulation_planner (forecast 5), direct_llm (forecast 0, `llama3.2:latest`), and refinement_llm (forecast 5, `max_proposals_per_step` 3, `llama3.2:latest`). Forecasts, model calls, tokens, and wall time stay four separate fields. An equal forecast cap is not equal total compute. `dev_chronic_0003_overload` was visible while the planner was written. The pre-registration is a development scenario, not a sealed generalization test.

On 2026-11-09 at 21:33 -0800 a probe of `http://127.0.0.1:11434/api/tags` with a 3-second timeout failed to connect. `llama3.2:latest` was not observed. Commit `0dd199a04db25fabca807273e6c9166c06b75ba2` appends that line in `blocker_log`. No controller episode was run. No survival number was filled in. No failed model call was replaced with a scripted action, because no model call was made. There is no `studies/study_controller_comparison_dev_chronic_0003/` directory.

## M6 — reproduction file and the checks it records

`studies/reproduction.md` was added in `20e3765b732c4325529e60e27b0965555ac0b44b` and records checks from this worktree at Studies commit `66934c2b824d9664ce196b1e6f9968151f23d896`.

Pytest, using `/Users/bradleyharaguchi/GridWorld/.venv/bin/pytest backend/tests -q --tb=line`: `120 passed, 2 warnings in 36.10s`, exit 0.

Frontend production build, `npm run build` in `frontend/`: exit 0. `tsc && vite build`, vite v6.4.5, built in 3.35s. `frontend/node_modules` was the existing symlink. `frontend/dist/` is gitignored.

Those commands leave the sealed grid episodes, the traffic seal, the LLM comparison, and a second Grid2Op case unrun. The Studies browser pass of `66934c2b824d9664ce196b1e6f9968151f23d896` was already tested before that file. This package does not repeat it. study_001 wording remains `5f342a858b4d540f34514760ae8a0883b39d615c`: that discovery study did not execute sealed chronics 10 and 11, and it points at `studies/study_sealed_chronics_10_11` without copying those rows.

## Seals and the benchmark fixture

Checked at `0dd199a04db25fabca807273e6c9166c06b75ba2` and left unchanged.

| File | Git blob | SHA-256 |
| --- | --- | --- |
| `studies/sealed/manifest.json` | `4920146ff45e602f72181302f7a692fe484ca097` | `550d5d29de1a327232fb756310fba53e77a1b655194ea49485edecc0de027a60` |
| `studies/traffic/sealed/manifest.json` | `b4d70163457622c03f2ca3205dc06e5d61505f93` | `78b9ccfbd2bd7d882f4728585af3f000e207b461f050053071f06804daaa5a89` |
| `experiments/fixtures/benchmark_matrix_results.json` | `31d813b42d61a658f11057606d125fcdc2ab8817` | `2dd48431fe09bac030ca844edd7721c6552399607c19091b08987bf89d65bcb5` |

## Negative results on disk

- `studies/study_001_chronic1_planner/note.json`: `discovery_closed`, `negative_result`. No attack met `non_trivial_failure`. This discovery study did not execute sealed chronics 10 and 11.
- `studies/study_sealed_chronics_10_11/note.json`: `validation_closed`, `negative_result`. The authorized grid seal ran through `ExperimentRunner`. The default path still refuses.
- `studies/study_level2_section6/note.json`: `nothing_left_to_test`. Acquisition `nothing_left_to_test`, revision `no_revision`, memory `empty`, `live_adaptive_discovery` `not_demonstrated`. No experiment was run.
- `studies/study_level2_chronic4/note.json`: `negative_result` on the two-episode chronic-4 development trace. Memory `empty`.
- `studies/study_sealed_traffic_routes_2_3/note.json`: `validation_closed`, `negative_result`, same-author administration.

## What this package does not say

Independent Level 1 sign-off is not recorded. The chronic-4 trace is two development episodes, and the chronic-1 live discovery remains `not_demonstrated`. The traffic seal is same-author. A second Grid2Op case is not installed. The controller comparison is preregistered and not run, and no survival number exists for it. This package is not autonomous discovery over the whole space and not real-grid safety.
