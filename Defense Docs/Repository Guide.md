# Repository Guide

**Repository:** [https://github.com/yeageurr/Ormoc-Transport-App.git](https://github.com/yeageurr/Ormoc-Transport-App.git)  
**Version for defense:**

## Repository map

| Folder or File | Contents |
|---|---|
| `backend/` | FastAPI API, database models, migrations, and seed scripts. |
| `ai_ml/` | ETA model training and inference utilities. |
| `mobile/` | Expo/React Native Driver and Commuter apps. |
| `web_ui/` | System Administrator React/Vite web portal. |
| `Defense Docs/` | User manuals, installation/deployment guides, and defense documents/evidence. |
| `Functional Requirements/` | Functional requirements and database model/matrix. |
| `Non-functional Requirements/` | System non-functional requirements. |
| `System Test Cases/` | System test cases. |
| `User Stories/` | Project user stories. |
| `Prototype/` and `UIs/` | Prototype and UI reference files. |
| `ormoctransportapp/` | SRS versions and project context documents. |
| `README.md` | Project overview, configuration, dependencies, and repository layout. |
| `System Architecture.md` | System architecture description. |

## Documents

| Document | Location |
|---|---|
| `System Administrator User Manual.pdf`; `Driver User Manual.pdf`; `Commuter User Manual.pdf` | `Defense Docs/` |
| `Installation Guide.pdf`; `Deployment Guide.pdf` | `Defense Docs/Deployment and Installation Guides/` |
| `System Architecture.pdf`; `Entity Relationship Diagram.pdf` | `Defense Docs/` |
| `System_Demonstration_Plan.pdf`; `Technology_Stack.pdf` | `Defense Docs/` |
| `Backup and Restore Process and Evidence.pdf`; `db-backup.yml`; `gps_cleanup.yml` | `Defense Docs/Backup, Recovery, and Maintenance/` |
| `GPS Cleanup Workflow Evidence.pdf` | `Defense Docs/Evidence/Backup and Recovery/` |
| `Defect_Log_and_Retesting_Evidence.pdf`; `Defect Log and Retesting Evidence.csv` | `Defense Docs/Evidence/Testing and Evaluation/` |
| `Final Manuscript.pdf` | `Defense Docs/Submitted Files/` |
| `EVSU_Ormoc_IT_Capstone_2_Final_Defense_Guidelines.pdf` | `Defense Docs/` |
| System Evaluation Questionnaire PDFs | `Defense Docs/` |
| Current SRS v12 PDF | `ormoctransportapp/SRS_Smart_Public_Transport_Tracking_and_Commuter_Information_System_v12.pdf` |
| Database Matrix (`Database Matrix.md`; no separate Data Dictionary PDF found in `Defense Docs/`) | `Functional Requirements/` |
| System Test Cases (`System Test Cases.md`) | `System Test Cases/` |
| `Initial Project Reviewer.md`; `Manuscript Revision Checklist.md` | `Defense Docs/` |
| `README.md` | `Defense Docs/` |
| System design DFD/UML source and rendered diagrams | `Defense Docs/Submitted Files/UML/` and `Defense Docs/Submitted Files/DFD/` |

## How to run

1. Start with [`README.md`](../README.md) and the [Installation Guide](Deployment%20and%20Installation%20Guides/Installation%20Guide.md).
2. Clone the repository and enter its folder: `git clone https://github.com/yeageurr/Ormoc-Transport-App.git`, then `cd Ormoc-Transport-App`.
3. Follow the Installation Guide to configure the backend environment and install dependencies. From `backend/`, apply migrations with `python -m alembic upgrade head`, then seed routes with `python -m seed.seed_routes`. Seed the administrator with `python -m seed.seed_admin` after setting its documented environment variables.
4. For the web portal, from `web_ui/web/`, run `npm ci` and `npm run dev`.
5. For either mobile app, from its directory under `mobile/`, run `npm ci` and `npm start`. See the Installation Guide for native build requirements.
