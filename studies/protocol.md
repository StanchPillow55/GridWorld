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
