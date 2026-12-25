# Release readiness

Status: READY FOR USER AUTHORIZATION.

Aligned on 2026-11-09 against `research/discovery-lab` at `08048680273debc3e31fc50ff0c2d9d807e99201`. The commit that aligns this file is the child of that SHA. Nothing in this file was pushed, merged, or opened as a pull request. Authorization is a user decision. This status does not publish the branch. This alignment does not claim autonomous discovery, independent sign-off, or real-grid safety. It does not change a blocked milestone to complete.

`studies/acceptance/research_package.md` remains the point-in-time package against `0dd199a04db25fabca807273e6c9166c06b75ba2`. `studies/acceptance/acquisition_comparison_note.md` covers `efb24017479d13926d879a5f7488e696ebfab171`. This alignment does not rewrite that package.

`CURSOR_MIGRATION_HANDOFF.md` and `frontend/node_modules` are untracked in the worktree. They are not part of this readiness record.

## Branch ancestry

| Ref | SHA | Relationship to this branch |
| --- | --- | --- |
| `research/discovery-lab` evidence HEAD | `08048680273debc3e31fc50ff0c2d9d807e99201` | This alignment is written against this SHA. The commit that aligns this file is its child. 42 commits after `main`. |
| `main` | `239bac31e5b491c7c441720bb931d19bd8c9e168` | Ancestor. Subject `feat(evals): verify GW-001 through GW-013 with 20-run benchmark matrix and fresh replay validation`. Not moved. |
| `staging/audit-integration` | `f9e05256965ef81a519892389fd18cab13b694e2` | Not an ancestor. Merge-base with this branch is `52b0b8f9dd7f650b5bd4ece74119b8c6f7be2c16`. Not moved. The checkout at `/Users/bradleyharaguchi/GridWorld` is this ref. |
| `audit/scientific-delta` | `f2742ff603e566e85b87292ef81a8f5bd07c1316` | Ancestor of this branch. The worktree `/Users/bradleyharaguchi/GridWorld-audit` is still checked out at this SHA and was not moved. |

`staging/audit-integration` has two commits that are not on `research/discovery-lab`: `f9e05256965ef81a519892389fd18cab13b694e2` and `7f8fcafaac8853f6c3c21662f8e0c545d6a75259` (`fix(budgeting): actively enforce simulation and model call budget limits in BudgetEnforcedControllerWrapper.act`). This branch carries the laboratory commits from `c3d406e` (`feat(lab-r0): establish discovery protocol, pre-registered search space, and sealed manifest with SHA-256 seal enforcement`) through `08048680273debc3e31fc50ff0c2d9d807e99201`. That range includes the controller-comparison blocker `0dd199a04db25fabca807273e6c9166c06b75ba2`, the regression refresh written against `95ea8ad95602348624cb9367a2de70c5ee4e74cb`, the finished 20-line chronic-4 development space at `b0f1eba2b3e3e84dcd682507bbfda4139e075de0`, and the note at `08048680273debc3e31fc50ff0c2d9d807e99201`. Those laboratory commits are not on `staging/audit-integration`.

This alignment re-checked `main`, `staging/audit-integration`, the audit worktree, and both seal files. The three SHAs in the table are unchanged. The grid seal digest is `550d5d29de1a327232fb756310fba53e77a1b655194ea49485edecc0de027a60`. The traffic seal digest is `78b9ccfbd2bd7d882f4728585af3f000e207b461f050053071f06804daaa5a89`. Both match the recorded `.sha256` files. Neither seal was executed or rewritten.

## What would belong in a demo versus the lab

The frontend has two workspaces. Live demo is the interactive surface: topology, scenario selection, a run against the local simulator, and timeline replay. Studies is a read-only browser of committed notes. When a stage is missing, that view says "Not recorded in this study."

A demo may show the Live demo workspace on `l2rpn_case14_sandbox`, and it may open the Studies workspace on notes that are already committed. A demo of those screens is a walk through the sandbox UI and the recorded archive. It is not a new experiment.

The lab is the `studies/` tree. `studies/acceptance/research_package.md` remains the point-in-time package against `0dd199a04db25fabca807273e6c9166c06b75ba2`: the protocol, discovery spaces, study notes, both seals, the controller pre-registration, `studies/reproduction.md`, and that package. `studies/acceptance/acquisition_comparison_note.md` covers the later comparison at `efb24017479d13926d879a5f7488e696ebfab171`. The lab record includes the negative results, the blocked independent review, the missing second Grid2Op case, and the comparison that was not run. `b0f1eba2b3e3e84dcd682507bbfda4139e075de0` finished the registered 20-line chronic-4 development space: `non_trivial_failure` was 0, line 18 was `outage_sufficient`, and memory stayed empty. `08048680273debc3e31fc50ff0c2d9d807e99201` notes that result in `studies/acceptance/chronic4_full_space_note.md`. That result does not separate adaptive ranking from deterministic enumeration. It is a sandbox record, not autonomous discovery over the whole space.

