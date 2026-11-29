# Software Requirements Specification (SRS): Account Management and Audit

**Document ID:** SRS-ND-ADMIN  
**Version:** 1.0  
**Review date:** 2026-11-29


> This SRS specifies the current no-dispatch system. Dispatch-ticketing and reservation workflows are documented separately as historical design material.

## 1. Introduction

### 1.1 Purpose

This document specifies the web portal's driver-account and vehicle management features and its audit-log access.

### 1.2 Scope

The management portal is limited to driver accounts, associated vehicles, account status actions, and audit review. Dispatch operations, ticket issuance, and dispatcher assignment are excluded.

## 2. Overall description

**Actors:** Authorized account-management operator.

## 3. Specific requirements

- **SRS-ND-ADMIN-FR-001:** The operator shall create a Driver account and its associated vehicle information in one guided workflow.
- **SRS-ND-ADMIN-FR-002:** The vehicle workflow shall support creating a new vehicle or selecting an existing eligible vehicle for a borrowing relationship, while preserving its canonical owner.
- **SRS-ND-ADMIN-FR-003:** The operator shall be able to view Driver account details and vehicle association, and suspend/reactivate a Driver account.
- **SRS-ND-ADMIN-FR-004:** The operator shall be able to inspect audit records for account and driver-related actions, including actor, action, target, time, result/details when available.
- **SRS-ND-ADMIN-FR-005:** The portal shall not present dispatch operations, dispatcher assignments, dispatch-ticket management, or dispatch-record history as available workflows.
- **SRS-ND-ADMIN-FR-006:** Account and vehicle actions shall be authorized by the backend and recorded in the audit log where the corresponding audit operation exists.
- **SRS-ND-ADMIN-FR-007:** When creating a Driver and a new vehicle through the driver-creation workflow, the vehicle type shall be fixed to Multicab. Existing selectable vehicles shall be limited to eligible multicabs.
- **SRS-ND-ADMIN-FR-008:** The Admin portal shall provide Driver account and vehicle management and audit-history pages.

## 4. System behavior

- The Admin portal supports Driver account and vehicle creation, permitted account and regulatory-data updates, account suspension/reactivation, and audit-history review.
- Driver creation supports a new multicab or selection of an eligible existing vehicle, preserving canonical ownership and borrower assignment.
- Admin actions and supported Driver/account operations are recorded in the audit history with actor, action, affected entity, outcome, and timestamp.
- Dispatch assignment, ticketing, reservations, and incident reports are outside the current product scope.
