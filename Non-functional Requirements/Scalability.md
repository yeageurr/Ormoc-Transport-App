# Software Requirements Specification (SRS): Non-functional Requirements — Scalability

**Document ID:** SRS-NFR-SCALE
**Version:** 1.0
**Review date:** 2026-11-29

## 1. Purpose and scope

This document defines how the API, database, live map, passenger queue, and WebSocket services shall accommodate growth in Drivers, commuters, trips, and location samples.

## 2. Requirements

### 2.1 API and database

- **SRS-NFR-SCALE-API-001:** Collection endpoints shall support pagination, date/route filtering, or another bounded retrieval strategy before record volume can make full-table responses impractical.
- **SRS-NFR-SCALE-DB-001:** Query patterns for active queue counts, Driver trip history, route trips, and latest vehicle locations shall have appropriate indexes verified against representative query plans.
- **SRS-NFR-SCALE-DB-002:** High-volume GPS history shall support retention/archive decisions without slowing account, route, and active-trip operations beyond their performance targets.

### 2.2 Live location and queue

- **SRS-NFR-SCALE-REALTIME-001:** The real-time delivery layer shall support multiple API workers/instances without losing or duplicating targeted queue-count updates; shared pub/sub or an equivalent cross-worker mechanism shall distribute events across horizontally scaled workers.
- **SRS-NFR-SCALE-MAP-001:** Commuter maps shall request live vehicle data scoped to active routes and visible map context.
- **SRS-NFR-SCALE-QUEUE-001:** Queue-count calculation shall remain route-scoped and use database-side aggregation rather than loading individual commuter sessions into application memory.

### 2.3 Client applications

- **SRS-NFR-SCALE-CLIENT-001:** Driver and Commuter apps shall handle increasing trip/notification history through bounded pages or date filters and shall not retain an unbounded history in memory.

## 3. System behavior

- Queue counts use database-side route aggregation and indexes over route, active state, and heartbeat time. Trip and GPS history use bounded retrieval and date/route filters.
- Realtime queue updates use shared messaging so connected Driver clients receive updates across API workers/instances without duplicate count events.
- Mobile clients load bounded history and current operational data rather than retaining unbounded records in memory. Live-map data is route/viewport scoped as the active vehicle population grows.
- Capacity targets and indexes are defined for representative client workloads and can be adjusted as measured traffic grows.
