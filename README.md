# Roborock Vision

🇫🇷 [Lire en français](README.fr.md)

A ready-made dashboard for Roborock vacuums in Home Assistant, with the live video, remote driving and the photos of detected objects.

It works next to the built-in [Roborock integration](https://www.home-assistant.io/integrations/roborock/) and does not replace it. It adds:

- a **ready-made dashboard**, with nothing to build or configure. You [add it from the Home Assistant menu](#add-the-ready-made-dashboard) and it fills itself with your own vacuums: map, controls, dock, history and maintenance;
- a **map** where you touch a room to clean it, or a detected object or pet to see its photo;
- your **pets recognized** on the photos of the vacuum, with [their own page](#recognize-your-pets);
- the **live video**, with arrows to drive the vacuum and a button to send it back to its dock;
- the **cleaning modes of the Roborock app**, including *vacuum, then mop*;
- a **button for each routine** created in the Roborock app. Hold it to see its cleanings: those started from Home Assistant or by its schedule, because the vacuum does not tell which routine was started from the app. After adding one in the app, reload the built-in Roborock integration to see it.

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

`custom:roborock-start-card` (`vacuum`) and `custom:roborock-choice-card` (`entity`: a cleaning mode, or a vacuum for its suction) are the start and mode buttons. `custom:roborock-pets-card` (`vacuum`) shows the pets.

### Photos of detected objects

Touch an object or a pet on the map to see the photo taken by the vacuum. Nothing else has to be installed, this integration does it all:

1. It asks the vacuum for its map and reads the objects in it: position, type, confidence and photo name. It also reads the longer format of recent vacuums.
2. When you touch an object, it asks the vacuum for the full-size photo through the Roborock cloud. If that fails, it shows the thumbnail.
3. The photo is sent to your browser and kept in memory only, never written to disk, except [photos of pets](#recognize-your-pets) if you ask for it.

Objects without a photo only show their type. The vacuum clears its list of objects at each new cleaning.

### Recognize your pets

The vacuum photographs the pets it meets, then forgets the photos at the next cleaning. Roborock Vision can keep them and learn who is who: each pet then has its own photos, with when and in which room it was seen, and its name on the map.

It is off until you turn it on:

1. Go to **Settings → Devices & services → Roborock Vision → Configure** and turn on **Keep the photos of pets**. The dashboard gets a **Pets** page. Refresh the page of your browser if it does not show.
2. Install the **Roborock Vision Pets** app, which recognizes the animals. Without it, everything works but you sort all the photos by hand.

   [![Add the repository to my Home Assistant](https://my.home-assistant.io/badges/supervisor_add_addon_repository.svg)](https://my.home-assistant.io/redirect/supervisor_add_addon_repository/?repository_url=https%3A%2F%2Fgithub.com%2FAvataar120%2Froborock-vision)

   Or go to **Settings → Apps → Install app**, open **Repositories** in the menu, add `https://github.com/Avataar120/roborock-vision`, then install **Roborock Vision Pets** and start it. The first installation takes several minutes. The integration finds the app by itself.
3. On the **Pets** page, tell who is on the photos: choose **New pet…** and give its name once, then choose it from the list. Choose **Not a pet** when the vacuum was wrong.

Recognition starts when two pets have at least 5 photos sorted by hand. A photo that clearly shows a pet is then sorted without asking. When in doubt, a name is suggested and you decide.

- It only learns from the photos you sorted, so its mistakes are never learned. Touch a pet to check its photos and correct them: those sorted automatically have a small wand, and **All correct** teaches them all at once.
- With at least 20 photos sorted by hand over several days, the page shows how well recognition does on your own pets.
- The names at the top of the page show the photos of one pet only. **Select photos** gives the same name to several photos at once.
- Two pets that look the same are hard to tell apart: expect more questions.
- Each vacuum with a camera gets a sensor, **Pet photos to sort**, for a notification for example.
- The latest 200 photos of each pet are kept, those sorted by hand first. The vacuum has to be connected to Home Assistant for its photos to be kept.

The app needs a 64-bit processor and about 400 MB of memory. Home Assistant installed without apps (Container) can use it too. Run it on any computer of your network, then enter its address in **Configure**, for example `http://192.168.1.10:8101`:

```
docker build -t roborock-vision-pets "https://github.com/Avataar120/roborock-vision.git#main:pet_recognition"
docker run -d --restart unless-stopped -p 8101:8101 --name roborock-vision-pets roborock-vision-pets
```

It has no password: keep it on your home network.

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
- Photos of objects are kept in memory only. Photos of pets are kept in Home Assistant, and in its backups, only if you turned on [that option](#recognize-your-pets). Everything about them is computed at home. They are deleted with the integration.
- The login to your Roborock account is stored in Home Assistant, like the one of the built-in integration. Your email address and the code are only sent to Roborock.
- The integration contacts only the Roborock servers, your vacuums and the recognition app.

## Troubleshooting

- **No camera:** the vacuum does not report live video. A camera used only to avoid obstacles is not enough.
- **The video does not start:** close it in the Roborock app first, only one viewer is possible at a time. Some models ask you to press a button on the vacuum.
- **The pattern is refused:** open **Configure** on the integration and enter it again.
- **A new vacuum does not appear:** reload the integration.
- **The recognition app does not answer:** check that it is started in **Settings → Apps**. Photos wait, nothing is lost.
- **Still stuck:** turn on debug logging for the integration, try again, then open an issue with the log and the diagnostics. They do not contain the pattern, its digest, your login or the identifiers of the vacuum.

## Credits

The video part is based on [pickeld/roborock-camera](https://github.com/pickeld/roborock-camera) (MIT). It uses [python-roborock](https://github.com/Python-roborock/python-roborock), like the built-in integration. Pets are recognized with [YOLOX](https://github.com/Megvii-BaseDetection/YOLOX) and [DINOv2](https://github.com/facebookresearch/dinov2) (Apache 2.0).
