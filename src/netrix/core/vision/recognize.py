"""Recognize a network topology in a picture (screenshot, photo of a diagram), offline.

Text is read with RapidOCR (PP-OCR models bundled in the package, ONNX Runtime, no network).
Device names such as ``Router0``, ``SW1`` or ``PC3`` become devices; a model label next to a
name (``2911``, ``2960-24TT``, ``PC-PT``) picks the model. Straight lines between two devices
become links. Everything found is a proposal: the user reviews it before anything is added.
"""

from __future__ import annotations

import itertools
import math
import re
from dataclasses import dataclass, field
from pathlib import Path
from statistics import median
from typing import Any

MAX_IMAGE_PIXELS = 40_000_000
MAX_SIDE = 4000
ICON_OFFSET = 2.4  # icon centre above the name label, in label heights


class VisionUnavailableError(RuntimeError):
    """The optional OCR packages are not installed in this build."""


class ImageReadError(ValueError):
    """The file is not an image that can be read."""


@dataclass(frozen=True, slots=True)
class TextBox:
    text: str
    score: float
    x: float  # centre, image pixels
    y: float
    w: float
    h: float


@dataclass(frozen=True, slots=True)
class DetectedDevice:
    hostname: str
    model_ref: str
    x: float  # estimated icon centre, image pixels
    y: float
    confidence: float
    label_height: float


@dataclass(frozen=True, slots=True)
class DetectedLink:
    a: int  # indexes into Recognition.devices
    b: int
    confidence: float


@dataclass(slots=True)
class Recognition:
    width: int
    height: int
    devices: list[DetectedDevice] = field(default_factory=list)
    links: list[DetectedLink] = field(default_factory=list)
    texts: list[TextBox] = field(default_factory=list)


ROUTER, ROUTER_BIG = "cisco.isr.1941", "cisco.isr.2911"
SWITCH, SWITCH_L3 = "cisco.catalyst.2960-24tt", "cisco.catalyst.3560-24ps"
PC, LAPTOP, SERVER, AP = "generic.pc", "generic.laptop", "generic.server", "generic.access-point"

_NAME_RULES: tuple[tuple[re.Pattern[str], str, float], ...] = tuple(
    (re.compile(pattern, re.IGNORECASE), model, weight) for pattern, model, weight in (
        (r"^multi\s*layer\s*switch\s*\d+$", SWITCH_L3, 1.0),
        (r"^(mls|l3sw|dsw|csw|core)[-_]?\d+$", SWITCH_L3, 0.9),
        (r"^router\s*\d+$", ROUTER, 1.0),
        (r"^r\d+$", ROUTER, 0.85),
        (r"^switch\s*\d+$", SWITCH, 1.0),
        (r"^(sw|asw)[-_]?\d+$", SWITCH, 0.9),
        (r"^s\d+$", SWITCH, 0.75),
        (r"^pc\s*\d+$", PC, 1.0),
        (r"^(h|host)\d+$", PC, 0.8),
        (r"^laptop\s*\d+$", LAPTOP, 1.0),
        (r"^(server|srv)\s*\d+$", SERVER, 1.0),
        (r"^(ap|access\s*point)\s*\d+$", AP, 0.9),
    ))
_MODEL_LABELS: tuple[tuple[re.Pattern[str], str], ...] = tuple(
    (re.compile(pattern, re.IGNORECASE), model) for pattern, model in (
        (r"^1941$", ROUTER), (r"^(2911|2901|2811|1841|isr4321)$", ROUTER_BIG),
        (r"^router-?pt$", ROUTER), (r"^2960(-24tt)?$", SWITCH), (r"^switch-?pt$", SWITCH),
        (r"^3560(-24ps)?$", SWITCH_L3), (r"^3650(-24ps)?$", SWITCH_L3),
        (r"^pc-?pt$", PC), (r"^laptop-?pt$", LAPTOP), (r"^server-?pt$", SERVER),
        (r"^accesspoint-?pt$", AP),
    ))
_PORT_LABEL = re.compile(r"^(fa|gi|se|eth?|te|f|g)\d+(/\d+)+$", re.IGNORECASE)


