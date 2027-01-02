# Changelog

## 0.3.1

Changed:

- The **Pets** page shows a clear orange message when the recognition app is not installed, with the steps and a button that adds the repository. It also stands out when the app does not answer.

Fixed:

- "1 photos" is now "1 photo" on the **Pets** page.

## 0.3.0

Added:

- Pet library, off until you turn it on with **Configure**: the photos of pets are kept, sorted by hand or automatically, and shown on a new **Pets** page of the dashboard. The map gives the name of the pet.
- **Roborock Vision Pets**, an optional app in this same repository, which recognizes your pets without sending anything to the internet.
- Sensor with the number of pet photos to sort.
- Buttons on the dashboard to start the routines created in the Roborock app. Hold one to see its cleanings.

## 0.2.1

Fixed:

- Reloading the integration failed when a vacuum was offline at startup and answered later.
- The dashboard and the cards were sometimes not found ("Custom element doesn't exist") when the page loaded quickly.

## 0.2.0

Changed:

- Roborock Vision has its own connection to your Roborock account, by email and code. It no longer uses the internal parts of the built-in integration. After the update, Home Assistant asks you to log in. The video pattern is kept.
- The dashboard is no longer added to the sidebar by the integration. Add it with **Settings → Dashboards → Add dashboard → Roborock Vision**.
- Choosing a mode only changes the mode: the suction, the water flow, the route and the number of passes stay as the vacuum reports them. Nothing is sent when one of them is unknown.
- Starting a cleaning no longer sends any setting.
- The choice between "vacuum and mop" and "vacuum, then mop" is read from the vacuum, including when it is changed in the Roborock app.
- The scrub intensity is unknown until it is chosen in Home Assistant, and is only sent at that moment.

Fixed:

- The button to return to the dock was missing when the live video card was used without naming the vacuum.

## 0.1.0

First release, based on [pickeld/roborock-camera](https://github.com/pickeld/roborock-camera) 0.1.7.

Added:

- Dashboard in the sidebar, built from the entities of each vacuum, in English and French.
- Map card: rooms to clean, detected objects and pets with their photo.
- Live video card with arrows to drive the vacuum and a button to return to the dock.
- Cleaning modes of the Roborock app, including "vacuum, then mop", and scrub intensity.
- Action `roborock_vision.clean`.
- Diagnostics.

Changed from the original:

- The camera also appears when the vacuum reports its features after Home Assistant has started.
- A cloud connection that does not answer is given up after 5 seconds, then the local connection goes first for 2 minutes.
- A pattern refused by the vacuum is never sent again by itself.
- Network addresses are exchanged as soon as the vacuum answers, and for 30 seconds.
- Renaming the camera entity no longer stops the video from working.
- Unloading or reloading the Roborock integration no longer raises an error.
