# M1–M8 evidence matrix

Observed 2026-11-09 on `/Users/bradleyharaguchi/GridWorld-research`, branch `research/discovery-lab`, HEAD `52d0cc3b802dbc8504ff2314839a70e700676bf2`. This file records the worktree as it was before the Studies-chain commit. It does not add a scientific result.

M6 was updated later the same day, after Studies commit `66934c2b824d9664ce196b1e6f9968151f23d896`. Checkout commands and the pytest and frontend-build checks are in `studies/reproduction.md`. The protected refs below were checked again and were still at these SHAs and hashes. This update does not add a scientific result.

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
- `studies/study_level2_chronic4/note.json`: `negative_result` on the two-step chronic-4 development trace. Memory `empty`. The original chronic-1 live discovery remains `not_demonstrated`. This is not independent validation, and two episodes are not a claim of sample efficiency or of autonomous discovery over the whole space.
- `studies/study_sealed_traffic_routes_2_3/note.json`: `validation_closed`, `negative_result`, `administration` `same_author_preregistered`, `blinded` false, `independently_administered` false, `feeds_policy_selection` false. Not independent validation.
- `studies/domains/second_electrical_environment.md`: only `l2rpn_case14_sandbox` is installed. No second Grid2Op case was run.
- `studies/comparisons/controller_comparison_preregistration.json`: `preregistered_not_run`. The endpoint `http://127.0.0.1:11434` did not answer. No survival number was filled in.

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

- Status: EXPERIMENTALLY VERIFIED only for the two-step chronic-4 development trace
- Latest SHA: registration `ae41bc5e448f9a87480c2bfc19bb61250e3a4333`. Ranking code remains `2a48abaaa9c5ebddc03415d35e46623a00b76e36`. The runner code was not changed before the episodes. The trace commit records the two episodes.
- Evidence: `studies/development/discovery_space.json`, `studies/study_level2_chronic4/search.json`, `studies/study_level2_chronic4/hypotheses.json`, `studies/study_level2_chronic4/memory.json`, `studies/study_level2_chronic4/note.json`, `backend/tests/test_lab_development_trace.py`, `backend/app/lab/acquisition.py`
- Accomplished: the chronic-4 space was registered before any episode. It was not chosen from sealed outcomes. Two physical episodes then ran through `ExperimentRunner` with `simulation_planner` and `noop`, horizon 10, seed 42, forecast cap 5. The pool was `studies/development/discovery_space.json` only. Beta(1, 1) posterior variance, tie-break lowest line id, selected line 0 and then line 1. Both rows are `planner_survived`, with planner steps 10 and noop steps 10. Neither row is `non_trivial_failure`. Both hypotheses are negative, and no cause was inferred. Memory stored nothing. Outcome `negative_result`. The second selection, line 1, differed from a fresh Beta(1, 1) tie-break, which still selects line 0 when this study's rows are removed.
- Remaining: the original chronic-1 live discovery remains `not_demonstrated`. `studies/study_level2_section6/note.json` still says `nothing_left_to_test` and `live_adaptive_discovery` `not_demonstrated`. Lines 2 through 19 were not run. Two episodes are not a claim of sample efficiency or of autonomous discovery over the whole space. This is not independent validation.
- Next dependency: none for this two-step trace. A claim over the rest of the development space would be a different protocol.
- User decision: none for this trace.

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
- Latest SHA: `52d0cc3b802dbc8504ff2314839a70e700676bf2`
- Evidence: `studies/comparisons/controller_comparison_preregistration.json`
- Accomplished: a development split is pre-registered for noop, simulation planner, direct LLM, and refinement LLM. Sealed chronics 10 and 11 and both seals are excluded. Status is `preregistered_not_run`.
- Remaining: no episode ran. No model output, resource vector, or survival number exists for this comparison. A preregistration is not the comparison. `studies/reproduction.md` does not run this comparison.
- Next dependency: a live `llama3.2:latest` endpoint at `http://127.0.0.1:11434`.
- User decision: start that endpoint and authorize the pre-registered development run. This assignment does not call Ollama. A failed call must stay a failed arm.

## M6 — Historical study accuracy and Studies view

