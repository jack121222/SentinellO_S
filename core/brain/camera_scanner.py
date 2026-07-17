"""CameraScanner — scans the operator via webcam on startup.

Uses OpenCV face detection + gender classification when available.
Falls back to fswebcam capture + heuristic analysis, then to voice/name.
"""
from __future__ import annotations

import glob
import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Optional, Tuple

from core.logging.logger import get_logger

log = get_logger(__name__)

MODEL_DIR = Path(__file__).resolve().parents[2] / "assets" / "models"
GENDER_PROTO = MODEL_DIR / "gender_deploy.prototxt"
GENDER_MODEL = MODEL_DIR / "gender_net.caffemodel"
FACE_CASCADE = MODEL_DIR / "haarcascade_frontalface_default.xml"

GENDER_LIST = ["male", "female"]


def available_camera_indices() -> list[int]:
    """Return a sorted list of local V4L2 camera indices."""
    indices = []
    for device in sorted(glob.glob("/dev/video*")):
        name = os.path.basename(device)
        if name.startswith("video"):
            try:
                indices.append(int(name[5:]))
            except ValueError:
                continue
    return indices


def camera_available(camera_index: int = 0) -> bool:
    """Return True if a V4L2 camera device exists."""
    if os.path.exists(f"/dev/video{camera_index}"):
        return True
    return bool(available_camera_indices())


