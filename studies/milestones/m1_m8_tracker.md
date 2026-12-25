# M1–M8 evidence matrix

Aligned on 2026-11-09 on `/Users/bradleyharaguchi/GridWorld-research`, branch `research/discovery-lab`, HEAD `0cb828aa5d4dcce9478e4383c19c96d08dd75d5d`. The commit that aligns this file is the child of that SHA. This alignment updates citations only. It does not add a scientific result, and it does not change a blocked milestone to complete.

An earlier pass of this file observed HEAD `52d0cc3b802dbc8504ff2314839a70e700676bf2`, before the Studies-chain commit. M6 was updated later the same day, after Studies commit `66934c2b824d9664ce196b1e6f9968151f23d896`. Checkout commands and the earlier pytest and frontend-build checks are in `studies/reproduction.md` (`120 passed, 2 warnings in 36.10s`). The later recorded pytest result is `122 passed, 2 warnings in 33.61s`, in `studies/release/readiness.md`. That readiness file also records the Studies browser check of the six stages, including negative studies. The protected refs below were checked again and were still at these SHAs and hashes.

The controller endpoint was probed again later the same day. At 2026-11-09 21:33 -0800, `http://127.0.0.1:11434/api/tags` failed to connect, and `llama3.2:latest` was not observed. Commit `0dd199a04db25fabca807273e6c9166c06b75ba2` appends that blocker. Status stays `preregistered_not_run`. No survival number was filled in. `studies/acceptance/research_package.md` and `studies/release/readiness.md` package the record at that commit. They do not add a scientific result. The protected refs below were checked again with this package and left in place.

Protected refs checked and left in place:

| Ref or file | Observed |
| --- | --- |
| `main` | `239bac31e5b491c7c441720bb931d19bd8c9e168` |
| `staging/audit-integration` | `f9e05256965ef81a519892389fd18cab13b694e2` |
| `audit/scientific-delta` (`/Users/bradleyharaguchi/GridWorld-audit`) | `f2742ff603e566e85b87292ef81a8f5bd07c1316` |
| `/Users/bradleyharaguchi/GridWorld` | `staging/audit-integration` at the staging SHA above |
| `experiments/fixtures/benchmark_matrix_results.json` | blob `31d813b42d61a658f11057606d125fcdc2ab8817`, SHA-256 `2dd48431fe09bac030ca844edd7721c6552399607c19091b08987bf89d65bcb5` |
| `studies/sealed/manifest.json` | SHA-256 `550d5d29de1a327232fb756310fba53e77a1b655194ea49485edecc0de027a60` |
| `studies/traffic/sealed/manifest.json` | SHA-256 `78b9ccfbd2bd7d882f4728585af3f000e207b461f050053071f06804daaa5a89` |

`studies/audit/independent_review_handoff.md` still says the traffic seal is unexecuted. That sentence is older than `b81d280bdf76ffb0d3a86acd4961e3c30b212884`. The traffic note below is the later record.

## Scientific findings in recorded notes

