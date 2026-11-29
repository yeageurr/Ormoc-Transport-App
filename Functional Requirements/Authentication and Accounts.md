# Software Requirements Specification (SRS): Authentication and Accounts

**Document ID:** SRS-ND-AUTH  
**Version:** 1.0  
**Review date:** 2026-11-29


> This SRS specifies the current no-dispatch system. Dispatch-ticketing and reservation workflows are documented separately as historical design material.

## 1. Introduction

### 1.1 Purpose

This document specifies authentication, account status, initial password setup, and password recovery for the no-dispatch-ticketing system.

### 1.2 Scope

Driver authentication and account access used by the driver mobile app and the account-management web portal. Dispatcher and ticketing workflows are outside this system scope.

## 2. Overall description

**Actors:** Driver and Admin operating the management web portal.

## 3. Specific requirements

- **SRS-ND-AUTH-FR-001:** The system shall authenticate a Driver using the Driver's phone-based username and password through the Driver portal.
- **SRS-ND-AUTH-FR-002:** The system shall deny authentication when credentials are invalid or the account is disabled or suspended, without disclosing whether an identity exists in another portal.
- **SRS-ND-AUTH-FR-003:** A newly created account shall require an initial password change before the Driver can use protected app functions. The successful initial change shall set `must_change_password` to false.
- **SRS-ND-AUTH-FR-004:** The Driver shall be able to recover account access by verifying a one-time code sent to the registered email address or mobile number, then setting and confirming a replacement password.
- **SRS-ND-AUTH-FR-007:** The system shall send recovery codes to the registered phone through the configured UniSMS service and shall keep provider credentials on the backend only.
- **SRS-ND-AUTH-FR-008:** The system shall enforce a 60-second resend cooldown and, after three sends, a three-minute cooldown. OTP verification attempts are uncapped; OTPs expire and are delivered only to the account’s registered recovery destination.
- **SRS-ND-AUTH-FR-005:** The system shall apply the configured password-strength validation and shall not return or store plaintext passwords or OTPs.
- **SRS-ND-AUTH-FR-006:** The system shall provide an authenticated logout that clears the app's locally stored access token.

## 4. System behavior

- The system provides the admin and driver roles. Login enforces portal-role compatibility and returns a generic failure for invalid credentials, inactive accounts, or role mismatch.
- Newly provisioned accounts require an initial password change before protected use. Drivers can change their password at any time through current-password verification and SMS OTP verification; recovery supports OTP delivery by registered email or phone.
- Login is limited after three consecutive failed attempts. OTP sending uses a 60-second resend cooldown and a three-minute cooldown after three sends. OTP verification attempts remain uncapped.
- UniSMS sends mobile OTPs through backend-only credentials. Email OTP and account notices use the configured SMTP service. Driver tokens are stored using Expo SecureStore.
- Passwords, OTPs, and reset tokens are never returned in plaintext or written to application logs; verification challenges and tokens are time-limited and stored as hashes.
