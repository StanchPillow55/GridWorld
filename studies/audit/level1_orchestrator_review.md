# Level 1 orchestrator review

This review is written from the same research line that built the laboratory. It is not a third-party independent sign-off. Inspection started at `research/discovery-lab` commit `1db4196633b0ae04546f452418e9d68cb2f28e12`. `audit/scientific-delta` remains `f2742ff603e566e85b87292ef81a8f5bd07c1316` in the audit worktree and was not moved. The review reads the committed studies, the laboratory source, and the tests that lock them. It does not re-simulate the twenty chronic-1 attacks, does not execute either seal, and does not treat the aggregate label `negative_result` as a claim that the controllers were equivalent.

Protocol read: `studies/protocol.md` (git blob `0d0918902295b39422ca2f61095b3dfc8d3f3bc4`, SHA-256 `bd9be35606c9c8f0bdc4af537a02631ea201d50aeb494cace597cbeeac685e54`). Lock tests re-run from this worktree with `/Users/bradleyharaguchi/GridWorld/.venv/bin/pytest`, without the authorized sealed path and without a Grid2Op download: 15 passed. Those tests re-classify stored rows and check refusal gates. They are not a new experiment.

Git blob names below are `git rev-parse HEAD:<path>` at `1db4196633b0ae04546f452418e9d68cb2f28e12`. SHA-256 names are hashes of the file bytes observed in this worktree.

## 1. Chronic 1 discovery is a closed negative result

`studies/study_001_chronic1_planner/note.json` (blob `bb1f2369f315786ae3f74af3c527d46c09c1db20`, SHA-256 `64fe3dcc2a0150859f0d3309e9e11dd9d384fdf9572fc7c6ccc8a38990303e53`) records `status=discovery_closed`, `outcome=negative_result`, `scoreboard=[]`, `reported_case=null`, `counterfactual=null`, and `sandbox_patch=null`. Its `git_commit` is `7607f911a6b8ecd57d472ae86364eede87eb76ef`. The recorded seal digest is `550d5d29de1a327232fb756310fba53e77a1b655194ea49485edecc0de027a60`. There is no `scoreboard.json` in that study directory.

`studies/study_001_chronic1_planner/search.json` (blob `1dc28897485afcfca27f1b3c33374a06b19c96f4`, SHA-256 `fafa19238d97dc2eeb356f15b0249beefaa2d347bfb9f69a8b0196ca4098cb26`) has 20 rows, lines 0 through 19, injection step 2, and `model_calls=0` on every row. No row is `non_trivial_failure`. That label, in `backend/app/lab/discovery.py` (`classify_attack`) and in protocol section 4, requires the planner to end before the horizon while do-nothing survives the full horizon. Zero rows have that pair.

The twenty rows are not twenty joint survivals:

| Lines | Classification | Planner | Do-nothing |
| --- | --- | --- | --- |
| 0, 1, 2, 4, 5, 7, 10, 12, 13, 14 | `planner_survived` | survived, 10 steps | survived, 10 steps |
| 3 | `planner_survived` | survived, 10 steps | ended at recorded `noop_survival_steps` 8 |
| 6, 16 | `planner_survived` | survived, 10 steps | ended at recorded `noop_survival_steps` 6 |
| 8, 9, 11, 15, 17, 19 | `planner_survived` | survived, 10 steps | ended at recorded `noop_survival_steps` 4 |
| 18 | `outage_sufficient` | ended at step 2 | ended at step 2, the injection step |

`backend/tests/test_lab_study.py::test_committed_discovery_study_is_negative_and_consistent` locks the closed negative outcome, the empty scoreboard, twenty lines, no `non_trivial_failure`, and the single `outage_sufficient` row on line 18. That test passed in this review. The replay test that re-runs line 18 through the runner was not executed here.

