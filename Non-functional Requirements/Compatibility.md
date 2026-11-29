# Software Requirements Specification (SRS): Non-functional Requirements — Compatibility

**Document ID:** SRS-NFR-COMP
**Version:** 1.0
**Review date:** 2026-11-29

## 1. Purpose and scope

This document defines compatibility requirements for the Android Driver and Commuter apps, Admin web portal, and shared FastAPI JSON API.

## 2. Requirements

### 2.1 Mobile applications

- **SRS-NFR-COMP-MOBILE-001:** Driver and Commuter Android builds shall use the Android SDK minimum configured by the generated native project and shall be checked on at least one physical Android device before release.
- **SRS-NFR-COMP-MOBILE-002:** Location, secure storage, maps, and camera functions shall degrade with a clear user-facing explanation when a device permission or required native service is unavailable.
- **SRS-NFR-COMP-MOBILE-003:** Each EAS build profile shall use the correct app identity, API base URL, map credentials, and runtime/update configuration for that environment.

### 2.2 Admin web portal

- **SRS-NFR-COMP-WEB-001:** The Admin portal shall support current stable releases of Chromium-based browsers, Firefox, and Safari.
- **SRS-NFR-COMP-WEB-002:** Responsive tables and forms shall remain usable at supported desktop and tablet viewport widths without clipping essential actions.

### 2.3 API contracts

- **SRS-NFR-COMP-API-001:** Mobile and web clients shall communicate with the backend through documented JSON schemas and explicit authentication rules; incompatible schema changes shall be coordinated with client releases or versioned.
- **SRS-NFR-COMP-API-002:** Date/time values shall include timezone information or a documented timezone convention; persisted event times shall be interpreted consistently across clients.

## 3. System behavior

- Driver and Commuter applications use Expo Router and React Native, with Android and iOS platform configuration, secure storage, location, and map integrations.
- The Admin portal uses React/Vite and browser APIs. Responsive layouts support desktop and tablet workflows.
- Mobile and web clients exchange JSON with the FastAPI service over HTTP(S); Pydantic schemas and client API modules define request and response contracts. API timestamps use timezone-aware values and the documented Asia/Manila operating calendar where applicable.
- EAS profiles provide environment-specific application identity, backend URL, map credentials, runtime version, and update channel.