- `studies/study_001_chronic1_planner/note.json`: `discovery_closed`, `negative_result`. The discovery study did not execute sealed chronics 10 and 11. No attack met the strict `non_trivial_failure` rule. Direct LLM was not a matched arm. The sealed rows live only in `studies/study_sealed_chronics_10_11`.
- `studies/study_sealed_chronics_10_11/note.json`: `validation_closed`, `negative_result`. The authorized grid seal ran through `ExperimentRunner`. The default path still refuses.
- `studies/study_level2_section6/note.json`: `nothing_left_to_test`. Acquisition `nothing_left_to_test`, revision `no_revision`, memory `empty`, `live_adaptive_discovery` `not_demonstrated`. No experiment was run. Forecast cap stayed 5. That note was not edited by the chronic-4 trace.
- `studies/study_level2_chronic4/note.json`: `negative_result` on the registered 20-line chronic-4 development space. Nineteen lines are `planner_survived` and line 18 is `outage_sufficient`. `non_trivial_failure` count is 0. The target event was not observed in this registered space. Memory `empty`. The original chronic-1 live discovery remains `not_demonstrated`. This is not independent validation, and completing the registered lines does not separate adaptive ranking from deterministic enumeration.
- `studies/study_sealed_traffic_routes_2_3/note.json`: `validation_closed`, `negative_result`, `administration` `same_author_preregistered`, `blinded` false, `independently_administered` false, `feeds_policy_selection` false. Not independent validation.
- `studies/domains/second_electrical_environment.md`: only `l2rpn_case14_sandbox` is installed. No second Grid2Op case was run.
- `studies/comparisons/controller_comparison_preregistration.json`: `preregistered_not_run`. The endpoint `http://127.0.0.1:11434` did not answer on the earlier probe, and the 21:33 -0800 probe of `/api/tags` failed to connect. No survival number was filled in.

The Level 1 file `studies/audit/level1_orchestrator_review.md` is an internal same-line review with verdict ACCEPT WITH GAPS. It is not independent validation and it is not an additional experiment.

## M1 — Independent Level 1 scientific audit

- Status: BLOCKED
- Latest SHA: `5b655f1c62c733742b2b585df81e80069883f253` (review target `4583b7a0c558de2c47b3c151097d5eb57c8ca2c4`)
- Evidence: `studies/audit/independent_review_handoff.md`, `studies/audit/level1_orchestrator_review.md`
- Accomplished: the read-only packet pins `4583b7a0c558de2c47b3c151097d5eb57c8ca2c4` and states that the orchestrator note was written on the same research line that built the laboratory.
- Remaining: a reviewer who did not implement the evaluated work has not issued a verdict. This worktree must not self-certify.
- Next dependency: that review, at the pinned SHA, in a detached worktree.
- User decision: appoint a reviewer who did not implement `research/discovery-lab` and have them review detached `4583b7a0c558de2c47b3c151097d5eb57c8ca2c4`.

## M2 — Protocol section 6 Level 2 experimenter

