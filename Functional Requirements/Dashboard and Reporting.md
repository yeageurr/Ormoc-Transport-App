# Software Requirements Specification (SRS): Dashboard and Reporting

**Document ID:** SRS-ND-REPORT  
**Version:** 1.0  
**Review date:** 2026-11-29


> This SRS specifies the current no-dispatch system. Dispatch-ticketing and reservation workflows are documented separately as historical design material.

## 1. Introduction

### 1.1 Purpose

This document specifies Driver daily dashboard values and account-management operational summaries in the no-dispatch-ticketing system.

### 1.2 Scope

Driver trip metrics and account/audit visibility. Dispatch, reservation, ticket, and incident reporting are excluded.

## 2. Overall description

**Actors:** Driver and authorized account-management operator.

## 3. Specific requirements

- **SRS-ND-REPORT-FR-001:** The Driver dashboard shall calculate completed one-way trips for the current Asia/Manila date; outgoing and returning legs count as separate trips.
- **SRS-ND-REPORT-FR-002:** The Driver dashboard shall calculate distance and average speed from completed trip records and display zero or an empty state when valid measurements are absent.
- **SRS-ND-REPORT-FR-003:** The Driver dashboard shall show recent trips completed today and provide access to full trip history.
- **SRS-ND-REPORT-FR-004:** Account-management reporting shall show audit information relevant to driver/account actions, not dispatch-operation summaries.
- **SRS-ND-REPORT-FR-005:** The system shall distinguish unavailable data from a measured value of zero and shall not fabricate ETA or passenger counts.

## 4. System behavior

- The Driver Home screen presents Asia/Manila current-day completed one-way trip count, trip distance and average speed where measured, recent trips, location readiness, and the current route passenger-presence count.
- Trip history provides date filtering and trip details with the ordered GPS path. Missing measurements and unavailable data are shown distinctly from measured zero values.
- During an active trip, the Driver receives the AI ETA prediction based on route progress and current trip features. The Admin portal provides account-management summaries and audit history; it does not provide an Admin live map or dispatch-operation reporting.