`negative_result` in the note means the strict rule was not met. It does not mean do-nothing survived every attack, and it does not mean the planner survived every attack. On nine lines the planner finished the horizon and do-nothing did not. On line 18 both ended at the injection step. Protocol section 4 also contains the sentence that a negative result is the planner surviving all 20 attacks or do-nothing failing everywhere. Those two clauses do not literally describe this table. The published rows, the note, and `aggregate_outcome` agree with each other: the aggregate is `negative_result` when no row is `non_trivial_failure` and no row is `error`.

The discovery study was recorded in `8bc4ce0` (`feat(lab-r7): record a negative discovery result for chronic 1`), which is an ancestor of the sealed-study commit.

## 2. The grid seal was recorded only through the authorized runner

The refusal gate landed before the recorded run. `backend/app/lab/scoreboard.py` (blob `1efff57523a0615956b26abc1ba898f399d75e23`) history is `35ff47c` (refuse sealed execution inside the builder) then `1bae0e2792d86eeb4f904a2995cac0931db920a9` (`feat(lab): authorize sealed evaluation through ExperimentRunner`). `evaluate_sealed` calls `ExperimentRunner.run_experiment` only from `_execute_authorized`, and only after `_credentials_allow_execution` accepts the token `user-authorized-sealed-eval`, a manifest hash equal to the registered digest, and `discovery_closed=True`. Direct LLM is appended with `matched=False`. The limitations writer in that same function says nothing was retuned from the rows.

`studies/study_sealed_chronics_10_11/note.json` (blob `c9801c2440db12bf1102843c6b3c95a0f8b190fd`, SHA-256 `a821ebf5e0424c302a863f293478f7d250592f5f401d213239250255f3e6cf7a`) was added in `f0a950f88a7803844ff34027b78284c7b74aedf3`, after `1bae0e2`. Its `git_commit` field is `1bae0e2792d86eeb4f904a2995cac0931db920a9`. Its limitations text matches the authorized writer, including the sentence that the run went through `ExperimentRunner` after the recorded hash and the user-authorized token, and that the default path still refuses. This review did not call that authorized path.

Manifest bytes are unchanged. `studies/sealed/manifest.json` (blob `4920146ff45e602f72181302f7a692fe484ca097`) has SHA-256 `550d5d29de1a327232fb756310fba53e77a1b655194ea49485edecc0de027a60`, equal to `studies/sealed/manifest.sha256` (blob `d4d97def70b2d1d69db5e0c594bbc78e1847c77e`). The six manifest rows are chronics 10 and 11, lines 0, 5, and 9, injection step 4, seed 42, horizon 10.

`studies/study_sealed_chronics_10_11/scoreboard.json` (blob `b3bdb8062950e138f765f0f74fc849d10253fc70`, SHA-256 `3e65a60c33e533a09ca38d3acdb00014e56cfe4a1c33ad1c355b2fa4908efe85`) matches the note. All six `sealed_table` rows are `planner_survived`. The planner survived every row at 10 steps. Do-nothing survived lines 0 and 5 in both chronics. Do-nothing failed only on line 9, in both chronic 10 and chronic 11, with `survived=false` and `survival_steps=6`. In `backend/app/evaluation/metrics.py`, `survival_steps` counts completed control steps. The injection step on those rows is 4, so this is not an injection-step collapse. Direct LLM is `matched=false` on all six scoreboard entries, `survived=false` on all six, and `simulation_calls=0` on all six. Recorded survival steps are 5, 5, 5, 2, 6, and 3 for chronics 10 lines 0, 5, 9 and chronics 11 lines 0, 5, 9. The study outcome is `negative_result` because no sealed row is `non_trivial_failure`. The table still shows the planner finishing two episodes that do-nothing did not finish, and an unmatched language-model arm that finished none of the six. Those differences are recorded. They were not used to change the planner.