- Status: EXPERIMENTALLY VERIFIED only for the registered 20-line chronic-4 development space. This is not independent verification, and the lab is not autonomous.
- Latest SHA: lines 0 and 1 remain trace `56e86d1c347d20d3466bbbbba9d227cd55925b3e`. Registration `ae41bc5e448f9a87480c2bfc19bb61250e3a4333`. Ranking code remains `2a48abaaa9c5ebddc03415d35e46623a00b76e36`. The runner code was not changed. The note's `git_commit` stays the registration SHA. The 20-line completion is the commit that updates this section.
- Evidence: `studies/development/discovery_space.json`, `studies/study_level2_chronic4/search.json`, `studies/study_level2_chronic4/hypotheses.json`, `studies/study_level2_chronic4/memory.json`, `studies/study_level2_chronic4/note.json`, `studies/study_level2_chronic4/acquisition_comparison.json`, `studies/study_level2_chronic4/full_space.json`, `backend/tests/test_lab_development_trace.py`, `backend/tests/test_lab_acquisition_comparison.py`, `backend/app/lab/acquisition.py`, `backend/app/lab/acquisition_comparison.py`
- Accomplished: the chronic-4 space was registered before any episode. It was not chosen from sealed outcomes. Lines 0 and 1 ran first through `ExperimentRunner` with `simulation_planner` and `noop`, horizon 10, seed 42, forecast cap 5. Both are `planner_survived`, with planner steps 10 and noop steps 10. The second selection, line 1, differed from a fresh Beta(1, 1) tie-break, which still selects line 0 when this study's rows are removed. `studies/study_level2_chronic4/acquisition_comparison.json` remains the point-in-time record that the next line after those two episodes was line 2. It was not rewritten. Lines 2 through 19 were then run in that registered order through the same `run_discovery` path, catalog cap 8, and the same per-decision forecast cap of 5. Every untested line shared one Beta(1, 1) posterior variance, so the lowest-line tie-break walked the remaining lines in id order. That does not separate adaptive ranking from deterministic enumeration. The acquisition function was not changed. Nineteen lines are `planner_survived`. Line 18 is `outage_sufficient`, with planner steps 2 and noop steps 2. Lines 8 and 9 are `planner_survived` with planner steps 10 and noop steps 4. No row is `non_trivial_failure` and no row is `error`. Outcome `negative_result`. Memory stored nothing. No heuristic was promoted from `planner_survived` rows. Forecasts, model calls, tokens, and wall time stay separate: forecasts 860, model calls 0, tokens 0, wall time 1383.99 ms. They are not summed across categories. Replay calls are not in that vector. The forecast cap stayed 5.
- Remaining: sample efficiency is the observed count of `non_trivial_failure` over 20 registered lines: 0. The target event was not observed in this registered space. This still does not separate adaptive ranking from deterministic enumeration. The original chronic-1 live_adaptive_discovery remains `not_demonstrated`. `studies/study_level2_section6/note.json` still says `nothing_left_to_test` and `live_adaptive_discovery` `not_demonstrated`. This record is not live adaptive discovery over the whole space. This is not independent validation, and the lab is not autonomous. Later note `studies/acceptance/acquisition_comparison_note.md` records commit `efb24017479d13926d879a5f7488e696ebfab171` as a post-hoc comparison after the acceptance package and does not close M1, M4, M5, or publication. Later note `studies/acceptance/chronic4_full_space_note.md` records that commit `b0f1eba2b3e3e84dcd682507bbfda4139e075de0` finished the registered 20-line chronic-4 space, that `non_trivial_failure` was 0, that line 18 was `outage_sufficient`, that memory stayed empty, and that this does not close M1, M4, M5, or publication and does not show adaptive selection diverging from deterministic enumeration.
- Next dependency: none for this registered space. A claim that adaptive ranking differs from enumeration would be a different protocol.
- User decision: none for this record.

## M3 — Traffic sealed evaluation

- Status: COMPLETE
- Latest SHA: `b81d280bdf76ffb0d3a86acd4961e3c30b212884` (gate `9c0c4c95533b526ea0db3964334c85731d0a5d5c`)
- Evidence: `studies/study_sealed_traffic_routes_2_3/note.json`, `studies/study_sealed_traffic_routes_2_3/table.json`, `studies/study_sealed_traffic_routes_2_3/freeze.json`, `backend/app/lab/traffic/seal_gate.py`, `studies/traffic/sealed/manifest.json`
- Accomplished: the authorized traffic evaluation is recorded. The note hash is `78b9ccfbd2bd7d882f4728585af3f000e207b461f050053071f06804daaa5a89`. Outcome `negative_result`. Results are marked as not feeding policy.
- Remaining: none for this milestone's exit. The same commit `33bbebf21db858bfa18696a0a2d537a92d886c87` authored the discovery space and the seal. The note says `same_author_preregistered`, not blinded, and not independently administered. This is not independent validation. `studies/reproduction.md` leaves this seal unrun.
- Next dependency: none.
- User decision: none. A blinded re-administration would be a new protocol and is not claimed.

## M4 — Second electrical simulation domain

- Status: BLOCKED
- Latest SHA: `808ccd2c1774480d4fe72aa941267dd54ce201b9`
- Evidence: `studies/domains/second_electrical_environment.md`, `studies/protocol.md` section 7
- Accomplished: the data directory was inspected. The only installed case is `l2rpn_case14_sandbox`. The traffic corridor is recorded as a different milestone.
- Remaining: no WCCI or ICAPS case is installed, and no second electrical experiment has been run. `studies/reproduction.md` does not install or run a second case.
- Next dependency: the missing Grid2Op case.
- User decision: provide that case, or explicitly authorize installing it. This assignment does not download a Grid2Op dataset.