- Status: COMPLETE
- Latest SHA: `66934c2b824d9664ce196b1e6f9968151f23d896` for the Studies chain. study_001 wording remains `5f342a858b4d540f34514760ae8a0883b39d615c`. Reproduction commands and checks are in `studies/reproduction.md`.
- Evidence: `studies/study_001_chronic1_planner/note.json`, `backend/app/lab/study.py`, `backend/tests/test_lab_study.py`, `backend/app/lab/router.py`, `backend/tests/test_lab_router.py`, `frontend/src/components/StudyView.tsx`, `studies/reproduction.md`
- Accomplished: study_001 says this discovery study did not execute sealed chronics 10 and 11, and it points at `studies/study_sealed_chronics_10_11` without copying those rows. Commit `66934c2` records six stages (discovery, hypothesis, counterfactual, policy intervention, validation, scientific record) and the Studies view says "Not recorded in this study" when a stage is missing. The list route omits directories without `note.json`. A traffic-shaped note is listed, and its detail route returns 200 in `backend/tests/test_lab_router.py`. The router does not import the seal module. The Studies browser pass is already TESTED. This update did not repeat that browser pass.
- Checks on 2026-11-09, from this worktree, using the existing `/Users/bradleyharaguchi/GridWorld/.venv` and the existing `frontend/node_modules` symlink, without a from-scratch reinstall: pytest reported `120 passed, 2 warnings in 36.10s` (exit 0). `npm run build` in `frontend/` completed (exit 0; `tsc && vite build`, vite v6.4.5, 3.35s). Both checks are recorded in `studies/reproduction.md`.
- Remaining: none for this milestone's exit. Those commands leave the sealed grid episodes, the traffic seal, the LLM comparison, and a second Grid2Op case unrun.
- Next dependency: none.
- User decision: none for the Studies chain or this reproduction record.

## M7 — Final scientific acceptance

- Status: NOT STARTED
- Latest SHA: none. No acceptance package is in the tree.
- Evidence: none beyond the milestone notes above.
- Accomplished: nothing assembled as a fixed-SHA acceptance package.
- Remaining: the package cannot claim autonomous discovery, real-grid safety, or independent sign-off. M1, M4, and M5 are still open. M2 is experimentally verified only for a two-step chronic-4 development trace. The chronic-1 live discovery remains not_demonstrated, and that trace is not autonomous discovery over the whole space.
- Next dependency: those four milestones.
- User decision: none until the open milestones have a recorded disposition.

## M8 — Publication and git integration

- Status: NOT STARTED
- Latest SHA: none for a release commit. Branch head at the earlier matrix observation was `52d0cc3b802dbc8504ff2314839a70e700676bf2`. Later reproduction commands are in `studies/reproduction.md`.
- Evidence: branch tips listed in the protected-ref table. No pull request is open from this assignment.
- Accomplished: the protected tips match the expected SHAs. Nothing was pushed, merged, rebased, or reset.
- Remaining: engineering is not ready. `READY FOR USER AUTHORIZATION` does not apply.
- Next dependency: M7.
- User decision: do not push, open a PR, or merge. Publication approval is not requested.

## Checkpoint

- Complete: M3, as a same-author pre-registered traffic evaluation, not as an independent or blinded test. M6, with the Studies chain at `66934c2b824d9664ce196b1e6f9968151f23d896` (browser pass already TESTED) and the checks in `studies/reproduction.md` (120 pytest passes, frontend production build exit 0).
- Experimentally verified only for a two-step chronic-4 development trace: M2. The original chronic-1 live discovery remains not_demonstrated. Memory on that trace is empty. Outcome `negative_result`.
- Blocked: M1 (no independent reviewer), M4 (no second Grid2Op case), M5 (model endpoint down).
- Not started: M7, M8.
- `studies/reproduction.md` does not independently verify M1, demonstrate the chronic-1 live adaptive discovery, finish M4, or record an M5 result. The chronic-4 trace is a separate record and is not a reproduction-file result.
- Next eligible work that does not need a user decision: none from this reproduction pass. Do not start a grid run, execute another seal, download a case, or call Ollama.