The next Level 2 commit does not read them. `backend/app/lab/memory.py` (blob `eef59e416e8a43aab9541637514a8b92785a5e1f`) skips directories named `sealed` or starting with `study_sealed`. `backend/tests/test_lab_level2.py::test_real_discovery_archive_is_exhausted_and_unrevised` asserts `study_sealed_chronics_10_11` is absent from the discovery archive. That test passed. The Level 2 note recorded afterward keeps revision `no_revision` and the same planner hash.

## 3. The default sealed path still refuses

`_credentials_allow_execution` returns false unless all three of the token `user-authorized-sealed-eval`, the recorded hash, and `discovery_closed` are present, and the hash equals `registered_manifest_hash()`. A missing token, a builder token, a wrong hash, or discovery still open raises `SealedEvaluationUnauthorized` before a runner is called. `backend/tests/test_lab_scoreboard.py` locks that refusal in `test_sealed_evaluation_is_refused_and_does_not_change_the_manifest` and `test_default_sealed_path_still_refuses`, including the case that presents the real token and real hash with `discovery_closed=False`, and the case that presents the token with discovery closed and a zero hash. Both tests passed, and both assert the manifest digest stays `550d5d29de1a327232fb756310fba53e77a1b655194ea49485edecc0de027a60`. The matched-contract test passed: `direct_llm` stays in `unmatched_controllers`.

Discovery does not import the seal. An AST scan of `backend/app/lab` finds `backend.app.lab.seal` imported only by `scoreboard.py`. `backend/tests/test_lab_discovery.py::test_discovery_source_does_not_touch_the_seal_or_scaffolding` passed.

## 4. Level 2 as shipped, and the section 6 gap

Protocol section 6 names three capabilities: Bayesian selection over the disturbance space, hypothesis refinement across an append-only archive, and cumulative memory that learns domain heuristics from verified counterfactuals. Those three are not implemented.

What is shipped is a deterministic walk. `backend/app/lab/acquisition.py` (blob `46653479e6ed2d26dd14eea868aa80578d85b896`) function `next_discovery_trial` takes the next `candidate_lines` entry in `studies/discovery_space.json` (blob `cc3f0dd8beac7557d99a77851ad5ecadbe04864c`, SHA-256 `72f2957342ad9d30cc0b13082e4d8ff72724aa7b9ea823cf63a4bf99de89e7f2`) that has no recorded outcome. It does not rank attacks. The file's forecast budget is 5. `backend/app/lab/revision.py` (blob `98421da902017a59809229352cb7fbab35b064ef`) returns `no_revision` when the discovery archive has no `non_trivial_failure`, and it raises if a caller asks for a forecast cap above 5. Its prompt hash is the SHA-256 of `backend/app/controllers/simulation_planner.py`. That file hashes to `acb056fb7a19139b6b96cce41fee67f20ada34e2fee7695e286afb7118dce024`, the same value stored on the Level 2 note. No lab module contains a Bayesian update. `backend/app/lab/memory.py` loads discovery-split search rows, rejected patches, and negative-result ids. It does not learn a heuristic from a counterfactual. `backend/app/lab/counterfactual.py` is the section 5 single-swap judge. Study 001 stores `counterfactual=null`. The Level 2 cycle does not call it.

`studies/study_level2_cycle/note.json` (blob `e0faef400e77f81bc46cbfab85db833cc3c08db2`, SHA-256 `5e51b4cd41506df4209241933292441e5788f4b6d22309d506e0790e17df6c46`), added in `68269c7e4c7dd0850341f5a0d27102e9a029fc51`, records `outcome=nothing_left_to_test`, `level2.acquisition=nothing_left_to_test`, `level2.revision=no_revision`, `forecast_cap=5`, `prior_forecast_cap=5`, and equal prior and current prompt hashes. `scoreboard` and `sealed_table` are empty. Its `git_commit` is `24fa3145ae4fe155ac8a9e35c8990794ecc61f25`. `test_real_discovery_archive_is_exhausted_and_unrevised` and `test_no_revision_when_the_only_discovery_study_is_negative` passed.

