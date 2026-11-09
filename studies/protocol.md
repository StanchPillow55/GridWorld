# GridWorld Autonomous Scientific Discovery Laboratory — Research Protocol

## 1. Environment & Chronic Catalog Provenance
- **Environment**: `l2rpn_case14_sandbox` (14 substations, 20 lines, 6 generators, 11 loads).
- **Physical Backend**: LightSim2Grid C++ accelerated solver with PandaPower fallback.
- **Total Available Chronics**: **1004 chronics** (indexed from `0000` through `1003`).
- **Discovery Chronics**: Chronic `0001` (heavy transmission loading).
- **Known Counterfactual Positive Control**: Chronic `0003` (initial Line 17 overload $\rho=1.0282$ mitigated by Line 7 switch).
- **Sealed Evaluation Chronics**: Chronics `0010` and `0011` (strictly quarantined from discovery and tuning).

---

## 2. Evaluation Isolation Framework
We maintain strict scientific distinction between:
1. **Pre-Registration**: `studies/discovery_space.json` specifies the exhaustive disturbance search space prior to execution, preventing post-hoc cherry-picking.
2. **Integrity Hashing**: `studies/sealed/manifest.sha256` commits the cryptographic hash of the evaluation scenarios before any discovery results are observed.
3. **Evaluation Secrecy & Governance**: The sealed scenarios are isolated architecturally. Discovery code, prompt tuning, and strategy revision modules are forbidden from importing or querying `backend/app/lab/seal.py` or `studies/sealed/manifest.json`. True evaluation secrecy is maintained by treating the sealed manifest as an independent auditor benchmark that is scored only after discovery search logs are sealed.

---

## 3. The Core Scientific Thesis & The LLM Question
The laboratory investigates:
> Under what grid disruption conditions does numerical simulation feedback make a learned or language-model controller safer than acting directly, and under what conditions does conventional numerical search dominate on survival, reliability, and computational cost?

Level 1 establishes the matched numerical-planner counterfactual intervention. The complete laboratory framework maintains the 5-way comparative evaluation:
- **Direct LLM**: Single-shot candidate selection without lookahead (0 simulation calls, 1 model call).
- **Simulation-Guided Refinement LLM**: Propose $\to$ Simulate $\to$ Feedback $\to$ Revise loop under an explicit forecast cap.
- **Conventional Numerical Planner**: Deterministic lookahead optimizer evaluated under an identical candidate catalog and forecast cap.

### Disaggregated 4-Vector Resource Accounting
Comparisons strictly disclose separate dimensions of computational expenditure:
$$\mathbf{R} = \langle N_{\text{forecast}}, N_{\text{model}}, N_{\text{tokens}}, \Delta t_{\text{wall}} \rangle$$
Forecast calls and LLM tokens are never summed or conflated into a single metric.

---

## 4. Search Space & Row Classification Protocol
- **Discovery Space**: Chronic 1, seed 42, horizon 10, single forced line outage at step 2 across lines 0 through 19.
- **Triviality Control**: All 20 attacks are executed under the Do-Nothing (`noop`) baseline.
- **Classification Rules**:
  1. **`non_trivial_failure`**: The planner terminates early ($\text{done}=\text{True}$ before step 10), and Do-Nothing survives the full horizon on that same attack.
  2. **`outage_sufficient`**: Do-Nothing terminates early at the disturbance step, proving the line outage itself immediately islands the network or triggers non-convergent power flow regardless of control.
  3. **`negative_result`**: The planner survives all 20 attacks or Do-Nothing fails everywhere. A negative result is a fully valid and publishable laboratory finding.

---

## 5. Causal Diagnosis & Intervention Protocol
1. **Trajectory Intervention (Counterfactual)**: Replaces the blamed action at step $t^*$ while preserving all subsequent recorded actions in a fresh environment replay.
   - If no catalog alternate changes survival or peak loading beyond $\Delta \rho > 10^{-3}$, the event is classified as **`unexplained_by_single_action`**.
2. **Policy Intervention (Sandbox Patch)**: Injects the candidate action at step $t^*$, then allows the original controller to resume acting on the newly evolved observation and updated candidate catalog.
   - A patch that causes regressions on previously survived scenarios is rejected.

---

## 6. Long-Term Vision: Autonomous Research Laboratory (Level 2)
Level 2 extends this foundation with:
- **Adaptive Experiment Selection**: Bayesian optimization over the discrete disturbance space to prioritize attack families with high epistemic uncertainty.
- **Hypothesis Refinement**: Tracking failure patterns across an append-only study archive without rewriting historical records.
- **Cumulative Scientific Memory**: Learning domain heuristics from verified counterfactuals.
These capabilities will be implemented only after Level 1 has been validated by independent audit.

---

## 7. Level 3 — Second Domain

Level 1 is the closed case14 laboratory. Level 2 is the autonomous experimenter on that discovery split. Level 3 runs the same find-and-seal protocol on a second physical domain.

The architecture named another Grid2Op case, such as an L2RPN WCCI or ICAPS environment, as the first electrical extension. That environment is not installed in this worktree. This milestone does not download one, and a second chronic of `l2rpn_case14_sandbox` is not a second domain. The domain that is run is a deterministic single-lane traffic corridor, `traffic.single_lane_corridor`. It has its own queue physics, action catalog, and jam rule. It does not share a reward or a forecast cap with the grid planner.

### Pre-registered discovery
`studies/traffic/discovery_space.json`. Route 1, seed 42, horizon 8, one capacity cut at step 2, disturbance ids 0–3 with residual capacities 3, 2, 1, and 0. Target `queue_planner`, baseline `noop`, catalog `[noop, meter]` in that order, per-decision forecast cap 3, catalog cap 2. Jam limit 5, base capacity 4, base inflow 3, meter inflow 1, initial queue 0. The capacity cut persists after the injection step. The official runner is `backend/app/lab/traffic/runner.py`. It does not call `ExperimentRunner`.

### Sealed split
`studies/traffic/sealed/manifest.json`, hash `78b9ccfbd2bd7d882f4728585af3f000e207b461f050053071f06804daaa5a89`. Routes 2 and 3, injection step 4, disturbance ids 4 and 5. Discovery and Level 2 memory must not open that directory or `studies/sealed/`. The default sealed path refuses unless the caller passes the token `user-authorized-traffic-sealed-eval`, that recorded hash, and a closed traffic discovery study. The grid token does not authorize this seal. Hash verification is not authorization. This milestone does not execute the traffic seal.

### Labels and accounting
A row is `non_trivial_failure` only when the queue planner ends before the horizon and do-nothing survives the full horizon. Do-nothing dying at the injection step is `outage_sufficient`. Any other joint failure keeps both horizons. A single-action swap that changes neither survival nor peak queue is `unexplained_by_single_action`, not exogenous. The study publishes every discovery row. Forecasts, model calls, tokens, and wall time stay four numbers. Malformed actions are `INVALID`.

### Level 3 cycle
The cycle walks `studies/traffic/discovery_space.json` only. It cannot see either seal. If every pre-registered disturbance already has an outcome, the cycle records `nothing_left_to_test` and does not invent disturbances. It does not raise the traffic forecast cap and it does not change the grid planner forecast cap of 5. The grid Level 2 cycle stays `no_revision`.

