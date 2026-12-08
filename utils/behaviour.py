"""
Classroom Behaviour Detection Module
Detects: Phone usage (YOLOv8 with multi-evidence) and Sleeping students (Time-based)
"""

import time
import logging
import cv2
import numpy as np
from utils import config
from collections import defaultdict

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class BehaviourDetector:
    def __init__(self):
        self.yolo_model = None
        self.frame_count = 0
        self.last_face_seen = {}  # {roll: timestamp}
        self.sleeping_students = set()
        self.phone_users = set()  # Confirmed phone users (logged once per period)
        self.behaviour_log = []  # List of (roll, name, behaviour, time)

        # Multi-evidence phone detection
        self.phone_detection_buffer = defaultdict(
            list
        )  # {roll: [(timestamp, confidence)]}
        self.detected_phones = []  # Current frame's phone boxes for visualization

        # Load YOLO only if enabled
        if config.ENABLE_BEHAVIOUR_DETECTION:
            try:
                from ultralytics import YOLO

                # Load the model lazily
                self.model_path = "yolov8n.pt"
                self.yolo_instance = None  # Lazy load in detect
            except ImportError:
                logger.warning(
                    "Ultralytics not installed. Behaviour detection disabled."
                )
                config.ENABLE_BEHAVIOUR_DETECTION = False

    def get_yolo_model(self):
        if self.yolo_instance is None:
            from ultralytics import YOLO

            logger.info("Loading YOLOv8n model...")
            self.yolo_instance = YOLO(self.model_path)
        return self.yolo_instance

    def validate_phone_shape(self, box, face_area):
        """
        Validate if detected object has phone-like shape and size
        box: (x1, y1, x2, y2)
        face_area: area of associated face box
        Returns: True if valid phone shape
        """
        x1, y1, x2, y2 = box
        width = x2 - x1
        height = y2 - y1

        if width == 0 or height == 0:
            return False

        # Aspect ratio check (phones are taller than wide, typically 1.6-2.5)
        aspect_ratio = max(height, width) / min(height, width)

        if not (
            config.PHONE_ASPECT_RATIO_MIN
            <= aspect_ratio
            <= config.PHONE_ASPECT_RATIO_MAX
        ):
            return False

        # Size check: phone should be smaller than face
        phone_area = width * height
        if phone_area >= face_area:
            return False

        return True

    def check_face_proximity(self, phone_box, face_box):
        """
        Check if phone is near face (within proximity thresholds)
        phone_box: (px1, py1, px2, py2)
        face_box: (ftop, fright, fbottom, fleft)
        Returns: True if phone is near this face
        """
        px1, py1, px2, py2 = phone_box
        ftop, fright, fbottom, fleft = face_box

        # Phone center
        phone_cx = (px1 + px2) / 2
        phone_cy = (py1 + py2) / 2

        # Face dimensions
        face_w = fright - fleft
        face_h = fbottom - ftop
        face_cx = (fleft + fright) / 2
        face_cy = (ftop + fbottom) / 2

        # Distance from phone to face center
        dx = abs(phone_cx - face_cx)
        dy = abs(phone_cy - face_cy)

        # Proximity thresholds
        horizontal_threshold = face_w * config.PHONE_PROXIMITY_HORIZONTAL
        vertical_threshold = face_h * config.PHONE_PROXIMITY_VERTICAL

        return dx <= horizontal_threshold and dy <= vertical_threshold

    def check_temporal_confirmation(self, roll):
        """
        Check if phone detected for this student in at least N frames within time window
        Returns: True if temporally confirmed
        """
        now = time.time()

        # Clean old detections outside window
        self.phone_detection_buffer[roll] = [
            (ts, conf)
            for ts, conf in self.phone_detection_buffer[roll]
            if now - ts <= config.PHONE_TEMPORAL_WINDOW
        ]

        # Check if we have enough detections
        return len(self.phone_detection_buffer[roll]) >= config.PHONE_TEMPORAL_FRAMES

    def detect_behaviour(self, frame, active_rolls, face_locations_dict=None):
        """
        Main detection method called every frame (throttled internally)
        active_rolls: dict {roll: name} of currently visible students
        face_locations_dict: dict {roll: (top, right, bottom, left)} of faces
        Returns: list of behaviour events
        """
        if not config.ENABLE_BEHAVIOUR_DETECTION:
            return []

        self.frame_count += 1
        events = []

        # 1. SLEEPING DETECTION (Time-based)
        # ----------------------------------
        now = time.time()

        # Update timestamp for currently seen faces
        for roll in active_rolls:
            self.last_face_seen[roll] = now

        # Check for missing faces (Potentially sleeping)
        for roll, last_seen in list(self.last_face_seen.items()):
            if roll not in active_rolls:
                elapsed = now - last_seen
                if elapsed > config.SLEEPING_THRESHOLD_SECONDS:
                    if roll not in self.sleeping_students:
                        self.sleeping_students.add(roll)
                        events.append(
                            {
                                "roll": roll,
                                "name": active_rolls.get(roll, "Unknown"),
                                "behaviour": "Sleeping",
                                "time": time.strftime("%H:%M:%S"),
                                "method": "Time-based",
                                "confidence": "Medium",
                                "duration": int(elapsed),
                                "frames": "—",
                                "remarks": f"Face missing > {int(config.SLEEPING_THRESHOLD_SECONDS)}s",
                            }
                        )

        # 2. MULTI-EVIDENCE PHONE DETECTION
        # ----------------------------------
        if (
            self.frame_count % config.BEHAVIOUR_CHECK_INTERVAL == 0
            and face_locations_dict
        ):
            self.detected_phones = []  # Reset for this frame
            phone_events = self.detect_phone_usage_enhanced(
                frame, face_locations_dict, active_rolls
            )
            events.extend(phone_events)

        return events

    def detect_phone_usage_enhanced(self, frame, face_locations_dict, active_rolls):
        """
        Enhanced phone detection with multi-evidence validation
        """
        if not config.ENABLE_BEHAVIOUR_DETECTION:
            return []

        model = self.get_yolo_model()
        if not model:
            return []

        events = []
        now = time.time()

        # Resize frame for speed
        scale = 0.5
        small_frame = cv2.resize(frame, (0, 0), fx=scale, fy=scale)

        # Run YOLO detection
        results = model(
            small_frame,
            classes=[67],
            verbose=False,
            conf=config.PHONE_CONFIDENCE_THRESHOLD,
        )

        # Extract phone boxes
        phone_boxes = []
        for r in results:
            for box in r.boxes:
                x1, y1, x2, y2 = box.xyxy[0].tolist()
                confidence = float(box.conf[0])
                # Scale back to original frame size
                phone_boxes.append(
                    (x1 / scale, y1 / scale, x2 / scale, y2 / scale, confidence)
                )

        # Check each student's face against detected phones
        for roll, (ftop, fright, fbottom, fleft) in face_locations_dict.items():
            face_area = (fright - fleft) * (fbottom - ftop)

            for px1, py1, px2, py2, confidence in phone_boxes:
                phone_box = (px1, py1, px2, py2)
                face_box = (ftop, fright, fbottom, fleft)

                # EVIDENCE 1: Shape & Size Validation
                if not self.validate_phone_shape(phone_box, face_area):
                    continue

                # EVIDENCE 2: Face Proximity
                if not self.check_face_proximity(phone_box, face_box):
                    continue

                # Phone is valid and near this student - add to buffer
                self.phone_detection_buffer[roll].append((now, confidence))

                # Store for visualization
                self.detected_phones.append(
                    {
                        "box": phone_box,
                        "roll": roll,
                        "name": active_rolls.get(roll, "Unknown"),
                    }
                )

                # EVIDENCE 3: Temporal Confirmation
                if self.check_temporal_confirmation(roll):
                    # Check if already logged this period
                    if roll not in self.phone_users:
                        self.phone_users.add(roll)
                        # Calculate duration and frames
                        buffer_data = self.phone_detection_buffer[roll]
                        first_detection = buffer_data[0][0]
                        duration = int(now - first_detection)
                        frames_count = len(buffer_data)
                        avg_confidence = sum(conf for _, conf in buffer_data) / len(
                            buffer_data
                        )

                        events.append(
                            {
                                "roll": roll,
                                "name": active_rolls.get(roll, "Unknown"),
                                "behaviour": "Mobile Usage",
                                "time": time.strftime("%H:%M:%S"),
                                "method": "YOLO + Proximity",
                                "confidence": (
                                    "High" if avg_confidence > 0.5 else "Medium"
                                ),
                                "duration": duration,
                                "frames": frames_count,
                                "remarks": "Phone detected near face",
                            }
                        )
                        logger.info(
                            f"Mobile Usage confirmed for {roll} (temporal: {len(self.phone_detection_buffer[roll])} frames)"
                        )

                break  # One phone per student

        return events

    def get_detected_phones(self):
        """Return current frame's detected phones for visualization"""
        return self.detected_phones

    def reset_period(self):
        """Reset detection state for new period"""
        self.phone_users.clear()
        self.sleeping_students.clear()
        self.phone_detection_buffer.clear()
        self.detected_phones = []
