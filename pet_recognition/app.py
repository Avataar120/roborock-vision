"""Finds the animal in a photo and describes it with numbers that can be compared.

  GET  /health   {"status": "ok", "model": "..."}
  POST /analyze  body = a JPEG or PNG image
                 {"model": "...", "animals": [{"box": [left, top, right, bottom],
                  "score": 0.65, "embedding": "<base64, 384 little-endian float16>"}]}

Nothing is stored and nothing leaves this machine: Home Assistant keeps the photos, the
names and what it has learned. "model" changes when descriptions can no longer be compared
with the previous ones.
"""

import base64
import io
import json
import os
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import numpy as np
import onnxruntime as ort
from PIL import Image

MODEL = "yolox_s+dinov2_s:1"
PORT = 8101
MODELS = os.environ.get("MODELS", "/app/models")
MAX_BYTES = 8 * 1024 * 1024
MAX_PIXELS = 20_000_000
MAX_ANIMALS = 3
MIN_SCORE = 0.25
OVERLAP = 0.5
SIDE = 640
# From bird to giraffe in the COCO list: an unusual pet is often taken for another animal.
ANIMALS = slice(14, 24)
MEAN = np.array([0.485, 0.456, 0.406], np.float32)
STD = np.array([0.229, 0.224, 0.225], np.float32)

Image.MAX_IMAGE_PIXELS = MAX_PIXELS


def _session(name: str) -> ort.InferenceSession:
    options = ort.SessionOptions()
    # Leave processors to Home Assistant.
    options.intra_op_num_threads = max(1, min(4, (os.cpu_count() or 2) // 2))
    return ort.InferenceSession(
        os.path.join(MODELS, name), options, providers=["CPUExecutionProvider"]
    )


def _grid() -> tuple[np.ndarray, np.ndarray]:
    cells, strides = [], []
    for stride in (8, 16, 32):
        count = SIDE // stride
        y, x = np.mgrid[:count, :count]
        cells.append(np.stack([x, y], -1).reshape(-1, 2))
        strides.append(np.full((count * count, 1), stride))
    return np.concatenate(cells), np.concatenate(strides)


DETECTOR = _session("yolox_s.onnx")
DESCRIBER = _session("dinov2_s.onnx")
CELLS, STRIDES = _grid()
LOCK = threading.Lock()


def find_animals(image: Image.Image) -> list[tuple[list[int], float]]:
    """Return the boxes of the animals, the most certain first."""
    ratio = min(SIDE / image.width, SIDE / image.height)
    canvas = Image.new("RGB", (SIDE, SIDE), (114, 114, 114))
    size = (max(1, round(image.width * ratio)), max(1, round(image.height * ratio)))
    canvas.paste(image.resize(size, Image.BILINEAR), (0, 0))
    data = np.asarray(canvas, np.float32)[:, :, ::-1].transpose(2, 0, 1)[None]
    found = DETECTOR.run(None, {"images": data})[0][0]
    scores = (found[:, 4:5] * found[:, 5:])[:, ANIMALS].max(1)
    centers = (found[:, :2] + CELLS) * STRIDES
    sizes = np.exp(found[:, 2:4]) * STRIDES
    boxes = np.concatenate([centers - sizes / 2, centers + sizes / 2], 1) / ratio
    boxes[:, [0, 2]] = boxes[:, [0, 2]].clip(0, image.width)
    boxes[:, [1, 3]] = boxes[:, [1, 3]].clip(0, image.height)
    kept: list[int] = []
    for index in np.argsort(-scores):
        if scores[index] < MIN_SCORE or len(kept) == MAX_ANIMALS:
            break
        left, top, right, bottom = boxes[index]
        if right - left < 8 or bottom - top < 8:
            continue
        if all(_overlap(boxes[index], boxes[other]) < OVERLAP for other in kept):
            kept.append(int(index))
    return [([round(float(v)) for v in boxes[i]], float(scores[i])) for i in kept]


def _overlap(a: np.ndarray, b: np.ndarray) -> float:
    width = min(a[2], b[2]) - max(a[0], b[0])
    height = min(a[3], b[3]) - max(a[1], b[1])
    if width <= 0 or height <= 0:
        return 0.0
    both = width * height
    areas = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1])
    return float(both / (areas - both))


def describe(image: Image.Image, box: list[int]) -> np.ndarray:
    """Return the description of what is in a box, whichever way it is facing."""
    left, top, right, bottom = box
    side = round(max(right - left, bottom - top) * 1.1)
    x, y = (left + right - side) // 2, (top + bottom - side) // 2
    # Outside of the photo is filled with grey, so that proportions stay right.
    crop = Image.new("RGB", (side, side), (124, 116, 104))
    crop.paste(image, (-x, -y))
    data = np.asarray(crop.resize((224, 224), Image.BICUBIC), np.float32) / 255
    data = (data - MEAN) / STD
    both = np.stack([data, data[:, ::-1]]).transpose(0, 3, 1, 2)
    found = DESCRIBER.run(None, {"pixel_values": both})[0][:, 0].mean(0)
    return found / np.linalg.norm(found)


def analyze(content: bytes) -> dict:
    """Return the animals of a photo."""
    image = Image.open(io.BytesIO(content))
    if image.format not in ("JPEG", "PNG") or image.width * image.height > MAX_PIXELS:
        raise ValueError("Unsupported image")
    image = image.convert("RGB")
    with LOCK:
        animals = [
            {
                "box": box,
                "score": round(score, 3),
                "embedding": base64.b64encode(
                    describe(image, box).astype("<f2").tobytes()
                ).decode(),
            }
            for box, score in find_animals(image)
        ]
    return {"model": MODEL, "animals": animals}


class Handler(BaseHTTPRequestHandler):
    """Answers Home Assistant."""

    timeout = 30

    def log_message(self, *args) -> None:
        """Keep the log short."""

    def _answer(self, status: int, content: dict) -> None:
        body = json.dumps(content).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        """Tell that the models are loaded."""
        if self.path == "/health":
            self._answer(200, {"status": "ok", "model": MODEL})
        else:
            self._answer(404, {"error": "not found"})

    def do_POST(self) -> None:
        """Analyze a photo."""
        if self.path != "/analyze":
            self._answer(404, {"error": "not found"})
            return
        try:
            length = int(self.headers.get("Content-Length", ""))
        except ValueError:
            length = 0
        if not 0 < length <= MAX_BYTES:
            self._answer(413, {"error": "unexpected size"})
            return
        started = time.monotonic()
        try:
            result = analyze(self.rfile.read(length))
        except Exception as err:  # noqa: BLE001 - a damaged image can fail anywhere
            print(f"[pets] unreadable photo: {type(err).__name__}")
            self._answer(400, {"error": "unreadable photo"})
            return
        scores = [animal["score"] for animal in result["animals"]]
        print(f"[pets] animals {scores} in {time.monotonic() - started:.2f}s")
        self._answer(200, result)


if __name__ == "__main__":
    print(f"[pets] {MODEL} ready on port {PORT}")
    ThreadingHTTPServer(("0.0.0.0", PORT), Handler).serve_forever()
