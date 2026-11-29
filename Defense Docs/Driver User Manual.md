# Driver User Manual

## 1. Purpose and access

The Driver Mobile App lets a Driver manage their permitted profile details, start and manage route-based trips, send optional delay notices to Commuters, review trip history, and see the passenger-presence count for the Driver’s route when available.

You need an active Driver account created by the System Administrator, an Android or supported iOS device with the app installed, and location permission. A Driver account is for the Driver app only; it cannot sign in to the Administrator web portal.

## 2. Sign in and password access

1. Open the Driver app and select **Login** if the entrance screen appears.
2. Enter the phone-based username and password provided for your account.
3. If this is your first sign-in, follow the required password-change flow before continuing.

### Change your password while signed in

1. Open **Profile** and select **Change password**.
2. Enter your current password and request the SMS verification code.
3. Enter the code sent to your registered mobile number.
4. Enter and confirm your new password, then submit.

### Recover a forgotten password

1. From the login screen, select **Forgot password**.
2. Enter the email address or phone number registered to your account and request a code.
3. Enter the received one-time code.
4. Set and confirm a new password, then return to login.

SMS delivery depends on the backend’s UniSMS configuration and mobile network availability. Email delivery depends on the configured email service.

## 3. Home screen

The Home screen summarizes your current operating state, recent trips, daily trip information, and passenger queue count when available.

- Select **Start Trip** when no trip is active.
- Select **View Map** to return to an active trip.
- Use the GPS status indicator to check whether location is available. If prompted, grant location permission and enable the device’s location service.
- The passenger count represents active Commuter app presence sessions for a route. It is not a verified passenger headcount.
- Open notifications to review account or system messages.

## 4. Start a trip

1. From Home, select **Start Trip**.
2. Choose an active route.
3. Choose the trip direction, **Outgoing** or **Returning**.
4. For an **Outgoing** trip, be physically inside the configured terminal geofence, allow location permission, and make sure device location services are on. The app obtains a fresh GPS fix and the backend checks it before starting the trip.
5. A **Returning** trip may be started from outside the terminal geofence.
6. When the trip starts, keep the app’s trip screen in the foreground for the most reliable location capture.

The system allows only one unfinished trip for the vehicle at a time. An inactive route or unavailable vehicle can also prevent a trip from starting; follow the error shown in the app.

## 5. During an active trip

The trip screen displays trip status and available trip information. Location samples are requested about every five seconds while the trip screen is open and active and location services can provide a fix. The latest vehicle location is used for the Commuter live map; trip GPS samples are retained for trip history and ETA processing.

### Pause and send a delay notice

1. Stop safely before interacting with the phone.
2. Select **Pause**.
3. Choose a reason such as traffic, accident, road incident, or **Other**. If choosing **Other**, enter a short explanation.
4. Choose whether to broadcast the reason to Commuters.
5. Select the broadcast/pause action, or choose **Nothing’s wrong** if you are pausing without a notice.

The notice appears to Commuters viewing the affected route only when broadcast is selected. When you resume the trip, the notice is no longer active. GPS capture can continue during a pause when the app is foregrounded and a fix is available.

### Resume or end the trip

- Select **Resume Trip** to continue after a pause.
- Select **End Trip** when the one-way leg is complete and confirm if prompted. Review the trip summary.
- An unfinished trip is automatically completed after 24 hours by the backend.

## 6. Trip logs

Open **Trip Logs** to view your recorded trips. Filter by date when needed and select a trip to open its route-history overlay. The path is drawn from the GPS samples that reached and were saved by the backend. If there are too few samples, the displayed path may be incomplete or unavailable.

## 7. Profile and vehicle information

Open **Profile** to view your account and associated vehicle. Use **Edit Profile** to update permitted personal details.

- Phone numbers must contain exactly 11 digits.
- To change your email, verify the new address using the one-time code sent to it; the address updates after successful verification.
- Drivers can update permitted personal and vehicle details shown in the app. Regulatory Driver and vehicle fields managed by the Administrator are not editable here.
- If the vehicle shown is incorrect, contact the System Administrator.

## 8. Important location and connectivity limits

- The current app uses foreground location capture. It does not guarantee tracking while the phone is locked, the app is in the background, or the operating system has stopped it.
- GPS positioning and internet connectivity are different: the phone may determine its location without mobile data, but the current app sends each trip sample immediately to the backend. If the upload fails, the sample is not stored for automatic replay and may be missing from the trip history.
- Keep location services enabled and maintain a data connection during a trip. If the map or GPS status appears stale, check device permissions, location services, and network connectivity.
- ETA may be unavailable when a fresh GPS fix, route geometry, or usable speed data is absent. A labeled baseline may be used when the trained model is not available; it should not be interpreted as guaranteed arrival time.

## 9. Sign out

Open **Profile** and select **Log out**. Confirm if prompted. Sign out when the device is shared or no longer in your possession.