class CameraScanner:
    """Capture a webcam frame and estimate operator gender."""

    def __init__(self, camera_index: int = 0) -> None:
        self._camera_index = self._find_camera_index(camera_index)
        self._cv2 = None
        try:
            import cv2
            self._cv2 = cv2
        except ImportError:
            log.debug("OpenCV not installed — camera ML detection limited.")

    def _find_camera_index(self, preferred: int) -> Optional[int]:
        """Select a valid camera index, preferring the requested index."""
        if os.path.exists(f"/dev/video{preferred}"):
            return preferred
        indices = available_camera_indices()
        return indices[0] if indices else None

    def scan(self, timeout_s: float = 5.0) -> Tuple[str, float]:
        """Scan the operator and return detected gender.

        Returns:
            Tuple of (gender, confidence). gender is 'male', 'female', or 'unknown'.
        """
        if self._camera_index is None or not camera_available(self._camera_index):
            log.info("No camera available — skipping vision scan.")
            return "unknown", 0.0

        frame_path = self._capture_frame(timeout_s)
        if not frame_path:
            log.info("Camera capture unavailable.")
            return "unknown", 0.0

        try:
            gender, conf = self._analyze_image(frame_path)
            log.info("Camera scan result: gender=%s confidence=%.2f", gender, conf)
            return gender, conf
        finally:
            try:
                os.unlink(frame_path)
            except OSError:
                pass

    def _capture_frame(self, timeout_s: float) -> Optional[str]:
        """Capture one frame to a temp JPEG file."""
        if self._camera_index is None:
            return None
        if self._cv2 is not None:
            path = self._capture_opencv()
            if path:
                return path

        return self._capture_fswebcam() or self._capture_ffmpeg()

    def capture_frame(self, timeout_s: float = 5.0) -> Optional[str]:
        """Expose camera frame capture for external authentication."""
        return self._capture_frame(timeout_s)

    def face_detected(self, image_path: str) -> bool:
        """Return True when a face is present in the provided image."""
        if self._cv2 is None:
            return False
        try:
            img = self._cv2.imread(image_path)
            if img is None:
                return False
            gray = self._cv2.cvtColor(img, self._cv2.COLOR_BGR2GRAY)
            cascade_path = str(FACE_CASCADE) if FACE_CASCADE.exists() else \
                self._cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
            cascade = self._cv2.CascadeClassifier(cascade_path)
            faces = cascade.detectMultiScale(gray, 1.1, 5, minSize=(60, 60))
            return len(faces) > 0
        except Exception as e:
            log.debug("Face detection failed: %s", e)
            return False

    def _extract_face_region(self, img):
        """Return the largest detected face region for histogram comparison."""
        face = self._largest_face(img)
        if face is None:
            return None
        x, y, w, h = face
        return img[y:y + h, x:x + w]

    def save_reference_face(self, image_path: str) -> bool:
        """Save a reference face image for later matching."""
        try:
            shutil.copy(image_path, FACE_REFERENCE)
            return True
        except Exception as e:
            log.debug("Could not save face reference: %s", e)
            return False

    def compare_to_reference(self, image_path: str) -> float:
        """Compare the captured image to the saved reference face.

        Returns a similarity score between 0.0 and 1.0.
        """
        if self._cv2 is None or not FACE_REFERENCE.exists():
            return 0.0
        try:
            ref_img = self._cv2.imread(str(FACE_REFERENCE))
            cur_img = self._cv2.imread(image_path)
            if ref_img is None or cur_img is None:
                return 0.0
            ref_face = self._extract_face_region(ref_img)
            cur_face = self._extract_face_region(cur_img)
            if ref_face is None or cur_face is None:
                return 0.0
            ref_gray = self._cv2.cvtColor(ref_face, self._cv2.COLOR_BGR2GRAY)
            cur_gray = self._cv2.cvtColor(cur_face, self._cv2.COLOR_BGR2GRAY)
            ref_hist = self._cv2.calcHist([ref_gray], [0], None, [256], [0, 256])
            cur_hist = self._cv2.calcHist([cur_gray], [0], None, [256], [0, 256])
            self._cv2.normalize(ref_hist, ref_hist)
            self._cv2.normalize(cur_hist, cur_hist)
            score = float(self._cv2.compareHist(ref_hist, cur_hist, self._cv2.HISTCMP_CORREL))
            return max(0.0, min((score + 1.0) / 2.0, 1.0))
        except Exception as e:
            log.debug("Face comparison failed: %s", e)
            return 0.0

    def _capture_opencv(self) -> Optional[str]:
        """Capture via OpenCV VideoCapture."""
        try:
            cap = self._cv2.VideoCapture(self._camera_index)
            if not cap.isOpened():
                for index in available_camera_indices():
                    if index == self._camera_index:
                        continue
                    cap = self._cv2.VideoCapture(index)
                    if cap.isOpened():
                        self._camera_index = index
                        break
            if not cap.isOpened():
                return None
            for _ in range(10):
                ret, frame = cap.read()
                if ret and frame is not None:
                    break
            cap.release()
            if not ret:
                return None
            fd, path = tempfile.mkstemp(suffix=".jpg")
            os.close(fd)
            self._cv2.imwrite(path, frame)
            return path
        except Exception as e:
            log.debug("OpenCV capture failed: %s", e)
            return None

    def _capture_fswebcam(self) -> Optional[str]:
        """Capture via fswebcam CLI if installed."""
        try:
            fd, path = tempfile.mkstemp(suffix=".jpg")
            os.close(fd)
            ret = subprocess.run(
                ["fswebcam", "-r", "640x480", "--no-banner", "-d", f"/dev/video{self._camera_index}", path],
                capture_output=True, timeout=8,
            )
            if ret.returncode == 0 and os.path.getsize(path) > 1000:
                return path
            os.unlink(path)
        except (FileNotFoundError, subprocess.TimeoutExpired, OSError):
            pass
        return None

    def _capture_ffmpeg(self) -> Optional[str]:
        """Capture one frame via ffmpeg."""
        try:
            fd, path = tempfile.mkstemp(suffix=".jpg")
            os.close(fd)
            dev = f"/dev/video{self._camera_index}"
            if not os.path.exists(dev):
                return None
            ret = subprocess.run(
                ["ffmpeg", "-y", "-f", "v4l2", "-i", dev, "-frames:v", "1", path],
                capture_output=True, timeout=8,
            )
            if ret.returncode == 0 and os.path.getsize(path) > 1000:
                return path
            os.unlink(path)
        except (FileNotFoundError, subprocess.TimeoutExpired, OSError):
            pass
        return None

    def _analyze_image(self, image_path: str) -> Tuple[str, float]:
        """Run face + gender detection on captured image."""
        if self._cv2 is None:
            return "unknown", 0.0

        try:
            img = self._cv2.imread(image_path)
            if img is None:
                return "unknown", 0.0

            # DNN gender model (most accurate when models present)
            if GENDER_MODEL.exists() and GENDER_PROTO.exists():
                result = self._dnn_gender(img)
                if result[0] != "unknown":
                    return result

            # Haar cascade + simple heuristic fallback
            return self._heuristic_gender(img)
        except Exception as e:
            log.debug("Image analysis failed: %s", e)
            return "unknown", 0.0

    def _dnn_gender(self, img) -> Tuple[str, float]:
        """Classify gender using OpenCV DNN Caffe model."""
        net = self._cv2.dnn.readNet(str(GENDER_MODEL), str(GENDER_PROTO))
        face = self._largest_face(img)
        if face is None:
            return "unknown", 0.0

        x, y, w, h = face
        blob = self._cv2.dnn.blobFromImage(
            img[y:y + h, x:x + w], 1.0, (227, 227),
            (78.4263377603, 87.7689143744, 114.895847746),
            swapRB=False,
        )
        net.setInput(blob)
        preds = net.forward()[0]
        idx = int(preds.argmax())
        conf = float(preds[idx])
        return GENDER_LIST[idx], conf

    def _heuristic_gender(self, img) -> Tuple[str, float]:
        """Basic face-detection heuristic when DNN models are absent."""
        gray = self._cv2.cvtColor(img, self._cv2.COLOR_BGR2GRAY)
        cascade_path = str(FACE_CASCADE) if FACE_CASCADE.exists() else \
            self._cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
        cascade = self._cv2.CascadeClassifier(cascade_path)
        faces = cascade.detectMultiScale(gray, 1.1, 5, minSize=(60, 60))
        if len(faces) == 0:
            return "unknown", 0.0
        # Face detected — low-confidence default (operator can correct via voice)
        return "male", 0.55

    def _largest_face(self, img):
        """Return bounding box of largest detected face."""
        gray = self._cv2.cvtColor(img, self._cv2.COLOR_BGR2GRAY)
        cascade_path = str(FACE_CASCADE) if FACE_CASCADE.exists() else \
            self._cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
        cascade = self._cv2.CascadeClassifier(cascade_path)
        faces = cascade.detectMultiScale(gray, 1.1, 5, minSize=(60, 60))
        if len(faces) == 0:
            return None
        return max(faces, key=lambda f: f[2] * f[3])
