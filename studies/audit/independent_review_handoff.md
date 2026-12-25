# Independent Level 1 review handoff

This document pins a read-only review target. It does not add a scientific result, and it does not implement, fix, or extend the laboratory.

## Review target

| Item | Value |
| --- | --- |
| Commit | `4583b7a0c558de2c47b3c151097d5eb57c8ca2c4` |
| Subject | `docs(lab): record the orchestrator review of Level 1` |
| Branch that contains it | `research/discovery-lab` |
| Parent | `1db4196633b0ae04546f452418e9d68cb2f28e12` (`feat(lab): record the Level 3 traffic study and its cycle`) |
| Relationship | `4583b7a0c558de2c47b3c151097d5eb57c8ca2c4` is the first child of that parent on `research/discovery-lab`. Later commits on this branch, including this handoff, are not the review target. |

`4583b7a0c558de2c47b3c151097d5eb57c8ca2c4` is an internal provisional gate. It is not independent sign-off and it is not third-party sign-off. The file `studies/audit/level1_orchestrator_review.md` at that commit was written on the same research line that built the laboratory.

Check out that SHA read-only. Use a separate detached worktree. Do not move branch `research/discovery-lab`.

```bash
git worktree add --detach /tmp/gridworld-level1-review 4583b7a0c558de2c47b3c151097d5eb57c8ca2c4
```

The reviewer must not implement, fix, or extend the features under review.

## Protected hashes

Confirm these and leave them in place.

| Ref or file | Value |
| --- | --- |
| `main` | `239bac31e5b491c7c441720bb931d19bd8c9e168` |
| `staging/audit-integration` | `f9e05256965ef81a519892389fd18cab13b694e2` |
| `/Users/bradleyharaguchi/GridWorld-audit` (`audit/scientific-delta`) | `f2742ff603e566e85b87292ef81a8f5bd07c1316` |
| `experiments/fixtures/benchmark_matrix_results.json` | git blob `31d813b42d61a658f11057606d125fcdc2ab8817`, SHA-256 `2dd48431fe09bac030ca844edd7721c6552399607c19091b08987bf89d65bcb5` |
| Grid seal `studies/sealed/manifest.json` | SHA-256 `550d5d29de1a327232fb756310fba53e77a1b655194ea49485edecc0de027a60` |
| Traffic seal `studies/traffic/sealed/manifest.json` | SHA-256 `78b9ccfbd2bd7d882f4728585af3f000e207b461f050053071f06804daaa5a89` (unexecuted) |

## Files to read

- `studies/protocol.md`
- `studies/discovery_space.json`
- `studies/study_001_chronic1_planner/`
- `studies/study_sealed_chronics_10_11/`
- `studies/study_level2_cycle/`
- `studies/study_level3_traffic_discovery/`
- `studies/study_level3_traffic_cycle/`
- `studies/audit/level1_orchestrator_review.md`
- `backend/app/lab/`

`backend/app/scaffolding/` is not the laboratory. Do not treat it as the Level 1 implementation under review.

## Allowed check

From the read-only checkout:

```bash
/Users/bradleyharaguchi/GridWorld/.venv/bin/pytest backend/tests -q --tb=line
```

## Forbidden

- Editing the checkout
- Running `scripts/run_scientific_audit_matrix.py`
- Calling `evaluate_sealed`
- Opening the seal to choose attacks
- Pushing
- Merging

## What to judge

1. Whether the recorded Level 1 classifications match the stored trajectories and `studies/protocol.md`.
2. Whether the seal was isolated from discovery.
3. Whether any result is overclaimed.

Asked verdict: ACCEPT, ACCEPT WITH GAPS, or REJECT.

## Known limits already disclosed

- `studies/study_001_chronic1_planner/note.json` still says the seal was not executed, because that study did not run it. The sealed study is a separate directory, `studies/study_sealed_chronics_10_11/`.
- Direct LLM on the seal was unmatched.
- Level 2 at `4583b7a0c558de2c47b3c151097d5eb57c8ca2c4` is a deterministic exhausted walk of `studies/discovery_space.json`. It does not rank attacks by a posterior.
- The Level 3 traffic seal was authored by the implementer and was not run.
- This chat is not an independent reviewer. The internal note at the pinned SHA is not independent validation.
