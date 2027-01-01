"""Downloads the two models while the image is built, and checks them."""

import hashlib
import sys
import urllib.request
from pathlib import Path

MODELS = {
    "yolox_s.onnx": (
        "https://github.com/Megvii-BaseDetection/YOLOX/releases/download/0.1.1rc0/yolox_s.onnx",
        "c5c2d13e59ae883e6af3b45daea64af4833a4951c92d116ec270d9ddbe998063",
    ),
    "dinov2_s.onnx": (
        "https://huggingface.co/onnx-community/dinov2-small/resolve/main/onnx/model.onnx",
        "f22797eabf810a75e41de68d378541ebea372122b25c4ce3ef25ff618250c20a",
    ),
}

folder = Path(sys.argv[1])
folder.mkdir(parents=True, exist_ok=True)
for name, (url, digest) in MODELS.items():
    with urllib.request.urlopen(url, timeout=300) as answer:
        content = answer.read()
    if hashlib.sha256(content).hexdigest() != digest:
        sys.exit(f"{name}: unexpected content")
    (folder / name).write_bytes(content)
    print(name, len(content), "bytes")