A demo script does not include executing either seal, downloading a Grid2Op case, calling the model endpoint, or presenting the chronic-4 trace as autonomous discovery over the whole space. Simulator results in a demo remain sandbox results. They are not real-grid safety. The same-author traffic seal and the internal Level 1 review stay labeled as recorded in the lab, not as independent sign-off.

## Regression evidence at this HEAD

Pytest and the frontend build below were re-run on 2026-11-09 from this worktree at `95ea8ad95602348624cb9367a2de70c5ee4e74cb`, using the existing scientific virtualenv and the existing `frontend/node_modules` symlink. That was not a from-scratch install. `studies/reproduction.md` still records the earlier run (`120 passed, 2 warnings in 36.10s`, frontend build in 3.35s). Pytest was recorded again at `b0f1eba2b3e3e84dcd682507bbfda4139e075de0`: `122 passed, 2 warnings in 34.22s`. `08048680273debc3e31fc50ff0c2d9d807e99201` is docs-only on top of that commit. This alignment does not re-run pytest and does not invent a newer pytest result.

Pytest, from the repository root:

```bash
/Users/bradleyharaguchi/GridWorld/.venv/bin/pytest backend/tests -q --tb=line
```

Result at `95ea8ad95602348624cb9367a2de70c5ee4e74cb`: `122 passed, 2 warnings in 33.61s`. Exit code 0. The warnings in that run were Grid2Op's missing-numba warning and Starlette's deprecation warning about `httpx` with `starlette.testclient`. The later recorded pytest result, at `b0f1eba2b3e3e84dcd682507bbfda4139e075de0`, is `122 passed, 2 warnings in 34.22s`. `08048680273debc3e31fc50ff0c2d9d807e99201` did not change Python. This alignment does not re-run that suite.

Frontend production build, from `frontend/`:

```bash
npm run build
```

Result at `95ea8ad95602348624cb9367a2de70c5ee4e74cb`: exit code 0. `tsc && vite build`, vite v6.4.5, 1608 modules transformed, built in 1.97s. Node was v22.23.2 and npm was 10.9.8. `frontend/node_modules` was already a symlink to `/Users/bradleyharaguchi/GridWorld/frontend/node_modules`. `npm ci` and `npm install` were not run. This alignment does not re-run the frontend build.

A 3-second probe of `http://127.0.0.1:11434/api/tags` on 2026-11-09 failed to connect. `llama3.2:latest` was not listed. `studies/comparisons/controller_comparison_preregistration.json` stays `preregistered_not_run` and was not edited.

## Studies browser check

On 2026-11-09 the Studies view was checked again in the browser after the 20-line chronic-4 result. The check opened `study_level2_chronic4`, then re-opened `study_001_chronic1_planner`. Each showed six stages: discovery, hypothesis, counterfactual, policy intervention, validation, and scientific record. Missing stages said "Not recorded in this study." The check did not execute a seal or call a model. The rows for `study_level2_section6` and `study_sealed_chronics_10_11` remain the earlier check recorded against `0cb828aa5d4dcce9478e4383c19c96d08dd75d5d`.

| Study | Outcome on screen | Recorded | Not recorded |
| --- | --- | --- | --- |
| `study_001_chronic1_planner` | Negative result: no qualifying non-trivial failure. Status `discovery_closed`. Discovery lists the chronic-1 archive: line 0 peak rho is 0.956 / 0.964, and line 3 do-nothing failed at 8. | Discovery, Scientific record | Hypothesis, Counterfactual, Policy intervention, Validation |
| `study_level2_section6` | `nothing_left_to_test`. Status `completed`. | Hypothesis, Scientific record | Discovery, Counterfactual, Policy intervention, Validation |
| `study_sealed_chronics_10_11` | Negative result: no qualifying non-trivial failure. Status `validation_closed`. | Validation, Scientific record | Discovery, Hypothesis, Counterfactual, Policy intervention |
| `study_level2_chronic4` | Negative result: no qualifying non-trivial failure. Status `completed`. Discovery lists lines 0–19. Line 18 is `outage_sufficient`, with planner and do-nothing failed at 2. The other lines are `planner_survived`. | Discovery, Hypothesis, Scientific record | Counterfactual, Policy intervention, Validation |

`studies/reproduction.md` states that those commands leave unrun: the sealed grid episodes in `studies/study_sealed_chronics_10_11`, the traffic seal in `studies/study_sealed_traffic_routes_2_3`, the LLM comparison, and a second Grid2Op case. They also leave M1 without an independent review. The chronic-1 live adaptive discovery remains `not_demonstrated`.

## Authorization

Status: READY FOR USER AUTHORIZATION.

The user can authorize a later push, pull request, or merge. This file does not do those things. `main`, `staging/audit-integration`, and the audit worktree stay at the SHAs in the table above. This status is not autonomous discovery, not independent sign-off, and not real-grid safety.