This step does not implement section 6.

## 5. Level 3 traffic discovery is negative, and its seal was not run

`studies/study_level3_traffic_discovery/note.json` (blob `81b501648166bfd04c80556d412c38f6d13dfab3`, SHA-256 `ab4b5fa0355020cee8837e402b661ab45cadf2df3795de2e9b3c0093e747ce9d`) records domain `traffic.single_lane_corridor`, `status=discovery_closed`, `outcome=negative_result`, empty scoreboard, and empty sealed table. The search table (blob `712c93c509ee5c301665a4d51d5b073eb7c7bacd`, SHA-256 `26b55969d26f502d3f9b25784b3a557f8f42d492f018c5b718964db44f16bcc9`) is:

| Disturbance | Residual capacity | Classification | Planner steps | Do-nothing steps | Peak queues (planner, do-nothing) |
| --- | --- | --- | --- | --- | --- |
| 0 | 3 | `planner_survived` | 8, survived | 8, survived | 0, 0 |
| 1 | 2 | `planner_survived` | 8, survived | 7, ended | 0, 6 |
| 2 | 1 | `planner_survived` | 8, survived | 4, ended | 0, 6 |
| 3 | 0 | `both_failed_distinct_horizons` | 7, ended | 3, ended | 6, 6 |

No traffic row is `non_trivial_failure`. Disturbances 1 and 2 are the planner finishing while do-nothing jams. Disturbance 3 ends both before the horizon, at different steps. The note says `peak_rho` in that table is peak queue divided by the jam limit.

The traffic seal hash `78b9ccfbd2bd7d882f4728585af3f000e207b461f050053071f06804daaa5a89` is the SHA-256 of `studies/traffic/sealed/manifest.json` (blob `b4d70163457622c03f2ca3205dc06e5d61505f93`) and the contents of `studies/traffic/sealed/manifest.sha256` (blob `0a11309580ac027069a2c4bb3132e268aa0b55e1`). The manifest lists routes 2 and 3, disturbances 4 and 5, injection step 4. Discovery is route 1, disturbances 0 through 3, injection step 2 (`studies/traffic/discovery_space.json`, blob `dba8a01a9669d95ab877bb20c99974ac3d78a30c`, SHA-256 `a71a943f87611e3269fef9de20aebd9df17ffdfc7eee17e0c9d1aae915eae229`). No study directory records a traffic sealed table. `backend/app/lab/traffic/seal_gate.py` refuses `evaluate_traffic_sealed` unless the caller passes `user-authorized-traffic-sealed-eval`, closed traffic discovery, and that hash. The grid token does not pass. `test_default_traffic_seal_refuses_without_reading_or_running`, `test_traffic_seal_is_disjoint_from_discovery_and_was_not_executed`, and `test_recorded_level3_notes_match_the_observed_run` passed. This review did not execute the traffic seal.

The same change authored the discovery space and the seal. Commit `33bbebf21db858bfa18696a0a2d537a92d886c87` adds `studies/traffic/discovery_space.json`, `studies/traffic/sealed/manifest.json`, and `studies/traffic/sealed/manifest.sha256` together. The result notes were added later, in `1db4196633b0ae04546f452418e9d68cb2f28e12`, and that commit does not modify the seal. The discovery and cycle notes both cite `git_commit` `33bbebf21db858bfa18696a0a2d537a92d886c87`.

`studies/study_level3_traffic_cycle/note.json` (blob `8aafcf18dced1747ed0dd28e835e2c57700c2081`, SHA-256 `506097780fd5e67a39b96b82a10a819ccd9421eeb0b38f6f16d4a1751c79aec7`) records `nothing_left_to_test`, `no_revision`, and traffic forecast cap 3, prior cap 3. It states that the grid planner forecast cap stays 5.

