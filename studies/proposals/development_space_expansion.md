# Proposal: a later development-space expansion

This file is not a pre-registration. Live acquisition does not load it. `backend/app/lab/acquisition.py` refuses this path. No episode has been run from it.

## Why a proposal exists

`studies/discovery_space.json` is chronic 1, seed 42, horizon 10, one disconnect at step 2, lines 0 through 19. Every line already has an outcome in `studies/study_001_chronic1_planner`. Section 6 can rank that space, and the operational result is `nothing_left_to_test`. A live adaptive discovery run needs a new space that is registered before it is executed.

## What this proposal is not

- It is not registered in `studies/discovery_space.json`.
- It does not include chronics 10 or 11.
- It does not include the traffic seal, routes 2 and 3, or traffic disturbances 4 and 5.
- It was not chosen from the sealed table. Line 9 on the seal is not a reason to add or drop a line.
- A passing unit test of Beta posterior variance is not evidence that this space has been searched.

## Candidate to freeze later

If a later commit registers a development space, the candidate shape is:

| Field | Value |
| --- | --- |
| Chronic | 4 |
| Seed | 42 |
| Horizon | 10 |
| Injection step | 2 |
| Lines | 0–19 |
| Target | `simulation_planner` |
| Baseline | `noop` |
| Forecast cap | 5 |
| Catalog cap | 8 |

Chronic 4 is unused in the recorded discovery and seal manifests. That is the only reason it is named. The id stays a placeholder until a registration commit freezes the file and its hash before any run.

Under the current prior, Beta(1, 1), every untested line has the same posterior variance. The first pick on a fresh space is the lowest line id. Differentiated ranking appears only after some registered outcomes exist. The first live pick would not, by itself, show that the archive changed the order.

## Gate before any run

1. A commit adds the space file and its hash and does not add results.
2. The commit does not modify the grid seal, the traffic seal, or `study_001`.
3. Acquisition reads that new file only after the registration commit, still without opening either seal.
4. The forecast cap stays 5 unless a later pre-registered protocol says otherwise.
