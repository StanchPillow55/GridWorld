# M1–M8 evidence matrix

Observed 2026-11-09 on `/Users/bradleyharaguchi/GridWorld-research`, branch `research/discovery-lab`, HEAD `52d0cc3b802dbc8504ff2314839a70e700676bf2`. This file records the worktree as it was before the Studies-chain commit. It does not add a scientific result.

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
- `studies/study_level2_section6/note.json`: `nothing_left_to_test`. Acquisition `nothing_left_to_test`, revision `no_revision`, memory `empty`, `live_adaptive_discovery` `not_demonstrated`. No experiment was run. Forecast cap stayed 5.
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

- Status: IN PROGRESS
- Latest SHA: `b779ff1a373f17d59812824f9ff6a8a0b905be4c` (ranking code `2a48abaaa9c5ebddc03415d35e46623a00b76e36`)
- Evidence: `backend/app/lab/acquisition.py`, `backend/app/lab/memory.py`, `backend/app/lab/revision.py`, `backend/tests/test_lab_section6.py`, `studies/study_level2_section6/note.json`, `studies/study_level2_section6/memory.json`, `studies/study_level2_section6/hypotheses.json`, `studies/proposals/development_space_expansion.md`
- Accomplished: posterior-variance ranking over the pre-registered chronic-1 space, append-only hypothesis records, and an empty-memory record. The operational note says every pre-registered attack already has an outcome, so nothing was run.
- Remaining: live adaptive discovery is `not_demonstrated`. Memory is empty. Unit tests are not an operational discovery. `studies/proposals/development_space_expansion.md` says it is not a pre-registration and that acquisition refuses that path.
- Next dependency: a development space registered before any run, excluding both seals, then one live trace. Not experimentally verified.
- User decision: whether to pre-register a new non-sealed development space and authorize a live run. The proposal names chronic 4 only as an unregistered candidate.

## M3 — Traffic sealed evaluation

- Status: COMPLETE
- Latest SHA: `b81d280bdf76ffb0d3a86acd4961e3c30b212884` (gate `9c0c4c95533b526ea0db3964334c85731d0a5d5c`)
- Evidence: `studies/study_sealed_traffic_routes_2_3/note.json`, `studies/study_sealed_traffic_routes_2_3/table.json`, `studies/study_sealed_traffic_routes_2_3/freeze.json`, `backend/app/lab/traffic/seal_gate.py`, `studies/traffic/sealed/manifest.json`
- Accomplished: the authorized traffic evaluation is recorded. The note hash is `78b9ccfbd2bd7d882f4728585af3f000e207b461f050053071f06804daaa5a89`. Outcome `negative_result`. Results are marked as not feeding policy.
- Remaining: none for this milestone's exit. The same commit `33bbebf21db858bfa18696a0a2d537a92d886c87` authored the discovery space and the seal. The note says `same_author_preregistered`, not blinded, and not independently administered. This is not independent validation.
- Next dependency: none.
- User decision: none. A blinded re-administration would be a new protocol and is not claimed.

## M4 — Second electrical simulation domain

- Status: BLOCKED
- Latest SHA: `808ccd2c1774480d4fe72aa941267dd54ce201b9`
- Evidence: `studies/domains/second_electrical_environment.md`, `studies/protocol.md` section 7
- Accomplished: the data directory was inspected. The only installed case is `l2rpn_case14_sandbox`. The traffic corridor is recorded as a different milestone.
- Remaining: no WCCI or ICAPS case is installed, and no second electrical experiment has been run.
- Next dependency: the missing Grid2Op case.
- User decision: provide that case, or explicitly authorize installing it. This assignment does not download a Grid2Op dataset.

## M5 — Controlled LLM versus planner comparison

- Status: BLOCKED
- Latest SHA: `52d0cc3b802dbc8504ff2314839a70e700676bf2`
- Evidence: `studies/comparisons/controller_comparison_preregistration.json`
- Accomplished: a development split is pre-registered for noop, simulation planner, direct LLM, and refinement LLM. Sealed chronics 10 and 11 and both seals are excluded. Status is `preregistered_not_run`.
- Remaining: no episode ran. No model output, resource vector, or survival number exists for this comparison. A preregistration is not the comparison.
- Next dependency: a live `llama3.2:latest` endpoint at `http://127.0.0.1:11434`.
- User decision: start that endpoint and authorize the pre-registered development run. This assignment does not call Ollama. A failed call must stay a failed arm.

## M6 — Historical study accuracy and Studies view

- Status: IN PROGRESS
- Latest SHA: `5f342a858b4d540f34514760ae8a0883b39d615c` for the study_001 wording. The chain UI is uncommitted on this worktree.
- Evidence: `studies/study_001_chronic1_planner/note.json`, `backend/app/lab/study.py`, `backend/tests/test_lab_study.py`, plus uncommitted `backend/app/lab/router.py`, `backend/tests/test_lab_router.py`, `frontend/src/components/StudyView.tsx`
- Accomplished: study_001 now says this discovery study did not execute the seal, and it points at the separate sealed study without copying those rows. The uncommitted Studies view has six stages (discovery, hypothesis, counterfactual, policy intervention, validation, scientific record) and the text "Not recorded in this study" for a missing stage.
- Observed API, before this tracker commit: `GET /api/studies` returned 200 and seven note-backed studies. Directories without `note.json` (`audit`, `comparisons`, `domains`, `proposals`, `traffic`) were absent. `GET /api/studies/study_sealed_traffic_routes_2_3` returned 500 because that note is not a `StudyNote`. `GET /api/studies/study_sealed_traffic_routes_2_3/chain` returned 200. The router does not import the seal module.
- Remaining: the chain is not committed, the traffic-note detail route still 500s, and this reconciliation has not browser-verified the three studies. Clean-environment reproduction is not shown.
- Next dependency: finish and verify that Studies chain. No new experiment.
- User decision: none for the Studies chain.

## M7 — Final scientific acceptance

- Status: NOT STARTED
- Latest SHA: none. No acceptance package is in the tree.
- Evidence: none beyond the milestone notes above.
- Accomplished: nothing assembled as a fixed-SHA acceptance package.
- Remaining: the package cannot claim autonomous discovery, real-grid safety, or independent sign-off. M1, M2, M4, and M5 are still open.
- Next dependency: those four milestones.
- User decision: none until the open milestones have a recorded disposition.

## M8 — Publication and git integration

- Status: NOT STARTED
- Latest SHA: none for a release commit. Branch head is `52d0cc3b802dbc8504ff2314839a70e700676bf2`.
- Evidence: branch tips listed in the protected-ref table. No pull request is open from this assignment.
- Accomplished: the protected tips match the expected SHAs. Nothing was pushed, merged, rebased, or reset.
- Remaining: engineering is not ready. `READY FOR USER AUTHORIZATION` does not apply.
- Next dependency: M7.
- User decision: do not push, open a PR, or merge. Publication approval is not requested.

## Checkpoint

- Complete: M3, as a same-author pre-registered traffic evaluation, not as an independent or blinded test.
- In progress: M2, M6.
- Blocked: M1 (no independent reviewer), M4 (no second Grid2Op case), M5 (model endpoint down).
- Not started: M7, M8.
- Next eligible work that does not need a user decision: finish the uncommitted M6 Studies chain, including the traffic-note list path, then browser-verify. Do not start a grid run, execute another seal, download a case, or call Ollama.
