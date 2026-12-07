# Appendix G Notes

## Differences from manuscript testing tables

- **Table 4.2 (functional requirements):** all listed requirements remain marked “Not Run” / “Not verified.” That is appropriate for full requirement verification. The repository defect log separately contains four dated visual retests (BUG-002 through BUG-005) marked as visual passes; these narrow screen checks do not establish the corresponding end-to-end requirements as verified. Appendix G records those limited results explicitly.
- **Table 4.3 (non-functional requirements):** all listed requirements remain “Not Run” / “Not verified.” No qualifying security, compatibility, user acceptance, performance, availability, scalability, or maintainability test record was found. The new cases leave them Not Run pending execution and approved thresholds.
- **Table 4.4 (test-category summary):** the table has no executed totals or pass rate. Appendix G currently contains 42 case rows: 4 Passed (limited dated visual retests), 0 Failed, and 38 Not Run. Therefore “all categories Not Run” should be read as no category-level test cycle completed, not as there being no individual visual retests. The summary table should be reconciled if Appendix G is adopted.
- **Table 4.5 (security/privacy):** its verification results state “Not verified in the available system test records.” No executed security evidence was found, so the new security cases remain Not Run.

## Other traceability and implementation gaps

- The existing `System Test Cases/System Test Cases.md` is a planned no-dispatch test set and says its cases are Not Run. Its traceability IDs use `SRS-ND-*`, unlike the bare `FR-*` and `NFR-*` identifiers in the manuscript’s Appendix D. Reconcile the identifiers before final submission.
- The existing system test-case document names PhilSMS as its SMS provider; current project documentation identifies UniSMS. This Appendix G uses UniSMS. Update the older test source only after team review.
- Appendix D does not list direct requirement IDs for anonymous passenger queue presence or audit logging. Appendix G includes coverage cases and flags this missing traceability instead of assigning invented IDs.
- NFR-01 has no numeric refresh threshold in Appendix D. NFR-16 has no approved load profile. Both are marked `[to confirm]`; performance cannot receive a pass/fail verdict until the team defines measurable targets.
- NFR-23 has no system-level case; a code/architecture review and acceptance criteria are needed.
- NFR-25 asks for MAE, RMSE and MAPE. The repository contains an ETA trainer, but no trained model artifact or dataset/export. The trainer reports MAE and median absolute error, not RMSE/MAPE. Model-accuracy cases are therefore not executable from the current repository evidence.

## Automated checks performed for this Appendix

- Backend: `backend/.venv/bin/python -m pytest -q` could not start because `pytest` is not installed. Repository discovery found no backend test files or pytest configuration; root `tests.py` is only a comment.
- Frontend project manifests have no test scripts. `npm run lint` for Driver and Admin web ran as static analysis and exited with errors; these are not system-test failures. Exact output is in `Defense Docs/Test Evidence/Automated Checks.txt`.
- Commuter `npm run lint` was not completed. Expo attempted to install missing ESLint packages in offline mode; the command was interrupted before dependency installation. The temporary `package.json` change was restored. Do not treat this as a passed or failed application test.
- No app behavior, production API, production database or external provider was exercised in this run.

## Items marked `[to confirm]`

1. Numerical refresh/propagation threshold for NFR-01.
2. Approved NFR-16 concurrent-user workload, run duration and acceptance threshold.
3. Non-production API deployment/build, database project label and Alembic revision for each execution.
4. Current app build identifiers, exact device/network details, and tester names/dates for manual runs.
5. Direct Appendix D requirement IDs for passenger queue presence and audit logging, if the team wants those features formally traced.
6. Measurable NFR-23 review criteria and the review owner.
7. Whether NFR-25 should remain an acceptance requirement until a trained artifact/dataset and RMSE/MAPE implementation/results exist.
