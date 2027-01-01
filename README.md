# Roborock Vision

🇫🇷 [Lire en français](README.fr.md)

A ready-made dashboard for Roborock vacuums in Home Assistant, with the live video, remote driving and the photos of detected objects.

It works next to the built-in [Roborock integration](https://www.home-assistant.io/integrations/roborock/) and does not replace it. It adds:

- a **ready-made dashboard**, with nothing to build or configure. You [add it from the Home Assistant menu](#add-the-ready-made-dashboard) and it fills itself with your own vacuums: map, controls, dock, history and maintenance;
- a **map** where you touch a room to clean it, or a detected object or pet to see its photo;
- the **live video**, with arrows to drive the vacuum and a button to send it back to its dock;
- the **cleaning modes of the Roborock app**, including *vacuum, then mop*.

The interface is available in English and French.

> This is an unofficial project, not affiliated with or endorsed by Roborock.

## Requirements

- Home Assistant 2026.10 or newer
- The built-in Roborock integration, set up and running

Only the features that your vacuum supports are shown:

| Vacuum | Dashboard and map | Object photos | Live video | Driving | Vacuum, then mop |
| --- | --- | --- | --- | --- | --- |
| Saros 20 Flow | ✅ | ✅ | ✅ | ✅ | ✅ |

Tested another model? Please [open an issue](https://github.com/Avataar120/roborock-vision/issues) to say what works. The Q7 and Q10 series use another protocol and are not supported. With Home Assistant 2026.10, objects have a thumbnail instead of the full-size photo.

## Installation

### With HACS

*Available once Roborock Vision has been accepted in the HACS default list.*

1. In HACS, search for **Roborock Vision** and download it.
2. Restart Home Assistant.

Until then, add it as a custom repository: in the HACS menu, open **Custom repositories**, add `https://github.com/Avataar120/roborock-vision` with the type **Integration**, then follow the same steps.

### Manual

1. Download the source code of the [latest release](https://github.com/Avataar120/roborock-vision/releases/latest).
2. Copy the folder `custom_components/roborock_vision` into the `custom_components` folder of your Home Assistant configuration. Create that folder if it does not exist.
3. Restart Home Assistant.

### Setup

Go to **Settings → Devices & services → Add integration → Roborock Vision**.

1. Enter the **email address** of your Roborock account. Roborock sends you a code.
2. Enter the **code**. Roborock Vision has its own connection to your account: the built-in integration and the app stay logged in.
3. Enter the **video pattern**, only needed for the live video. It is the pattern you draw in the Roborock app, written as digits. For example, an "L" going down the left side and then right is `14789`. Include every dot the line passes through. It can be changed later with **Configure**.

   ```
   1 2 3
   4 5 6
   7 8 9
   ```

If you already use `pickeld/roborock-camera`, remove it first: only one of the two can use the camera at a time.

### Add the ready-made dashboard

The whole dashboard comes with the integration. Home Assistant only needs you to add it, once:

1. Go to **Settings → Dashboards** and select **Add dashboard**.
2. Under **Community dashboards**, choose **Roborock Vision**. If it is not in the list, refresh the page of your browser.
3. Choose a name and select **Create**.

It is now in the sidebar, ready to use, with your vacuums already in it.

### Updating from version 0.1

Home Assistant asks you to log in to your Roborock account. Your video pattern is kept. The dashboard is no longer added by itself: [add it from the menu](#add-the-ready-made-dashboard).

## Dashboard

The [ready-made dashboard](#add-the-ready-made-dashboard) has one page per vacuum and follows your vacuums and entities by itself. To change a page, open the dashboard, choose **Edit**, then **Take control**.

If you prefer YAML, create an empty dashboard and paste this in its **Raw configuration editor**:

```yaml
strategy:
  type: custom:roborock-vision
```

The cards can also be used in any dashboard. There is no resource to add.

```yaml
type: custom:roborock-map-card
vacuum: vacuum.my_vacuum
```

```yaml
type: custom:roborock-live-view-card
entity: camera.my_vacuum_camera
```

`custom:roborock-start-card` (`vacuum`) and `custom:roborock-choice-card` (`entity`: a cleaning mode, or a vacuum for its suction) are the start and mode buttons.

### Photos of detected objects

Touch an object or a pet on the map to see the photo taken by the vacuum. Nothing else has to be installed, this integration does it all:

1. It asks the vacuum for its map and reads the objects in it: position, type, confidence and photo name. It also reads the longer format of recent vacuums.
2. When you touch an object, it asks the vacuum for the full-size photo through the Roborock cloud. If that fails, it shows the thumbnail.
3. The photo is sent to your browser and kept in memory only, never written to disk.

Objects without a photo only show their type. The vacuum clears its list of objects at each new cleaning.

### Live video and driving

The vacuum turns its camera on only while the window is open. Avoid cards with `camera_view: live`, which would turn it on every time the dashboard is shown.

Hold an arrow to move, release it to stop. The arrow keys of a keyboard work too. The first press can take a few seconds.

- Each move lasts 0.7 seconds, so the vacuum stops by itself if the connection is lost.
- The vacuum only moves while its video is open.
- Driving is refused during a cleaning, so as not to interrupt it.
- The vacuum stays where it is when you close the window.

The video goes directly from the vacuum to your browser, or through Roborock's relay when a direct connection is not possible.

## Automations

The action `roborock_vision.clean` starts a cleaning with the settings of the vacuum, in some rooms or everywhere. Room numbers are given by the action `roborock.get_maps`.

```yaml
action: roborock_vision.clean
data:
  entity_id: vacuum.my_vacuum
  rooms: [16, 17]
```

Vacuums that can mop after vacuuming also get two selectors: **App cleaning mode** and **Scrub intensity**.

- Choosing a mode only changes the mode. The suction, the water flow and the route stay as the vacuum reports them. After SmartPlan or a mode without mopping, the last reported levels are used. If one is still unknown, nothing is sent: choose the mode once in the Roborock app.
- The vacuum does not report the scrub intensity. The selector shows the last choice made in Home Assistant, and stays unknown until then.
- Each room can have its own settings in the Roborock app. The mode is then shown as unknown.

## Privacy

- Anyone who can open the camera in your Home Assistant can watch the video, without entering the pattern. Tell the people you live with.
- The integration stores the digest of the pattern that the vacuum asks for, not the pattern itself. A pattern is short, so its digest is easy to reverse: treat your Home Assistant backups as sensitive.
- Photos of objects are kept in memory only.
- The login to your Roborock account is stored in Home Assistant, like the one of the built-in integration. Your email address and the code are only sent to Roborock.
- The integration contacts only the Roborock servers and your vacuums.

## Troubleshooting

- **No camera:** the vacuum does not report live video. A camera used only to avoid obstacles is not enough.
- **The video does not start:** close it in the Roborock app first, only one viewer is possible at a time. Some models ask you to press a button on the vacuum.
- **The pattern is refused:** open **Configure** on the integration and enter it again.
- **A new vacuum does not appear:** reload the integration.
- **Still stuck:** turn on debug logging for the integration, try again, then open an issue with the log and the diagnostics. They do not contain the pattern, its digest, your login or the identifiers of the vacuum.

## Credits

The video part is based on [pickeld/roborock-camera](https://github.com/pickeld/roborock-camera) (MIT). It uses [python-roborock](https://github.com/Python-roborock/python-roborock), like the built-in integration.
