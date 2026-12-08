"""
Face Recognition Module
Handles face detection, encoding, and recognition with 3-frame validation
"""

import face_recognition
import cv2
import os
import numpy as np
import logging
from collections import defaultdict

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class FaceRecognition:
    """Face recognition with consecutive frame validation"""

    def __init__(
        self, known_faces_dir="faces/known_faces", tolerance=0.5, consecutive_frames=3
    ):
        self.known_faces_dir = known_faces_dir
        self.tolerance = tolerance
        self.consecutive_frames = consecutive_frames

        self.known_encodings = []
        self.known_names = []
        self.known_rolls = []

        self.frame_detections = defaultdict(int)
        self.last_detection = None

    def load_known_faces(self):
        try:
            if not os.path.exists(self.known_faces_dir):
                os.makedirs(self.known_faces_dir, exist_ok=True)
                return 0

            count = 0
            for filename in os.listdir(self.known_faces_dir):
                if filename.lower().endswith((".jpg", ".jpeg", ".png")):
                    image = cv2.imread(os.path.join(self.known_faces_dir, filename))
                    if image is None:
                        continue

                    rgb = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
                    encodings = face_recognition.face_encodings(rgb)

                    if not encodings:
                        continue

                    filename_no_ext = os.path.splitext(filename)[0]
                    # Parse roll number (format: roll_name.jpg or just roll.jpg)
                    roll = (
                        filename_no_ext.split("_")[0]
                        if "_" in filename_no_ext
                        else filename_no_ext
                    )

                    self.known_encodings.append(encodings[0])
                    self.known_rolls.append(roll)
                    self.known_names.append(roll)

                    count += 1
                    logger.info(f"Loaded face: {roll}")

            return count

        except Exception as e:
            logger.error(e)
            return 0

    def update_names_from_db(self, student_data):
        roll_to_name = dict(student_data)
        for i, roll in enumerate(self.known_rolls):
            if roll in roll_to_name:
                self.known_names[i] = roll_to_name[roll]

    # --------------------------------------------------
    # MULTI-FACE RECOGNITION
    # --------------------------------------------------
    def recognize_faces(self, frame):
        from utils import config

        results = []
        try:
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)

            # Distance improvement: Optional upscaling
            scale_factor = (
                config.CNN_SCALE_FACTOR if hasattr(config, "CNN_SCALE_FACTOR") else 1.0
            )
            if scale_factor > 1.0:
                rgb = cv2.resize(rgb, (0, 0), fx=scale_factor, fy=scale_factor)

            # Use configured model (hog or cnn)
            model = "cnn" if getattr(config, "USE_CNN_DETECTION", False) else "hog"
            locations = face_recognition.face_locations(rgb, model=model)

            # Scale locations back if upscaled
            if scale_factor > 1.0:
                scaled_locations = []
                for top, right, bottom, left in locations:
                    scaled_locations.append(
                        (
                            int(top / scale_factor),
                            int(right / scale_factor),
                            int(bottom / scale_factor),
                            int(left / scale_factor),
                        )
                    )
                locations = scaled_locations

            encodings = face_recognition.face_encodings(rgb, locations)

            for encoding in encodings:
                distances = face_recognition.face_distance(
                    self.known_encodings, encoding
                )
                if len(distances) == 0:
                    continue

                index = np.argmin(distances)
                distance = distances[index]

                if distance <= self.tolerance:
                    results.append(
                        (self.known_names[index], self.known_rolls[index], 1 - distance)
                    )
                else:
                    results.append((None, None, None))

            return results

        except Exception as e:
            logger.error(e)
            return []

    # --------------------------------------------------
    # BACKWARD COMPATIBILITY (DO NOT REMOVE)
    # --------------------------------------------------
    def recognize_face(self, frame):
        faces = self.recognize_faces(frame)
        for name, roll, confidence in faces:
            if roll is not None:
                return name, roll, confidence
        return None, None, None

    # --------------------------------------------------
    # 3-FRAME VALIDATION (MULTI-STUDENT SAFE)
    # --------------------------------------------------
    def validate_consecutive_frames(self, detected_rolls):
        validated = set()

        for roll in detected_rolls:
            self.frame_detections[roll] += 1
            if self.frame_detections[roll] >= self.consecutive_frames:
                validated.add(roll)

        for roll in list(self.frame_detections.keys()):
            if roll not in detected_rolls:
                self.frame_detections[roll] = 0

        return validated

    def reset_validation(self):
        self.frame_detections.clear()
        self.last_detection = None

    # --------------------------------------------------
    # DRAW FACE BOXES
    # --------------------------------------------------
    def draw_face_boxes(self, frame, recognized_faces):
        try:
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            locations = face_recognition.face_locations(rgb)

            for (top, right, bottom, left), (name, roll, conf) in zip(
                locations, recognized_faces
            ):
                color = (0, 255, 0) if name else (0, 0, 255)
                cv2.rectangle(frame, (left, top), (right, bottom), color, 2)

                label = "Unknown"
                if name:
                    label = f"{name} ({roll}) - {conf:.2%}"

                cv2.putText(
                    frame,
                    label,
                    (left, bottom - 5),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.6,
                    (255, 255, 255),
                    1,
                )

            return frame

        except Exception as e:
            logger.error(e)
            return frame
