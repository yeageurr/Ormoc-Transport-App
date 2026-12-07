# Commuter User Manual

## 1. Purpose and access

The Commuter Mobile App provides a map of supported multicab routes and vehicles, current vehicle information, route-matched delay notices, and an optional terminal queue-presence feature. Commuters do not need to create an account or sign in.

## 2. Open the live map

1. Open the Commuter app.
2. If the entrance screen appears, tap the **Tap to continue** control.
3. Continue through the introduction screen if it appears. The live map opens after the map has loaded.
4. Allow location permission if you want to see your own location and receive location-based route prompts.

The map uses your device’s current location when permission and a fresh location fix are available. If location is unavailable, check that location permission is granted and the phone’s location service is on. The app may show an unavailable message when it cannot determine or name your current location.

## 3. Browse routes and vehicles

- Select **Routes** to browse the available routes and view the route information on the map.
- Live vehicle markers show vehicles currently reported as operating on a route. Vehicle positions and delay notices refresh periodically, so a marker may take a short time to reflect a new location.
- Tap a vehicle marker to view the available vehicle, route, trip, and delay information.
- When a vehicle is selected, the location header can show the selected vehicle’s current reported location; when no vehicle is selected, it shows your location when available.
- Use the vehicle or route information panel controls to close the panel and return to the map.

Vehicle positions depend on GPS updates reaching the backend from the Driver app. A missing or old location does not necessarily mean the vehicle is physically stopped; it can indicate a stale fix, app state, or network interruption.

## 4. Join a route queue at the terminal

The route prompt is available only when the app determines that your device is inside the configured terminal geofence and location access is available.

1. When the **Going Somewhere?** route prompt appears, choose **Next** to continue or **No thanks** to dismiss it for the current visit.
2. Select your route in the queue flow.
3. Review the selection and confirm that you want to join.
4. Wait for the success confirmation; you will return to the live map.

The queue is an anonymous app-presence session, not a reservation, numbered ticket, or confirmed passenger count. One active app session represents one person in the displayed count. The app sends periodic presence updates while you remain queued. Leaving the geofence is reflected after a subsequent location/heartbeat update, and inactive sessions eventually stop counting if updates cease.

If you do not want to join a queue, choose **No thanks** or dismiss the prompt. You can still use the live map without joining.

## 5. View delay notices

When a Driver pauses and chooses to broadcast a delay notice, the app can show it with the relevant vehicle or route. A notice may include the reason, optional explanation, and pause information. Notices are route-specific and refresh periodically. A notice stops appearing as active after the Driver resumes the trip or it is no longer current.

The app does not provide emergency dispatch, incident reporting, fare payment, ticket booking, or a passenger reservation service.

## 6. Location and privacy notes

- Location permission is used to show your position and to determine whether you are within the terminal geofence for the route prompt and queue.
- Queue participation does not require your name, phone number, or an account; the app uses an opaque session token to maintain your queue presence.
- If you deny location permission, you can still browse available routes and map data, but location-centered features may not work.
- Live vehicle and notice information is retrieved periodically from the service and may be delayed by device connectivity or the Driver’s location upload.

## 7. Troubleshooting

| Problem | What to try |
|---|---|
| My location is missing or incorrect | Enable device location services, grant the app location permission, and wait for a fresh fix in an open area. |
| Route prompt does not appear | Confirm that location is enabled and that you are inside the terminal geofence. The prompt is not shown outside it. |
| Vehicle marker does not move | Wait for the next refresh. The Driver app must have location access and a working data connection to upload fresh positions. |
| Delay notice remains visible briefly | The Commuter app refreshes periodically; wait for the next refresh after the Driver resumes. |
| Queue count differs from people physically waiting | The count is active app sessions, not a manually verified headcount. |
