# AUR-052 run record — 2026-12-07 UTC

Hermes, self-checked under AUR-OVERNIGHT (Claude’s delegated instruction). B5 clean-local fixture fallback only; no commit or tag.

| UTC | Action and evidence |
|---|---|
| Before 20:50 | Read runbook §2 (hard limits), B5 (pp. 6–7), §6/8 and Appendix A. Read overnight task state and confirmed the task was in progress. Inventory and tag blob checks in `logs/provenance.log`. Prior session reportedly stopped on HTTP 429; its HTTP trace was not present in the staged folder. No HTTP retry. `logs/red.log` is the prior import-failure log, not a 429 transcript. |
| Before 20:50 | With staged `integration.py` now present, network-denied baseline completed 5/5. Fresh venv install initially failed when offline uv tried resolving registry metadata despite cached payloads; full attempts in `logs/setup.log` and `logs/setup-default-index.log`. Installed the exact five pins from the existing cache using offline `--no-deps` and checked closure (`logs/setup-no-deps.log`, `logs/reproduce-command.log`). No version substitutions. |
| 20:50–20:51 | Added notebook execution tests; expected missing-runner failure in `logs/notebook-red.log`. Added the plain-Python notebook and socket-free runner; existing integration and vendor files unchanged. |
| 20:51–20:53 | Clean allowlisted staging twice under sandbox network and out-of-tree write denial: seven tests passed, then both notebooks exited 0. Full commands and output: `logs/run-first.log`, `logs/run-second.log`. Loopback-bind probe denied (`logs/provenance.log`). Read-back and byte comparison: `logs/verification.log`. |
| 20:53:12–20:55:32 | Exercised the returned `/bin/bash reproduce.sh "$(.venv/bin/python -B -c 'import sys; print(sys._base_executable)')"` from task root. Fresh venv installed exact offline pins and `uv pip check` succeeded. Both clean notebook executions and independent artifact verifier passed, 7/7 tests, exit 0; full stdout/stderr in `logs/reproduce-command.log`. All shipped outputs matched this independent reproduction. |

## Worked trace from the saved artifact

`outputs/model_audit.fixture.json`: primary rotation 1, 30 minutes, `fixture-06-00` (block 6), issue `2024-02-02T23:30:00+00:00`, valid `2024-02-03T00:00:00+00:00`. Latest raw `0.6031883368725439` → Platt `0.5734939472125625`; history raw `0.6800892191737153` → Platt `0.6568778011195283`. Climatology `0.5`; geomagnetic baseline null because a required predictor is missing. It remains an HGB pair. In the pooled primary 30-minute table the two-model denominator is 720, distinct from 603 matched geomagnetic rows. `AUDIT.md` and `outputs/availability.fixture.json` show an admitted and a rejected availability candidate.

## Blockers and scope

- Local fixture verification is complete. Hosted Colab was not run and no login was attempted. Linux package and hosted runtime verification remain unperformed. A supported, separately authorized hosted session would be required to test that path.
- Production intentionally raises `NotImplementedError`; no snapshot or B1 archive verification, ingest, or B6 clearance, as the production prerequisites B1/B2/B3/B6 were outside this task. No real predictor or outcome files opened. No forecast merit or protocol decision inferred from fixture numbers.
- Task-local installed runtime and uv cache are prerequisites, not contents of the evidence bundle or portable Linux wheels. The artifact checksum list covers sources, original setup/test logs, notebook outputs, audits and reports. Verify with `shasum -a 256 -c SHA256SUMS`.
