# Non-functional Requirements

**System baseline:** Current no-dispatch source for the Admin web portal, Driver mobile app, and public Commuter mobile app.
**Review date:** 2026-11-29

These SRS documents are split by quality attribute. Each document scopes requirements and system behavior to the modules those quality needs affect.

| Quality area | Document | Main module coverage |
|---|---|---|
| Performance | [Performance](Performance.md) | API, Admin account/audit tables, mobile maps, GPS, queue, notifications |
| Security | [Security](Security.md) | Authentication, Admin portal, Driver app, public Commuter endpoints |
| Reliability | [Reliability](Reliability.md) | Trips/GPS, commuter queue, notifications, authentication, database writes |
| Usability | [Usability](Usability.md) | Admin web, Driver app, Commuter app |
| Scalability | [Scalability](Scalability.md) | API, WebSocket, map/queue data, database |
| Data integrity | [Data Integrity](Data%20Integrity.md) | Accounts/vehicles, routes/trips, GPS, queue, audit and OTP records |
| Compatibility | [Compatibility](Compatibility.md) | Android clients, Admin web browsers, API contracts |
| Maintainability | [Maintainability](Maintainability.md) | Backend, migrations, mobile apps, web portal, operational configuration |
| Accuracy | [Accuracy](Accuracy.md) | GPS, trip metrics/AI ETA, geofence, commuter queue and delay notice |

## System baseline

The requirements describe the current no-dispatch product: Admin account management and audit, Driver trip operations, and public Commuter live-map and queue functions. ETA prediction uses the trained model, and password OTP delivery uses the configured SMS/email providers.
