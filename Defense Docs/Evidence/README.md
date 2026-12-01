# Final Defense Evidence

Store image evidence and exported diagrams in the folders below. Prefer PNG for app screenshots and SVG or high-resolution PNG for diagrams. Use descriptive filenames that include the feature and, for test evidence, the test/defect ID.

The existing UI screenshots and UML/DFD exports in this folder were restored from evidence files in commit `de51653` on the `defectTests` branch. Only evidence documents and images were copied; application code from that branch was not brought into `main`.

```text
Evidence/
├── Implemented UI Screenshots/
│   ├── Commuter App/
│   ├── Driver App/
│   └── Admin Portal/
├── System Design Diagrams/
│   ├── Architecture/
│   ├── UML/
│   ├── DFD/
│   └── ERD and Data Dictionary/
├── Testing and Evaluation/
│   ├── System Test Cases/
│   ├── Defect Log/
│   ├── Retesting/
│   ├── User Acceptance Testing/
│   └── Evaluation Instrument and Findings/
└── Backup and Recovery/
```

## What to store

- **Implemented UI Screenshots:** screenshots captured from the running apps/portal, grouped by user role. Keep prototype images separate from implementation evidence.
- **System Design Diagrams:** final exported diagram images, grouped by diagram type. Keep editable source files alongside the exports when available.
- **System Test Cases:** evidence of actual test execution and actual results.
- **Defect Log / Retesting:** original defect evidence and separate after-fix retest evidence, labeled with the defect ID.
- **User Acceptance Testing:** stakeholder test evidence, signed forms, and acceptance results, with private information redacted where appropriate.
- **Evaluation Instrument and Findings:** approved questionnaire/instrument and result charts or summary visuals.
- **Backup and Recovery:** backup workflow run evidence and screenshots/results from a restore validation.

Do not place passwords, OTPs, API tokens, database URLs, or unredacted personal data in evidence files.
