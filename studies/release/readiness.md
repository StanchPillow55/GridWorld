# Release readiness

Status: READY FOR USER AUTHORIZATION.

Written on 2026-11-09 against `research/discovery-lab` at `0dd199a04db25fabca807273e6c9166c06b75ba2` (the controller-comparison blocker). The commit that adds this file is the child of that SHA. Nothing in this file was pushed, merged, or opened as a pull request. Authorization is a user decision. This status does not publish the branch.

`CURSOR_MIGRATION_HANDOFF.md` and `frontend/node_modules` are untracked in the worktree. They are not part of this readiness record.

## Branch ancestry

| Ref | SHA | Relationship to this branch |
| --- | --- | --- |
| `research/discovery-lab` evidence HEAD | `0dd199a04db25fabca807273e6c9166c06b75ba2` | Parent of the commit that adds this file. 35 commits after `main`. |
| `main` | `239bac31e5b491c7c441720bb931d19bd8c9e168` | Ancestor. Subject `feat(evals): verify GW-001 through GW-013 with 20-run benchmark matrix and fresh replay validation`. Not moved. |
| `staging/audit-integration` | `f9e05256965ef81a519892389fd18cab13b694e2` | Not an ancestor. Merge-base with this branch is `52b0b8f9dd7f650b5bd4ece74119b8c6f7be2c16`. Not moved. The checkout at `/Users/bradleyharaguchi/GridWorld` is this ref. |
| `audit/scientific-delta` | `f2742ff603e566e85b87292ef81a8f5bd07c1316` | Ancestor of this branch. The worktree `/Users/bradleyharaguchi/GridWorld-audit` is still checked out at this SHA and was not moved. |

`staging/audit-integration` has two commits that are not on `research/discovery-lab`: `f9e05256965ef81a519892389fd18cab13b694e2` and `7f8fcafaac8853f6c3c21662f8e0c545d6a75259` (`fix(budgeting): actively enforce simulation and model call budget limits in BudgetEnforcedControllerWrapper.act`). This branch carries the laboratory commits from `c3d406e` (`feat(lab-r0): establish discovery protocol, pre-registered search space, and sealed manifest with SHA-256 seal enforcement`) through the blocker `0dd199a04db25fabca807273e6c9166c06b75ba2`. Those laboratory commits are not on `staging/audit-integration`.

## What would belong in a demo versus the lab

The frontend has two workspaces. Live demo is the interactive surface: topology, scenario selection, a run against the local simulator, and timeline replay. Studies is a read-only browser of committed notes. When a stage is missing, that view says "Not recorded in this study."

A demo may show the Live demo workspace on `l2rpn_case14_sandbox`, and it may open the Studies workspace on notes that are already committed. A demo of those screens is a walk through the sandbox UI and the recorded archive. It is not a new experiment.

The lab is the `studies/` tree at the fixed SHA in `studies/acceptance/research_package.md`: the protocol, discovery spaces, study notes, both seals, the controller pre-registration, `studies/reproduction.md`, and that package. The lab record includes the negative results, the blocked independent review, the missing second Grid2Op case, and the comparison that was not run.

A demo script does not include executing either seal, downloading a Grid2Op case, calling the model endpoint, or presenting the chronic-4 trace as autonomous discovery over the whole space. Simulator results in a demo remain sandbox results. They are not real-grid safety. The same-author traffic seal and the internal Level 1 review stay labeled as recorded in the lab, not as independent sign-off.

## Regression commands already documented

The commands and the results below are the ones already written in `studies/reproduction.md`. This readiness note does not re-run them. No Python change is part of the acceptance-package commit.

Documented pytest, from the repository root, using the existing scientific virtualenv:

```bash
/Users/bradleyharaguchi/GridWorld/.venv/bin/pytest backend/tests -q --tb=line
```

Recorded result in `studies/reproduction.md`: `120 passed, 2 warnings in 36.10s`. Exit code 0. The warnings were Grid2Op's missing-numba warning and Starlette's deprecation warning about `httpx` with `starlette.testclient`.

Documented frontend production build, from `frontend/`:

```bash
npm run build
```

Recorded result: exit code 0. `tsc && vite build`, vite v6.4.5, 1608 modules transformed, built in 3.35s. Node was v22.23.2 and npm was 10.9.8. `frontend/node_modules` was already a symlink to `/Users/bradleyharaguchi/GridWorld/frontend/node_modules`.

The same file also documents a from-scratch checkout (`python3 -m venv .venv`, `pip install -r requirements.txt`, and `npm ci` followed by `npm run build`). Those install commands were not what the recorded checks ran. The recorded checks used the existing stack.

`studies/reproduction.md` states that those commands leave unrun: the sealed grid episodes in `studies/study_sealed_chronics_10_11`, the traffic seal in `studies/study_sealed_traffic_routes_2_3`, the LLM comparison (`studies/comparisons/controller_comparison_preregistration.json` stays `preregistered_not_run`), and a second Grid2Op case. They also leave M1 without an independent review. The chronic-1 live adaptive discovery remains `not_demonstrated`.

## Authorization

Status: READY FOR USER AUTHORIZATION.

The user can authorize a later push, pull request, or merge. This file does not do those things. `main`, `staging/audit-integration`, and the audit worktree stay at the SHAs in the table above.
