# Software Requirements Specification (SRS): Driver Profiles and Vehicles

**Document ID:** SRS-ND-PROFILE  
**Version:** 1.0  
**Review date:** 2026-11-29


> This SRS specifies the current no-dispatch system. Dispatch-ticketing and reservation workflows are documented separately as historical design material.

## 1. Introduction

### 1.1 Purpose

This document specifies Driver profile data, vehicle ownership/borrowing, and self-service updates.

### 1.2 Scope

Driver identity and contact details, license information, associated vehicle, and vehicle operational state. Dispatch-specific vehicle assignment is excluded.

## 2. Overall description

**Actors:** Driver and authorized account-management operator.

## 3. Specific requirements

- **SRS-ND-PROFILE-FR-001:** Each Driver profile shall be linked to one account and have a unique Driver identifier and contact number.
- **SRS-ND-PROFILE-FR-002:** A Driver shall be able to view their profile and currently associated vehicle details.
- **SRS-ND-PROFILE-FR-003:** A Driver shall be able to update permitted basic contact details and email; email changes shall be persisted only after OTP verification of the new address.
- **SRS-ND-PROFILE-FR-004:** A vehicle shall have one canonical owner. If another Driver borrows it, the system shall reference that same vehicle record and preserve the owner/borrower distinction.
- **SRS-ND-PROFILE-FR-005:** Vehicle data shall include plate, body number, color, vehicle type, registration expiry, condition, and current activity status as applicable.
- **SRS-ND-PROFILE-FR-006:** The system shall validate phone numbers as strings containing exactly 11 numeric digits and validate email structure before submission.

## 4. System behavior

- Every Driver account has one linked profile. The profile view includes the Driver's associated vehicle and plate number.
- Drivers can update permitted personal/contact details. A phone-number change requires password verification; an email change requires password verification followed by OTP verification of the new email before it is saved.
- The Admin portal creates Driver accounts with either a new multicab or an eligible existing vehicle, and manages Driver license and vehicle regulatory fields. Drivers can update their permitted personal information and vehicle color/body number.
- Vehicle ownership and borrowing use the same vehicle record: the canonical owner remains attached while a borrower is assigned. Vehicle changes are reflected wherever that vehicle is used.
- Phone input is validated as exactly 11 numeric digits, and email input is validated before submission.
