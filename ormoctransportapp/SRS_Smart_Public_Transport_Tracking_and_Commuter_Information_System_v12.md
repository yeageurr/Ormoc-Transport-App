# SOFTWARE REQUIREMENTS SPECIFICATION — VERSION 12 (FINAL)

> Complete text-based revision of SRS v11. Tables retain their extracted column spacing.

```text
SOFTWARE REQUIREMENTS SPECIFICATION
   SMART PUBLIC TRANSPORT TRACKING AND
    COMMUTER INFORMATION SYSTEM WITH
GPS-BASED PREDICTIVE ARRIVAL ESTIMATION FOR
          MULTICABS IN ORMOC CITY




                        Prepared by:

                   Domasig, Anthony O.
                   Malinao, Rafael III B.
                  Manawatao, Trisha Mae A.




        Eastern Visayas State University - Ormoc Campus
                         December, 2026
                         Version 12 – Final
                           Version 11
TABLE OF CONTENTS

1. INTRODUCTION . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 5
    1.1. Purpose . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 5
    1.2. Problem Statement and Objectives . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 5
    1.3. Scope and Limitations . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 6
    1.4. Definitions, Acronyms, and Abbreviation . . . . . . . . . . . . . . . . . . . . . . . . . . . 6
    1.5. Document Overview . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 8
    1.6. Sustainable Development Goals (SDGs) Alignment . . . . . . . . . . . . . . . . . . . . . 8
    1.7. Gender and Development (GAD) Compliance . . . . . . . . . . . . . . . . . . . . . . . . 8

2. OVERALL DESCRIPTIONS . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 9
    2.1. Product Perspective . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 9
    2.2. Product Features . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 9
    2.3. User Classes and Characteristics . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 10
         2.3.1 Terminal Admin . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 10
         2.3.2 Driver . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 10
         2.3.3 Commuter . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 10
    2.4. Operating Environment . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 10
    2.5 Design Constraints . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 11
    2.6 Assumptions and Dependencies . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 12
    2.7 Stakeholders . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 12

3. USE CASES . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 14
    3.1 UC-01: Start Trip and Transmit GPS Location . . . . . . . . . . . . . . . . . . . . . . . . 14
    3.2 UC-02: View Routes and Live Vehicle Information . . . . . . . . . . . . . . . . . . . . . 15
    3.3 UC-03: Pause Trip and Broadcast Delay Notice . . . . . . . . . . . . . . . . . . . . . . . 16
    3.4 UC-04: Join the Terminal Passenger Queue . . . . . . . . . . . . . . . . . . . . . . . . . 16
    3.5 UC-05: Manage Driver Accounts and Vehicles . . . . . . . . . . . . . . . . . . . . . . . . 17
    3.6 UC-06: View Audit Logs and Profile Information . . . . . . . . . . . . . . . . . . . . . . 18
    3.7 UC-07: Log In, Set Initial Password, and Recover Password . . . . . . . . . . . . . . . . . 18
    3.8 UC-08: View Trip Route History, Dashboard, Queue Count, and Notifications . . . . . . . 19

4. USER STORIES . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 21
    4.1 Epic A — Authentication and Account Access . . . . . . . . . . . . . . . . . . . . . . . . 21
    4.2 Epic B — Terminal Admin Driver and Vehicle Management . . . . . . . . . . . . . . . . 22


                                                      2
   4.3 Epic C — Driver Profile and Trip Operations . . . . . . . . . . . . . . . . . . . . . . . . . 24
   4.4 Epic D — Commuter Discovery and Queue Presence . . . . . . . . . . . . . . . . . . . . 26
   4.5 Epic E — Reliability and Future Capability . . . . . . . . . . . . . . . . . . . . . . . . . . 28

5. FUNCTIONAL REQUIREMENTS . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 29
   5.1 Authentication Module . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 29
   5.2 Account Management Module . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 30
   5.3 Vehicle Management Module . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 31
   5.4 GPS & Live Tracking Module . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 31
   5.5 Trip Management Module . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 32
   5.6 Route Data Module . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 33
   5.7 Passenger Queue Module . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 34
   5.8 Delay Notice Module . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 35
   5.9 ETA Prediction Module . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 35
   5.10 Audit & Notifications Module . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 36

6. NON-FUNCTIONAL REQUIREMENTS . . . . . . . . . . . . . . . . . . . . . . . . . . . . 38
   6.1 Performance . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 38
   6.2 Security . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 38
   6.3 Reliability . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 39
   6.4 Availability . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 40
   6.5 Usability . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 40
   6.6 Scalability . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 40
   6.7 Data Integrity . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 41
   6.8 Compatibility . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 41
   6.9 Maintainability . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 42
   6.10 Accuracy . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 42

7. SYSTEM ARCHITECTURE . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 44
   7.1 Architectural Overview . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 44
   7.2 Application Components . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 45
   7.3 Logical Architecture . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 46
   7.4 Key Runtime Data Flows . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 47
   7.5 Communication and State Ownership . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 48
   7.6 Security and Operational Boundaries . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 49
   7.7 Source Layout Reference . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 49


                                                    3
8. INTERFACE REQUIREMENTS . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 50
    8.1 User Interface . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 50
    8.2 Software Interface . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 50
    8.3 Hardware Interface . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 51

9. DATA REQUIREMENTS . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 52
    9.1 Database Overview . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 52
    9.2 Data Integrity . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 53
    9.3 Backup and Recovery . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 54

10. TESTING STRATEGY . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 55
    10.1 Unit Testing . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 55
    10.2 Integration Testing . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 55
    10.3 User Acceptance Testing (UAT) . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 55
    10.4 GPS Tracking and ETA Testing . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 55
    10.5 Security Testing . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 55
    10.6 Performance and Compatibility Testing . . . . . . . . . . . . . . . . . . . . . . . . . . . 56
    10.7 System Test Cases . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 56

11. ACCEPTANCE CRITERIA . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 61

12. REFERENCES . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 63

13. APPENDICES . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 64
    13.1 Appendix A – Use Case Diagram . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 64
    13.2 Appendix B – Entity-Relationship Diagram . . . . . . . . . . . . . . . . . . . . . . . . . 65
    13.3 Appendix C – System Architecture Diagram . . . . . . . . . . . . . . . . . . . . . . . . 66

APPENDIX D – REQUIREMENT TRACEABILITY MATRIX . . . . . . . . . . . . . . . . . 67

APPENDIX E – REPOSITORY REQUIREMENT CROSS-REFERENCE . . . . . . . . . . . 68
    E.1 Functional requirements (SRS-ND) . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 68
    E.2 Non-functional requirements (SRS-NFR) . . . . . . . . . . . . . . . . . . . . . . . . . . 69

APPENDIX F – DATABASE MATRIX . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 71




                                                    4
1. INTRODUCTION
1.1. Purpose
      The purpose of the Smart Public Transport Tracking and Commuter Information System is
to give Drivers, the Terminal Admin, and especially Commuters continuous, real-time
visibility into the location of multicabs operating to Valencia, Sabang Bao, Albuera,
Puertobello, and Montebello from the Ormoc City Public Terminal. The system provides an ETA
for active trips in the Driver app and active vehicles in the Commuter app. It uses the AI
regression model when a validated model is configured, a labeled distance/speed baseline
when valid inputs permit, and an unavailable state otherwise. By using GPS in drivers’
smartphones, the system captures live vehicle location, converts that data into arrival estimates,
and delivers it through a registration-free commuter mobile application, without requiring drivers
to purchase dedicated GNSS/AVL hardware.

      The system is developed mainly for commuters’ access to the live tracking of public utility
vehicles (PUVs). Drivers feed the live GPS locations from their own smartphones, and the
Terminal Admin creates and manages the driver accounts and vehicles that are allowed to do so.
This Software Requirements Specification (SRS) defines the functional and non-functional
requirements needed to build this system, guides the development team through design,
implementation, and testing, and serves as the basis of agreement between the researchers, the
adviser, and the stakeholders and end users, especially the commuters, regarding what the system
will and will not do.


1.2. Problem Statement and Objectives
     Commuters have no way of accessing live PUV locations, leaving them waiting for hours in
uncertainty about when the PUV for their destination will arrive and be available. The study
addresses this problem with the following objectives:

 ●   Create a mobile app that gives commuters real-time access to drivers’ live location while on
     route.
 ●   Serve real-time PUV locations using live GPS feeds from the driver.
 ●   Provide an ETA for active trips in the Driver and Commuter Mobile Apps. Use the validated
     AI regression model when configured, a labeled distance/speed baseline when valid inputs
     permit, and an unavailable state otherwise.
 ●   Let drivers broadcast a delay notice to the commuters viewing the route on which the driver
     is currently on trip.
 ●   Let drivers view their trip logs and the path taken on their past trips, based on GPS pings.
 ●   Show commuters’ anonymous presence at the terminal to drivers as a per-route waiting
     count, so that drivers know before departing.
 ●   Limit account creation to the Terminal Admin so that random user accounts and misleading
     live map feeds are prevented.



                                                 5
1.3. Scope and Limitations
     The Smart Public Transport Tracking and Commuter Information System covers real-time
GPS-based tracking, AI-based arrival estimation, trip management, route data, a terminal
passenger queue, delay notices, driver account and vehicle management, notifications, audit
logging, and a registration-free commuter mobile application for multicabs operating from the
Ormoc City Public Terminal. The five major routes in scope are the following:

 ●    Ormoc – Valencia (multicabs to Valencia)
 ●    Ormoc – Sabang Bao (multicabs to Sabang Bao)
 ●    Ormoc – Albuera (multicabs to Albuera)
 ●    Ormoc – Puertobello (multicabs to Puertobello)
 ●    Ormoc – Montebello (multicabs to Montebello)

The following limitations apply to the system:

 ●    The system is limited to the five major routes listed above.
 ●    The system is scoped to multicabs only, operating from the Ormoc City Public Terminal;
      buses, jeepneys, and tricycles are not included.
 ●    The system does not include passenger counting during a route or automatic passenger
      queuing. The passenger queue works only inside the terminal geofence, and commuters join
      it manually.
 ●    The system does not include terminal administration operations such as dispatch ticketing,
      system-based driver credential verification, vehicle monitoring, and digitalized dispatch
      records and logging. Dispatcher and ticketing-officer roles, reservations, QR tickets, and
      incident reporting were removed from the current system version.
 ●    The system does not provide fare information, integrated online payment, passenger
      booking, or reservations.
 ●    The system does not use dedicated GNSS/AVL hardware and does not predict the cause of
      an arrival delay.

     These limitations, along with their justification, are detailed in Section 2.5, Design
Constraints.


1.4. Definitions, Acronyms, and Abbreviation
         Term                                                     Definition
SRS                    Software Requirements Specification, this document.
PUV                    Public Utility Vehicle, such as a multicab, authorized to transport passengers for a fee under a
                       government-issued franchise.
GPS                    Global Positioning System - a satellite-based navigation technology that provides real-time
                       location and time information to a receiving device.
GNSS                   Global Navigation Satellite System - the general term for satellite positioning systems,
                       including GPS.
AVL                    Automatic Vehicle Location - technology that automatically determines and transmits a
                       vehicle’s real-time geographic position.



                                                        6
            Term                                                   Definition
ETA                     Estimated Time of Arrival - the predicted length of time before a vehicle reaches a specific
                        stop or destination.
API                     Application Programming Interface - the interface through which client applications
                        communicate with the backend system.
REST / WebSocket        REST is the request-response interface style used for data operations; WebSocket is the
                        persistent connection used to push live updates, such as the passenger-queue count and
                        notifications, to a Driver client.
RBAC                    Role-Based Access Control - restricting system features and data based on a user’s assigned
                        role.
OTP                     One-Time Password - a short code sent by email or SMS to verify a password recovery, a
                        signed-in Driver password change, or an email change.
UAT                     User Acceptance Testing - evaluation of the system by its intended users prior to final
                        acceptance.
Trip                    A one-way run of a vehicle on a route by a driver, with a direction of outgoing or returning and
                        a separate completion state.
Delay Notice            A message created when a driver pauses a trip, stating the reason for the delay, which the
                        driver may broadcast to commuters on the affected route.
Geofence                A rectangular geographic boundary around the terminal used to decide terminal readiness and
                        the commuter queue prompt.
Passenger Queue Entry   An anonymous commuter presence session for one route and terminal; it is not a reservation, a
                        numbered queue ticket, or a ticket.
Opaque Session Token    An unguessable random value that lets the Commuter app retrieve and update its queue session
                        without an account or personal identity.
Heartbeat               A periodic presence message (about every 30 seconds) from the Commuter app that keeps a
                        queue entry fresh.
Foreground Capture      GPS capture performed only while the Driver app trip screen is open and active; guaranteed
                        background or screen-off capture is not provided.
Trip Log                A record of a completed trip, including its route, driver, vehicle, and duration.
RA 10173                The Data Privacy Act of 2012, governing the collection and processing of personal data in the
                        Philippines.
PTMP                    The Public Transport Modernization Program administered by the Department of
                        Transportation (DOTr).
LTFRB                   Land Transportation Franchising and Regulatory Board - the national regulator of PUV
                        franchises.
Regression Model        A machine learning model that predicts a continuous value (travel time) from GPS and
                        historical trip data. The system uses a HistGradientBoostingRegressor trained on historical trip
                        data when a validated model artifact is configured.
Baseline ETA            A labeled distance/speed estimate (remaining route distance divided by usable speed) returned
                        while no validated trained model is available; it is not an AI/ML prediction.
Terminal Admin          The user responsible for creating and managing driver accounts along with their vehicles in the
                        Admin Web Portal; the ADMIN account role in the backend.
Supabase                The hosted platform that provides the system’s PostgreSQL database.
Alembic                 The database migration tool that applies ordered schema revisions to the PostgreSQL database.
Expo / EAS              The React Native toolchain and build service used for the Driver and Commuter Mobile Apps.
UniSMS                  The SMS provider used to deliver one-time codes to Philippine mobile numbers.
Trip Route History      The record of a driver’s past trips and the path taken on each, based on the GPS pings of the
                        trip; available to the driver.




                                                         7
1.5. Document Overview
      This SRS is organized as follows: Section 2 (Overall Descriptions) situates the system
within its operating context; Section 3 (Use Cases) and Section 4 (User Stories) describe how
each user role interacts with the system; Section 5 (Functional Requirements) groups what the
system must do under its ten system modules, and Section 6 (Non-Functional Requirements)
states the qualities it must exhibit; Section 7 (System Architecture) and Section 8 (Interface
Requirements) describe the system’s technical structure; Section 9 (Data Requirements) defines
the data model and its integrity, backup, and migration provisions; Sections 10 and 11 describe
how the system will be tested, including the system test cases, and formally accepted; and the
remaining sections provide references, diagrams, the requirement traceability matrix, the source
cross-reference, and the full Database Matrix.


1.6. Sustainable Development Goals (SDGs) Alignment
      This project supports United Nations Sustainable Development Goal 9 (Industry,
Innovation, and Infrastructure) by introducing an accessible digital innovation to a local public
transportation system, and Sustainable Development Goal 11 (Sustainable Cities and
Communities) by improving access to safe, reliable, and information-rich public transport for the
residents of Ormoc City, particularly the student and daily commuters who rely on PUVs as their
primary mode of transportation.


1.7. Gender and Development (GAD) Compliance
     The system is designed to be gender-inclusive and equally accessible to all users regardless
of gender. The commuter-facing application requires no account registration or personal
information, and its passenger queue stores only an opaque session token, minimizing exposure of
any user’s personal data. Interview and survey instruments used during requirements gathering
were administered without gender-based restriction, and features such as real-time tracking and
delay notices are intended to improve commuting safety and convenience for all commuters,
including women and other riders who travel during late hours.




                                               8
2. OVERALL DESCRIPTIONS
2.1. Product Perspective
      The Smart Public Transport Tracking and Commuter Information System is a standalone
platform made up of a FastAPI backend with a PostgreSQL database hosted on Supabase, an
Admin Web Portal built with ReactJS and Tailwind CSS, and two mobile applications built with
React Native (Expo) for Android and iOS: the Driver Mobile App and the Commuter Mobile
App. It is developed mainly to give commuters access to the live tracking of multicabs operating
from the Ormoc City Public Terminal, using live GPS feeds from the drivers’ own smartphones,
and to provide ETA estimates to Drivers and Commuters. The system is designed to complement, not replace, the regulatory
framework of the Department of Transportation’s (DOTr) Public Transport Modernization
Program (PTMP) by extending GNSS-based monitoring benefits to a commuter-facing use case at
the local terminal level, without requiring dedicated GNSS/AVL hardware.

     The backend is the shared application boundary: the mobile and web clients communicate
with it over HTTPS, the Driver app additionally opens an authenticated WebSocket for
server-pushed events, and PostgreSQL is the durable source of truth (see Section 7).


2.2. Product Features
 ●   Authentication with role-based access, login, mandatory initial password setup, password
     recovery by one-time code (email or SMS), and signed-in password change with
     current-password verification (SMS code for Drivers).
 ●   Account management: the Terminal Admin creates and manages driver accounts, and
     drivers manage their own permitted profile details.
 ●   Vehicle management: creating, modifying, and storing vehicle data linked to their owners,
     including borrowed vehicles.
 ●   GPS and live tracking: recording driver trip locations and showing live vehicles on the
     commuter map.
 ●   Trip management: starting, pausing, resuming, completing, and reviewing trips, including
     the Trip Route History and the Driver daily dashboard.
 ●   Route data: route information and geometry for trips and maps, fixed and seeded for the five
     routes.
 ●   Passenger queue: commuters inside the terminal geofence join a route queue, which updates
     the driver’s passenger count.
 ●   Delay notice: a driver’s trip pause reason shared with commuters on that route.
 ●   ETA prediction: remaining travel time shown in the Driver and Commuter apps, using the
     trained AI regression model when a validated artifact is configured, a labeled distance/speed
     baseline when valid inputs permit, and an unavailable state otherwise.



                                               9
 ●   Audit and notifications: recording supported account and system actions and delivering
     in-app notifications and security emails.


2.3. User Classes and Characteristics
User classes are listed from the highest to the most basic system privilege, per the adviser’s
directive:

2.3.1 Terminal Admin
      Highest system privilege. Responsible for creating and managing driver accounts along with
their vehicles in the Admin Web Portal, including modifying, suspending, and reactivating them,
and for reviewing the audit logs. The Terminal Admin portal has three pages (Users, Audit Logs,
and Profile Information) and no dashboard, live map, or trip history, and no other terminal staff
accounts are supported. The initial Terminal Admin account is created through a database seed
together with the fixed route and terminal geofence data, and its default credentials must be
changed before deployment. Basic to moderate computer literacy is assumed.

2.3.2 Driver
      The user who runs a multicab and feeds the live GPS locations for the live map vehicle feed.
Uses a mobile-optimized interface to sign in, set or recover a password, start, pause, resume, and
end trips (which automatically transmits GPS location), broadcast a delay notice when pausing,
view trip logs and the path taken on past trips, see the daily dashboard and the passenger-queue
count, maintain permitted profile details, and read notifications. A driver account can only be
created by the Terminal Admin. Only basic smartphone literacy is assumed, so the interface must
require minimal input while driving or waiting.

2.3.3 Commuter
      The system’s largest and least technical user group, who view and access the Commuter
Mobile App for live map viewing and tracking. The commuter needs no account: the app is used
without registration to view routes, live vehicle locations, and delay notices, and to join the
terminal queue when inside the terminal geofence. No account, technical background, or prior
training is assumed.


2.4. Operating Environment
      The back end is built with Python (3.11 or later) and FastAPI, run with Uvicorn, and
provides REST endpoints and WebSocket connections for authentication, role-based access
control, GPS data ingestion, trip processing, ETA estimation, and live updates. Its relational
database is PostgreSQL hosted on Supabase, accessed through SQLAlchemy, with schema
changes managed by Alembic migrations. Authentication uses JWT access credentials with
hashed passwords. The Admin Web Portal is a ReactJS (React 19, React Router, Vite) application
styled with Tailwind CSS for modern desktop and tablet browsers, using Leaflet for its maps. The


                                               10
Driver Mobile App and Commuter Mobile App are React Native (Expo, Expo Router)
applications built with EAS, using device location services, secure local storage, and a native
Mapbox map.

      The AI regression model is a HistGradientBoostingRegressor trained on historical trip data,
including the GPS feeds of each route trip and its total trip duration, and the ETA Prediction
module uses it when a compatible, validated artifact is configured through ETA_MODEL_PATH;
otherwise the module returns the labeled distance/speed baseline, or an unavailable state when the
GPS fix or route geometry is missing or stale. Route distances use an OSRM route-distance
integration, email verification and notices use SMTP, and SMS one-time codes use the UniSMS
service. Vehicle location is captured using the smartphone’s built-in GPS/GNSS sensor while the
trip screen is in the foreground; no dedicated GNSS/AVL hardware is used.


2.5 Design Constraints
 ●   The project must be delivered within a fixed academic development timeframe, requiring an
     Agile Scrum methodology to manage development scope and prevent scope creep.
 ●   The system does not include dedicated GNSS/AVL hardware; all vehicle location data
     depends on the driver’s personal smartphone and its data connection.
 ●   The system is limited to the five major routes (Valencia, Sabang Bao, Albuera, Puertobello, and
     Montebello) and to multicabs operating from the Ormoc City Public Terminal; buses,
     jeepneys, and tricycles are excluded, since tricycles operate under separate barangay-level
     permits rather than the terminal’s centralized, LTFRB-franchised system.
 ●   The system does not count passengers during a route and does not queue passengers
     automatically; the passenger queue applies only inside the terminal geofence.
 ●   The system does not include terminal administration operations such as dispatch ticketing,
     system-based driver credential verification, vehicle monitoring, and digitalized dispatch
     records and logging.
 ●   Driver accounts can be created only by the Terminal Admin, and commuters have no
     accounts.
 ●   Route geometry (such as the start and end points of each route) and the terminal geofence
     points are fixed and are seeded together with the Terminal Admin account; no client
     application can edit them.
 ●   The system does not provide fare information or integrated online payment, and does not
     support passenger booking or reservations.
 ●   The AI model is limited to arrival time estimation; arrival-delay-cause prediction is outside
     the scope of the system, and delay notices are entered by the driver.
 ●   GPS capture occurs while the trip screen of the Driver Mobile App is in the foreground.
     Commuter updates (live vehicles and delay notices) are obtained by polling about every 10
     seconds, not by push notifications.




                                               11
 ●   WebSocket connections are held in backend process memory, so more than one backend
     worker requires shared messaging for cross-worker delivery.
 ●   The database is PostgreSQL hosted on Supabase.


2.6 Assumptions and Dependencies
 ●   The Ormoc City Public Terminal administration will continue to cooperate with the research
     team during design, pilot deployment, and evaluation.
 ●   Drivers on the five routes have a smartphone capable of running the Driver Mobile App,
     maintain a data connection for most of their route, and keep the trip screen in the
     foreground.
 ●   Commuters have a smartphone capable of running the Commuter Mobile App, with location
     permission for the map and queue features.
 ●   Drivers will pause the trip in the app and choose to broadcast whenever a delay occurs, since
     delay information is entered by the driver.
 ●   Historical trip data, including route trip GPS feeds and total trip duration, is sufficient (at
     least 30 distinct completed trips and 200 GPS snapshots) to train and keep the ETA model
     accurate.
 ●   The five routes are representative enough of terminal operations to validate the system
     before any wider rollout, and the seeded pilot route coordinates and fallback distances are
     verified before production.
 ●   SMTP and SMS provider credentials, the Mapbox credentials, and the Supabase
     configuration are set up for the deployed system, and each target database has been migrated
     to the Alembic head.


2.7 Stakeholders
      Stakeholders are grouped into Primary Stakeholders, who are the system’s intended end
users and main beneficiaries, Secondary Stakeholders, who are the users who operate the system,
and External Stakeholders, who are organizations that influence, regulate, or have an interest in
the system but do not directly use its features during normal operations.

Primary Stakeholders
 ●   Commuters – the primary end users and main beneficiaries of real-time vehicle tracking,
     route information, delay notices, and the terminal queue.

Secondary Stakeholders
 ●   Terminal Admin – creates and manages driver accounts along with their vehicles and
     reviews audit logs.
 ●   Drivers – run the multicabs, transmit live GPS location, broadcast delay notices through the
     Driver Mobile App, and review their own trips.



                                                12
External Stakeholders
 ●   Land Transportation Franchising and Regulatory Board (LTFRB) – the national regulator of
     PUV franchises, with an indirect interest in improved fleet monitoring and route
     compliance.
 ●   Department of Transportation (DOTr) – oversees the Public Transport Modernization
     Program (PTMP), which this system complements at the local terminal level.




                                             13
3. USE CASES
3.1 UC-01: Start Trip and Transmit GPS Location
Actor: Driver
Description: Allows the driver to start a route-based, one-way trip through the Driver Mobile
App, initiating real-time GPS transmission for live vehicle tracking and ETA estimation in the
Driver app. No dispatch ticket is required.
Preconditions: The driver has a registered, active account, has completed initial password setup,
is linked to a multicab, has location services enabled on their smartphone, and neither the driver
nor the vehicle has an incomplete trip.
Trigger: The driver is ready to depart on a route (outgoing from the terminal, or returning).
Main Success Scenario
1. The driver logs into the Driver Mobile App.
2. The driver selects an active route and a direction (outgoing or returning).
3. The driver starts the trip.
4. For an outgoing trip, the app obtains a fresh GPS fix and the system checks that the fix is
   inside the terminal geofence; a returning trip needs no such check.
5. The system creates a trip record with the driver, vehicle, route, direction, and departure time.
6. While the trip screen is in the foreground, the app requests a GPS fix about every five seconds
   and uploads it, and the system keeps the driver’s latest location up to date.
7. The vehicle’s live location becomes visible on the Commuter Mobile App, and the Driver app
   shows the AI-generated ETA.
8. Upon reaching the destination, the driver ends the trip; the system stores the arrival time,
   duration, distance, and speed, marks the trip complete, and shows a trip summary.
Alternative Flows
   A1 – Start Rejected: If the route is inactive, the vehicle is unavailable or under maintenance,
   the vehicle already has an incomplete trip, or an outgoing start has no fresh fix inside the
   terminal geofence, the system refuses to start the trip and tells the driver why.
   A2 – No Fresh Fix: If the device cannot provide a current position, the app shows the location
   as unavailable or stale and does not reuse the previous coordinate.
   A3 – Upload Failure: If a GPS upload fails, the app continues with the next fix; pings missed
   during the network loss are absent from the server trip history.
   A4 – 24-Hour Limit: If the trip is still active after 24 hours, the system completes it
   automatically.
Postconditions




                                                 14
 ●    Normal Flow: Trip information is saved, GPS history is recorded, and the completed trip
      becomes available in the driver’s Trip Logs.
 ●    Postcondition for A1: No trip is created.
 ●    Postcondition for A3: The trip continues and the path shows no pings for the period of the
      outage.
 ●    Postcondition for A4: The trip is marked complete without a driver action.


3.2 UC-02: View Routes and Live Vehicle Information
Actor: Commuter
Description: Allows commuters to view available routes and real-time vehicle information and
delay notices in the Commuter Mobile App without requiring account registration.
Preconditions: The commuter has internet access; at least one vehicle on a route may or may not
have an active trip.
Trigger: The commuter wants to check the location or estimated arrival time of a ride before or
while waiting.
Main Success Scenario
1. The commuter opens the Commuter Mobile App.
2. The app shows the commuter’s human-readable location where available and the active public
   routes.
3. The commuter selects a route.
4. The app shows the route’s origin, destination, and distance, and the active vehicles and their
   live locations.
5. If a driver has broadcast a pause on the route, the app shows the delay notice with its reason.
6. Where fresh data allows, the map shows a nearby approaching vehicle.
Alternative Flows
     A1 – No Active Vehicle: If no vehicle is currently active on the selected route, the app
     informs the commuter that no live vehicle data is currently available.
     A2 – Location Unavailable: If location permission is denied or GPS is unavailable, the app
     explains this and does not misstate the commuter’s location.
     A3 – Stale Data: If vehicle or notice data is stale, the app indicates this rather than implying a
     current update.
Postconditions
 ●    Normal Flow: The commuter obtains real-time transport information without authentication;
      the live map refreshes about every 10 seconds.
 ●    Postcondition for A1: Commuters can check anytime if there will be active vehicles on their
      selected route.




                                                  15
3.3 UC-03: Pause Trip and Broadcast Delay Notice
Actor: Driver
Description: Allows the driver to pause an active trip, give a reason for the delay, and choose to
broadcast it to commuters. GPS transmission continues during the pause.
Preconditions: The driver is logged in to the Driver Mobile App and has an active trip.
Trigger: The driver must stop because of traffic, an accident, a road incident, or another
disruption.
Main Success Scenario
1. The driver taps “Pause Trip.”
2. The app offers a list of delay reasons (including “Nothing’s wrong”) and, for Others, a details
   field to be filled in only when the vehicle is safely stopped.
3. The driver chooses whether to broadcast the delay to commuters and confirms.
4. The system stores a pause event with the reason, details, broadcast choice, and pause time.
5. If the driver chose to broadcast, the Commuter Mobile App shows the delay notice on the
   matching route when it next polls.
6. When the driver taps “Resume Trip,” the system records the resume time and the notice stops
   being shown as active, and an ended trip no longer shows its notice.
Alternative Flows
     A1 – No Broadcast: If the driver pauses without broadcasting, the pause is recorded but
     commuters see no notice.
Postconditions
 ●    Normal Flow: The pause is saved with its resume time; commuters see the notice only while
      it is active or recently resumed.
 ●    Postcondition for A1: The pause is available for trip records only.


3.4 UC-04: Join the Terminal Passenger Queue
Actor: Commuter
Description: Allows a commuter at the terminal to register presence for a route so that drivers can
see how many commuters are waiting. This is not a reservation or a ticket.
Preconditions: The commuter’s device is inside the terminal geofence with location permission,
and at least one route is active.
Trigger: The app shows the route prompt when the commuter is at the terminal.
Main Success Scenario
1. The app shows the route prompt only inside the terminal geofence.
2. The commuter selects a route and confirms.
3. The system validates the coordinates against the terminal geofence and creates an anonymous
   queue entry with an opaque session token.

                                                 16
4. The app shows processing and success states and returns to the live map.
5. About every 30 seconds, while the app is in the foreground, the app sends a presence
   heartbeat.
6. When the commuter leaves the geofence, the next heartbeat deactivates the queue entry.
Alternative Flows
     A1 – Dismiss: The commuter selects “No thanks” and the prompt is hidden for the current
     terminal visit.
     A2 – Stale Entry: If the app closes without leaving, the entry is no longer counted after two
     minutes without a heartbeat.
Postconditions
 ●    Normal Flow: The entry is counted while it is active and fresh, and it holds no personal data.
 ●    Postcondition for A2: The active count excludes the stale entry.


3.5 UC-05: Manage Driver Accounts and Vehicles
Actor: Terminal Admin
Description: Allows the Terminal Admin to create Driver accounts together with their vehicles,
modify driver and vehicle details, and suspend or reactivate Driver accounts. No registration is
available to drivers or commuters, and no additional terminal staff accounts are supported.
Preconditions: The Terminal Admin is logged in to the Admin Web Portal with the Terminal
Admin account.
Trigger: A new driver needs system access, or an existing driver account or vehicle record needs
to be updated, suspended, or reactivated.
Main Success Scenario
1. The Terminal Admin opens the Users page and selects “Add New Driver” or selects an
   existing driver.
2. The Terminal Admin enters the driver’s name, phone number, optional email, and license
   number and expiry.
3. The Terminal Admin creates a new vehicle (type fixed to Multicab) or selects an eligible
   existing multicab to be borrowed, which preserves the vehicle’s owner.
4. The system validates all fields and checks that the phone number, license number, plate
   number, and body number are unique.
5. The system creates the account with a temporary password and a first-use flag, the driver
   profile, and the vehicle link as one operation, and writes an audit record.
6. To change an existing record, the Terminal Admin modifies the permitted driver or vehicle
   fields, or suspends or reactivates the driver after confirming the identified driver.
Alternative Flows




                                                17
     A1 – Duplicate or Invalid Data: If a phone number, license number, plate number, or other
     field is duplicated or invalid, the system rejects the entry, leaves no partial record, and
     prompts the Terminal Admin to correct it.
     A2 – Account Suspension: The Terminal Admin suspends a driver; the system revokes the
     driver’s ability to log in while retaining historical records.
Postconditions
 ●    Normal Flow: The driver can log in and must set a new password before using protected
      functions.
 ●    Postcondition for A1: The Terminal Admin corrects the entry and resubmits; nothing was
      created.
 ●    Postcondition for A2: The suspended driver can no longer log in, but trip and audit records
      remain intact.


3.6 UC-06: View Audit Logs and Profile Information
Actor: Terminal Admin
Description: Allows the Terminal Admin to review the audit records of account and system
actions and to view the basic profile information of the Terminal Admin account.
Preconditions: The Terminal Admin is logged in with valid credentials.
Trigger: The Terminal Admin wants to check who changed an account or vehicle and when.
Main Success Scenario
1. The Terminal Admin opens the Audit Logs page.
2. The system shows the actor, action, target, time, and outcome of the recorded account and
   system actions.
3. The Terminal Admin opens the Profile Information page to view the basic information of the
   Terminal Admin account.
Alternative Flows
     A1 – No Data Available: If no audit record exists, the page shows an empty state.
Postconditions
 ●    Normal Flow: The Terminal Admin has a record of account and system actions; audit
      records stay separate from trip records.
 ●    Postcondition for A1: The Terminal Admin checks again after the next recorded action.


3.7 UC-07: Log In, Set Initial Password, and Recover Password
Actor: Driver, Terminal Admin
Description: Allows a user to sign in to the correct portal, complete the mandatory first password
change, and recover access with a one-time code.




                                                18
Preconditions: The account exists and is active; for recovery, the account has a registered email
address or mobile number.
Trigger: The user opens the Driver Mobile App or the Admin Web Portal, or has forgotten the
password.
Main Success Scenario
1. The user enters the username (the phone number for drivers) and password.
2. The system verifies the credentials, the account status, and that the role matches the portal.
3. If the account still requires its initial password setup, the system blocks protected functions
   and asks for a new password.
4. The user sets and confirms a new password that meets the strength rules.
5. The system stores the new password hash, clears the first-use flag, and opens the home screen.
Alternative Flows
     A1 – Invalid Login: An unknown account, a disabled or suspended account, or a role
     mismatch returns “Account doesn’t exist,” a wrong password for an active account returns
     “Incorrect password,” and neither returns a token.
     A2 – Forgot Password: The user requests a one-time code by email or mobile number, enters
     it, and sets a replacement password. Resends wait 60 seconds, and a three-minute cooldown
     applies after three sends.
     A3 – Logout: The user logs out and the stored token is cleared.
     A4 – Change Password: A signed-in Driver opens the profile, enters the current password,
     requests and enters the SMS code, and sets and confirms a new password; a signed-in
     Terminal Admin confirms the current password and sets a new one.
Postconditions
 ●    Normal Flow: The user is authenticated and the password is no longer a temporary one.
 ●    Postcondition for A2: The password is replaced and the one-time reset token can no longer
      be used.
 ●    Postcondition for A4: The password is replaced only after the current password and, for a
      Driver, the SMS code are verified.


3.8 UC-08: View Trip Route History, Dashboard, Queue Count, and
Notifications
Actor: Driver
Description: Allows the driver to review the day’s performance and past trips, see how many
commuters are waiting, read notifications, and maintain permitted profile details.
Preconditions: The driver is logged in to the Driver Mobile App.
Trigger: The driver opens Home, Trip Logs, Notifications, or Profile.
Main Success Scenario



                                                 19
1. The driver opens Home and sees today’s completed trips, distance, average speed, recent trips,
   and GPS readiness.
2. Home shows the waiting-commuter count for the driver’s current route; WebSocket updates
   arrive quickly and periodic refresh is the fallback.
3. The driver opens Trip Logs, filters by date, and opens a trip to see its recorded path.
4. The driver opens Notifications and marks items as read.
Alternative Flows
     A1 – Count Unavailable: If the count cannot be retrieved, the app shows an unavailable state
     instead of zero.
     A2 – Update Profile: The driver opens Profile, views personal and vehicle details, and edits
     permitted contact details; a changed email is saved only after the code sent to the new address
     is verified.
Postconditions
 ●    Normal Flow: The driver has current figures, and unavailable data is never shown as zero.
 ●    Postcondition for A1: The count refreshes when the connection returns.
 ●    Postcondition for A2: The old email stays in place until the new one is verified.




                                                 20
4. USER STORIES
      The user stories below describe user goals and acceptance criteria for the Driver app,
Commuter app, and Admin web portal. They are grouped into epics, and each story traces to the
requirements of Sections 5 and 6. Use the System Test Cases (Section 10.7) for end-to-end
verification.


4.1 Epic A — Authentication and Account Access

US-AUTH-001 — Driver sign-in
Story: As a Driver, I want to sign in with my phone-based username and password so that I can
use my own protected trip and profile functions.
Acceptance criteria:
 ●   Valid Driver credentials create a Driver session and open the appropriate Driver app flow.
 ●   Unknown accounts, inactive accounts, and use of credentials from the wrong portal are
     rejected with the same “Account doesn’t exist” response, and a wrong password for an
     active account returns “Incorrect password.”
 ●   A rejected login does not return an access token or protected account data.

Traceability: FR-01, NFR-SEC-01

US-AUTH-002 — Required initial password setup
Story: As a newly created Driver, I want to set a new password before using the app so that my
temporary account password is not my continuing credential.
Acceptance criteria:
 ●   While must_change_password is true, ordinary protected Driver functions remain
     inaccessible.
 ●   A valid initial password change updates the account flag to false and permits normal app
     use.
 ●   An invalid password leaves the account requirement unchanged and gives useful validation
     feedback.

Traceability: FR-02, NFR-SEC-02

US-AUTH-003 — Recover password with OTP
Story: As a Driver who cannot sign in, I want to verify a code sent to my registered email or
phone and set a new password so that I can recover access without staff resetting it manually.
Acceptance criteria:
 ●   A code is sent only through a configured email or SMS provider to an account’s registered
     recovery destination.



                                                21
 ●   A valid, unexpired code allows the Driver to set and confirm a valid new password.
 ●   An incorrect or expired code, or a mismatched password confirmation, does not change the
     password.
 ●   Provider credentials, plaintext OTPs, and plaintext passwords are not returned in client
     responses or logs.
 ●   Resend cooldown is enforced: 60 seconds between sends and a three-minute cooldown after
     three sends.

Traceability: FR-03, FR-05, FR-06, NFR-SEC-03, NFR-SEC-04

US-AUTH-004 — Safely end a session
Story: As a Driver, I want to log out and have my saved session cleared so that another person
using my phone cannot access my account.
Acceptance criteria:
 ●   Logout removes the locally stored access token.
 ●   Returning to a protected screen after logout requires authentication.
 ●   A temporary failure while restoring a session results in a recoverable loading or error state
     rather than a permanent blank screen.

Traceability: FR-07, NFR-REL-05

US-AUTH-005 — Change my password while signed in
Story: As a Driver, I want to change my password from my profile after verifying my current
password and an SMS code so that no one else can change it from my phone.
Acceptance criteria:
 ●   The Driver must enter the current password before a code is sent.
 ●   A valid, unexpired SMS code and a confirmed new password that meets the strength rules
     are required before the password changes.
 ●   A wrong or expired code, or a mismatched confirmation, leaves the password unchanged.
 ●   The 60-second resend cooldown and the three-minute cooldown after three sends apply.

Traceability: FR-03, FR-05, FR-06, FR-04


4.2 Epic B — Terminal Admin Driver and Vehicle Management

US-ADMIN-001 — Create a Driver and a vehicle
Story: As a Terminal Admin, I want to create a Driver account with a new multicab in one guided
flow so that the Driver can use the app with a valid vehicle association.
Acceptance criteria:
 ●   The form collects required Driver, contact, license, and vehicle details and validates them
     before submission.


                                                22
 ●   New-vehicle creation sets vehicle type to Multicab in this workflow.
 ●   The Driver and vehicle are linked only if the backend transaction succeeds; failure does not
     leave partial records.
 ●   The new account requires initial password setup.

Traceability: FR-09, FR-13, FR-14, FR-17, FR-18

US-ADMIN-002 — Assign a borrowed multicab
Story: As a Terminal Admin, I want to associate an eligible existing multicab with a borrowing
Driver while preserving its owner so that a borrowed vehicle is represented once and ownership
remains clear.
Acceptance criteria:
 ●   The selection list contains only eligible existing multicabs.
 ●   Assignment references the existing vehicle record; it does not duplicate the vehicle or
     replace its canonical owner.
 ●   Vehicle ownership and borrower association remain distinguishable in stored data and
     relevant views.
 ●   Invalid or conflicting assignments are rejected without partial changes.

Traceability: FR-17, FR-19

US-ADMIN-003 — Maintain Driver access and regulatory details
Story: As a Terminal Admin, I want to view Driver details, update permitted license and vehicle
regulatory information, and suspend or reactivate an account so that I can maintain operational
eligibility and access.
Acceptance criteria:
 ●   The Terminal Admin can view a Driver’s account and associated vehicle details.
 ●   Authorized edits cover the permitted license and vehicle fields; invalid or duplicate values
     are rejected.
 ●   Suspending a Driver blocks subsequent access; reactivation restores eligible access.
 ●   Supported changes record the actor, action, target, and timestamp in audit history.

Traceability: FR-12, FR-16, FR-18, FR-67, FR-68

US-ADMIN-004 — Review audit data
Story: As a Terminal Admin, I want to review audit information and my own profile so that I can
investigate supported account actions.
Acceptance criteria:
 ●   The Admin Web Portal provides the Users, Audit Logs, and Profile Information pages.
 ●   Trip and GPS history is distinguishable from audit history.
 ●   Empty, zero, and unavailable values are presented distinctly where supported.


                                                23
 ●   Access is enforced by the backend, not only by hiding UI controls.
 ●   Dispatch operations, ticket issuance, dispatcher assignment, and incident reporting are not
     offered in the current portal.

Traceability: FR-15, FR-16, FR-40, FR-68, FR-69, FR-70


4.3 Epic C — Driver Profile and Trip Operations

US-DRIVER-001 — View and update my profile
Story: As a Driver, I want to view my personal details and associated vehicle and update the
personal fields I am permitted to change so that my account information stays current.
Acceptance criteria:
 ●   The profile shows the signed-in Driver’s own details and associated vehicle plate where one
     exists.
 ●   Phone input contains exactly 11 numeric digits before it can be submitted.
 ●   A changed email is saved only after successful OTP verification of the new address.
 ●   The Driver cannot use profile requests to alter Admin-controlled regulatory fields.

Traceability: FR-13, FR-14, FR-18, FR-19

US-DRIVER-002 — Select route and trip direction
Story: As a Driver, I want to choose an active route and whether I am travelling outgoing or
returning so that each one-way leg is recorded accurately without a dispatch ticket.
Acceptance criteria:
 ●   Only active routes are offered for a new trip.
 ●   A new trip stores the authenticated Driver, associated vehicle, selected route, and selected
     direction.
 ●   Each outgoing or returning leg is a separate trip record; completion is not used as the
     direction value.
 ●   A route, ticket, or dispatch record is not required to start a trip.

Traceability: FR-32, FR-41, FR-42, FR-45

US-DRIVER-003 — Start a trip under the right conditions
Story: As a Driver, I want the app to check the selected route, vehicle availability, active-trip
state, and, for outgoing trips, a fresh GPS fix inside the terminal geofence so that the trip starts
with valid operational data.
Acceptance criteria:
 ●   Outgoing trip start requires a fresh GPS fix inside the configured terminal geofence.
 ●   Returning trip start does not require the Driver to be inside the terminal geofence.



                                                  24
 ●   An inactive route, unavailable vehicle, or conflicting active trip is rejected with no duplicate
     trip created.
 ●   A successful start opens the active-trip view and persists the trip.

Traceability: FR-33, FR-34, FR-44

US-DRIVER-004 — Track and complete an active trip
Story: As a Driver, I want my active trip to record fresh GPS samples and let me end the trip with
a summary so that the route and trip measurements can be reviewed later.
Acceptance criteria:
 ●   While the trip screen is foregrounded and location is available, the app requests and uploads
     GPS fixes approximately every five seconds.
 ●   GPS writes are associated with the authenticated Driver’s active trip; unauthorized or
     completed-trip samples are rejected.
 ●   The app does not treat an old fix as a new current location.
 ●   Ending a trip persists completion and available time, distance, and speed data.
 ●   Trip history displays ordered recorded samples as the traveled path; absent data is not
     fabricated.

Traceability: FR-24, FR-25, FR-26, FR-36, FR-38, FR-70

US-DRIVER-005 — Pause a trip and optionally notify commuters
Story: As a Driver, I want to pause during a delay, choose a reason, optionally add details and
broadcast it, then resume so that commuters can understand a route interruption.
Acceptance criteria:
 ●   The Driver can pause and resume an active trip.
 ●   Pause reason and optional “Others” details are stored with the pause event.
 ●   The Driver can choose not to broadcast; a non-broadcast pause is not exposed publicly.
 ●   A broadcast notice is associated with the trip’s route and shows its reason, details, and pause
     state to commuters while valid.
 ●   GPS sampling continues during the pause whenever the app can obtain a fresh fix.

Traceability: FR-35, FR-56, FR-57

US-DRIVER-006 — Review trips and daily metrics
Story: As a Driver, I want to see today’s completed trip count, measured distance and available
speed metrics, then review past trips and their GPS paths so that I can understand my recorded
activity.
Acceptance criteria:
 ●   Outgoing and returning completed legs count separately for the current Asia/Manila date.



                                                 25
 ●   Metrics use persisted trip data; incomplete or missing measurements are not presented as
     measured values.
 ●   Recent trips show the current-day records and trip history supports date filtering.
 ●   Opening a trip shows its details and route trace when GPS samples are available.

Traceability: FR-38, FR-39

US-DRIVER-007 — View notifications and passenger presence count
Story: As a Driver, I want to retrieve my notifications and see the current commuter presence
count for my operating route so that I can stay informed about account messages and passengers
waiting.
Acceptance criteria:
 ●   The Driver can list and mark their own notifications as read; another account’s notification
     is inaccessible.
 ●   The displayed queue value represents active, non-stale app sessions for the Driver’s current
     route, not a verified headcount.
 ●   Connected clients receive count changes when possible; REST refresh recovers after a
     WebSocket interruption.
 ●   A failed count request is shown as unavailable, not as zero.

Traceability: FR-40, FR-52, FR-53, FR-54, FR-71, FR-72


4.4 Epic D — Commuter Discovery and Queue Presence

US-COMM-001 — Explore routes and live vehicles
Story: As a Commuter, I want to view active routes, live vehicle positions, and my own current
location so that I can understand nearby transport options.
Acceptance criteria:
 ●   The map displays active public routes and current vehicle data available from the backend.
 ●   Device location follows a fresh device GPS fix and shows a human-readable address when
     reverse geocoding is available.
 ●   Public vehicle information does not expose Driver account credentials or private contact
     details.
 ●   Stale or unavailable location data is not presented as current.

Traceability: FR-28, FR-30, FR-45, NFR-ACC-01

US-COMM-002 — Get a route prompt at the terminal
Story: As a Commuter inside a terminal geofence, I want to be prompted to choose a route and
either join its waiting count or decline so that I can indicate my intent without creating an account.
Acceptance criteria:


                                                 26
 ●   The route prompt appears only when the device is inside the configured terminal geofence.
 ●   The Commuter can select an active route, proceed, or choose “No thanks.”
 ●   Declining dismisses the prompt for the current terminal visit and does not create a queue
     entry.
 ●   Prompt behavior uses current location and terminal configuration rather than a hard-coded
     terminal assumption.

Traceability: FR-47, FR-48

US-COMM-003 — Join and leave an anonymous queue session
Story: As a Commuter, I want to confirm my selected route and have my anonymous presence
counted while I am waiting at the terminal so that the Driver can see an approximate waiting
count.
Acceptance criteria:
 ●   Confirming creates an opaque route and terminal queue session without requiring identity or
     personal data.
 ●   Foreground heartbeat refreshes presence approximately every 30 seconds.
 ●   Leaving the geofence deactivates the entry when a location update is received; inactive
     entries and entries stale over two minutes are excluded from the count.
 ●   One queue entry represents one active commuter-app session, not a verified number of
     people or an inferred group size.
 ●   App or network failures do not show an unavailable count as zero.

Traceability: FR-48, FR-50, FR-51, FR-52, FR-54

US-COMM-004 — Notice approaching vehicles and trip delays
Story: As a Commuter, I want to see when a current vehicle is approaching and receive an active
route-matched delay notice so that I can make an informed decision while waiting.
Acceptance criteria:
 ●   The approaching cue appears only when current commuter location and sufficiently fresh
     vehicle data support the approach determination.
 ●   A delay notice appears only when the Driver chose to broadcast it and the notice matches the
     selected route.
 ●   Notice content reflects the stored reason, details, and pause and resume state.
 ●   Stale vehicle or notice data is not presented as live or current.

Traceability: FR-31, FR-56, FR-57, NFR-ACC-05




                                                 27
4.5 Epic E — Reliability and Future Capability

US-ETA-001 — Provide validated model-based ETA
Story: As a Driver or Commuter, I want an ETA based on validated trip data so that I can
plan around an active trip or upcoming ride.
Acceptance criteria:
 ●   The system uses a trained model evaluated against held-out historical trips before labeling
     its result as AI/ML ETA.
 ●   The ETA response includes enough status and source information to distinguish model
     output, fallback estimate, and unavailable state.
 ●   Stale or missing location or route geometry does not produce a misleading precise arrival
     estimate.
 ●   Accuracy acceptance thresholds are defined and approved before release.

Traceability: FR-59, NFR-ACC-03

US-SCALE-001 — Deliver live events across backend instances
Story: As a Driver or Commuter, I want live queue and notice updates to reach me regardless of
which backend instance handles my connection so that the displayed state remains consistent as
the service scales.
Acceptance criteria:
 ●   Cross-instance event delivery uses shared messaging or an equivalent mechanism.
 ●   A WebSocket interruption can recover authoritative state through REST refresh.
 ●   Duplicate, delayed, or out-of-order events do not corrupt displayed queue or trip state.

Traceability: FR-53, NFR-REL-04, NFR-SCL-03




                                                28
5. FUNCTIONAL REQUIREMENTS
      Each functional requirement (FR) below is presented with its description, the rationale
grounding it in the study’s fieldwork findings and project decisions, and the acceptance criteria
used to verify it, grouped by the ten system modules: Authentication, Account Management,
Vehicle Management, GPS & Live Tracking, Trip Management, Route Data, Passenger Queue,
Delay Notice, ETA Prediction, and Audit & Notifications. Under each requirement ID, the small
print gives the repository requirement IDs (SRS-ND-…) that the requirement realizes; Appendix
E lists the full cross-reference.


5.1 Authentication Module
        ID                            Description                             Rationale           Priority        Acceptance Criteria
FR-01                 The system shall authenticate a Driver with      Keeps Terminal Admin      High        An account cannot log in to a
SRS-ND-AUTH-FR-001,   the phone-based username and password in         and Driver access                     portal that does not match its
SRS-ND-AUTH-FR-002    the Driver Mobile App and the Terminal           separate and avoids                   role; unknown, inactive, and
                      Admin in the Admin Web Portal through            revealing which portal an             mismatched accounts return the
                      role-based access, shall verify that the         account belongs to.                   same message; a wrong
                      account role matches the portal, shall                                                 password returns “Incorrect
                      validate the account status and role on every                                          password”; no failure returns a
                      protected request, and shall issue no token                                            token or protected data.
                      when authentication fails. Unknown
                      accounts, disabled or suspended accounts,
                      and a role mismatch shall return the same
                      “Account doesn’t exist” response, and a
                      wrong password for an active account of
                      that portal shall return “Incorrect
                      password.”
FR-02                 A newly created account shall require an         New accounts start with    High       A new account is blocked from
SRS-ND-AUTH-FR-003    initial password change before protected         a temporary password                  protected operations until a
                      app functions can be used; a successful          that the account owner                new password is set; an invalid
                      change shall set the first-use flag              must replace.                         password leaves the
                      (must_change_password) to false.                                                       requirement unchanged.
FR-03                 A user shall be able to recover account          Users who forget a       High         A valid code allows a reset; a
SRS-ND-AUTH-FR-004,   access by verifying a time-limited one-time      password must be able to              wrong or expired code does
SRS-ND-AUTH-FR-008    code sent to the registered email address or     regain access without                 not; early resends are refused;
                      Philippine mobile number and then setting        help from another user.               the reset token cannot be
                      and confirming a replacement password.                                                 reused.
                      Resends shall wait 60 seconds, with a
                      three-minute cooldown after three sends,
                      and the post-verification reset token shall be
                      single-use.
FR-04                 A signed-in Driver shall be able to change       A password change           High      A Driver password change
                      the password from the profile by verifying       while signed in must be               succeeds only with the correct
                      the current password, requesting and             protected as strongly as              current password and a valid,
                      verifying a one-time code sent by SMS, and       recovery, so that a lost or           unexpired SMS code; a wrong
                      setting and confirming a new password; a         shared phone cannot                   or expired code leaves the
                      signed-in Terminal Admin shall change the        change the credential.                password unchanged; early
                      password by verifying the current                                                      resends are refused.
                      password. The 60-second resend cooldown
                      and the three-minute cooldown after three
                      sends shall apply to the Driver’s SMS
                      codes.
        ID                            Description                             Rationale           Priority        Acceptance Criteria
FR-05                 The system shall deliver one-time codes for      Keeps secrets out of       High       In a configured environment
SRS-ND-AUTH-FR-007    password recovery and signed-in Driver           clients and keeps                     SMS and email codes are
                      password changes to Philippine mobile            recovery working across               delivered; no client bundle,
                      numbers through the configured UniSMS            both channels.                        API response, or log contains
                      service and to email addresses through the                                             provider credentials or codes.
                      configured SMTP service, shall keep



                                                                       29
         ID                             Description                            Rationale          Priority        Acceptance Criteria
                        provider tokens and credentials on the
                        backend only, and shall not expose codes or
                        credentials when a provider fails.
FR-06                   The system shall apply the configured           Protects credentials in  High        A weak password is rejected
SRS-ND-AUTH-FR-005      password-strength validation and shall not      compliance with the Data             and no response or log contains
                        return, log, or store plaintext passwords or    Privacy Act of 2012 (RA              a password or code.
                        one-time codes.                                 10173).
FR-07                   The system shall provide an authenticated       Shared or lost phones      Medium    After logout the stored token is
SRS-ND-AUTH-FR-006      logout that clears the app’s locally stored     should not stay signed in,           removed and protected screens
                        access token, and a temporary failure while     and valid credentials                require login.
                        restoring a session shall produce a             should not be silently
                        recoverable loading or error state rather       lost.
                        than a blank screen.
FR-08                   The system shall allow commuters to use The commuter survey               High       A commuter can view routes,
                        the Commuter Mobile App without account confirmed a                                  live vehicles, and delay notices
                        registration or user authentication.    registration-free                            and join the terminal queue
                                                                experience as a priority.                    without creating an account or
                                                                                                             logging in.




5.2 Account Management Module
         ID                             Description                            Rationale          Priority        Acceptance Criteria
FR-09                   The Terminal Admin shall be able to create      Driver accounts must be   High       One submission creates the
SRS-ND-ADMIN-FR-001     a Driver account, together with the driver’s    created before drivers               account, the driver profile, and
                        vehicle, in one guided workflow that            can access the Driver                the vehicle; it fails to save, and
                        collects the driver’s name, phone number,       Mobile App, and every                leaves no partial record, if
                        optional email, and license number and          driver runs a vehicle.               required fields are missing or
                        expiry.                                                                              the phone number, license
                                                                                                             number, plate number, or body
                                                                                                             number is a duplicate.
FR-10                   Driver accounts shall be created only by the    Drivers play an           High       No registration endpoint or
                        Terminal Admin; drivers shall not be able       important role in the                screen is available to drivers or
                        to register accounts on their own, and the      system, and restricting              commuters; a request to create
                        Commuter Mobile App shall provide no            account creation prevents            an account without Terminal
                        registration.                                   random user accounts                 Admin authorization is refused.
                                                                        and misleading live map
                                                                        feeds.
FR-11                   The Terminal Admin shall be able to             Driver details change     Medium     A modification is saved, shown
                        modify a Driver account (name, contact          over time, and regulatory            in the driver’s record, and
                        details, and license number and expiry)         fields are                           audited; duplicates are rejected
                        through the Admin APIs.                         Admin-controlled.                    and unrelated personal details
                                                                                                             are unchanged.
FR-12                   The Terminal Admin shall be able to view        Access must be withheld High         A suspended driver cannot log
SRS-ND-ADMIN-FR-003     Driver account details and the associated       or restored when a driver            in; reactivation restores access;
                        vehicle, and to suspend and reactivate a        should or should no                  trip and audit history remain
                        Driver account after the identified driver      longer transmit locations.           intact.
                        and action are confirmed.
FR-13                   Each Driver profile shall be linked to        Keeps one profile per       High       Creating a second profile for
SRS-ND-PROFILE-FR-00    exactly one account and shall have a unique login and prevents                       one account, or reusing an
1, SRS-ND-DATA-FR-001   driver identifier and contact number; unique duplicate drivers.                      identifier, is rejected.
                        contact and vehicle fields shall retain their
                        unique constraints.
FR-14                   A Driver shall be able to sign in, view their   Drivers maintain their    Medium     A 10-digit or non-numeric
SRS-ND-PROFILE-FR-00    own profile and the associated vehicle, and     own contact details while            phone number is rejected; the
2, SRS-ND-PROFILE-FR-   update permitted contact details and email.     the committed email                  new email is not stored until
003, SRS-ND-PROFILE-F   Phone numbers shall be exactly 11 numeric       stays verified.                      the correct code is entered; the
R-006,                  digits, email structure shall be validated                                           Driver cannot alter
SRS-ND-DRIVER-FR-001    before submission, and an email change                                               Admin-controlled regulatory
                        shall be saved only after a one-time code                                            fields.
                        sent to the new address is verified.




                                                                        30
         ID                            Description                             Rationale           Priority        Acceptance Criteria
FR-15                  The Admin Web Portal shall provide a             The Terminal Admin         Medium     The Terminal Admin sees
SRS-ND-ADMIN-FR-005,   Users page for driver accounts and their         only manages driver                   exactly the Users, Audit Logs,
SRS-ND-ADMIN-FR-008    vehicles, an Audit Logs page, and a basic        accounts and vehicles                 and Profile Information pages
                       Profile Information (My Account) page for        and reviews audit                     after login.
                       the Terminal Admin, and shall not present        records.
                       dispatch operations, dispatcher
                       assignments, dispatch-ticket management,
                       or dispatch-record history.
FR-16                  Account and vehicle actions shall be        Hiding a page or button         High       A Driver token cannot call
SRS-ND-ADMIN-FR-006,   authorized by the backend (not by hidden    is not authorization.                      Admin-only endpoints, and a
SRS-ND-DATA-FR-005     client controls), roles and status shall be                                            supported Admin action creates
                       enforced by application authorization and                                              an audit record.
                       corresponding schema constraints, and each
                       supported action shall be recorded in the
                       audit log.




5.3 Vehicle Management Module
         ID                            Description                             Rationale           Priority        Acceptance Criteria
FR-17                  The Terminal Admin shall be able to create       The system is scoped to High          A new vehicle is saved with
SRS-ND-ADMIN-FR-002,   a vehicle record when creating a Driver          multicabs, and each                   type Multicab; only eligible
SRS-ND-ADMIN-FR-007    account. A new vehicle created in this           driver account is linked              existing multicabs can be
                       workflow shall be a Multicab, and an             to the multicab the driver            selected.
                       existing eligible multicab may be selected       runs.
                       instead for a borrowing relationship.
FR-18                  Vehicle data shall include plate number,         Relevant vehicle data      Medium     A vehicle record stores and
SRS-ND-PROFILE-FR-00   body number, color, vehicle type,                must be stored for each               returns all listed fields.
5                      registration state and expiry, condition, and    driver’s multicab.
                       activity status.
FR-19                  Each vehicle shall be linked to one              Vehicles can be         High          Borrowing sets the borrower on
SRS-ND-PROFILE-FR-00   canonical owner, and a vehicle may be            borrowed, and ownership               the existing vehicle and leaves
4                      borrowed by one other driver, as a single        must stay accurate.                   the owner unchanged; a driver
                       current borrower, without changing its                                                 borrows at most one vehicle.
                       owner.
FR-20                  The Terminal Admin shall be able to              Vehicle details change     Medium     A modification is saved,
                       modify a vehicle’s recorded details,             over time.                            audited, and shown in the
                       including plate, registration expiry,                                                  vehicle record.
                       condition, and activity status.
FR-21                  The system shall reject duplicate plate          Duplicate vehicles would High         Submitting a duplicate plate
                       numbers and body numbers.                        corrupt trip and tracking             number or body number is
                                                                        data.                                 rejected with a validation error.
FR-22                  A vehicle that is unavailable or under         Only usable vehicles      Medium        A trip start with such a vehicle
                       maintenance shall not be used to start a trip. should appear on the live               is refused.
                                                                      map.
FR-23                  Driver account creation with a new vehicle       A driver without a         High       A forced failure during creation
                       shall persist the account, profile, and          vehicle (or the reverse)              leaves no orphan account,
                       vehicle as one logical operation, and partial    would leave unusable                  profile, or vehicle.
                       records shall be rolled back or surfaced for     records.
                       explicit recovery.




5.4 GPS & Live Tracking Module
         ID                            Description                             Rationale           Priority        Acceptance Criteria
FR-24                  The system shall capture real-time GPS           Commuters currently        High       Given an active trip, GPS
SRS-ND-TRIP-FR-006     location data transmitted from the driver’s      have no way of knowing                coordinates are received and
                       smartphone during an active trip, about          where a multicab is once              stored at regular intervals
                       every five seconds while the trip screen is in   it leaves the terminal.               without manual driver input.
                       the foreground, together with the
                       device-reported accuracy of each sample,
                       using the device-provided coordinates and
                       capture time.


                                                                        31
         ID                             Description                              Rationale          Priority        Acceptance Criteria

FR-25                  The system shall accept GPS samples only          Keeps one driver’s data  High         A sample sent for another
SRS-ND-TRIP-FR-008,    for an active trip owned by the                   out of another driver’s               driver’s trip or for a completed
SRS-ND-DATA-FR-004     authenticated driver, shall reject samples for    trip and keeps completed              trip is rejected.
                       completed trips, and shall associate each         trip history unchanged.
                       stored sample with the trip it was captured
                       for, with its coordinates and capture time.
FR-26                  The Driver Mobile App shall not treat an     A stale position would   High              When no fresh fix is available,
SRS-ND-TRIP-FR-009     old location as a new fix, shall show the    mislead the live map and                   no new sample is created from
                       location as unavailable or stale when the    the ETA display.                           the previous coordinate and the
                       device cannot provide a current position,                                               app shows the location as
                       and shall never synthesize a position from a                                            unavailable.
                       prior coordinate.
FR-27                  The system shall keep one latest known            The live map needs the     High       A new location replaces the
                       location per driver and vehicle to support        newest position quickly               driver’s latest-location row and
                       the live map, separate from the ordered           while trip history needs              adds a GPS log row.
                       GPS history of each trip.                         every ping.
FR-28                  The system shall display the real-time       Commuters need to see    High              The app map updates a
SRS-ND-COMM-FR-002     location of on-route vehicles on a live map where a vehicle currently                   vehicle’s marker position at its
                       in the Commuter Mobile App, using each       is.                                        refresh interval (about 10
                       driver’s latest known location, with the                                                seconds) after a new GPS
                       active public route geometry and each                                                   transmission; stale data is not
                       vehicle’s recorded timestamp so that clients                                            presented as live.
                       can distinguish recent positions from stale
                       ones.
FR-29                  The live map and the public APIs shall            Protects driver personal   High       No driver contact or account
                       expose public vehicle details only and shall      data in compliance with               data is returned by the public
                       not expose driver contact or account data.        RA 10173.                             vehicle endpoints.
FR-30                  The Commuter Mobile App shall display             Helps commuters relate     Low        A readable place name is
SRS-ND-COMM-FR-003     the commuter’s current human-readable             their position to the                 shown; if unavailable, the app
                       location where device GPS and reverse             terminal and routes.                  says so.
                       geocoding are available, and shall explain
                       when location permission is denied or GPS
                       is unavailable without misstating the
                       location.
FR-31                  The Commuter Mobile App shall identify            Commuters waiting          Low        An approaching cue appears
SRS-ND-COMM-FR-007     nearby approaching vehicles on the map            along the road want to                only with fresh data.
                       when the current location and sufficiently        know when a ride is
                       fresh vehicle positions support it.               close.




5.5 Trip Management Module
         ID                             Description                              Rationale          Priority        Acceptance Criteria
FR-32                  The system shall allow a driver to start a        Starting a trip is what    High       A trip starts once a route and
SRS-ND-TRIP-FR-001,    one-way trip by selecting an active route         triggers GPS                          direction are chosen, and the
SRS-ND-TRIP-FR-002,    and a direction (outgoing or returning). The      transmission for live                 stored trip references the
SRS-ND-DATA-FR-002,    trip shall store the driver, vehicle, route,      tracking and ETA                      driver, vehicle, and route.
SRS-ND-DRIVER-FR-003   direction, and start time directly, with          estimation.
                       completion held in a separate field, and
                       shall not require a dispatch ticket or
                       dispatch ID.
FR-33                  An outgoing trip shall require a fresh GPS        Outgoing trips begin at    High       An outgoing start with a fix
SRS-ND-TRIP-FR-003     fix from the driver’s device that the             the terminal, while                   outside the terminal is refused;
                       backend finds inside the configured               returning trips begin                 a returning start outside the
                       terminal geofence at the moment the trip is       wherever the vehicle is.              terminal succeeds.
                       started; a returning trip may start outside the
                       terminal geofence.
FR-34                  The system shall reject a trip start, creating    Prevents trips on        High         Each of the three conditions
SRS-ND-TRIP-FR-004     no trip, when the selected route is inactive,     unusable routes or                    returns a refusal with a reason
                       the vehicle is unavailable or under               vehicles and prevents                 and creates no trip.
                       maintenance, or the same vehicle already          one vehicle from running
                       has an incomplete trip.                           two trips at once.




                                                                         32
         ID                             Description                            Rationale           Priority        Acceptance Criteria
FR-35                   The system shall allow a driver to pause and    Drivers stop along the     High       A pause stores the pause and
SRS-ND-TRIP-FR-011,     resume an active trip, storing the pause and    route, and the live map               resume times, and GPS
SRS-ND-DRIVER-FR-008    resume times. GPS sampling shall continue       should keep following                 samples continue during the
                        during the pause whenever a fix is              the vehicle.                          pause.
                        available.
FR-36                   The system shall complete a trip when the       Trip history and the AI    High       After “End Trip,” the trip is
SRS-ND-TRIP-FR-005,     driver ends it, storing the arrival time,       model need accurate trip              complete and shows arrival
SRS-ND-DRIVER-FR-004    duration, completion state, available speed     duration and distance.                time, duration, and distance;
                        data, and distance derived from accepted                                              repeating the request does not
                        GPS samples, and shall show a trip                                                    change the recorded history.
                        summary. Repeating the end request shall
                        not duplicate or alter the recorded history.
FR-37                   The system shall automatically complete an A trip that the driver          Medium     An active trip older than 24
                        active trip that reaches the 24-hour limit, forgot to end must not                    hours is marked complete by
                        using a periodic background job.            stay active indefinitely.                 the background job.
FR-38                   A driver shall be able to view their own trip   Drivers should be able to Medium      A driver can view a list of their
SRS-ND-TRIP-FR-007,     logs, with date filtering, and open a trip to   review their own trip                 past trips, filter by date, and
SRS-ND-DRIVER-FR-005    see the path taken based on its ordered GPS     history and the path they             open a trip to see its recorded
                        pings. Trip Route History shall be available    took.                                 path; no other role can open it.
                        to drivers only, and absent samples shall not
                        be replaced by a fabricated path.
FR-39                   The Driver home screen shall display the        Drivers need a quick      Medium      Home shows today’s figures
SRS-ND-REPORT-FR-001    current-day completed trips (Asia/Manila        view of their day without             from completed trips and an
, SRS-ND-REPORT-FR-00   date, outgoing and returning legs counted       exaggerated or invented               empty state when valid
2, SRS-ND-REPORT-FR-0   separately), measured distance and average      figures.                              measurements are absent.
03,                     speed from completed trip records, recent
SRS-ND-DRIVER-FR-002    trips with access to the full history, GPS
                        readiness, and the passenger-queue count
                        when available.
FR-40                   The system and the Driver app shall refresh     A failed request or       Medium      A failed request displays an
SRS-ND-REPORT-FR-005    profile, trip, notification, and queue data     insufficient samples must             unavailable state, not zero;
,                       when screens are revisited, and shall show      not be shown as a                     distance and speed are marked
SRS-ND-DRIVER-FR-006    unavailable data as unavailable (or             measured value of zero.               unavailable or incomplete
                        incomplete) rather than as zero.                                                      when the samples are
                                                                                                              insufficient.
FR-41                   The system shall record each one-way trip       Outgoing and returning     High       A trip row has direction,
SRS-ND-TRIP-FR-001      independently with a direction of outgoing      legs are separate trips               completion flag, and driver,
                        or returning and shall keep each trip’s         with their own duration               vehicle, and route references.
                        driver, vehicle, and route references; the      and path.
                        route label of a trip shall come from the
                        validated route-trip record.




5.6 Route Data Module
         ID                             Description                            Rationale           Priority        Acceptance Criteria
FR-42                   Description: The system shall serve five active routes: Ormoc–Valencia,
SRS-ND-ROUTE-FR-001     Ormoc–Sabang Bao, Ormoc–Albuera, Ormoc–Puertobello, and
                        Ormoc–Montebello. Each route shall include its terminal origin,
                        destination, distance, optional average duration, and optional geometry.
                        Rationale: Routes must be defined before selection. Priority: High.
                        Acceptance: Exactly five active routes return the listed fields.
FR-43                   Route geometry, such as the start and end    Routes are fixed for the      High       No driver or commuter request
SRS-ND-ROUTE-FR-005     points of each route, shall be fixed and     study’s five major                       can change route geometry, the
                        loaded by the initial database seed together routes.                                  Admin Web Portal offers no
                        with the Terminal Admin account. No                                                   route editing, and the seeded
                        Driver, Commuter, or client application                                               values are returned unchanged.
                        shall be able to create or change it, and
                        route-management operations shall be
                        restricted to authorized management access
                        on the backend; the Admin Web Portal shall
                        provide no route-editing page.




                                                                        33
        ID                            Description                           Rationale            Priority        Acceptance Criteria
FR-44                  The terminal shall have fixed geographic      Terminal readiness and   High          A coordinate inside the bounds
SRS-ND-ROUTE-FR-003    bounds (terminal geofence points) loaded      the commuter prompt                    is inside the geofence and one
                       by the initial database seed, used for        both depend on a defined               outside is not; no client role can
                       geofence checks and the commuter queue        terminal boundary.                     change the bounds.
                       prompt, and geofence outcomes shall be
                       computed from the configured boundary
                       and fresh device coordinates.
FR-45                  The system shall offer active public routes   Commuters view routes       High       The Commuter app lists the
SRS-ND-ROUTE-FR-002,   (with available geometry) to the Commuter     without an account, and                five routes with origin,
SRS-ND-COMM-FR-001     Mobile App without login and                  drivers choose a route to              destination, and distance;
                       authenticated route choices to the Driver     run.                                   inactive routes are not offered.
                       Mobile App after login.
FR-46                  Route and terminal identifiers shall remain   Trips and queue entries     Medium     Trips and queue entries keep
SRS-ND-ROUTE-FR-004    stable foreign-key references for trip and    depend on valid route                  valid references.
                       queue data.                                   and terminal references.




5.7 Passenger Queue Module
        ID                            Description                           Rationale            Priority        Acceptance Criteria
FR-47                  The Commuter Mobile App shall show a          The prompt is useful        Medium     The prompt appears inside the
SRS-ND-COMM-FR-004     route prompt only when the device is within   only at the terminal and               geofence only; “No thanks”
                       the configured terminal geofence, and the     should not nag the                     hides it for the visit and creates
                       commuter may dismiss it with “No thanks”      commuter.                              no queue entry.
                       for the current terminal visit.
FR-48                  A commuter shall be able to join a selected Lets drivers see how          High       A join request from outside the
SRS-ND-QUEUE-FR-001,   active route’s passenger queue only while     many people are waiting                geofence is refused; a
SRS-ND-COMM-FR-005     inside that route origin’s terminal geofence, at the terminal.                       confirmed selection creates one
                       validated on the server. After route                                                 queue entry and shows a
                       selection and confirmation, the app shall                                            success state.
                       show processing and success states and
                       return to the live map.
FR-49                  The passenger queue shall apply only inside   Passenger counting          High       A queue entry exists only after
                       the terminal geofence: commuters join         during the route and                   the commuter confirms; no
                       manually by confirming a route, the system    automatic queuing are                  count is produced for vehicles
                       shall not queue commuters automatically,      outside the study’s                    on route.
                       and the system shall not count passengers     scope.
                       during a route.
FR-50                  The system shall issue an unguessable        Commuters should not         High       The token is unguessable and
SRS-ND-QUEUE-FR-002,   opaque session token and associate it with   have to register or give                unique, and the entry holds no
SRS-ND-COMM-FR-008,    route, terminal, active state, join time,    personal information.                   personal data.
SRS-ND-DATA-FR-003     last-seen time, and optional leave time,
                       without requiring an account or personal
                       identity. Each queue entry represents one
                       active commuter-app session (presence);
                       the displayed count is not a verified number
                       of people waiting.
FR-51                  The Commuter Mobile App shall refresh         Keeps the count current     Medium     Last-seen time advances about
SRS-ND-QUEUE-FR-003,   presence about every 30 seconds while         as commuters leave the                 every 30 seconds; a heartbeat
SRS-ND-COMM-FR-006     queued and in the foreground, and a           terminal.                              outside the geofence sets the
                       heartbeat outside the geofence shall                                                 entry inactive.
                       deactivate the entry.
FR-52                  The active count shall be computed per        Apps that close without a High         An entry silent for more than
SRS-ND-QUEUE-FR-004    route in the database and shall exclude       leave event must not                   two minutes is not counted.
                       inactive entries and entries whose last       inflate the count.
                       heartbeat is older than two minutes.
FR-53                  The Driver Mobile App shall display the       Drivers want to know        Medium     A new queue entry reaches a
SRS-ND-QUEUE-FR-005,   active commuter count for the driver’s        whether commuters are                  connected driver quickly;
SRS-ND-DRIVER-FR-007   current operating route. The backend shall    waiting before they                    without the WebSocket, the
                       push count changes over an authenticated      depart.                                periodic refresh still updates
                       WebSocket, and the app shall also refresh                                            the count.
                       from the count API on screen focus and
                       periodically as a recovery fallback.




                                                                     34
         ID                            Description                              Rationale            Priority        Acceptance Criteria
FR-54                  The count shall be shown as unavailable           A failed request must not Medium       A failed count request shows
SRS-ND-QUEUE-FR-006,   when the request fails rather than as zero,       be shown as an empty                   an unavailable state.
SRS-ND-QUEUE-FR-007    and shall represent app sessions rather than      queue.
                       a verified headcount or an inferred group
                       size.




5.8 Delay Notice Module
         ID                            Description                              Rationale            Priority        Acceptance Criteria
FR-55                  When pausing a trip, the driver shall be able     Allows a driver to        High         A pause stores the reason,
                       to select a delay reason (such as traffic,        broadcast a single status              details, and broadcast choice.
                       accident, road incident, or other), enter         update instead of
                       details for Other, and choose whether to          repeating the explanation
                       broadcast a delay notice to commuters.            to each passenger.
                       Details shall be entered only when the
                       vehicle is safely stopped.
FR-56                  The system shall store each pause event           Ensures delay data is       High       A pause event is saved with all
SRS-ND-NOTIF-FR-005    with its reason, optional details, broadcast      retained and shown only                fields; a pause without
                       choice, and pause and resume times, and           when the driver wants                  broadcast creates no commuter
                       shall expose it to commuters as a delay           commuters to see it.                   notice.
                       notice only when the driver chose to
                       broadcast it, retaining the route, reason, and
                       times of the associated pause event.
FR-57                  The system shall allow commuters to view          Commuters should be         High       A broadcast pause appears on
SRS-ND-COMM-FR-009     the delay notices broadcast by drivers on         informed of delays                     the matching route and not on
                       the route they are viewing. The live map          without needing to ask                 other routes.
                       shall show a route-matched notice with its        drivers directly.
                       reason, optional details, and pause time.
FR-58                  The system shall stop showing a delay             Outdated delays must not Medium        After the trip resumes or ends,
                       notice as active once the trip is resumed or      mislead commuters.                     the notice is no longer shown
                       ended, or the notice is no longer recent.                                                as active.




5.9 ETA Prediction Module
         ID                            Description                              Rationale            Priority        Acceptance Criteria
FR-59                  The system shall estimate the remaining           Drivers and Commuters need a High       An active trip with a fresh GPS
SRS-ND-TRIP-FR-010     travel time of an active trip using the trained   remaining-time estimate                fix and route geometry returns
                       AI regression model                               for the active trip that               an ETA produced by the model
                       (HistGradientBoostingRegressor) once a            reflects route progress                when the artifact is available.
                       compatible, validated model artifact is           and historical trip data.
                       configured through the
                       ETA_MODEL_PATH setting, and shall
                       reserve “trained model” labeling for such a
                       validated model.
FR-60                  The model shall be trained on historical          Historical trip GPS and     High       The training data consists of
                       completed trips, one snapshot row per GPS         duration data teach the                completed trips with their GPS
                       fix, with the target being the actual             model how long trips on                pings, route geometry, and total
                       sample-to-arrival time. Training shall            each route take.                       duration; the split keeps each
                       validate on held-out trips (grouped by trip),                                            trip in one partition only.
                       shall refuse fewer than 30 distinct trips or
                       200 snapshots, and shall use only real data;
                       fabricated or synthetic rows shall not be
                       used to claim accuracy. After held-out
                       evaluation, the training script shall refit the
                       estimator on all eligible snapshots and save a
                       serialized model bundle to
                       ai_ml/models/eta_model.joblib by default. The
                       output path may be overridden when invoking the
                       script. The artifact is produced only when the
                       minimum data checks pass and training completes.
         ID                            Description                              Rationale            Priority        Acceptance Criteria
FR-61                  The ETA service shall take the current GPS        The inputs describe         High       Each ETA response contains an
                       location, current vehicle speed, route, and       where the vehicle is and               arrival estimate, a predicted
                       route geometry as inputs, derive the              how much of the route                  travel duration, and its source.
                       engineered features (remaining distance           remains.
                       along the route line, route distance, current
                       and route-average speed, elapsed minutes,
                       Manila-local hour and weekday, and



                                                                         35
        ID                             Description                           Rationale            Priority        Acceptance Criteria
                       return-leg flag), and return the ETA, the
                       predicted travel duration, the estimate
                       source, and the location timestamp.
FR-62                  When no trained artifact is available, the    Both users benefit from a   Medium     The baseline is labeled as an
                       system shall return a transparent             a clearly labeled baseline              estimate and is never described
                       distance/speed baseline that is labeled as an while data accumulates.                 as an AI/ML prediction.
                       estimate, shall use the route-average speed
                       below 5 km/h to avoid treating a temporary
                       stop as lasting speed, and shall not present
                       average route duration as a live ETA by
                       itself.
FR-63                   Description: Serve active-trip ETA to Drivers through an authenticated
                        API and include ETA in the public live-vehicle response for the
                        Commuter app. Public responses contain only required public vehicle
                        and trip data, not Driver account or contact data. Recalculate ETA as
                        fresh GPS data arrives. Rationale: Both users need a current estimate.
                        Priority: High. Acceptance: Both apps update ETA automatically as fresh
                        location data arrives.
FR-64                  The system shall show the ETA as               A wrong ETA is worse        High       With a stale fix or missing
                       unavailable when the GPS fix,                  than no ETA.                           geometry, the app shows
                       route-geometry match, or usable speed is                                              unavailable instead of a value.
                       missing or stale, and shall not invent an
                       ETA.
FR-65                  The training script shall report validation    Model accuracy must be        Medium     Validation Mean Absolute Error
                       Mean Absolute Error (MAE) and median         measured, not assumed.                    (MAE) and median absolute error
                       absolute error in minutes on held-out trips                                              are reported in minutes for
                       grouped by trip. The evaluation shall keep                                               held-out trips grouped by trip.
                       each trip wholly within either the training
                       or validation partition.
FR-66                  Exported training data                        Trip traces are sensitive    Medium     The export holds no personal
                       (data/trips_export.csv) shall be generated    location history (RA                    identifiers and is absent from
                       only from completed trips and persisted       10173).                                 version control.
                       GPS fixes, shall exclude personal identifiers
                       and raw account data, shall be git-ignored
                       and access-controlled, and shall not be
                       committed to public repositories.




5.10 Audit & Notifications Module
        ID                             Description                           Rationale            Priority        Acceptance Criteria
FR-67                  The system shall record supported account      Account and vehicle         High       A supported action creates one
SRS-ND-AUD-FR-001      and system actions with the actor, action,     actions must be                        audit record with those fields.
                       target entity, timestamp, outcome, and         traceable.
                       contextual details where available.
FR-68                  The Audit Logs page of the Admin Web           Audit data contains        High        A driver token cannot read
SRS-ND-ADMIN-FR-004,   Portal shall show the actor, action, target,   account activity that only             audit logs, and a failed
SRS-ND-AUD-FR-004,     time, and outcome of recorded account and      the Terminal Admin                     operation is not labeled as
SRS-ND-REPORT-FR-004   driver-related actions (not dispatch           should see.                            successful.
                       summaries), shall show an empty state
                       when no record exists, and shall be
                       restricted to the Terminal Admin. Audit
                       descriptions shall reflect the persisted
                       outcome.
FR-69                  The system shall keep audit records            Keeps operational           Medium     Audit and trip data are stored in
SRS-ND-AUD-FR-003      separate from trip records: a trip record      history and                            separate tables and shown in
                       describes a transport operation, while an      accountability records                 separate views.
                       audit record describes a system or account     distinct.
                       action.
FR-70                  The system shall retain driver trip start and Operational history must     Medium     Completed trips and their
SRS-ND-AUD-FR-002      end records and the associated trip and GPS remain available for                      ordered GPS samples remain
                       history for authorized review.                review.                                 retrievable by their authorized
                                                                                                             roles.



                                                                      36
        ID                            Description                           Rationale           Priority        Acceptance Criteria
FR-71                 A driver shall be able to retrieve             Drivers need to receive    Medium     A driver sees only their own
SRS-ND-NOTIF-FR-001   account-targeted notifications in the Driver   account and status                    notifications and can mark
                      Mobile App and mark an owned                   messages.                             them read.
                      notification as read.
FR-72                 The system shall save a notification before    Live delivery can fail     Medium     A notification created while the
SRS-ND-NOTIF-FR-002   attempting live WebSocket delivery so that     when a phone is offline.              driver is offline appears after
                      a reconnecting client can still retrieve it.                                         reconnection.
FR-73                 The system shall send account-security         Account owners should      Low        A supported event sends an
SRS-ND-NOTIF-FR-003   emails for supported account, profile, and     be told about                         email when SMTP is
                      password events, including the event date      security-relevant                     configured.
                      and time and the performer’s address when      changes.
                      available.
FR-74                 A notification delivery failure shall not      Delivery problems must     Medium     A failed email or WebSocket
SRS-ND-NOTIF-FR-004   silently change account, vehicle, queue, or    not corrupt operational               delivery does not roll back the
                      trip state.                                    data.                                 committed action.




                                                                     37
6. NON-FUNCTIONAL REQUIREMENTS
      The tables below define the quality attributes the system must exhibit, organized by category
with a measurable target for each. Requirements are grouped under Performance, Security,
Reliability, Availability, Usability, Scalability, Data Integrity, Compatibility, Maintainability, and
Accuracy. The small print under each ID gives the repository requirement IDs (SRS-NFR-…) that
the requirement realizes.


6.1 Performance
          ID                Category                        Requirement Statement                              Measurement / Target
NFR-PERF-01               Performance   Under a representative load of 25 concurrent client sessions,      95% within 2 seconds
SRS-NFR-PERF-API-001,                   ordinary authenticated read and write API requests, GPS sample
SRS-NFR-PERF-API-002                    writes, and queue joins and heartbeats shall complete server-side,
                                        excluding provider calls and network transit.
NFR-PERF-02               Performance   Collection endpoints used by dashboards, logs, users, and           Bounded or paginated
SRS-NFR-PERF-API-003                    vehicles shall use bounded or paginated result sets so that one     responses
                                        request never loads an unbounded history into the client.
NFR-PERF-03               Performance   Admin Web Portal pages shall show a loading state and render        ≤ 3 seconds at the 95th
SRS-NFR-PERF-ADMIN-00                   the first usable result at representative data volume; changing a   percentile
1, SRS-NFR-PERF-ADMIN-                  filter or page shall not trigger duplicate requests or block
002                                     unrelated controls.
NFR-PERF-04               Performance   The Driver app shall respond to local interactions promptly, shall About 5 seconds; ≤ 300 ms
SRS-NFR-PERF-DRIVER-0                   request a GPS fix about every five seconds during an active trip local response (95th
01, SRS-NFR-PERF-DRIVE                  when the operating system permits without upload delay             percentile)
R-002, SRS-NFR-PERF-DRI                 blocking the interface, and shall show progress and prevent
VER-003                                 duplicate submission of in-flight trip, profile, and queue-count
                                        actions.
NFR-PERF-05               Performance   The Commuter app shall refresh live vehicle positions and delay     ≤ 10 seconds (polling interval)
SRS-NFR-PERF-COMM-001                   notices at its polling interval without blocking map gestures or
,                                       route selection, and shall show a loading or unavailable state
SRS-NFR-PERF-COMM-002                   instead of freezing while requests are pending.
NFR-PERF-06               Performance   A committed passenger-count change shall reach a connected    ≤ 3 seconds at the 95th
SRS-NFR-PERF-QUEUE-00                   Driver by WebSocket, and REST polling shall remain a recovery percentile
1                                       path.



6.2 Security
          ID                Category                        Requirement Statement                              Measurement / Target
NFR-SEC-01                Security      Login shall verify that the account role matches the portal (admin 100% strict module isolation
SRS-NFR-SEC-AUTH-001,                   for the Admin Web Portal, driver for the Driver app); unknown,
SRS-NFR-SEC-AUTH-002,                   inactive, and role-mismatched accounts shall return the same
SRS-NFR-SEC-AUTH-003                    “Account doesn’t exist” response and no token, and a wrong
                                        password for an active account of that portal shall return
                                        “Incorrect password”; the backend shall validate account status
                                        and role on protected requests.
NFR-SEC-02                Security      Passwords shall be stored as one-way hashes and shall never be Password hashing; 0 plaintext
SRS-NFR-SEC-AUTH-004,                   returned in API responses or written to logs. Accounts that must credentials
SRS-NFR-SEC-AUTH-005                    change their password shall be blocked from protected operations
                                        until initial setup succeeds, and forgotten-password recovery
                                        shall be separately authorized by a valid OTP and reset token.
NFR-SEC-03                Security      Password-reset, signed-in Driver password-change, and               Hashed codes and tokens;
SRS-NFR-SEC-OTP-001,                    email-change OTP values shall be time-limited, stored only as       expiry enforced
SRS-NFR-SEC-OTP-003                     salted hashes, and compared without exposing the submitted or
                                        expected code; reset tokens shall be random, short-lived,
                                        single-use, stored as hashes, and invalidated after a successful
                                        reset.




                                                                   38
          ID                Category                        Requirement Statement                                Measurement / Target
NFR-SEC-04                Security      OTP delivery for password recovery and signed-in Driver               60 s / 3 min cooldown
SRS-NFR-SEC-OTP-002                     password changes shall enforce a 60-second resend cooldown
                                        and a three-minute cooldown after three sends. These limits
                                        apply to sending codes and do not limit incorrect code entries.
NFR-SEC-05                Security      Email-change verification shall accept at most five wrong codes       5 wrong codes
                                        for a pending email change.
NFR-SEC-06                Security      Phone and email changes shall require current-password                Verified before commit
SRS-NFR-SEC-OTP-004                     verification, and a new email shall not become the committed
                                        profile address until its OTP is verified.
NFR-SEC-07                Security      UniSMS and SMTP credentials and other secrets shall remain            0 secrets in source
SRS-NFR-SEC-OTP-005, SR                 backend-only and shall not be committed to source or client
S-NFR-SEC-COMMON-001                    bundles; provider failures shall not disclose OTPs or credentials;
                                        the seeded Admin credentials shall be changed before
                                        deployment.
NFR-SEC-08                Security      Admin driver, vehicle, audit, and account endpoints shall enforce 100% server-side
SRS-NFR-SEC-ADMIN-001,                  Admin authorization on the server, shall validate target          authorization
SRS-NFR-SEC-ADMIN-002,                  ownership and eligibility, shall record an audit event where
SRS-NFR-SEC-ADMIN-003                   auditing is supported, and shall not expose password hashes,
                                        OTP hashes, reset tokens, or unnecessary credentials.
NFR-SEC-09                Security      Driver requests shall use the authenticated Driver token and be       Secure storage; ownership
SRS-NFR-SEC-DRIVER-001                  scoped to the signed-in Driver; mobile access tokens shall be         enforced
, SRS-NFR-SEC-DRIVER-00                 kept in platform-secure storage and cleared on logout and
2,                                      password-recovery completion; GPS writes for another driver’s
SRS-NFR-SEC-DRIVER-003                  trip or after trip completion shall be rejected.
NFR-SEC-10                Security      Public Commuter APIs shall return only the fields their               0 driver personal fields in
SRS-NFR-SEC-COMM-001,                   commuter use requires (never Driver account or contact data),         public responses
SRS-NFR-SEC-COMM-002,                   queue sessions shall use an unguessable opaque token with
SRS-NFR-SEC-COMM-003                    server-side geofence validation, and incoming coordinates,
                                        tokens, and identifiers shall be validated and bounded.
NFR-SEC-11                Security      The backend shall access the PostgreSQL database only through         0 raw SQL string-built
                                        the ORM or parameterized queries, and all user-submitted input        queries; 0 unsanitized HTML
                                        (contact details, delay details, account fields) shall be sanitized   injections
                                        before rendering to prevent Cross-Site Scripting.
NFR-SEC-12                Security      Production traffic shall use TLS, diagnostic logs shall exclude       TLS transport encryption;
SRS-NFR-SEC-COMMON-0                    passwords, bearer tokens, OTP values, and full sensitive profile      configured origins only
01, SRS-NFR-SEC-COMMO                   data, and CORS shall allow only configured web origins in
N-002, SRS-NFR-SEC-COM                  production and shall not be treated as authorization.
MON-003




6.3 Reliability
          ID                Category                        Requirement Statement                                Measurement / Target
NFR-REL-01                Reliability   The backend shall report a state-changing operation as successful 100% commit-before-success
SRS-NFR-REL-API-001,                    only after its required database transaction commits; a transient
SRS-NFR-REL-API-002,                    notification, email, SMS, or WebSocket failure shall not roll
SRS-NFR-REL-API-003                     back committed state; retryable requests shall be idempotent or
                                        return enough state to determine whether the original request
                                        committed.
NFR-REL-02                Reliability   A trip start, pause or resume event, and trip completion shall        No orphaned trip events
SRS-NFR-REL-TRIP-001                    remain associated with the same persisted trip record after app
                                        navigation or process restart.
NFR-REL-03                Reliability   If GPS permission, the GNSS service, or a fresh fix is                0 stale fixes shown as current
SRS-NFR-REL-GPS-003                     unavailable, the app shall indicate the limitation and shall not
                                        represent an old fix as a current reading.
NFR-REL-04                Reliability   Stale queue entries shall be excluded from counts even if the app Entries older than 2 minutes
SRS-NFR-REL-QUEUE-001,                  closed without a leave event; and the Driver shall be able to     excluded
SRS-NFR-REL-QUEUE-002,                  refresh the authoritative count through REST if the WebSocket is
SRS-NFR-REL-QUEUE-003                   lost.
          ID                Category                        Requirement Statement                                Measurement / Target
NFR-REL-05                Reliability   Persistent in-app notifications shall remain retrievable after        Notifications retrievable after
SRS-NFR-REL-NOTIF-001,                  reconnection, and a temporary network failure while restoring a       reconnect


                                                                    39
          ID               Category                         Requirement Statement                                Measurement / Target
SRS-NFR-REL-AUTH-001                    session shall yield a recoverable loading or error state without
                                        deleting valid credentials.
NFR-REL-06               Reliability    The production database shall be backed up on an automated           Every 24 hours; RPO 24 h
                                        schedule to a secondary storage location to prevent data loss
                                        from hardware or infrastructure failure (see Section 9.3).



6.4 Availability
          ID               Category                         Requirement Statement                                Measurement / Target
NFR-AVL-01               Availability   The hosting environment shall maintain continuous uptime             ≥ 99% uptime
                                        during terminal operating hours, particularly during peak
                                        commuting periods.



6.5 Usability
          ID               Category                         Requirement Statement                                Measurement / Target
NFR-USE-01               Usability      The Driver app shall use plain, consistent labels for outgoing,      Distinct visible state for every
SRS-NFR-USE-DRIVER-00                   returning, active, paused, and completed states, and trip controls   trip action
1, SRS-NFR-USE-DRIVER-                  shall provide visible loading, disabled, success, and actionable
002                                     error states.
NFR-USE-02               Usability      The Driver app shall not require text entry while the vehicle is     0 text-entry steps while
SRS-NFR-USE-DRIVER-00                   moving (optional delay details only when safely stopped), and        moving
3, SRS-NFR-USE-DRIVER-                  important location and route labels shall be human-readable
004                                     rather than coordinates alone.
NFR-USE-03               Usability      Text and touch controls shall remain legible and operable at         Responsive layout,
SRS-NFR-USE-DRIVER-00                   supported screen sizes, font scaling settings, and safe-area insets. 360px–480px viewport widths
5

NFR-USE-04               Usability      Route selection, queue confirmation, queue success, and “No         Distinct states; stale data
SRS-NFR-USE-COMM-001,                   thanks” shall have visibly distinct labels and states; live vehicle labeled
SRS-NFR-USE-COMM-002,                   and delay-notice information shall identify its route and indicate
SRS-NFR-USE-COMM-003                    when data is unavailable or stale; and permission denials shall be
                                        explained with a recovery action that does not misrepresent the
                                        commuter’s location.
NFR-USE-05               Usability      The Commuter Mobile App shall be usable without account              ≤ 5 minutes to find a route
                                        registration or technical training, given that most surveyed         unaided
                                        commuters are first-time users of any transit application.
NFR-USE-06               Usability      Admin tables shall provide clear column headings, empty,             Confirmation on 100% of
SRS-NFR-USE-ADMIN-001,                  loading, and error states; account-status and destructive actions    status actions
SRS-NFR-USE-ADMIN-002,                  shall name the affected Driver or vehicle and require explicit
SRS-NFR-USE-ADMIN-003                   confirmation; forms shall identify required fields and the
                                        correction needed.
NFR-USE-07               Usability      The three applications shall use consistent names for shared         Consistent terminology;
SRS-NFR-USE-COMMON-0                    entities and states, and interactive controls shall expose an        accessible names
01, SRS-NFR-USE-COMMO                   accessible name and state, with non-text status indicators also
N-002                                   carrying text labels.



6.6 Scalability
          ID               Category                         Requirement Statement                                Measurement / Target
NFR-SCL-01               Scalability    The system architecture shall allow additional routes, vehicles,     Support ≥ 200 concurrent
SRS-NFR-SCALE-API-001,                  and drivers to be added as the pilot expands beyond its initial      users without performance
SRS-NFR-SCALE-CLIENT-                   coverage without architectural redesign, using bounded or            degradation
001                                     paginated collection endpoints, and route-scoped queue
                                        aggregation.
          ID               Category                         Requirement Statement                                Measurement / Target
NFR-SCL-02               Scalability    Query patterns for active queue counts, Driver trip history, route   Indexed hot paths; GPS
SRS-NFR-SCALE-DB-001,                   trips, and latest vehicle locations shall have appropriate indexes   retention policy
SRS-NFR-SCALE-DB-002                    verified against representative query plans, and high-volume


                                                                   40
          ID               Category                           Requirement Statement                               Measurement / Target
                                          GPS history shall support retention or archive decisions without
                                          slowing account, route, and active-trip operations.
NFR-SCL-03               Scalability      When the backend is deployed with more than one worker or            Cross-worker delivery
SRS-NFR-SCALE-REALTI                      instance, the real-time delivery layer shall use shared pub/sub or
ME-001                                    an equivalent mechanism so that targeted queue-count updates
                                          are neither lost nor duplicated across workers.
NFR-SCL-04               Scalability      The Commuter map shall request only the live vehicle data         Database-side aggregation
SRS-NFR-SCALE-MAP-001,                    needed for the visible region or route when full refreshes become
SRS-NFR-SCALE-QUEUE-0                     inefficient, and queue-count calculation shall remain
01                                        route-scoped using database-side aggregation.



6.7 Data Integrity
          ID               Category                           Requirement Statement                               Measurement / Target
NFR-DAT-01               Data Integrity   Each Driver profile shall reference exactly one account, and         0% duplicate unique-key
SRS-NFR-DATA-ACCOUN                       unique constraints shall be enforced on login, driver identifier,    insertion
T-001, SRS-NFR-DATA-QU                    phone number, email, license number, plate number, body
EUE-001                                   number, and queue session token without silent duplication.
NFR-DAT-02               Data Integrity   A vehicle shall retain one canonical owner independently of an       Owner never replaced by
SRS-NFR-DATA-VEHICLE-                     optional borrower; borrowing shall change only the assignment        borrowing
001, SRS-NFR-DATA-VEHI                    relationship; and creation of a Driver with a new vehicle shall
CLE-002                                   persist account, profile, and vehicle as one logical operation.
NFR-DAT-03               Data Integrity   Every new trip shall keep direct references to one Driver,         100% referenced trips
SRS-NFR-DATA-TRIP-001,                    vehicle, and route with direction separate from completion; every
SRS-NFR-DATA-GPS-001,                     accepted GPS sample shall belong to the Driver’s active trip and
SRS-NFR-DATA-TRIP-002                     keep its coordinates and capture time; repeated end requests shall
                                          not duplicate or alter a completed trip.
NFR-DAT-04               Data Integrity   Audit events shall identify the actor when known, action, target, Separate audit table; hashed
SRS-NFR-DATA-AUDIT-00                     outcome, and recorded time and shall remain distinct from trip     secrets
1,                                        and GPS records; OTP and reset-token secrets shall be stored as
SRS-NFR-DATA-OTP-001                      hashes with expiry, send, and attempt metadata tied to the correct
                                          account.
NFR-DAT-05               Data Integrity   Every schema change shall be an ordered Alembic migration that 100% of schema changes via
SRS-NFR-DATA-MIG-001,                     preserves data or documents its transformation, and a           migrations
SRS-NFR-DATA-MIG-002                      deployment shall be called schema-current only after the target
                                          database revision is checked against the migration head.
NFR-DAT-06               Data Integrity   The system shall validate GPS coordinates, trip records, pause    100% server-side validation
                                          events, and account and vehicle input for completeness and        on all input fields
                                          correct data type before committing them, to prevent corrupted or
                                          duplicate records.



6.8 Compatibility
          ID               Category                           Requirement Statement                               Measurement / Target
NFR-CMP-01               Compatibility    Driver and Commuter builds shall use the Android SDK            Android; ≥ 1 physical device
SRS-NFR-COMP-MOBILE-                      minimum configured by the generated native project and shall be
001                                       checked on at least one physical Android device before release.
NFR-CMP-02               Compatibility    Location, secure storage, maps, and camera functions shall       Clear message on denied
SRS-NFR-COMP-MOBILE-                      degrade with a clear explanation when a device permission or     permission
002, SRS-NFR-COMP-MOB                     native service is unavailable, and each EAS build profile shall
ILE-003                                   use the correct app identity, API base URL, map credentials, and
                                          update configuration.
NFR-CMP-03               Compatibility    The Admin Web Portal shall support current stable                    Chrome, Edge, Firefox, Safari
SRS-NFR-COMP-WEB-001,                     Chromium-based browsers, Firefox, and Safari (or document a
SRS-NFR-COMP-WEB-002                      narrower matrix), and its tables, maps, and forms shall remain
                                          usable at supported desktop and tablet widths without clipping
                                          essential actions.




                                                                      41
          ID               Category                           Requirement Statement                               Measurement / Target
NFR-CMP-04               Compatibility    Clients and the backend shall communicate through documented         OpenAPI-documented JSON;
SRS-NFR-COMP-API-001,                     JSON schemas and explicit authentication rules, incompatible         timezone-aware timestamps
SRS-NFR-COMP-API-002                      schema changes shall be coordinated or versioned, and date and
                                          time values shall carry timezone information or a documented
                                          convention.



6.9 Maintainability
          ID               Category                           Requirement Statement                               Measurement / Target
NFR-MNT-01               Maintainabilit   The backend shall separate routers, schemas, models, and           High cohesion and low
SRS-NFR-MAINT-API-001,   y                services for authentication, trips and GPS, routes and terminals, coupling
SRS-NFR-MAINT-API-002,                    passenger queue, notifications, and audit, with contracts
SRS-NFR-MAINT-API-003                     published in the generated OpenAPI documentation;
                                          authentication, role, and ownership checks shall be centralized or
                                          consistently reused; logs shall give diagnostic context without
                                          secrets.
NFR-MNT-02               Maintainabilit   Schema changes shall be made only through Alembic revisions          Reviewed migration chain
SRS-NFR-MAINT-DB-001,    y                (startup shall not silently mutate production schema), and
SRS-NFR-MAINT-DB-002                      migrations shall declare dependencies, upgrade behavior, and
                                          downgrade or data-retention limits and be reviewed against a
                                          backup before destructive deployment.
NFR-MNT-03               Maintainabilit   API access and shared types shall live in reusable client modules, Backend tests for
SRS-NFR-MAINT-CLIENT-    y                environment-specific URLs, tokens, and map credentials shall be authentication, geofence, and
001, SRS-NFR-MAINT-CLI                    kept outside committed source with safe example files, and           trips
ENT-002, SRS-NFR-MAINT                    critical flows (login, first password setup and recovery, trip start
-CLIENT-003                               and end, queue join and leave, Admin driver and vehicle actions)
                                          shall have repeatable automated or documented acceptance
                                          checks.
NFR-MNT-04               Maintainabilit   Requirements shall identify their module scope, stable IDs,          Stable requirement IDs
SRS-NFR-MAINT-DOC-001    y                implementation status, and known limitations, and superseded
,                                         requirements (the With Dispatch Ticketing set) shall be marked
SRS-NFR-MAINT-DOC-002                     historical and linked to the current baseline.



6.10 Accuracy
          ID               Category                           Requirement Statement                               Measurement / Target
NFR-ACC-01               Accuracy         Every stored trip GPS sample shall use the device-provided           0 stale fixes shown as current
SRS-NFR-ACC-GPS-001,                      coordinates and capture time (six-decimal storage shall not be
SRS-NFR-ACC-GPS-002,                      represented as measurement accuracy); location shall be shown
SRS-NFR-ACC-GPS-003                       as unavailable or stale when no fresh fix exists and never
                                          synthesized from an earlier coordinate; live vehicle data shall
                                          expose its recorded timestamp.
NFR-ACC-02               Accuracy         A trip’s route and direction shall come from the validated           Unavailable ≠ zero
SRS-NFR-ACC-TRIP-001,                     route-trip record, and trip distance and speed shall be derived
SRS-NFR-ACC-TRIP-002                      from accepted GPS measurements and marked unavailable or
                                          incomplete when samples are insufficient; unavailable values
                                          shall be kept distinct from zero.
NFR-ACC-03               Accuracy         The system shall generate ETA estimates using the trained AI         Evaluated via validation MAE
SRS-NFR-ACC-ETA-001                       regression model (HistGradientBoostingRegressor) built on            and median absolute error
                                          historical trip data when a compatible, validated artifact is
                                          configured, shall label the distance/speed baseline as an estimate
                                          until a trained model is deployed and validated on held-out data,
                                          and shall evaluate accuracy against actual arrival times.
NFR-ACC-04               Accuracy         Geofence outcomes shall be computed from the configured              Backend-authoritative
SRS-NFR-ACC-GEOFENCE                      terminal boundary and fresh device coordinates, and the              readiness
-001                                      user-facing readiness state shall reflect the backend’s
                                          authoritative status.
          ID               Category                           Requirement Statement                               Measurement / Target
NFR-ACC-05               Accuracy         A displayed queue count shall be the number of active, non-stale     Count = active, non-stale
SRS-NFR-ACC-QUEUE-001                     app sessions for the route (not a verified headcount), failed        sessions
, SRS-NFR-ACC-NOTICE-0                    retrieval shall be shown as unavailable, and a delay notice shall



                                                                     42
         ID               Category                       Requirement Statement                               Measurement / Target
01                                   retain its route, reason, details, and pause and resume times and
                                     appear only for the matching route in its active or recent window.
NFR-ACC-06              Accuracy     Dashboard metrics and trend comparisons shall be calculated          Documented source fields
SRS-NFR-ACC-DASH-001,                from documented source fields and time windows with zero,
SRS-NFR-ACC-AUDIT-001                missing, and unavailable values kept distinguishable, and audit
                                     descriptions shall reflect persisted outcome and target data.




                                                                43
7. SYSTEM ARCHITECTURE




                           Figure 7.1: System Architecture Diagram


7.1 Architectural Overview
      The Smart Public Transport Tracking and Commuter Information System is built upon a
multi-tier Client-Server Architecture. In this structure, client devices – the Driver Mobile App,
Commuter Mobile App, and Admin Web Portal – request and submit data over the internet to a
centralized backend server, which processes business logic, enforces authentication and
role-based access, and interacts with a shared relational database before returning responses to
each client. This pattern is well suited to the system because drivers, the Terminal Admin, and
commuters must all see the same live vehicle locations at the same time, and both mobile apps
show ETA estimates; centralizing GPS processing, queue counting, and ETA computation on the
server, rather than on individual devices, keeps every client synchronized to a single source of
truth. It also means that sensitive operations such as authentication, GPS data validation, and
database access remain on the server rather than on personal devices.

      The backend is the shared application boundary. Mobile and web clients communicate with
it over HTTPS; the Driver app also opens an authenticated WebSocket for server-pushed events.
PostgreSQL is the durable source of truth, and the WebSocket connection registry is held in


                                               44
backend process memory, not in a database or shared broker. The current product consists of two
mobile applications, one administrative web application, a FastAPI backend, and a PostgreSQL
database. Dispatcher and ticketing-officer portals, reservations, dispatch tickets and QR ticketing,
and incident-reporting modules are not part of this version; a driver pause may create an optional
commuter-facing delay notice, which is part of trip operations and not an incident-reporting
workflow.


7.2 Application Components

7.2.1 Driver Mobile Application
Located in mobile/driver-app, the Driver app is an Expo/React Native application using Expo
Router for navigation, with screens, API modules, hooks, and components kept in separate
folders. It provides driver sign-in, sign-out, password reset, and the enforced initial password
change; the driver profile and vehicle information with editable personal details; route and
direction selection, trip start, pause, resume, and completion; foreground GPS capture, current
vehicle location updates, and per-trip GPS history; daily trip metrics and trip-history path display;
the passenger queue count through REST refresh and WebSocket updates; and delay reason and
details submission when pausing, with an option to broadcast the notice to commuters. It uses
device location services, Mapbox for the native map, and secure local storage for session values.
Location permission and device Location Services are separate operating-system states.

7.2.2 Commuter Mobile Application
Located in mobile/commuter-app, this Expo/React Native application uses Expo Router and a
native Mapbox map, with an entrance flow and a live map. It requires no account. The live map
can display active routes and route geometry, the latest on-route vehicle positions, the commuter’s
own device location, approaching-vehicle cues, and active delay notices. A commuter may join a
route’s passenger-presence queue after the app validates the configured terminal geofence; a
locally stored anonymous session token identifies that session, and it is not a user account,
reservation, numbered queue ticket, or passenger identity record.

7.2.3 Admin Web Portal
Located in web_ui/web, the portal is a React single-page application built with Vite and React
Router. Its authenticated area contains the Users page (create and manage Driver accounts and
related vehicles, suspend or reactivate accounts, and edit administrator-controlled Driver and
vehicle fields), the Audit Logs page, and the Profile Information (account) page, with protected
and public-only route wrappers backed by the web authentication context. It provides no live
vehicle tracking, trip operations, dispatcher controls, or ticketing.




                                                 45
7.2.4 Backend API
Located in backend/app, the backend is a single FastAPI application. main.py configures CORS,
exception handling, health routes, REST routers, and the WebSocket router. Business logic is
organized into SQLAlchemy models, Pydantic schemas, API routers, core authentication and
permission helpers, and services. The active API areas include authentication and accounts,
Driver users and vehicles, routes and terminals, trips, GPS, geofencing, commuter public data and
passenger presence, notifications, audit logs, and ETA; /health and / provide basic service checks.

7.2.5 Persistence and Migrations
PostgreSQL stores accounts and Driver profiles, vehicles, terminals, destinations and routes, trip
records, trip GPS samples, latest Driver and vehicle locations, geofence events, passenger queue
sessions, trip pause and delay-notice events, notifications, audit logs, and email-verification,
password-reset, and Driver password-change OTP state. SQLAlchemy models define persistence
and relationships, and Alembic manages schema evolution. Applying a migration to source code
does not update a local or hosted database automatically; each target database must be migrated
separately.

7.2.6 ETA Prediction Workspace
The ai_ml folder owns ETA data export, feature preparation, model training, and local inference.
The backend provides an authenticated Driver ETA endpoint and includes ETA in the public
Commuter live-vehicle response, sharing the same inference service with the local command; it loads a compatible trained artifact when the ETA_MODEL_PATH
setting points to one and otherwise returns a transparent baseline.


7.3 Logical Architecture
      Within the Client-Server pattern, the system organizes its backend into a layered, modular
architecture consisting of a client application layer, a backend API layer, ten system modules, and
a shared relational database. The API layer validates input with Pydantic schemas, resolves
authenticated accounts and role permissions, applies domain rules, and uses SQLAlchemy
sessions to read and write PostgreSQL. Services contain reusable work such as audit recording,
geofence evaluation, route progress, ETA inference, and outbound email and SMS. The ten
system modules are Authentication, Account Management, Vehicle Management, GPS & Live
Tracking, Trip Management, Route Data, Passenger Queue, Delay Notice, ETA Prediction, and
Audit & Notifications. The Commuter and Driver apps consume these modules through the API,
and the Admin Web Portal uses the Account Management, Vehicle Management, and Audit &
Notifications modules.
     The ETA Prediction module takes the current GPS location, current vehicle speed, route,
and route geometry as inputs, applies the trained AI regression model (a
HistGradientBoostingRegressor trained on historical trip data, including the GPS feeds of each
route trip and its total trip duration) when a compatible, validated artifact is configured, and
otherwise a labeled distance/speed baseline, and returns the ETA and the predicted travel



                                                46
duration, or an unavailable state when the GPS fix or route geometry is missing or stale. Audit
records feed the Audit Logs page used by the Terminal Admin. This modular separation allows
each module to be developed, tested, and updated independently, consistent with the
Maintainability requirements (Section 6.9).


7.4 Key Runtime Data Flows

7.4.1 Authentication and Account Administration
 ●   A Driver or Admin submits credentials to the authentication API.
 ●   The backend verifies credentials and account status and role, then issues the session
     credential used by the client; browser requests can use the configured HTTP-only cookie,
     and mobile requests use the authorization header with secure local storage.
 ●   Protected API dependencies resolve the account on each request and enforce active status,
     required password setup, and role authorization.
 ●   The Admin portal uses account APIs to create and manage Drivers and their vehicles, and
     the backend records auditable actions and exposes audit records to authorized Admin
     accounts.
 ●   Password-reset codes can be delivered through the configured email or SMS integrations,
     depending on deployment configuration.

7.4.2 Driver Trip and GPS Recording
 ●   The Driver selects an active route and chooses outgoing or returning.
 ●   The trip API validates the Driver, vehicle, route, and trip state; outgoing departures use
     terminal readiness and geofence rules, and returning trips may start away from the terminal.
 ●   During foreground use, the shared location provider sends the latest location of the Driver’s
     vehicle to the backend, which updates the single current-location record and evaluates the
     applicable geofence state.
 ●   During an active trip, the trip screen separately captures higher-frequency GPS fixes (target
     about five seconds) and posts them against the trip; each accepted sample is stored in the trip
     GPS history.
 ●   Pause and resume actions are stored as trip pause events, GPS capture continues during a
     pause when fixes are available, and a selected reason and details can be exposed to
     commuters when the Driver chooses to broadcast.
 ●   At completion, the backend records arrival, duration, speed, and filtered distance metrics,
     and the Driver can later retrieve trip details and GPS history. GPS fixes, current location,
     and trip state are persisted in PostgreSQL; WebSocket messages are not the source of truth
     for GPS history or commuter map positions.




                                                47
7.4.3 Commuter Live Map and Vehicle Positions
 ●    The Commuter app requests public route geometry, terminal geofence data, live vehicles,
      and active delay notices from the backend.
 ●    Live vehicles are derived from each on-route vehicle’s latest stored Driver location and its
      current trip and route context, and the app refreshes live vehicle and delay-notice lists by
      HTTP polling (currently about ten seconds).
 ●    The commuter’s own device GPS is used on-device for map position and geofence
      evaluation, and queue join and heartbeat requests send the needed route and coordinates to
      the backend.
 ●    Map tiles and route rendering are provided by the mobile map SDK and configured mapping
      services, while PostgreSQL remains the source for routes and latest vehicle records.

7.4.4 Passenger Presence Queue and Driver Count Updates
 ●    A commuter joins a selected route’s queue session near the configured terminal geofence,
      and the backend creates or reactivates an anonymous session and returns a session token.
 ●    While the commuter remains present, the app sends periodic heartbeats; the backend updates
      last_seen_at, and inactive or stale sessions are excluded from the active count by the queue
      timeout rule.
 ●    The Driver app obtains the count for the relevant route over REST and receives
      count-change events over the authenticated WebSocket when connected, with periodic
      REST refresh as a fallback. The displayed value is an app-presence count, not a verified
      count of passengers.

7.4.5 Delay Notice Visibility
When a Driver pauses a trip, the app may submit a reason and optional details and choose whether
to broadcast them. The backend stores the event in the trip’s pause history, and the Commuter app
reads active notices through the public delay-notices API and refreshes them periodically. This is
separate from the removed incident-reporting feature.

7.4.6 ETA
The Driver-authenticated ETA API and Commuter public live-vehicle API use an active trip’s
latest sufficiently fresh GPS fix, route geometry, speed, and trip context to provide an ETA. The
backend loads a compatible validated model artifact for inference when available; otherwise it
returns a clearly labeled distance/speed baseline when valid inputs permit, or an unavailable state.
The Commuter response contains only public vehicle and trip fields and excludes Driver account and
contact information.


7.5 Communication and State Ownership
             Data or event                   Authoritative owner              Client access pattern
Accounts, Driver profiles, vehicles,   PostgreSQL via FastAPI      Authenticated REST; public route reads for
routes, terminals                                                  Commuter
Completed and active trips, pause      PostgreSQL via FastAPI      Authenticated REST
history




                                                       48
               Data or event                  Authoritative owner                         Client access pattern
Historical trip GPS                     gps_logs in PostgreSQL              Driver REST upload and own-trip history
                                                                            fetch
Latest Driver and vehicle position      driver_locations in PostgreSQL      Driver REST update; Commuter public REST
                                                                            polling
Anonymous passenger-presence session    PostgreSQL plus client-held         Commuter REST join and heartbeat; Driver
                                        session token                       REST count and WebSocket updates
Delay notice                            Persisted trip pause event          Driver REST write; Commuter REST polling
Targeted notifications                  PostgreSQL notification record      Authenticated REST list and read; WebSocket
                                                                            push when connected
Active WebSocket connections            Backend process memory              Authenticated WebSocket; reconnecting
                                                                            clients fall back to REST where implemented

WebSocket delivery is best-effort and process-local. Persistent records are read back through
REST; WebSocket messages are an update channel, not durable event storage.


7.6 Security and Operational Boundaries
 ●    Role and account-status checks are enforced by backend dependencies, not only by hidden
      client screens.
 ●    Driver trip and GPS endpoints verify that the authenticated Driver owns the referenced
      records.
 ●    Commuter map and queue endpoints expose only the public data needed for those functions,
      and queue sessions use opaque tokens rather than commuter accounts.
 ●    Secrets, database URLs, API base URLs, Mapbox credentials, CORS origins, and SMTP
      and SMS settings belong in environment configuration and must not be embedded in
      documents or committed as credentials.
 ●    The backend uses a single in-memory WebSocket manager; multi-worker or multi-instance
      deployments need a shared event broker or equivalent.


7.7 Source Layout Reference
                         Area                                                  Main path
FastAPI application and routers                  backend/app/main.py, backend/app/routers/
Models and request/response schemas              backend/app/models/, backend/app/schemas/
Shared business services and security            backend/app/services/, backend/app/core/
Alembic migrations and seeds                     backend/alembic/, backend/seed/
Driver mobile client                             mobile/driver-app/src/
Commuter mobile client                           mobile/commuter-app/src/
Admin web client                                 web_ui/web/src/
ETA workspace                                    ai_ml/src/, ai_ml/data/, ai_ml/models/




                                                           49
8. INTERFACE REQUIREMENTS
8.1 User Interface
 ●   Driver Mobile App: a mobile-optimized, minimal-input interface with large tap targets for
     Start Trip, Pause Trip, Resume Trip, and End Trip, a delay reason prompt, a trip summary,
     the trip ETA, Trip Logs with a path view, profile with password change, notifications, and
     the waiting-commuter count, designed to be usable one-handed while a driver is at a stop.
 ●   Admin Web Portal: a desktop/tablet-oriented interface with three pages – a Users page for
     creating, modifying, suspending, and reactivating driver accounts together with their
     vehicles, an Audit Logs page, and a basic Profile Information page – and with no dashboard
     page.
 ●   Commuter Mobile App: a registration-free interface with public routes, a live vehicle map
     with vehicle details and delay notices, the commuter’s readable location, a
     terminal-geofence route prompt with a “No thanks” option, queue confirmation and success
     states, and an approaching-vehicle cue, requiring no technical background to use.
 ●   All interfaces follow a consistent visual language (colors, iconography, terminology) across
     modules for ease of recognition by users who may switch between roles or devices. UI
     reference images are kept in the repository’s UIs and Prototype folders.


8.2 Software Interface
 ●   Backend REST API (JSON over HTTPS) and an authenticated WebSocket connecting the
     client applications to the system modules, with generated OpenAPI documentation (/docs)
     and health checks (/health).
 ●   PostgreSQL relational database hosted on Supabase, accessed through the backend’s
     SQLAlchemy data access layer and migrated with Alembic.
 ●   The AI regression model (HistGradientBoostingRegressor), called by the ETA Prediction
     module through GET /eta/trip/{trip_id}, with a labeled baseline fallback.
 ●   The device’s GPS/location services, accessed through the mobile application’s location API,
     with access tokens kept in secure device storage (Expo SecureStore).
 ●   A mapping service interface for rendering live vehicle locations and routes (Mapbox in the
     mobile apps, Leaflet in the Admin portal), including reverse geocoding for the commuter’s
     readable location, and an OSRM route-distance integration.
 ●   SMTP for emails and the UniSMS service for one-time codes, configured as backend-only
     secrets.




                                               50
8.3 Hardware Interface
 ●   The driver’s personal smartphone (Android or iOS), equipped with a GPS/GNSS sensor and
     cellular or Wi-Fi data connectivity; no dedicated GNSS/AVL hardware is required.
 ●   The commuter’s personal smartphone with location services and data connectivity.
 ●   A standard desktop, laptop, or tablet with a modern web browser for the Terminal Admin.
 ●   Application servers meeting the minimum specifications required to host the Backend API,
     and the Supabase-hosted database.




                                             51
9. DATA REQUIREMENTS
9.1 Database Overview
     The relational data model has 17 application tables in the PostgreSQL database hosted on
Supabase, defined by the SQLAlchemy models in backend/app/models. This section summarizes
the entities and their relationships; the complete field list, types, nullability, keys, and field
purposes are given in the Database Matrix (Appendix F), and the entity-relationship diagram is
provided in Appendix B.

           Entity / table                              Purpose in the no-dispatch system
accounts                    Login identity, password hash, role (admin or driver), status, and initial-password state.
users                       Driver identity, contact details, license data, and account relationship; Admin accounts
                            have no row here.
vehicles                    Canonical vehicle owner, optional borrower, plate, body number, color, type, condition,
                            registration, and activity state.
terminals                   Terminal identity and rectangular geofence bounds.
destinations                Route destination names and geographic coordinates.
routes                      Terminal-to-destination route, distance, optional average duration, geometry, and active
                            state.
trips                       One-way route trip with Driver, vehicle, route, direction, timestamps, measurements, and
                            completion state.
trip_pause_events           Pause and resume timestamps for a trip, with optional delay reason, details, and broadcast
                            flag; GPS tracking continues during a pause.
driver_locations            Latest known foreground location for a Driver and vehicle (one row per Driver).
gps_logs                    Ordered location samples linked to a trip.
geofence_events             Vehicle geofence enter and exit records where emitted by the trip-readiness workflow.
passenger_queue_entries     Anonymous route and terminal session with active and presence timestamps and an
                            opaque token.
notifications               Account-targeted message, type, read state, and timestamp.
audit_logs                  Actor, action, target, outcome, contextual data, and timestamp.
email_verifications         Pending email-change challenge with hashed OTP, expiry, attempts, and resend time.
password_reset_otps         Password-recovery challenge with hashed OTP and reset token, send count, and cooldown
                            state.
password_change_otps        Signed-in Driver password-change challenge with hashed OTP, expiry, attempts, send and
                            cooldown state, and hashed verification-token state.


Relationships
             Relationship                                      Cardinality and behavior
accounts → users                One account may have zero or one Driver profile; users.account_id is required and
                                unique. Admin accounts have no Driver profile.
accounts → terminals            A terminal may refer to zero or one Admin account; terminals.admin_id is nullable and
                                unique (a retained terminal-management reference).
users → vehicles (owner)        A vehicle has exactly one required canonical owner; owner_id is not unique, so an
                                owner may own multiple vehicles.




                                                       52
            Relationship                                                Cardinality and behavior
users → vehicles (borrower)             A vehicle may have no borrower or one borrower; borrower_id is nullable and unique,
                                        and borrowing never replaces the owner.
users, vehicles, routes → trips         Each trip requires one Driver, one vehicle, and one route; each can be used by many
                                        trips over time.
trips → gps_logs                        A trip may have zero or many GPS samples; each sample belongs to exactly one trip.
trips → trip_pause_events               A trip may have zero or many pause events; deleting a trip cascades to its pause events.
users → driver_locations                The Driver ID is also the primary key, so there is at most one latest-location row per
                                        Driver.
routes, terminals →                     Each anonymous queue session is tied to one route and one terminal; route or terminal
passenger_queue_entries                 deletion cascades to these entries.
accounts → notifications                An account can receive many notifications; each has one recipient.
accounts → audit_logs                   An audit event has zero or one account actor (none for system actions); actor_type
                                        preserves the actor category.
accounts → OTP tables                   Each email_verifications, password_reset_otps, and password_change_otps row
                                        belongs to one account; email_verifications and password_reset_otps allow at most one
                                        row per account (unique account_id) and cascade-delete with the account.
terminals, vehicles →                   Each event references one terminal and one vehicle; each can appear in many events.
geofence_events

alembic_version, if present in a database, is Alembic’s schema-version tracking table and is not
an application entity. Dispatch, reservation, ticket, dispatcher, and incident tables are excluded
from the current model; historical migrations remain in source to support upgrades from older
schemas.


9.2 Data Integrity
      Every piece of data stored by the system is validated at the point of entry before it is
committed to the database. GPS coordinates, trip records, pause events, user and vehicle records,
and queue entries are checked for completeness, correct data types, and duplicate values (such as
a repeated license, phone, or plate number) before being saved. Foreign-key relationships – for
example, a Trip referencing a valid Driver, Vehicle, and Route, a GPS Log referencing a valid
Trip, or a Driver profile referencing a valid Account – are enforced at the database level to
preserve consistent entity referencing across modules. A new trip stores its driver, vehicle, and
route directly. A passenger queue entry references one route and one terminal and carries an
opaque token with no personal data. Audit records reference their targets by table name and
identifier, so they cannot be foreign keys, and coordinates are stored to six decimal places, which
does not imply GPS accuracy.
    ID                                        Data integrity requirement                                        Realized by
DI-01        A Driver profile shall reference one account; identifiers and unique contact and vehicle        FR-13
             fields shall retain their applicable unique constraints.
DI-02        A route-based trip shall store direct Driver, vehicle, route, direction, start time, and        FR-32
             completion state; a new trip shall not require a dispatch record or ticket.
DI-03        A passenger queue entry shall reference one route and terminal and shall use an opaque          FR-50
             session token without commuter personal data.
DI-04        GPS samples shall reference the trip for which they were captured and retain capture time       FR-25
             and coordinates.




                                                                53
    ID                                    Data integrity requirement                                     Realized by
DI-05      Account roles and status shall be enforced by application authorization and corresponding   FR-16
           schema constraints.

Repository ID mapping: DI-01 to DI-05 correspond to SRS-ND-DATA-FR-001 to
SRS-ND-DATA-FR-005.


9.3 Backup and Recovery
     The production database is backed up by a scheduled GitHub Actions workflow, kept in a
separate private repository, that runs daily at 02:00 Asia/Manila. The workflow connects with the
Supabase PostgreSQL session-pooler connection string stored as a protected GitHub secret, takes
a dump of the schema and data, encrypts it with age using a public key, and uploads the resulting
dump.age file to a private GitHub repository that is separate from the live Supabase project. Only
the holder of the matching private key can decrypt the file.

      To recover, the encrypted artifact is retrieved from the private backup repository, decrypted
in a controlled environment with the protected private key, restored to a PostgreSQL or Supabase
target (preferably a separate recovery project first), and validated before it is treated as a recovery
copy. A restore was tested by loading a dump into a separate Supabase project and comparing the
restored database with the source. The system targets a Recovery Point Objective (RPO) of up to
24 hours, which follows from the daily schedule; the actual recovery time depends on the dump
size, the transfer, and the restore duration. In the event of server failure or data corruption, the
restored database is brought to the current schema revision by applying the Alembic migrations
before the system is brought back online. The Alembic source head is c9d1e3f5a7b2.
      The gps_logs table is the largest and fastest-growing table, because the Driver app captures
about one sample every five seconds during an active trip. A separate scheduled GPS archive
workflow limits its growth. The workflow selects completed trips that have had no new GPS
samples for at least 16 days, exports the GPS samples of exactly that trip set, and compares the
exported trip and sample counts with the selected records; a mismatch stops the cleanup. It then
encrypts the archive and uploads it to the off-platform private backup repository, and only after
the export and verification succeed does it delete the GPS samples of that same trip set. The trips
rows and their route, driver, vehicle, direction, timing, completion, and measured-summary fields
are kept. If selection, export, verification, encryption, or upload fails, the cleanup does not
proceed and the samples remain for a later retry.

     The ETA training-data exporter reads GPS samples from the live database, so samples that
have been archived must be restored from the archive before they are used to retrain the model.




                                                           54
10. TESTING STRATEGY
10.1 Unit Testing
     Individual components – such as authentication and role checks, GPS coordinate validation,
geofence evaluation, trip start rules, GPS ownership checks, distance and speed calculation, queue
expiry, ETA input preparation, and account-creation validation – are tested in isolation to confirm
each function behaves correctly against expected and edge-case inputs before integration.
Backend tests exist for authentication, geofence, and trips.


10.2 Integration Testing
      Verifies that modules interact correctly through the Backend API, for example, that a started
trip makes the vehicle appear on the commuter live map, that a broadcast pause surfaces its delay
notice in the Commuter Mobile App and clears after the trip resumes, that a queue join changes
the driver’s count, and that a Terminal Admin-created driver can log in and must set a new
password.


10.3 User Acceptance Testing (UAT)
     Conducted with the actual respondent groups: commuters, drivers, and the Terminal Admin.
These users exercise the pilot system on real or simulated routes and confirm that it matches how
multicab trips and commuting actually happen on the ground.


10.4 GPS Tracking and ETA Testing
      Live field trials along the five routes confirm GPS transmission accuracy and update
frequency, stale-fix handling, route geometry, and terminal geofence boundaries on the target
      devices. The training script evaluates the HistGradientBoostingRegressor using validation
Mean Absolute Error (MAE) and median absolute error in minutes on held-out trips. Trips are kept
grouped so that the same trip never appears in both training and validation. Training requires at
least 30 distinct completed trips and 200 valid GPS snapshots; after held-out evaluation, the
estimator is refit on all eligible snapshots and saved as a model bundle. The script does not report
RMSE or MAPE or compare the held-out error with the distance/speed baseline.


10.5 Security Testing
     Verifies role-based access control boundaries, login responses, initial-password
enforcement, signed-in password change, one-time-code and cooldown behavior, the
email-verification attempt cap, token and secret handling, Terminal Admin-only endpoints,
scoped driver access, and protection of commuter and driver data in compliance with the Data
Privacy Act of 2012 (RA 10173).



                                                55
10.6 Performance and Compatibility Testing
     Measures server responsiveness under a representative load of 25 concurrent sessions,
concurrent GPS transmissions, WebSocket delivery, and commuter polling, particularly during
simulated peak commuting periods, to confirm the system meets its performance and availability
requirements. Compatibility checks cover at least one physical Android device and one iOS
device, the supported browsers for the Admin Web Portal, the correct build configuration for each
environment, and the delivery of email and SMS codes on the deployed backend.


10.7 System Test Cases
These are planned system-level tests, not execution results. Every case is Not Run until performed
and recorded in a controlled test environment. They define end-to-end cases for the Driver Mobile
App, Commuter Mobile App, Admin Web Portal, and FastAPI backend within the current
no-dispatch scope. Do not run account, trip, or migration cases against production data.

10.7.1 Test Conventions and Entry Criteria
 ●   Test level: system and end-to-end, using the mobile clients, web portal, API, and a
     non-production database together.
 ●   Execution status: all cases start as Not Run. Record the actual result, date, tester, build and
     API revision, and defect ID when executed.
 ●   Priority: P1 = core access or trip and queue path; P2 = important supporting behavior; P3 =
     secondary or environment-dependent behavior.
 ●   Data safety: use dedicated test accounts, vehicles, routes, trips, and queue sessions; never
     exercise suspension, trip creation, OTP delivery, or destructive migration tests on production
     accounts or data.
 ●   Time handling: date-boundary and daily-metric cases use Asia/Manila. SMS cases need a
     configured UniSMS test-capable environment, and email cases need configured SMTP and a
     tester-controlled mailbox.

Before execution:
 ●   Confirm the backend, clients, and target database are the intended test revisions; record the
     Git commit or build version and the alembic current output.
 ●   Confirm the test database is at the source Alembic head and contains an active terminal, at
     least one active route with geometry, and test multicab vehicles.
 ●   Create one active Driver with a vehicle, one Admin, a suspended Driver, a disabled Driver,
     and a second Driver for authorization and ownership checks.
 ●   Configure one account with a verified email and one with a valid Philippine mobile number,
     and verify SMTP and UniSMS settings without exposing provider secrets in test evidence.
 ●   Install current Driver and Commuter builds on supported test devices with location
     permission and device location enabled, using a known location inside and outside the



                                                56
      terminal geofence.
 ●    Ensure a second device or session can observe commuter map and Driver queue changes,
      and record the device and network conditions for GPS timing tests.

10.7.2 Authentication and Accounts
     ID       Trace    Scenario and test data                    Steps                                Expected result                   Pri.   Status
ST-AUTH-0 FR-01       Driver signs in through the   Open the Driver app; submit        Authentication succeeds and the Driver           P1     Not
01                    Driver portal with a valid    valid credentials.                 reaches the appropriate protected flow. No              Run
                      phone username and                                               other portal’s role is disclosed.
                      password.
ST-AUTH-0 FR-01       Invalid password,         Submit credentials that are      Access is denied: an unknown account or a              P1     Not
02                    unknown username, or role invalid or belong to a different role mismatch returns “Account doesn’t                        Run
                      mismatch at a portal.     portal role.                     exist,” a wrong password for an active
                                                                                 account returns “Incorrect password,” and no
                                                                                 token or protected data is returned.
ST-AUTH-0 FR-01       Suspended and disabled        Attempt login once with each       Both accounts are denied with “Account           P1     Not
03                    Driver accounts attempt       inactive test account.             doesn’t exist”; the account remains                     Run
                      login.                                                           unchanged and the client receives no
                                                                                       protected session.
ST-AUTH-0 FR-02       New account requires an       Sign in with a new account;        Protected functions are blocked until a          P1     Not
04                    initial password change.      try navigating to Home before      successful change; must_change_password                 Run
                                                    changing the temporary             becomes false; the next login reaches the
                                                    password; complete a valid         normal app flow.
                                                    change and sign in again.
ST-AUTH-0 FR-03,      Password recovery by          Request reset for a test email;    The OTP is delivered and validated; the          P1     Not
05        FR-06       email OTP.                    retrieve the OTP; submit it; set   password is replaced; the new password                  Run
                                                    and confirm a valid new            works and the old one fails. No OTP or
                                                    password; log in.                  password is exposed in client responses or
                                                                                       logs.
ST-AUTH-0 FR-03,      Password recovery by          Request reset for a test           UniSMS delivers the OTP; verification and        P1     Not
06        FR-05       mobile OTP.                   Philippine mobile number;          reset succeed; login accepts the new                    Run
                                                    retrieve the SMS OTP; verify       password.
                                                    it; set a new password; log in.
ST-AUTH-0 FR-03       OTP resend cooldown.          Request a code, request            Resends are blocked during the 60-second         P2     Not
07                                                  another inside 60 seconds,         cooldown; after three sends the three-minute            Run
                                                    then test the three-send limit     cooldown applies. Record exact observed
                                                    and the subsequent cooldown        responses and times.
                                                    using controlled time or
                                                    recorded timestamps.
ST-AUTH-0 FR-06,      Password policy and           Submit a password that             The invalid password is rejected without         P1     Not
08        FR-07       logout.                       violates configured validation;    changing credentials. Logout clears the local           Run
                                                    then log in successfully and       access token and protected pages require
                                                    log out.                           authentication.



10.7.3 Driver Account, Profile, and Vehicle Management
     ID       Trace    Scenario and test data                    Steps                                Expected result                   Pri.   Status
ST-USER-0   FR-09,    Terminal Admin creates a      In the Admin portal, enter         Driver and vehicle are created and linked;       P1     Not
01          FR-17     Driver with a new vehicle.    valid personal, license, and       vehicle type is fixed to Multicab; the account          Run
                                                    vehicle data; submit.              requires initial password setup; success is
                                                                                       shown only after backend success.
ST-USER-0   FR-17     Terminal Admin assigns        Create a Driver and choose an      The existing vehicle is associated as           P1      Not
02                    an eligible existing          eligible existing vehicle;         borrowed without a duplicate or a replaced              Run
                      multicab to a borrowing       submit; inspect owner and          canonical owner; type and eligibility rules are
                      Driver.                       borrower records.                  enforced.
ST-USER-0   FR-09,    Invalid or duplicate        Attempt creation with        Client and API validation reject invalid data;           P1     Not
03          FR-14     account and vehicle values. malformed phone or email and no partial Driver or vehicle record is left                     Run
                                                  duplicate phone and plate    behind.
                                                  values.
ST-USER-0   FR-12     Terminal Admin views a        Open a Driver’s details from       Correct Driver details and vehicle are shown;    P2     Not
04                    Driver and the associated     the Admin portal.                  private fields of other accounts are not                Run
                      vehicle.                                                         exposed.
ST-USER-0   FR-12,    Terminal Admin suspends       Suspend a test Driver; confirm Status transitions persist; suspension blocks        P1     Not
05          FR-16     and reactivates a Driver.     login denial; reactivate; sign in access and reactivation restores it; each                Run
                                                    again.                            supported action creates its audit entry.



                                                                    57
    ID         Trace    Scenario and test data                    Steps                               Expected result                   Pri.   Status
ST-USER-0    FR-16     Terminal Admin edits          Update license number and         Authorized edits persist and are audited;        P2     Not
06                     license and vehicle           expiry and the vehicle plate;     duplicates and invalid fields are rejected;             Run
                       regulatory fields.            try duplicate values.             unrelated personal details are unchanged.
ST-USER-0    FR-14     Driver edits personal         Enter valid contact data; try a   Phone validation blocks invalid submission.      P1     Not
07                     details and verifies a        non-numeric or wrong-length       The new email is saved only after the correct           Run
                       changed email.                phone; change email and           OTP; cancellation or a wrong OTP leaves the
                                                     submit the OTP.                   old email intact.



10.7.4 Routes, Terminals, and Trip Lifecycle
    ID         Trace    Scenario and test data                    Steps                               Expected result                   Pri.   Status
ST-TRIP-00   FR-32,    Driver loads route choices.   Open the trip-start flow with     Only eligible active routes are selectable;      P1     Not
1            FR-42,                                  active and inactive routes in     route name, destination, direction, and                 Run
             FR-45                                   test data.                        available geometry match backend data.
ST-TRIP-00   FR-33,    Outgoing trip starts from a   Keep the Driver app               The backend confirms the fresh fix is inside     P1     Not
2            FR-44     fresh fix inside the          foregrounded; place the device    the geofence and creates one active outgoing            Run
                       terminal.                     inside the configured terminal    trip with the authenticated Driver, associated
                                                     geofence; select outgoing and     vehicle, and selected route.
                                                     start.
ST-TRIP-00   FR-33     Outgoing start outside the    With a fresh fix outside the      The start is rejected with an actionable reason P1      Not
3                      terminal.                     geofence, attempt an outgoing     and no trip record is created.                          Run
                                                     start.
ST-TRIP-00   FR-33     Returning trip may start      Select returning and an active    The trip starts without terminal readiness and   P1     Not
4                      away from the terminal.       route while outside the           is stored as returning with direct Driver,              Run
                                                     terminal geofence; start.         vehicle, and route identity.
ST-TRIP-00   FR-34     Prevent conflicting or        While a trip is active, try to    Each invalid attempt is rejected; the existing   P1     Not
5                      invalid trip starts.          start another; repeat with an     trip is unchanged and no duplicate active trip          Run
                                                     inactive route and an             is created.
                                                     unavailable vehicle.
ST-TRIP-00   FR-24,    GPS samples during an         Start a trip; keep the app        Successfully uploaded fresh fixes are stored   P1     Not
6            FR-25,    active trip and ownership     foregrounded and moving;          against the active owned trip. Uploads are              Run
             FR-26     enforcement.                  inspect samples; attempt a        attempted about every five seconds when the
                                                     sample for another Driver’s       app is foregrounded and a fresh fix is
                                                     trip and after completion.        available. Failed uploads are not queued for
                                                                                       later retry. Unauthorized and completed-trip
                                                                                       writes are rejected.
ST-TRIP-00   FR-36,    Complete a trip and inspect End the trip; open Trip Logs        Completion, arrival time, duration, and          P1     Not
7            FR-38     trip history.               and its detail overlay.             available measurements are saved; ordered               Run
                                                                                       GPS samples draw the path. Missing samples
                                                                                       are shown honestly, not as a fabricated path.
ST-TRIP-00   FR-35,    Pause and resume without      During an active trip, pause;     Pause and resume timestamps are stored; no       P1     Not
8            FR-56     a commuter broadcast.         choose “Nothing’s wrong”;         public delay notice is exposed; GPS logging             Run
                                                     resume.                           continues where fresh fixes are available.
ST-TRIP-00   FR-35,    Pause with a broadcast       Pause; choose each supported       Reason, details, and broadcast choice are        P1     Not
9            FR-56     reason and optional details. reason, including “Others”         stored. The matching route notice appears               Run
                                                    with details; enable broadcast;    while active and is no longer shown as active
                                                    view the Commuter live map;        after resumption.
                                                    resume.
ST-TRIP-01   FR-39     Driver Home daily metrics     Complete known trips with         Each completed one-way trip counts once;         P2     Not
0                      use completed trips for the   known distance and speed on       distance and speed use available                        Run
                       Manila date.                  the current day; view Home;       measurements; filtering uses Asia/Manila;
                                                     repeat across the date            empty values show an empty state and
                                                     boundary or with no               incomplete trips are not counted.
                                                     completed trips.



10.7.5 Commuter Live Map and Passenger Queue
    ID         Trace    Scenario and test data                    Steps                               Expected result                   Pri.   Status
ST-COMM-     FR-28,    Commuter sees active          Open the live map with            Route and vehicle details match API data; the P1        Not
001          FR-30,    routes, vehicles, and own     location permission granted;      location marker follows the device GPS; a               Run
             FR-45     location.                     compare route and vehicle         readable address appears when geocoding
                                                     data to the backend; move the     succeeds; no Driver contact or account data is
                                                     device.                           exposed.
ST-COMM-     FR-47     Route prompt appears only Test once inside and once             The prompt appears inside the geofence and       P1     Not
002                    inside the terminal.      outside the configured                not outside. “No thanks” dismisses it for the           Run
                                                 terminal bounds.                      current terminal visit.




                                                                      58
    ID       Trace    Scenario and test data                    Steps                               Expected result                    Pri.   Status
ST-COMM-   FR-48,    Commuter confirms a           Inside the geofence, select an    One opaque session is created for the route       P1     Not
003        FR-50     route and joins the           active route and confirm;         and terminal without personal identity; the              Run
                     anonymous queue.              inspect the API or database       app shows processing then success and
                                                   with test tooling.                returns to the live map.
ST-COMM-   FR-51,    Heartbeat, geofence exit,     Join; send heartbeats; leave      Heartbeats update last-seen; leaving              P1     Not
004        FR-52     and stale session behavior.   the geofence; separately let a    deactivates the session; inactive and stale              Run
                                                   test session age past two         sessions are excluded from counts.
                                                   minutes.                          Timeliness is bounded by foreground
                                                                                     execution and refresh behavior.
ST-COMM-   FR-53,    Driver queue count follows Connect the Driver and               The connected Driver receives count changes; P1          Not
005        FR-54     commuter join and leave.   Commuter apps; create and            REST refresh recovers after the interruption;            Run
                                                deactivate a session for the         an API failure is shown as unavailable, not
                                                Driver’s current route;              zero.
                                                interrupt the WebSocket once.
ST-COMM-   FR-31     Approaching vehicle cue.      With location permission, use     The approach cue appears only when current        P2     Not
006                                                a test vehicle whose fresh        location and sufficiently fresh vehicle                  Run
                                                   position approaches the           position satisfy the approach rule; stale or
                                                   commuter; then use stale or far   unrelated data creates no false cue.
                                                   vehicle data.
ST-COMM-   FR-56,    Commuter sees a Driver        The Driver broadcasts a pause     The Commuter sees the route-matched               P1     Not
007        FR-57     delay broadcast.              notice for a route; wait for      reason, details, and pause state while valid;            Run
                                                   map polling; resume the trip.     the notice ceases after resume or the recency
                                                                                     period. An unbroadcast pause is not public.



10.7.6 Notifications, Admin Pages, and Audit
    ID       Trace    Scenario and test data                    Steps                               Expected result                    Pri.   Status
ST-OPS-001 FR-71,    Driver reads and marks        Create or receive a test          The owned notification appears and the read       P2     Not
           FR-72     own notification.             notification; fetch it; mark it   state persists; cross-account access is denied;          Run
                                                   read; try to access another       the notification remains retrievable after
                                                   account’s notification.           reconnect if live delivery was missed.
ST-OPS-002 FR-16,    Terminal Admin reviews        Create or update a test account   Supported actions include actor, action,          P1     Not
           FR-67,    account and vehicle audit     and vehicle; suspend and          target, and timestamp or context where                   Run
           FR-68     activity.                     reactivate an account; inspect    implemented; audit access is restricted to the
                                                   the audit page or API.            authorized Admin.
ST-OPS-003 FR-69,    Trip history is separate      Start and end a test trip and     Trip and GPS data appear in trip history; the     P2     Not
           FR-70     from audit history.           generate one account action;      account action appears in audit history;                 Run
                                                   inspect each history surface.     neither is mislabeled as the other.
ST-OPS-004 FR-15,    Admin portal pages and        Log in as the Terminal Admin;     Only the Users, Audit Logs, and Profile           P2     Not
           FR-40,    removed features.             open Users, Audit Logs, and       Information pages exist, data matches the                Run
           FR-68                                   Profile Information; look for     APIs, empty and unavailable states are
                                                   dashboard, live map, trip logs,   distinct, and no dispatch feature is presented.
                                                   and dispatch features.



10.7.7 Cross-Cutting Security and Reliability Checks
    ID       Trace    Scenario and test data                    Steps                               Expected result                    Pri.   Status
ST-X-001   FR-01,    API authorization             With Driver credentials,          The backend rejects unauthorized role and         P1     Not
           FR-16,    boundaries.                   request Admin-only account,       ownership requests; changing client UI or                Run
           FR-68                                   audit, and route-management       request parameters cannot grant access.
                                                   endpoints; with one Driver
                                                   token, request another
                                                   Driver’s profile, trip, and
                                                   notification.
ST-X-002   FR-24,    Temporary network loss        Interrupt the network during      The app reports or recovers from the failure      P2     Not
           FR-25,    during foreground use.        trip GPS upload and during a      without corrupting trip or queue state.                  Run
           FR-26,                                  commuter heartbeat; restore it    Document any missing GPS samples or
           FR-38,                                  and inspect behavior.             delayed queue updates.
           FR-51
ST-X-003   FR-13,    Referential integrity and     Submit invalid foreign keys    Database and API constraints prevent orphan          P1     Not
           FR-16,    duplicate submissions.        and duplicate requests through or duplicate-invalid records; a failed                      Run
           FR-25,                                  an authorized test API client; operation leaves no partial transaction.
           FR-32,                                  inspect persisted records.
           FR-50
    ID       Trace    Scenario and test data                    Steps                               Expected result                    Pri.   Status
ST-X-004   FR-05,    Email or SMS provider         In the test environment,          Provider failure is handled without exposing      P2     Not
           FR-73,    unavailable.                  disable provider credentials or   secrets or undoing the committed action; the             Run



                                                                    59
    ID      Trace   Scenario and test data               Steps                            Expected result               Pri.   Status
          FR-74                              simulate a provider error;    failure is observable through safe logs or
                                             perform an eligible account   client behavior.
                                             action.



10.7.8 Exit Criteria and Known Exclusions
      The suite is ready for sign-off when all P1 cases have been executed on recorded client, API,
and database versions, failures have linked defect IDs, environment-dependent cases identify the
provider and build used, and unresolved known gaps are explicitly accepted or tracked. A test run
must not be reported as passed based solely on source inspection. For each execution, record the
test case ID, tester, date and time, app version or build, API commit or deployment, database
Alembic revision, actual result, pass, fail, or blocked status, concise evidence, defect reference,
device model and OS, permission state, network conditions, and non-sensitive test identifiers; for
external notification cases record the provider environment result without copying tokens or OTP
secrets.




                                                            60
11. ACCEPTANCE CRITERIA
     The table below defines the acceptance criteria used to formally verify that key functional
and non-functional requirements have been correctly implemented. The numeric targets of
Section 6 are acceptance criteria, and measured results are recorded in the test records.
 Criteria            Requirement                           Acceptance Test                               Pass Condition
   ID
AC-01       FR-24, FR-27, FR-28 – GPS         Start an outgoing trip on a test device at    While the app is foregrounded, uploads are
            capture & live display            the terminal and keep the trip screen in      attempted about every five seconds when a
                                              the foreground for 10 minutes.                fresh fix is available. Successfully received
                                                                                            pings are stored and the vehicle appears on
                                                                                            the Commuter map within the refresh interval.
                                                                                            Failed uploads are not queued for later retry;
                                                                                            connectivity interruptions may therefore
                                                                                            leave gaps in trip history.
AC-02   FR-59, FR-61, FR-63, FR-64 — ETA display
        Start an active trip in the Driver app. Observe the Driver ETA and the Commuter
        live-vehicle ETA with fresh GPS data, then test stale GPS and unavailable geometry.
        Expected: Both clients update when a valid estimate is available; the estimate source
        is identified, and unavailable inputs produce no ETA.
AC-03       FR-60, FR-65 – ETA accuracy       Run the trainer with eligible real data.   The script reports validation MAE and
                                              Inspect the held-out trip evaluation and  median absolute error in minutes for
                                              resulting model bundle.                  held-out trips grouped by trip. When
                                                                                         the training data checks pass, the
                                                                                         trainer saves the model bundle to the
                                                                                         configured output path (by default,
                                                                                         ai_ml/models/eta_model.joblib).
AC-04       FR-33, FR-34 – Trip start rules   Try to start an outgoing trip outside the    Each attempt is refused with a reason and
                                              terminal, a trip on an inactive route, and a no trip is created; a returning trip outside
                                              second trip with the same vehicle.           the terminal succeeds.
AC-05       FR-09, FR-13, FR-17, FR-21,       The Terminal Admin creates a driver with      Valid cases create the records (owner
            FR-23 – Driver account and        a new multicab, a driver with an existing     preserved on borrow, new vehicle type
            vehicle creation                  multicab to borrow, and a driver with a       Multicab); duplicates are rejected with a
                                              duplicate phone, license, or plate number.    validation error and leave no partial
                                                                                            record.
AC-06       FR-10, FR-08 – Admin-only         Try to register a driver account without      The request is refused and no registration
            account creation                  Terminal Admin authorization, and look        option exists for drivers or commuters.
                                              for a registration option in the Commuter
                                              app.
AC-07       FR-55, FR-56, FR-57, FR-58 –      A driver pauses a trip with a reason and      The notice appears on the matching route,
            Delay notice                      broadcast, the route is viewed in the         GPS continues during the pause, and the
                                              Commuter app, and the trip is then            notice no longer shows as active after
                                              resumed.                                      resume.
AC-08       FR-08, FR-45, FR-28 –             Open the Commuter Mobile App without          Route information for the five routes and
            Commuter access                   logging in and view a route.                  live vehicles display without requiring
                                                                                            registration or authentication.
AC-09       FR-47, FR-48, FR-49, FR-50 –      Open the Commuter app inside and              The prompt shows only inside; joining
            Queue join                        outside the terminal geofence and join a      requires confirmation and creates an
                                              route.                                        anonymous entry; “No thanks” hides the
                                                                                            prompt for the visit.
AC-10       FR-51, FR-52, FR-53, FR-54 –      Keep a queue entry fresh, then stop           The count includes the fresh entry and
            Queue count                       heartbeats for over two minutes, and          excludes the stale one, updates by
                                              observe the driver’s Home; then block the     WebSocket or refresh, and shows
                                              count request.                                unavailable when the request fails.
AC-11       FR-01, FR-02, FR-03 – Login       Log in with a driver account on the           Unknown, inactive, and mismatched
            and recovery                      Admin Web Portal, with a Terminal             accounts return “Account doesn’t exist”
                                              Admin account on the Driver app, with a       and a wrong password returns “Incorrect
                                              wrong password, and with a suspended          password,” with no token in either case;
                                              account; log in with a new account;           the new account must set a password
                                              request recovery codes and resend early.      before protected functions; early resends
                                                                                            are refused.
AC-12       FR-12, FR-67, FR-68 –             Suspend a driver and try to log in; open      The suspended driver cannot log in, an
            Suspension and audit              the Audit Logs page as the Terminal           audit record exists, and only the Terminal
                                              Admin and with a driver token.                Admin can read the audit logs.




                                                                61
Criteria            Requirement                          Acceptance Test                                Pass Condition
  ID
AC-13      FR-25, FR-43, FR-44, FR-16 –      Send a GPS sample to another driver’s         All requests are refused, the Admin portal
           Authorization and fixed route     trip and to a completed trip; try to change   offers no route editing, and the seeded
           data                              route geometry or terminal geofence           route and geofence values remain
                                             points with a driver token; look for a        unchanged.
                                             route-editing page in the Admin portal.
AC-14      FR-15 – Admin Web Portal          Log in to the Admin Web Portal as the         Only the Users, Audit Logs, and Profile
           pages                             Terminal Admin.                               Information pages are available, and there
                                                                                           is no dashboard, live map, trip history, or
                                                                                           dispatch page.
AC-15      FR-04 – Signed-in password        As a signed-in Driver, change the             Only the correct current password and a
           change                            password with a wrong current password,       valid code change the password; wrong or
                                             then the correct one with a wrong SMS         expired codes leave it unchanged; early
                                             code, then a valid code; request a code       resends are refused.
                                             again early.
AC-16      NFR-DAT-05 – Schema state         Run the Alembic current-revision              The revision equals the migration head of
                                             command against the target database.          the repository.
AC-17      NFR-CMP-01 to NFR-CMP-04 – Run the apps on a physical Android                   The apps and portal render and function
           Compatibility              device (and an iOS device where                      correctly on all tested platforms.
                                      available), and load the Admin Web
                                      Portal on at least two modern browsers.
AC-18      FR-14 – Driver profile and email Update a driver’s phone with 10 digits         Invalid phone numbers are rejected, and
           OTP                              and with non-numeric characters; change        the new email is stored only after the
                                            the email and submit a wrong, then the         correct code is entered.
                                            correct, code.
AC-19      FR-39, FR-40, FR-38, FR-36 –      Complete known outgoing and returning         Home counts each leg once for the Manila
           Driver dashboard and trip history trips, open Home and Trip Logs, filter by     date, a failed request shows unavailable
                                             date, and block the Home request once.        instead of zero, and the trip path is drawn
                                                                                           from recorded samples.
AC-20      FR-71, FR-72, FR-74 –             Create a notification while the driver is     The notification appears after reconnection
           Notifications                     offline, reconnect, and mark it read; then    and read state persists; a delivery failure
                                             simulate an email or WebSocket failure.       does not roll back the committed action.
AC-21      FR-37 – Automatic trip            Leave a test trip active for more than 24     The background job marks the trip
           completion                        hours.                                        complete without a driver action.




                                                               62
12. REFERENCES
●   Republic Act No. 10173 (2012). Data Privacy Act of 2012.
●   Department of Transportation (DOTr). Public Transport Modernization Program (PTMP)
    Guidelines.
●   Land Transportation Franchising and Regulatory Board (LTFRB). Franchising regulations
    for public utility vehicles.
●   International Organization for Standardization / International Electrotechnical Commission.
    ISO/IEC 25010:2011 - Systems and Software Engineering - Systems and Software Quality
    Requirements and Evaluation (SQuaRE) - System and Software Quality Models.
●   Institute of Electrical and Electronics Engineers. IEEE Std 29148-2018 - Systems and
    Software Engineering - Life Cycle Processes - Requirements Engineering.
●   Ormoc Transport App project repository (yeageurr/Ormoc-Transport-App), main branch:
    Functional Requirements (Account Management and Audit, Audit and Operational Logs,
    Authentication and Accounts, Commuter Mobile App, Dashboard and Reporting, Database
    Matrix, Database Model, Driver Mobile App, Driver Profiles and Vehicles, Entity
    Relationship Diagram, Notifications, Passenger Queue, Routes and Terminals, Trips and
    GPS), Non-functional Requirements (Accuracy, Compatibility, Data Integrity,
    Maintainability, Performance, Reliability, Scalability, Security, Usability), User Stories,
    System Test Cases, System Architecture, ai_ml README and data notes, and the project
    README.
●   Capstone Document Final Revisions and Requirements (problem statement, objectives,
    scope and limitations, stakeholders, user roles, technology, and system modules), project
    team, 2026.




                                             63
13. APPENDICES
13.1 Appendix A – Use Case Diagram




                      Figure 13.1: Use Case Diagram




                                   64
13.2 Appendix B – Entity-Relationship Diagram




                           Figure 13.2: Entity-Relationship Diagram

The diagram contains the 17 application tables registered by the ORM. Relationship cardinalities
are described in Section 9.1 and the full field list is in Appendix F.




                                              65
13.3 Appendix C – System Architecture Diagram




                      Figure 13.3: System Architecture




                                    66
APPENDIX D – REQUIREMENT
TRACEABILITY MATRIX
           Problem                         Objective                                     Requirement                            Use Case
Commuters have no way of         Create a mobile app that gives     The system shall let commuters use the Commuter           UC-02
accessing live PUV locations,    commuters real-time access to      Mobile App without registration to view the five routes
leaving them waiting for hours   drivers’ live location while on    and the live location of vehicles on route (FR-08, FR-42,
in uncertainty about when the    route.                             FR-45, FR-28, FR-29, FR-30, FR-31).
PUV for their destination will
arrive and be available.
Commuters have no way of         Serve real-time PUV locations The system shall let drivers start, pause, resume, and          UC-01
accessing live PUV locations,    using live GPS feeds from the end trips, capture and store GPS pings from the driver’s
leaving them waiting for hours   driver.                       smartphone, and keep the latest location of each driver
in uncertainty about when the                                  (FR-32, FR-33, FR-34, FR-35, FR-36, FR-41, FR-37,
PUV for their destination will                                 FR-24, FR-25, FR-26, FR-27).
arrive and be available.
Commuters have no way of         Display ETA to Drivers and        The system shall estimate remaining travel
accessing live PUV locations,    Commuters for active trips and     time with a validated model or labeled
leaving them waiting for hours   upcoming rides.                     distance/speed baseline; return it to the
in uncertainty about when the                                        Driver API and public Commuter feed,
PUV for their destination will                                       recalculate it as fresh GPS arrives, and
arrive and be available.                                              evaluate accuracy (FR-59 to FR-66). UC-01,
                                                                        UC-02
Commuters have no way of         Let drivers broadcast a delay      The system shall let drivers pause and resume trips,    UC-03,
accessing live PUV locations,    notice to the commuters            choose a delay reason and broadcast it, and show active UC-02
leaving them waiting for hours   viewing the route on which the     delay notices to commuters on that route (FR-35, FR-55,
in uncertainty about when the    driver is currently on trip.       FR-56, FR-57, FR-58).
PUV for their destination will
arrive and be available.
Commuters have no way of         Let drivers view their trip logs The system shall keep each trip’s GPS history and let        UC-08
accessing live PUV locations,    and the path taken on their      drivers view their trip logs, route history, and daily
leaving them waiting for hours   past trips, based on GPS pings. dashboard (FR-38, FR-39, FR-40, FR-36, FR-70).
in uncertainty about when the
PUV for their destination will
arrive and be available.
Commuters have no way of         Limit account creation to the      The system shall let only the Terminal Admin create and UC-05,
accessing live PUV locations,    Terminal Admin so that             manage driver accounts and their vehicles, secure        UC-06,
leaving them waiting for hours   random user accounts and           sign-in, and record account actions in audit logs (FR-09 UC-07
in uncertainty about when the    misleading live map feeds are      to FR-16, FR-17 to FR-23; FR-01 to FR-07, FR-04,
PUV for their destination will   prevented.                         FR-67 to FR-69).
arrive and be available.
Commuters have no way of         Show commuters how many            The system shall use the terminal geofence to let          UC-04
accessing live PUV locations,    people are waiting at the          commuters join an anonymous queue and shall show
leaving them waiting for hours   terminal for each route, so that   drivers the active count inside the terminal (FR-44,
in uncertainty about when the    drivers know before departing.     FR-47, FR-48, FR-49, FR-50, FR-51, FR-52, FR-53,
PUV for their destination will                                      FR-54).
arrive and be available.
Commuters have no way of         Keep drivers and commuters         The system shall persist account-targeted notifications    UC-08,
accessing live PUV locations,    informed through account           before live delivery, let drivers read them, and send      UC-07
leaving them waiting for hours   notifications and security         account-security emails without failing committed
in uncertainty about when the    emails.                            actions (FR-71 to FR-74).
PUV for their destination will
arrive and be available.




                                                                    67
APPENDIX E – REPOSITORY
REQUIREMENT CROSS-REFERENCE
This appendix cross-references requirements in the repository’s Functional Requirements and
Non-functional Requirements documents with the SRS requirement or section that covers them.
Repository requirements explicitly listed in E.3 are not implemented in the current code and are
not claimed as current system behavior. Requirements without a repository counterpart come from
the Capstone Document.


E.1 Functional requirements (SRS-ND)
         Repository ID           SRS ID               Repository ID             SRS ID
SRS-ND-ADMIN-FR-001      FR-09               SRS-ND-DRIVER-FR-008     FR-35
SRS-ND-ADMIN-FR-002      FR-17               SRS-ND-NOTIF-FR-001      FR-71
SRS-ND-ADMIN-FR-003      FR-12               SRS-ND-NOTIF-FR-002      FR-72
SRS-ND-ADMIN-FR-004      FR-68               SRS-ND-NOTIF-FR-003      FR-73
SRS-ND-ADMIN-FR-005      FR-15               SRS-ND-NOTIF-FR-004      FR-74
SRS-ND-ADMIN-FR-006      FR-16               SRS-ND-NOTIF-FR-005      FR-56
SRS-ND-ADMIN-FR-007      FR-17               SRS-ND-PROFILE-FR-001    FR-13
SRS-ND-ADMIN-FR-008      FR-15               SRS-ND-PROFILE-FR-002    FR-14
SRS-ND-AUD-FR-001        FR-67               SRS-ND-PROFILE-FR-003    FR-14
SRS-ND-AUD-FR-002        FR-70               SRS-ND-PROFILE-FR-004    FR-19
SRS-ND-AUD-FR-003        FR-69               SRS-ND-PROFILE-FR-005    FR-18
SRS-ND-AUD-FR-004        FR-68               SRS-ND-PROFILE-FR-006    FR-14
SRS-ND-AUTH-FR-001       FR-01               SRS-ND-QUEUE-FR-001      FR-48
SRS-ND-AUTH-FR-002       FR-01               SRS-ND-QUEUE-FR-002      FR-50
SRS-ND-AUTH-FR-003       FR-02               SRS-ND-QUEUE-FR-003      FR-51
SRS-ND-AUTH-FR-004       FR-03               SRS-ND-QUEUE-FR-004      FR-52
SRS-ND-AUTH-FR-005       FR-06               SRS-ND-QUEUE-FR-005      FR-53
SRS-ND-AUTH-FR-006       FR-07               SRS-ND-QUEUE-FR-006      FR-54
SRS-ND-AUTH-FR-007       FR-05               SRS-ND-QUEUE-FR-007      FR-54
SRS-ND-AUTH-FR-008       FR-03               SRS-ND-REPORT-FR-001     FR-39
SRS-ND-COMM-FR-001       FR-45               SRS-ND-REPORT-FR-002     FR-39
SRS-ND-COMM-FR-002       FR-28               SRS-ND-REPORT-FR-003     FR-39
SRS-ND-COMM-FR-003       FR-30               SRS-ND-REPORT-FR-004     FR-68
SRS-ND-COMM-FR-004       FR-47               SRS-ND-REPORT-FR-005     FR-40
SRS-ND-COMM-FR-005       FR-48               SRS-ND-ROUTE-FR-001      FR-42
SRS-ND-COMM-FR-006       FR-51               SRS-ND-ROUTE-FR-002      FR-45
SRS-ND-COMM-FR-007       FR-31               SRS-ND-ROUTE-FR-003      FR-44
SRS-ND-COMM-FR-008       FR-50               SRS-ND-ROUTE-FR-004      FR-46
SRS-ND-COMM-FR-009       FR-57               SRS-ND-ROUTE-FR-005      FR-43
SRS-ND-DATA-FR-001       FR-13               SRS-ND-TRIP-FR-001       FR-32, FR-41
SRS-ND-DATA-FR-002       FR-32               SRS-ND-TRIP-FR-002       FR-32
SRS-ND-DATA-FR-003       FR-50               SRS-ND-TRIP-FR-003       FR-33
SRS-ND-DATA-FR-004       FR-25               SRS-ND-TRIP-FR-004       FR-34
SRS-ND-DATA-FR-005       FR-16               SRS-ND-TRIP-FR-005       FR-36
SRS-ND-DRIVER-FR-001     FR-14               SRS-ND-TRIP-FR-006       FR-24




                                            68
         Repository ID             SRS ID            Repository ID                SRS ID
SRS-ND-DRIVER-FR-002       FR-39            SRS-ND-TRIP-FR-007           FR-38
SRS-ND-DRIVER-FR-003       FR-32            SRS-ND-TRIP-FR-008           FR-25
SRS-ND-DRIVER-FR-004       FR-36            SRS-ND-TRIP-FR-009           FR-26
SRS-ND-DRIVER-FR-005       FR-38            SRS-ND-TRIP-FR-010           FR-59
SRS-ND-DRIVER-FR-006       FR-40            SRS-ND-TRIP-FR-011           FR-35
SRS-ND-DRIVER-FR-007       FR-53

Backup and recovery functional requirements are covered by NFR-REL-06 and Section 9.3:

| Repository ID | SRS reference |
|---|---|
| SRS-ND-DATA-FR-006 | NFR-REL-06; Section 9.3 |
| SRS-ND-DATA-FR-007 | NFR-REL-06; Section 9.3 |
| SRS-ND-DATA-FR-008 | Section 9.3 |




E.2 Non-functional requirements (SRS-NFR)
         Repository ID             SRS ID            Repository ID                SRS ID
SRS-NFR-ACC-AUDIT-001      NFR-ACC-06       SRS-NFR-REL-API-002          NFR-REL-01
SRS-NFR-ACC-DASH-001       NFR-ACC-06       SRS-NFR-REL-API-003          NFR-REL-01
SRS-NFR-ACC-ETA-001        NFR-ACC-03       SRS-NFR-REL-AUTH-001         NFR-REL-05
SRS-NFR-ACC-GEOFENCE-001   NFR-ACC-04       SRS-NFR-REL-GPS-003          NFR-REL-03
SRS-NFR-ACC-GPS-001        NFR-ACC-01       SRS-NFR-REL-NOTIF-001        NFR-REL-05
SRS-NFR-ACC-GPS-002        NFR-ACC-01       SRS-NFR-REL-QUEUE-001        NFR-REL-04
SRS-NFR-ACC-GPS-003        NFR-ACC-01       SRS-NFR-REL-QUEUE-002        NFR-REL-04
SRS-NFR-ACC-NOTICE-001     NFR-ACC-05       SRS-NFR-REL-QUEUE-003        NFR-REL-04
SRS-NFR-ACC-QUEUE-001      NFR-ACC-05       SRS-NFR-REL-TRIP-001         NFR-REL-02
SRS-NFR-ACC-TRIP-001       NFR-ACC-02       SRS-NFR-SCALE-API-001        NFR-SCL-01
SRS-NFR-ACC-TRIP-002       NFR-ACC-02       SRS-NFR-SCALE-CLIENT-001     NFR-SCL-01
SRS-NFR-COMP-API-001       NFR-CMP-04       SRS-NFR-SCALE-DB-001         NFR-SCL-02
SRS-NFR-COMP-API-002       NFR-CMP-04       SRS-NFR-SCALE-DB-002         NFR-SCL-02
SRS-NFR-COMP-MOBILE-001    NFR-CMP-01       SRS-NFR-SCALE-MAP-001        NFR-SCL-04
SRS-NFR-COMP-MOBILE-002    NFR-CMP-02       SRS-NFR-SCALE-QUEUE-001      NFR-SCL-04
SRS-NFR-COMP-MOBILE-003    NFR-CMP-02       SRS-NFR-SCALE-REALTIME-001   NFR-SCL-03
SRS-NFR-COMP-WEB-001       NFR-CMP-03       SRS-NFR-SEC-ADMIN-001        NFR-SEC-08
SRS-NFR-COMP-WEB-002       NFR-CMP-03       SRS-NFR-SEC-ADMIN-002        NFR-SEC-08
SRS-NFR-DATA-ACCOUNT-001   NFR-DAT-01       SRS-NFR-SEC-ADMIN-003        NFR-SEC-08
SRS-NFR-DATA-AUDIT-001     NFR-DAT-04       SRS-NFR-SEC-AUTH-001         NFR-SEC-01
SRS-NFR-DATA-GPS-001       NFR-DAT-03       SRS-NFR-SEC-AUTH-002         NFR-SEC-01
SRS-NFR-DATA-MIG-001       NFR-DAT-05       SRS-NFR-SEC-AUTH-003         NFR-SEC-01
SRS-NFR-DATA-MIG-002       NFR-DAT-05       SRS-NFR-SEC-AUTH-004         NFR-SEC-02
SRS-NFR-DATA-OTP-001       NFR-DAT-04       SRS-NFR-SEC-AUTH-005         NFR-SEC-02
SRS-NFR-DATA-QUEUE-001     NFR-DAT-01       SRS-NFR-SEC-COMM-001         NFR-SEC-10
SRS-NFR-DATA-TRIP-001      NFR-DAT-03       SRS-NFR-SEC-COMM-002         NFR-SEC-10
SRS-NFR-DATA-TRIP-002      NFR-DAT-03       SRS-NFR-SEC-COMM-003         NFR-SEC-10
SRS-NFR-DATA-VEHICLE-001   NFR-DAT-02       SRS-NFR-SEC-COMMON-001       NFR-SEC-07, NFR-SEC-12
SRS-NFR-DATA-VEHICLE-002   NFR-DAT-02       SRS-NFR-SEC-COMMON-002       NFR-SEC-12
SRS-NFR-MAINT-API-001      NFR-MNT-01       SRS-NFR-SEC-COMMON-003       NFR-SEC-12
SRS-NFR-MAINT-API-002      NFR-MNT-01       SRS-NFR-SEC-DRIVER-001       NFR-SEC-09
SRS-NFR-MAINT-API-003      NFR-MNT-01       SRS-NFR-SEC-DRIVER-002       NFR-SEC-09
SRS-NFR-MAINT-CLIENT-001   NFR-MNT-03       SRS-NFR-SEC-DRIVER-003       NFR-SEC-09
SRS-NFR-MAINT-CLIENT-002   NFR-MNT-03       SRS-NFR-SEC-OTP-001          NFR-SEC-03
SRS-NFR-MAINT-CLIENT-003   NFR-MNT-03       SRS-NFR-SEC-OTP-002          NFR-SEC-04
SRS-NFR-MAINT-DB-001       NFR-MNT-02       SRS-NFR-SEC-OTP-003          NFR-SEC-03
SRS-NFR-MAINT-DB-002       NFR-MNT-02       SRS-NFR-SEC-OTP-004          NFR-SEC-06




                                            69
         Repository ID            SRS ID            Repository ID            SRS ID
SRS-NFR-MAINT-DOC-001     NFR-MNT-04       SRS-NFR-SEC-OTP-005      NFR-SEC-07
SRS-NFR-MAINT-DOC-002     NFR-MNT-04       SRS-NFR-USE-ADMIN-001    NFR-USE-06
SRS-NFR-PERF-ADMIN-001    NFR-PERF-03      SRS-NFR-USE-ADMIN-002    NFR-USE-06
SRS-NFR-PERF-ADMIN-002    NFR-PERF-03      SRS-NFR-USE-ADMIN-003    NFR-USE-06
SRS-NFR-PERF-API-001      NFR-PERF-01      SRS-NFR-USE-COMM-001     NFR-USE-04
SRS-NFR-PERF-API-002      NFR-PERF-01      SRS-NFR-USE-COMM-002     NFR-USE-04
SRS-NFR-PERF-API-003      NFR-PERF-02      SRS-NFR-USE-COMM-003     NFR-USE-04
SRS-NFR-PERF-COMM-001     NFR-PERF-05      SRS-NFR-USE-COMMON-001   NFR-USE-07
SRS-NFR-PERF-COMM-002     NFR-PERF-05      SRS-NFR-USE-COMMON-002   NFR-USE-07
SRS-NFR-PERF-DRIVER-001   NFR-PERF-04      SRS-NFR-USE-DRIVER-001   NFR-USE-01
SRS-NFR-PERF-DRIVER-002   NFR-PERF-04      SRS-NFR-USE-DRIVER-002   NFR-USE-01
SRS-NFR-PERF-DRIVER-003   NFR-PERF-04      SRS-NFR-USE-DRIVER-003   NFR-USE-02
SRS-NFR-PERF-QUEUE-001    NFR-PERF-06      SRS-NFR-USE-DRIVER-004   NFR-USE-02
SRS-NFR-REL-API-001       NFR-REL-01       SRS-NFR-USE-DRIVER-005   NFR-USE-03

Backup and GPS archive non-functional requirements are covered by NFR-REL-06 and Section 9.3:

| Repository ID | SRS reference |
|---|---|
| SRS-NFR-REL-BACKUP-001 | NFR-REL-06; Section 9.3 |
| SRS-NFR-REL-BACKUP-002 | NFR-REL-06; Section 9.3 |
| SRS-NFR-REL-GPS-ARCHIVE-001 | NFR-REL-06; Section 9.3 |
| SRS-NFR-REL-GPS-ARCHIVE-002 | NFR-REL-06; Section 9.3 |

E.3 Repository requirements not implemented in the current code
The following repository requirements are not included as current implemented SRS behavior.
They remain visible here for disposition and shall not be treated as passed requirements:

| Repository requirement ID | Current status |
|---|---|
| SRS-NFR-REL-GPS-001 | Durable local GPS buffering and automatic upload retry are not implemented; failed uploads may leave gaps in trip history. |
| SRS-NFR-REL-GPS-002 | GPS sample idempotency keys and server-side deduplication for retried samples are not implemented. |
| SRS-NFR-SEC-AUTH-006 | A limit of three consecutive failed login attempts and its recovery cooldown are not implemented. |




                                           70
APPENDIX F – DATABASE MATRIX
Source of truth: SQLAlchemy models in backend/app/models (Database Matrix
SRS-ND-DATA-MATRIX, version 1.0, review date 2026-11-25). Types are shown in
PostgreSQL-oriented form. PK means primary key, FK foreign key, UQ unique, and IDX
indexed. Enum columns use PostgreSQL named enum types, and the labels below use the Python
enum names unless noted. Defaults describe model or database defaults where declared. TSTZ
stands for TIMESTAMP WITH TIME ZONE.

accounts
Login identity, authorization role, account status, and credentials for Admin and Driver users.
             Field             Main data type            Null / key / default                              Purpose
account_id                  Integer               Not null; PK; autoincrement        Internal identity referenced by profile, notification,
                                                                                     audit, and verification records.
account_code                VARCHAR(10)           Not null; UQ                       Human-readable account reference used in
                                                                                     management and audit contexts.
username                    VARCHAR(50)           Not null; UQ                       Login identifier; Driver accounts use the
                                                                                     phone-based username.
display_name                VARCHAR(100)          Nullable                           Optional label for Admin-facing account display.
email                       VARCHAR(255)          Nullable; UQ                       Optional account contact and email-based password
                                                                                     recovery destination.
password_hash               VARCHAR(255)          Not null                           One-way password hash; plaintext credentials must
                                                                                     not be stored.
password_reset_token_hash   VARCHAR(64)           Nullable                           Hashed legacy or reset token value; avoids storing a
                                                                                     usable reset token in plaintext.
password_reset_expires_at   TIMESTAMP WITH        Nullable                           Expiry for the legacy or reset token.
                            TIME ZONE
status                      ENUM account_status   Not null; default ACTIVE           Controls whether the account can authenticate;
                                                                                     values: ACTIVE, SUSPENDED, DISABLED.
role                        ENUM account_role     Not null                           Selects authorization policy; current values:
                                                                                     ADMIN, DRIVER.
created_on                  TIMESTAMP WITH        Not null; server default current   Records account creation time.
                            TIME ZONE             time
updated_on                  TIMESTAMP WITH        Nullable; updated on change        Records the latest account update time when an
                            TIME ZONE                                                update occurs.
last_login                  TIMESTAMP WITH        Not null; server default current   Stores the last recorded login time.
                            TIME ZONE             time
must_change_password        BOOLEAN               Not null; default true             Gates first use until the temporary password is
                                                                                     replaced; password reset clears the flag.



users
Driver profile and licensing and contact details. Admin accounts do not have a row here.
             Field             Main data type            Null / key / default                              Purpose
user_id                     Integer               Not null; PK; autoincrement        Internal Driver-profile identity used by trips,
                                                                                     vehicles, and locations.
driver_id                   VARCHAR(10)           Not null; UQ                       Public Driver identifier shown in the Driver app;
                                                                                     separate from internal user_id.
account_id                  Integer               Not null; FK →                     Connects one Driver profile to its login account and
                                                  accounts.account_id; UQ            enforces one profile per account.




                                                               71
              Field      Main data type                Null / key / default                              Purpose
first_name            VARCHAR(50)               Not null                           Driver’s given name for profile and operational
                                                                                   displays.
last_name             VARCHAR(50)               Not null                           Driver’s family name for profile and operational
                                                                                   displays.
contact_number        VARCHAR(11)               Not null; UQ                       Phone contact and Driver login identifier; stored as
                                                                                   text to preserve leading zeroes.
email                 VARCHAR(255)              Nullable; UQ                       Optional Driver contact and verified email-recovery
                                                                                   address.
license_num           VARCHAR(13)               Not null; UQ                       Driver license identifier for regulatory and account
                                                                                   administration.
license_expiry        TIMESTAMP WITH            Not null                           Date and time at which the recorded Driver license
                      TIME ZONE                                                    expires.



vehicles
Vehicle identity, canonical ownership, optional borrowing, registration state, and operational
availability.
              Field      Main data type                Null / key / default                              Purpose
vehicle_id            Integer                   Not null; PK; autoincrement        Internal vehicle identity referenced by trips,
                                                                                   locations, and geofence events.
owner_id              Integer                   Not null; FK → users.user_id       Canonical Driver owner; ownership remains
                                                                                   attached when another Driver borrows the vehicle.
borrower_id           Integer                   Nullable; FK → users.user_id;      Optional current borrower; unique so one Driver is
                                                UQ                                 borrower of at most one vehicle at a time.
body_color            VARCHAR(7)                Not null                           Vehicle color, stored as a short color value
                                                                                   (typically a hex code).
body_number           VARCHAR(10)               Not null; UQ                       Internal or visible vehicle body identifier.
plate_number          VARCHAR(8)                Not null; UQ                       Vehicle registration plate used for identity and
                                                                                   operational displays.
vehicle_type          VARCHAR(50)               Not null                           Vehicle class; Driver-account creation currently
                                                                                   fixes this workflow to Multicab.
condition             ENUM                      Not null; default NEW              Maintenance and roadworthiness state; values:
                      vehicle_condition                                            NEW, OPERATIONAL,
                                                                                   UNDER_MAINTENANCE.
activity_status       ENUM                      Not null by typed model; default   Current operation state; values: ACTIVE,
                      vehicle_activity_status   ACTIVE                             LOADING, ON_ROUTE.
is_registered         BOOLEAN                   Not null                           Whether the vehicle registration is recorded as valid
                                                                                   and current.
registry_expiration   TIMESTAMP WITH            Not null                           Registration expiry used for vehicle compliance
                      TIME ZONE                                                    review.
created_on            TIMESTAMP WITH            Not null; server default current   Vehicle record creation time.
                      TIME ZONE                 time
updated_on            TIMESTAMP WITH            Nullable; updated on change        Latest vehicle edit time.
                      TIME ZONE



terminals
Terminal location and rectangular geofence bounds used by commuter presence and Driver
readiness flows.
              Field      Main data type                Null / key / default                              Purpose
terminal_id           Integer                   Not null; PK; autoincrement        Internal terminal identity referenced by routes,
                                                                                   queue entries, and geofence events.
admin_id              Integer                   Nullable; FK →                     Optional Admin association retained for terminal
                                                accounts.account_id; UQ            administration.




                                                             72
            Field            Main data type          Null / key / default                          Purpose
terminal_name             VARCHAR(50)         Not null                      Human-readable terminal name.
min_latitude              NUMERIC(9,6)        Not null                      Southern (smallest) latitude boundary of the
                                                                            rectangular geofence.
min_longitude             NUMERIC(9,6)        Not null                      Western (smallest) longitude boundary of the
                                                                            rectangular geofence.
max_latitude              NUMERIC(9,6)        Not null                      Northern (largest) latitude boundary of the
                                                                            rectangular geofence.
max_longitude             NUMERIC(9,6)        Not null                      Eastern (largest) longitude boundary of the
                                                                            rectangular geofence.
address                   TEXT                Not null; UQ                  Human-readable terminal address for display and
                                                                            administration.



destinations
Named route endpoints with coordinates and a display address.
            Field            Main data type          Null / key / default                          Purpose
destination_id            Integer             Not null; PK; autoincrement   Internal destination identity referenced by routes.
name                      VARCHAR(50)         Not null                      Destination or route label shown to Drivers and
                                                                            commuters.
latitude                  NUMERIC(9,6)        Not null                      Destination latitude for mapping and route
                                                                            geometry.
longitude                 NUMERIC(9,6)        Not null                      Destination longitude for mapping and route
                                                                            geometry.
address                   TEXT                Not null; UQ                  Human-readable destination address.



routes
Route definition between a terminal origin and a destination, including distance, optional
travel-time reference, and map geometry.
            Field            Main data type          Null / key / default                          Purpose
route_id                  Integer             Not null; PK; autoincrement   Stable route identity referenced by trips and queue
                                                                            entries.
origin_id                 Integer             Not null; FK →                Identifies the route’s starting terminal.
                                              terminals.terminal_id
destination_id            Integer             Not null; FK →                Identifies the route’s destination.
                                              destinations.destination_id
distance                  NUMERIC(6,2)        Not null                      Configured route distance, used in route details and
                                                                            baseline calculations.
average_travel_duration   NUMERIC(6,2)        Nullable                      Historical or configured average duration in
                                                                            minutes; not an AI prediction.
route_geometry            JSON                Nullable                      Optional GeoJSON-like LineString coordinates for
                                                                            drawing the route and the map-matching ETA
                                                                            baseline.
is_active                 BOOLEAN             Not null; default true        Whether a route is offered for new trips and public
                                                                            route discovery.



trips
One-way trip leg with direct Driver, vehicle, and route references. Completion is separate from
direction.
            Field            Main data type          Null / key / default                          Purpose
trip_id                   Integer             Not null; PK; autoincrement   Internal trip identity for detail, GPS, pause, and
                                                                            reporting records.



                                                           73
              Field         Main data type          Null / key / default                              Purpose
driver_id                Integer             Not null; FK → users.user_id       Driver who performed the trip.
vehicle_id               Integer             Not null; FK →                     Vehicle used for the trip.
                                             vehicles.vehicle_id
route_id                 Integer             Not null; FK → routes.route_id;    Route selected for this trip leg; indexed for route
                                             IDX                                and time queries.
status                   ENUM trip_status    Not null; default OUTGOING         Direction only: OUTGOING or RETURNING.
                                                                                Completion is represented by is_complete.
time_departed            TIMESTAMP WITH      Not null                           Trip start or departure time.
                         TIME ZONE
time_arrived             TIMESTAMP WITH      Nullable                           Trip completion or arrival time; null while the trip
                         TIME ZONE                                              is active.
trip_duration_minutes    NUMERIC(6,2)        Nullable                           Measured duration in minutes, calculated when the
                                                                                trip ends.
average_speed_km         NUMERIC(6,2)        Nullable                           Recorded or calculated average speed in km/h when
                                                                                available.
distance_traveled_km     NUMERIC(8,3)        Nullable                           Distance calculated from accepted GPS samples.
is_complete              BOOLEAN             Not null; model default false      Lifecycle flag distinguishing active from completed
                                                                                trips, independent of direction.



trip_pause_events
Pause and resume history for active trips, including optional delay notice data.
              Field         Main data type          Null / key / default                              Purpose
pause_event_id           Integer             Not null; PK; autoincrement        Identifies one pause interval.
trip_id                  Integer             Not null; FK → trips.trip_id, ON Associates the pause with its trip and speeds
                                             DELETE CASCADE; IDX              trip-event lookup.
paused_at                TIMESTAMP WITH      Not null; server default current   When the Driver paused the trip.
                         TIME ZONE           time
resumed_at               TIMESTAMP WITH      Nullable                           When the Driver resumed; null means the pause is
                         TIME ZONE                                              still open.
delay_reason             VARCHAR(32)         Nullable                           Selected reason such as traffic, accident, road
                                                                                incident, or other.
delay_details            TEXT                Nullable                           Driver-entered explanation when additional detail is
                                                                                needed.
broadcast_to_commuters   BOOLEAN             Not null; default false            Whether this pause is exposed as a commuter delay
                                                                                notice.



driver_locations
Latest known Driver and vehicle location snapshot; this is not a trip’s ordered GPS history.
              Field         Main data type          Null / key / default                              Purpose
driver_id                Integer             Not null; PK and FK →              Driver identity and one-row-per-Driver key.
                                             users.user_id
vehicle_id               Integer             Not null; FK →                     Vehicle associated with the latest location.
                                             vehicles.vehicle_id
latitude                 NUMERIC(9,6)        Not null                           Latest known latitude.
longitude                NUMERIC(9,6)        Not null                           Latest known longitude.
speed_kmh                NUMERIC(6,2)        Not null; default 0                Latest reported speed for map and status
                                                                                presentation.
recorded_at              TIMESTAMP WITH      Not null; server default and       Time of the latest location write.
                         TIME ZONE           update time




                                                          74
gps_logs
Time-ordered GPS samples captured during a trip; used for trip path and measured distance.
               Field          Main data type          Null / key / default                              Purpose
gps_log_id                 Integer             Not null; PK; autoincrement        Identifies a stored GPS sample.
trip_id                    Integer             Not null; FK → trips.trip_id       Associates the sample with the trip whose path it
                                                                                  documents.
latitude                   NUMERIC(9,6)        Not null                           Captured latitude.
longitude                  NUMERIC(9,6)        Not null                           Captured longitude.
recorded_at                TIMESTAMP WITH      Not null; server default current   Capture or persistence timestamp used to order the
                           TIME ZONE           time                               path.
speed_kmh                  NUMERIC(6,2)        Not null                           Speed reported with the GPS sample; supports
                                                                                  measurement and analysis.
accuracy_meters            NUMERIC(7,2)        Nullable                           Device-reported horizontal accuracy of this sample,
                                                                                  in meters; helps assess point quality.



passenger_queue_entries
Anonymous commuter presence session for one selected route and terminal; it is not a numbered
reservation or passenger identity record.
               Field          Main data type          Null / key / default                              Purpose
passenger_queue_entry_id   Integer             Not null; PK; autoincrement        Internal queue-session identity.
session_token              VARCHAR(64)         Not null; UQ                       Opaque credential allowing the commuter app to
                                                                                  retrieve and update its queue session without an
                                                                                  account.
route_id                   Integer             Not null; FK → routes.route_id,    Route selected by the commuter; groups the live
                                               ON DELETE CASCADE                  count by route.
terminal_id                Integer             Not null; FK →                     Terminal geofence where the queue session was
                                               terminals.terminal_id, ON          created.
                                               DELETE CASCADE
is_active                  BOOLEAN             Not null; default true             Whether the session is currently counted, subject to
                                                                                  heartbeat freshness.
joined_at                  TIMESTAMP WITH      Not null; server default current   Time the commuter joined the route queue.
                           TIME ZONE           time
last_seen_at               TIMESTAMP WITH      Not null; server default current   Most recent heartbeat, used to age out stale
                           TIME ZONE           time                               presence.
left_at                    TIMESTAMP WITH      Nullable                           Time the session was explicitly deactivated after
                           TIME ZONE                                              leaving.


The model declares the composite index ix_passenger_queue_route_active_seen on (route_id,
is_active, last_seen_at) to support active-count queries.

notifications
Persistent account-targeted in-app notices with read state.
               Field          Main data type          Null / key / default                              Purpose
notification_id            Integer             Not null; PK; autoincrement        Notification identity used by list and read
                                                                                  operations.
recipient_id               Integer             Not null; FK →                     Account allowed to retrieve and mark the
                                               accounts.account_id                notification read.
notification_type          ENUM                Not null                           Categorizes the notification; values:
                           notification_type                                      SUSPENSION, WARNING, UPDATED.
message                    TEXT                Nullable                           User-facing notification content.




                                                            75
               Field      Main data type          Null / key / default                                Purpose
is_read                BOOLEAN             Not null; model default false      Tracks whether the recipient has read the
                                                                              notification.
created_at             TIMESTAMP WITH      Not null; server default current   Notification creation time for ordering and display.
                       TIME ZONE           time



audit_logs
Audit records for supported account, vehicle, trip, and system actions. This is distinct from trip
and GPS history.
               Field      Main data type          Null / key / default                                Purpose
audit_id               Integer             Not null; PK; autoincrement        Audit event identity.
actor_id               Integer             Nullable; FK →                     Account that performed the action, when the actor
                                           accounts.account_id                is an account; null for system actions.
actor_type             VARCHAR(20)         Not null; default account          Distinguishes account-originated actions from other
                                                                              actor types, including system activity.
action                 ENUM audit_action   Not null                           Action category; persisted labels are lowercase:
                                                                              create, update, suspend, resolve, delete.
target_table           VARCHAR(50)         Not null                           Name of the logical entity or table affected.
target_id              Integer             Not null                           Identifier of the affected record; polymorphic
                                                                              target, so not a single-table FK.
details                TEXT                Not null                           Human-readable summary of the action and
                                                                              affected data.
outcome                VARCHAR(20)         Not null; default success          Outcome label for successful or failed action
                                                                              attempts.
context                JSON                Nullable                           Additional structured context, such as request and
                                                                              actor metadata.
created_at             TIMESTAMP WITH      Not null; server default current   Time the audit event was recorded.
                       TIME ZONE           time



email_verifications
Pending email-change OTP challenge, stored separately from the Driver’s committed profile
email.
               Field      Main data type          Null / key / default                                Purpose
verification_id        Integer             Not null; PK; autoincrement        Email verification challenge identity.
account_id             Integer             Not null; FK →                     Associates at most one pending email verification
                                           accounts.account_id, ON            with an account.
                                           DELETE CASCADE; UQ
pending_email          VARCHAR(255)        Not null                           Proposed email address, not trusted until successful
                                                                              verification.
code_salt              VARCHAR(32)         Not null                           Salt used when hashing the OTP.
code_hash              VARCHAR(64)         Not null                           Hash of the OTP; the raw code is not stored.
expires_at             TIMESTAMP WITH      Not null                           Expiration time after which the code cannot verify
                       TIME ZONE                                              the email.
attempts               Integer             Not null; model default 0          Counts OTP verification attempts for the challenge.
last_sent_at           TIMESTAMP WITH      Not null; server default current   Supports resend cooldown enforcement.
                       TIME ZONE           time




                                                        76
password_reset_otps
Email or SMS password-recovery challenge, including hashed OTP and hashed one-time reset
token state.
               Field             Main data type           Null / key / default                             Purpose
reset_id                      Integer              Not null; PK; autoincrement        Password-reset challenge identity.
account_id                    Integer              Not null; FK →                     Allows at most one current reset challenge per
                                                   accounts.account_id, ON            account.
                                                   DELETE CASCADE; UQ
target_email                  VARCHAR(255)         Nullable                           Email delivery destination when email recovery is
                                                                                      selected.
target_phone                  VARCHAR(11)          Nullable                           SMS delivery destination when phone recovery is
                                                                                      selected.
code_salt                     VARCHAR(32)          Not null                           Salt for the OTP hash.
code_hash                     VARCHAR(64)          Not null                           Hashed OTP; the raw recovery code is not stored.
expires_at                    TIMESTAMP WITH       Not null                           OTP expiry time.
                              TIME ZONE
attempts                      Integer              Not null; model default 0          Counts submitted OTP attempts; the current flow
                                                                                      does not enforce a maximum.
send_count                    Integer              Not null; default 0                Tracks sends for the cooldown and three-send
                                                                                      policy.
last_sent_at                  TIMESTAMP WITH       Not null; server default current   Enforces minimum delay between code sends.
                              TIME ZONE            time
cooldown_until                TIMESTAMP WITH       Nullable                           Extended cooldown expiry after the configured
                              TIME ZONE                                               send threshold.
reset_token_hash              VARCHAR(64)          Nullable                           Hash of the short-lived token issued after OTP
                                                                                      verification.
reset_token_expires_at        TIMESTAMP WITH       Nullable                           Expiry for the post-verification password-reset
                              TIME ZONE                                               token.


The model declares ck_password_reset_otp_single_destination, requiring exactly one of
target_email or target_phone to be non-null.

password_change_otps
Signed-in Driver password-change                      challenge,           including        hashed         OTP         and      hashed
verification-token state.
               Field             Main data type           Null / key / default                             Purpose
Account reference             Integer              Not null; FK →                     Account of the signed-in Driver whose password
                                                   accounts.account_id                change the challenge belongs to.
OTP hash and salt             VARCHAR              Not null                           Salt and hash of the SMS code; the raw code is not
                                                                                      stored.
Expiry                        TIMESTAMP WITH       Not null                           Time after which the code can no longer be
                              TIME ZONE                                               verified.
Attempts                      Integer              Not null                           Counts submitted code attempts; wrong codes are
                                                                                      counted but not blocked.
Send count and cooldown       Integer; TIMESTAMP   Send count not null; cooldown      Tracks sends for the 60-second resend interval and
                              WITH TIME ZONE       nullable                           the three-minute cooldown after three sends.
Verification token hash and   VARCHAR;             Nullable                           Hash and expiry of the short-lived token issued
expiry                        TIMESTAMP WITH                                          after the code is verified.
                              TIME ZONE




                                                                77
geofence_events
Vehicle enter and exit events for a terminal geofence; used to support terminal readiness and
operational state.
              Field       Main data type            Null / key / default                             Purpose
event_id               Integer               Not null; PK; autoincrement        Geofence event identity.
terminal_id            Integer               Not null; FK →                     Terminal boundary where the event occurred.
                                             terminals.terminal_id
vehicle_id             Integer               Not null; FK →                     Vehicle associated with the geofence event.
                                             vehicles.vehicle_id
event_type             ENUM                  Not null; default ENTER            Event kind; values: ENTER, EXIT.
                       geofence_event_type
event_time             TIMESTAMP WITH        Not null; server default current   Time the enter or exit event was recorded.
                       TIME ZONE             time



Cross-table notes
 ●     Direction values in trips.status are OUTGOING and RETURNING; the COMPLETED
       value was removed, and trips.is_complete records lifecycle completion.
 ●     Driver, vehicle, and route identity is required directly on every current trip; dispatch and
       ticket foreign keys are not part of the current model.
 ●     Coordinates use six decimal places in stored NUMERIC(9,6) fields. Device location
       accuracy and heading are not currently persisted in these models beyond
       gps_logs.accuracy_meters.
 ●     GPS capture is foreground-oriented in the mobile app. The models do not provide a durable
       offline upload queue, client sample idempotency key, or background synchronization state.
 ●     Vehicle owner_id is required and borrower_id is optional. The API defines operational
       assignment behavior; a database foreign key alone does not prove the assigned Driver is
       permitted to use the vehicle.
 ●     alembic_version, if present, is migration infrastructure, not an application model. Historical
       dispatch and incident migrations remain in the repository, but those entities are not in the
       current ORM model registry.




                                                          78
```
