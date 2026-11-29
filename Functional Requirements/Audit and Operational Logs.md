# Software Requirements Specification (SRS): Audit and Operational Logs

**Document ID:** SRS-ND-AUD  
**Version:** 1.0  
**Review date:** 2026-11-29


> This SRS specifies the current no-dispatch system. Dispatch-ticketing and reservation workflows are documented separately as historical design material.

## 1. Introduction

### 1.1 Purpose

This document specifies auditability for account/vehicle management and Driver trip operations.

### 1.2 Scope

Account, vehicle, and trip activity that remains within the no-dispatch-ticketing system. Dispatch departure logs and ticket/reservation history are excluded.

## 2. Overall description

**Actors:** Driver and authorized account-management operator.

## 3. Specific requirements

- **SRS-ND-AUD-FR-001:** The system shall record supported account-management actions with actor, action, target entity, timestamp, and contextual details where available.
- **SRS-ND-AUD-FR-002:** The system shall retain Driver trip start/end and associated trip/GPS history for authorized review.
- **SRS-ND-AUD-FR-003:** Audit history shall remain distinct from trip history; a trip record shall describe a transport operation, while an audit record shall describe a system/account action.
- **SRS-ND-AUD-FR-004:** The management portal shall restrict audit-log access to authorized accounts.

## 4. System behavior

- Audit events are stored separately from trip records and GPS samples. Admin audit pages retrieve and display account, vehicle, authentication, and supported operational events.
- Audit entries identify the actor when known, action, affected entity, outcome, timestamp, and contextual details. Trip history remains the record of transportation activity; the audit trail records system and account actions.
- Dispatch departure logs, ticket/reservation history, dispatcher assignment records, and incident reports are outside the current product scope.