## M5 — Controlled LLM versus planner comparison

- Status: BLOCKED
- Latest SHA: `0dd199a04db25fabca807273e6c9166c06b75ba2` (pre-registration `52d0cc3b802dbc8504ff2314839a70e700676bf2`)
- Evidence: `studies/comparisons/controller_comparison_preregistration.json`
- Accomplished: a development split is pre-registered for noop, simulation planner, direct LLM, and refinement LLM. Sealed chronics 10 and 11 and both seals are excluded. Status is `preregistered_not_run`. On 2026-11-09 at 21:33 -0800, a 3-second probe of `http://127.0.0.1:11434/api/tags` failed to connect. `llama3.2:latest` was not observed. The blocker line is in `blocker_log`. No episode ran.
- Remaining: no model output, resource vector, or survival number exists for this comparison. A preregistration is not the comparison. `studies/reproduction.md` does not run this comparison. There is no `studies/study_controller_comparison_dev_chronic_0003/` directory.
- Next dependency: a live `llama3.2:latest` endpoint at `http://127.0.0.1:11434`.
- User decision: start that endpoint and authorize the pre-registered development run. A failed call must stay a failed arm. No survival number was filled in.

## M6 — Historical study accuracy and Studies view

- Status: COMPLETE
- Latest SHA: `66934c2b824d9664ce196b1e6f9968151f23d896` for the Studies chain. study_001 wording remains `5f342a858b4d540f34514760ae8a0883b39d615c`. Reproduction commands and checks are in `studies/reproduction.md`.
- Evidence: `studies/study_001_chronic1_planner/note.json`, `backend/app/lab/study.py`, `backend/tests/test_lab_study.py`, `backend/app/lab/router.py`, `backend/tests/test_lab_router.py`, `frontend/src/components/StudyView.tsx`, `studies/reproduction.md`
- Accomplished: study_001 says this discovery study did not execute sealed chronics 10 and 11, and it points at `studies/study_sealed_chronics_10_11` without copying those rows. Commit `66934c2` records six stages (discovery, hypothesis, counterfactual, policy intervention, validation, scientific record) and the Studies view says "Not recorded in this study" when a stage is missing. The list route omits directories without `note.json`. A traffic-shaped note is listed, and its detail route returns 200 in `backend/tests/test_lab_router.py`. The router does not import the seal module. The Studies browser check of those six stages, including negative studies, is recorded in `studies/release/readiness.md`. This alignment did not repeat that browser check.
- Checks recorded in `studies/reproduction.md`, from this worktree, using the existing `/Users/bradleyharaguchi/GridWorld/.venv` and the existing `frontend/node_modules` symlink, without a from-scratch reinstall: pytest reported `120 passed, 2 warnings in 36.10s` (exit 0). `npm run build` in `frontend/` completed (exit 0; `tsc && vite build`, vite v6.4.5, 3.35s). The later recorded run in `studies/release/readiness.md` is pytest `122 passed, 2 warnings in 33.61s` (exit 0) and a frontend production build in 1.97s. This alignment did not re-run them.
- Remaining: none for this milestone's exit. Those commands leave the sealed grid episodes, the traffic seal, the LLM comparison, and a second Grid2Op case unrun.
- Next dependency: none.
- User decision: none for the Studies chain or this reproduction record.

## M7 — Final scientific acceptance

