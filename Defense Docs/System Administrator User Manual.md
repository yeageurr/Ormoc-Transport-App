# System Administrator User Manual

## 1. Purpose and access

The System Administrator uses the web portal to manage Driver accounts and vehicles, review audit history, and manage their own account information. The portal does not provide dispatch operations, a live vehicle map, trip logs, or route editing.

You need an active Administrator account and a supported web browser. Open the Admin Web Portal URL provided by the system administrator and sign in with your account credentials. The portal accepts Administrator accounts only; Driver accounts cannot sign in here.

## 2. Sign in and sign out

1. Open the Admin Web Portal.
2. Enter your username or email and password.
3. Select **Log in**.
4. When finished, use the profile or navigation menu to select **Log out**.

Newly created accounts may require an initial password change before protected pages are available. Follow the password-change prompt when shown.

## 3. Manage Driver accounts

Open **Users** to search and review Driver accounts. Use the page filters and search field to locate a Driver. Select the row action to view the Driver and associated vehicle details.

### Create a Driver and vehicle

1. In **Users**, select **Add New Driver**.
2. Enter the Driver’s personal and contact information, license number, and license expiry date.
3. Select whether to create a vehicle or assign an eligible existing vehicle.
4. For a new vehicle, enter the requested vehicle details. The vehicle type is Multicab, which is the current project scope.
5. For an existing vehicle, choose an eligible vehicle. This records a borrower relationship and preserves the vehicle’s canonical owner.
6. Review the information and submit the form.
7. Provide the Driver with the account login details through the organization’s approved channel. The initial password is the Driver’s phone number; the Driver must replace it during first use.

If the form reports a validation error, correct the highlighted field and submit again. Duplicate phone, license, plate, or body-number values cannot be used.

### Edit Driver or vehicle details

1. Find the Driver in **Users** and open the edit action.
2. Update the permitted Driver regulatory fields, such as license number and expiry, or the permitted vehicle fields, such as plate number and registration expiry.
3. Save the change and check the success or error message.

Personal contact information and password changes are handled by the Driver from the Driver app. Vehicle ownership and borrowing are separate; editing a shared vehicle changes the canonical vehicle record.

### Suspend, reactivate, or disable an account

1. Locate the Driver in **Users**.
2. Choose the available account-status action.
3. Review the confirmation prompt and verify the correct Driver is named.
4. Confirm the action.

Suspension blocks sign-in while preserving account history. Reactivation restores access to a suspended account. Disabling is a soft-disable action; it preserves associated historical records rather than physically deleting them. Use status filters to find accounts that are not active.

## 4. Review audit logs

Open **Audit Logs** to review recorded account, vehicle, and system actions. Use the available search and filters to narrow the records. Open a record’s details to inspect its actor, action, affected record, time, outcome, and contextual information when available.

Audit logs are for reviewing administrative and Driver-related activity. They are not a dispatch-record or trip-history page. A missing record can mean that the action is outside current audit coverage; the audit page should not be treated as a complete GPS or trip viewer.

## 5. Manage your Administrator account

Open **My Account** or **Profile Information** to view your account role and email. Use the available controls to change your password or email.

- Password changes require the current password.
- Email changes require verification of the new address using the code sent to it. The new address is not committed until verification succeeds.
- If a code does not arrive, check the address, wait for the resend cooldown, and request another code when the page allows it.

## 6. Important operating notes

- The portal is for Administrator account, Driver/vehicle, and audit tasks only.
- Do not use a Driver account in the web portal.
- Do not share temporary passwords. Ask the Driver to change the initial password promptly.
- Route, terminal geofence, and live trip operations are not managed from this portal.
- Sign out when using a shared computer.