_PORT_PREFIX = re.compile(r"^[/|]*(fa|gi|se|f|g)[0-9oO/]*(?=[A-Z])", re.IGNORECASE)
_PORT_SUFFIX = re.compile(r"(?<=[0-9OoIl])[/|]?(fa|gi|se)[0-9oO/]*$", re.IGNORECASE)
_DIGIT_SLIPS = str.maketrans("OoIl", "0011")


def _clean(text: str) -> str:
    """Undo common OCR slips around names: a port label glued in front ("Fa0Switch0") and
    letters read for digits at the end ("Routero", "PCO")."""
    text = _PORT_PREFIX.sub("", text.strip().strip(".,;:|'\"/"))
    text = _PORT_SUFFIX.sub("", text)
    match = re.match(r"^(.*?[A-Za-z])([0-9OoIl]+)$", text)
    if match:
        fixed = match.group(1) + match.group(2).translate(_DIGIT_SLIPS)
        if any(pattern.match(fixed) for pattern, _model, _weight in _NAME_RULES):
            return fixed
    return text


def _hostname(text: str) -> str:
    """``router 0`` → ``Router0``; keeps the user's capitalisation otherwise."""
    compact = re.sub(r"\s+", "", text)
    return compact[:1].upper() + compact[1:] if compact.islower() else compact


def classify(texts: list[TextBox]) -> list[DetectedDevice]:
    """Turn OCR text boxes into device proposals (pure; no OCR needed)."""
    names: list[tuple[TextBox, str, str, float]] = []
    models: list[tuple[TextBox, str]] = []
    for box in texts:
        cleaned = _clean(box.text)
        if _PORT_LABEL.match(cleaned):
            continue
        for pattern, model in _MODEL_LABELS:
            if pattern.match(cleaned):
                models.append((box, model))
                break
        else:
            for pattern, model, weight in _NAME_RULES:
                if pattern.match(cleaned):
                    names.append((box, _hostname(cleaned), model, weight))
                    break
    devices: list[DetectedDevice] = []
    seen: set[str] = set()
    for box, hostname, by_name, weight in sorted(names, key=lambda n: (n[0].y, n[0].x)):
        if hostname.lower() in seen:
            continue
        seen.add(hostname.lower())
        label = _model_label(box, models)
        model = label or by_name
        certainty = 1.0 if label else weight
        devices.append(DetectedDevice(hostname, model, box.x, box.y - ICON_OFFSET * box.h,
                                      round(box.score * certainty, 2), box.h))
    return devices


def _model_label(name: TextBox, models: list[tuple[TextBox, str]]) -> str | None:
    """A model label right above or below a device name (as Packet Tracer draws them)."""
    best: tuple[float, str] | None = None
    for box, model in models:
        dx, dy = abs(box.x - name.x), abs(box.y - name.y)
        if dx <= max(name.w, box.w) and dy <= 2.5 * max(name.h, box.h):
            distance = math.hypot(dx, dy)
            if best is None or distance < best[0]:
                best = (distance, model)
    return best[1] if best else None


# --- links -------------------------------------------------------------------------------


Segment = tuple[float, float, float, float]


def links_from_segments(segments: list[Segment], devices: list[DetectedDevice]
                        ) -> list[DetectedLink]:
    """Join devices along drawn line segments.

    Devices near a segment's ends, or sitting on it (a line drawn through an icon to the
    next device), are linked in order along the segment.
    """
    found: dict[tuple[int, int], float] = {}
    for x1, y1, x2, y2 in segments:
        length = math.hypot(x2 - x1, y2 - y1)
        if length == 0:
            continue
        along = sorted(_devices_on(devices, (x1, y1, x2, y2), length))
        for (t1, a), (t2, b) in itertools.pairwise(along):
            if a == b:
                continue
            pair = (min(a, b), max(a, b))
            covered = max(0.0, min(t2, 1.0) - max(t1, 0.0)) * length
            span = math.hypot(devices[b].x - devices[a].x, devices[b].y - devices[a].y)
            confidence = round(0.6 + 0.4 * min(1.0, covered / max(span * 0.5, 1.0)), 2)
            found[pair] = max(found.get(pair, 0.0), confidence)
    return [DetectedLink(a, b, conf) for (a, b), conf in sorted(found.items())]