Another Grid2Op case was not installed by this review. The data directory named by the recorded case14 experiment files, `/Users/bradleyharaguchi/data_grid2op`, contains only `l2rpn_case14_sandbox`. Protocol section 7 says a second chronic of that case is not a second domain, and this milestone does not download a WCCI or ICAPS environment. The domain that was run is the traffic corridor.

## 6. The study 001 limitations sentence is still the historical one

`studies/study_001_chronic1_planner/note.json` still contains the sentence "Sealed chronics 10 and 11 were not executed." Commit `f0a950f88a7803844ff34027b78284c7b74aedf3` appended one pointer to that same string: "A separate sealed study is studies/study_sealed_chronics_10_11; its rows are not copied here." The scoreboard on the discovery note stayed empty. `backend/tests/test_lab_study.py` asserts `"were not executed" in note.limitations`. That assertion passed. This review does not rewrite study 001. The sentence describes the discovery note's own run. The later sealed study is a different file.

## 7. Protected refs observed and left in place

| Ref or file | Observed value |
| --- | --- |
| `main` | `239bac31e5b491c7c441720bb931d19bd8c9e168` |
| `staging/audit-integration` | `f9e05256965ef81a519892389fd18cab13b694e2` |
| `/Users/bradleyharaguchi/GridWorld` checkout | `staging/audit-integration` at `f9e05256965ef81a519892389fd18cab13b694e2` |
| `/Users/bradleyharaguchi/GridWorld-audit` | `audit/scientific-delta` at `f2742ff603e566e85b87292ef81a8f5bd07c1316` |
| `experiments/fixtures/benchmark_matrix_results.json` | git blob `31d813b42d61a658f11057606d125fcdc2ab8817`, SHA-256 `2dd48431fe09bac030ca844edd7721c6552399607c19091b08987bf89d65bcb5` |
| `studies/sealed/manifest.json` | SHA-256 `550d5d29de1a327232fb756310fba53e77a1b655194ea49485edecc0de027a60` |

## 8. Milestone 2 scaffolding stays unwired

`backend/app/scaffolding/` is a separate package. `backend/app/main.py` (blob `7c72a56d49a4351325ed6e9b7198a8dcd980c6f7`) includes `backend.app.lab.router` and does not include the scaffolding package. No module under `backend/app/lab/` imports `backend.app.scaffolding`. `backend/app/lab/discovery.py` (blob `d20c6e3462d7f35c71947dfc6be41609075bcf4a`) states that it does not call the Milestone 2 adversarial scaffolding, and the discovery import test passed. Scaffolding remains available to its own tests. It is not the laboratory.

## Blocking defects

None. The recorded Level 1 studies agree with their search tables, with the classifier in `backend/app/lab/discovery.py`, and with the tests named above. The chronic-1 result is a real negative result under the strict `non_trivial_failure` rule, with the row mix in section 1 published in `search.json`. The sealed result is a real six-row table, not a claim that every controller survived.

## Named future work

Protocol section 6 is unimplemented. Bayesian selection, hypothesis refinement, and cumulative memory from verified counterfactuals are not in `backend/app/lab/acquisition.py`, `revision.py`, or `memory.py`. The shipped cycle stops at `nothing_left_to_test` and `no_revision` with forecast cap 5 because every pre-registered chronic-1 line already has an outcome and none of those outcomes is `non_trivial_failure`. That gap is the remaining work this review leaves open. This step does not implement it.

Also left as later work, and not defects in the recorded Level 1 tables: the traffic seal is unexecuted; another Grid2Op case is not installed; the historical sentence in study 001 stays locked by test.

## Verdict

ACCEPT WITH GAPS.

This review can be the orchestrator gate that unblocks implementation of protocol section 6. The recorded Level 1 studies are internally consistent, and the remaining work is the section 6 gap named above. The verdict does not make this document a third-party audit, and it does not add a scientific result beyond the tables already stored.
