# Roborock Vision Pets

Finds the animal on the photos taken by your vacuum and describes it with numbers, so that the [Roborock Vision](https://github.com/Avataar120/roborock-vision) integration can tell your pets apart.

It is only useful with that integration.

## Use

1. Start the app. The first installation downloads about 250 MB and can take several minutes.
2. In **Settings → Devices & services → Roborock Vision → Configure**, turn on **Keep the photos of pets**.
3. Open the **Pets** page of the Roborock Vision dashboard and sort some photos by hand, at least 5 for each pet.

There is nothing to set here: the integration finds the app by itself.

## Privacy

Photos are analyzed on this machine and never stored by the app. Names, photos and what was learned stay in the integration. Nothing is sent to the internet.

## Resources

The app needs about 400 MB of memory and a 64-bit processor. It only works for a moment for each new photo.

## Licences

[YOLOX](https://github.com/Megvii-BaseDetection/YOLOX) finds the animals and [DINOv2](https://github.com/facebookresearch/dinov2) describes them. Both are under the Apache 2.0 licence, and downloaded from their publishers when the app is built.