def _devices_on(devices: list[DetectedDevice], segment: Segment, length: float
                ) -> list[tuple[float, int]]:
    """(position along the segment, device index) for devices on or at the ends of it."""
    x1, y1, x2, y2 = segment
    dx, dy = (x2 - x1) / length, (y2 - y1) / length
    result = []
    for index, device in enumerate(devices):
        reach = 3.6 * device.label_height
        t = ((device.x - x1) * dx + (device.y - y1) * dy) / length
        offset = abs((device.x - x1) * dy - (device.y - y1) * dx)
        if -reach / length <= t <= 1 + reach / length and offset <= 2.2 * device.label_height:
            result.append((t, index))
    return result


# --- the heavy part (optional packages, imported lazily) ----------------------------------


def available() -> bool:
    try:
        import cv2  # noqa: F401, PLC0415
        import rapidocr_onnxruntime  # noqa: F401, PLC0415
    except ImportError:
        return False
    return True


def _load(path: Path) -> Any:
    try:
        import cv2  # noqa: PLC0415
        import numpy as np  # noqa: PLC0415
    except ImportError as exc:
        raise VisionUnavailableError(str(exc)) from exc
    data = np.fromfile(str(path), dtype=np.uint8)  # works with non-ASCII paths on Windows
    image = cv2.imdecode(data, cv2.IMREAD_COLOR) if data.size else None
    if image is None:
        raise ImageReadError(str(path))
    height, width = image.shape[:2]
    if width * height > MAX_IMAGE_PIXELS:
        raise ImageReadError(str(path))
    scale = min(1.0, MAX_SIDE / max(width, height))
    if scale < 1.0:
        image = cv2.resize(image, (int(width * scale), int(height * scale)),
                           interpolation=cv2.INTER_AREA)
    return image


def _ink_mask(image: Any) -> Any:
    """Pixels that differ clearly from the background colour."""
    import numpy as np  # noqa: PLC0415

    flat = image.reshape(-1, 3)
    sample = flat[:: max(1, len(flat) // 50_000)]
    background = np.median(sample, axis=0)
    distance = np.abs(image.astype(np.int16) - background.astype(np.int16)).sum(axis=2)
    return (distance > 60).astype(np.uint8)


def line_segments(mask: Any, label_height: float) -> list[Segment]:
    """Straight line segments in the ink mask; gaps up to ~1.5 labels are bridged (dashes)."""
    import cv2  # noqa: PLC0415
    import numpy as np  # noqa: PLC0415

    found = cv2.HoughLinesP(mask * 255, 1, np.pi / 360, threshold=40,
                            minLineLength=int(2.5 * label_height),
                            maxLineGap=int(1.5 * label_height))
    if found is None:
        return []
    return [(float(x1), float(y1), float(x2), float(y2))
            for x1, y1, x2, y2 in np.asarray(found).reshape(-1, 4)]


_ENGINE: Any = None


def read_text(image: Any) -> list[TextBox]:
    global _ENGINE  # noqa: PLW0603 - the OCR engine is costly to create; keep one
    try:
        from rapidocr_onnxruntime import RapidOCR  # noqa: PLC0415
    except ImportError as exc:
        raise VisionUnavailableError(str(exc)) from exc
    if _ENGINE is None:
        _ENGINE = RapidOCR()
    result, _elapsed = _ENGINE(image)
    boxes = []
    for points, text, score in result or []:
        xs = [p[0] for p in points]
        ys = [p[1] for p in points]
        boxes.append(TextBox(str(text), float(score), (min(xs) + max(xs)) / 2,
                             (min(ys) + max(ys)) / 2, max(xs) - min(xs), max(ys) - min(ys)))
    return boxes


def recognize(path: Path) -> Recognition:
    """Read ``path`` and propose devices and links. Raises ImageReadError or
    VisionUnavailableError."""
    image = _load(path)
    texts = read_text(image)
    devices = classify(texts)
    height, width = image.shape[:2]
    links: list[DetectedLink] = []
    if len(devices) > 1:
        segments = line_segments(_ink_mask(image), typical_label_height(devices))
        links = links_from_segments(segments, devices)
    return Recognition(width, height, devices, links, texts)


def typical_label_height(devices: list[DetectedDevice]) -> float:
    return median(d.label_height for d in devices) if devices else 12.0