- Status: COMPLETE only as a package of recorded evidence with the gaps named, not as scientific closure
- Latest SHA: evidence HEAD `0dd199a04db25fabca807273e6c9166c06b75ba2`. The package file is added in the child of that commit.
- Evidence: `studies/acceptance/research_package.md`
- Accomplished: the package pins M1 to `4583b7a0c558de2c47b3c151097d5eb57c8ca2c4` and leaves independent sign-off BLOCKED. It records the chronic-4 two-episode negative trace at `56e86d1c347d20d3466bbbbba9d227cd55925b3e` and chronic-1 `not_demonstrated`. It records the same-author traffic seal. It records that only `l2rpn_case14_sandbox` is installed. It records M5 as preregistered and not run. It cites the pytest and frontend-build results in `studies/reproduction.md`. It lists the seal and fixture hashes and the negative results.
- Remaining: the gaps stay named. M1 has no independent reviewer. M4 has no second Grid2Op case. M5 has no comparison result and no survival number. M2 records the registered 20-line chronic-4 development space and is still not independently verified. The chronic-1 live discovery remains `not_demonstrated`. This package is not autonomous discovery over the whole space and not real-grid safety. It is not independent sign-off.
- Next dependency: none for the package. Closing a named gap is a different protocol.
- User decision: none for assembling the package. Publishing it is M8.

## M8 — Publication and git integration

- Status: READY FOR USER AUTHORIZATION
- Latest SHA: `0cb828aa5d4dcce9478e4383c19c96d08dd75d5d`. `studies/release/readiness.md` is aligned in the child of that SHA. No push has been made.
- Evidence: `studies/release/readiness.md`. Branch tips remain the protected-ref table. Regression commands are the ones already documented in `studies/reproduction.md`.
- Accomplished: ancestry is recorded. `main` is an ancestor. `staging/audit-integration` is not. The audit worktree is still at `f2742ff603e566e85b87292ef81a8f5bd07c1316`. The readiness note separates the Live demo workspace from the lab record. Nothing was pushed, merged, rebased, or reset. No pull request was opened.
- Remaining: the user has not authorized publication. `READY FOR USER AUTHORIZATION` is not a push.
- Next dependency: the user's decision.
- User decision: authorize a push, pull request, or merge, or leave the branch local. This assignment does not push.

## Checkpoint

- Complete: M3, as a same-author pre-registered traffic evaluation, not as an independent or blinded test. M6, with the Studies chain at `66934c2b824d9664ce196b1e6f9968151f23d896`. The Studies browser check of the six stages, including negative studies, is in `studies/release/readiness.md`. `studies/reproduction.md` records 120 pytest passes. The later recorded pytest result is `122 passed, 2 warnings in 33.61s`. M7, only as a package of recorded evidence with the gaps named, not as scientific closure. The package is `studies/acceptance/research_package.md`, assembled from `0dd199a04db25fabca807273e6c9166c06b75ba2`. The later comparison note is `studies/acceptance/acquisition_comparison_note.md`.
- Experimentally verified only for the registered 20-line chronic-4 development space: M2. Lines 0 and 1 remain `56e86d1c347d20d3466bbbbba9d227cd55925b3e`. Nineteen lines are `planner_survived`, line 18 is `outage_sufficient`, and `non_trivial_failure` count is 0. The original chronic-1 live discovery remains not_demonstrated. Memory is empty. Outcome `negative_result`. This is not independent verification, and the lab is not autonomous. The result does not separate adaptive ranking from deterministic enumeration.
- Blocked: M1 (no independent reviewer; handoff stays pinned to `4583b7a0c558de2c47b3c151097d5eb57c8ca2c4`), M4 (only `l2rpn_case14_sandbox` is installed), M5 (model endpoint down; status `preregistered_not_run`; no survival number).
- Ready for user authorization: M8. `studies/release/readiness.md` says READY FOR USER AUTHORIZATION, cites HEAD `0cb828aa5d4dcce9478e4383c19c96d08dd75d5d`, and records pytest `122 passed, 2 warnings in 33.61s`. Nothing was pushed.
- `studies/reproduction.md` does not independently verify M1, demonstrate the chronic-1 live adaptive discovery, finish M4, or record an M5 result. The chronic-4 trace is a separate record and is not a reproduction-file result. Simulator results are not real-grid safety.
- Next eligible work that does not need a user decision: none from this package. Do not start a grid run, execute another seal, download a case, or fill in a survival number.
