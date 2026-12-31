# Changelog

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
