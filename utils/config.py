"""
Configuration Settings for Smart Attendance System Extensions
"""

# Face Recognition Settings
USE_CNN_DETECTION = False  # Set to True for better accuracy/distance (High CPU usage)
CNN_SCALE_FACTOR = 1.0  # Scale factor for CNN input (max 1.2x recommended)
CNN_FRAME_INTERVAL = 5  # Run face recognition every N frames

# Behaviour Detection Settings
ENABLE_BEHAVIOUR_DETECTION = True
BEHAVIOUR_CHECK_INTERVAL = 8  # Run YOLO detection every 8 frames (User Request)
SLEEPING_THRESHOLD_SECONDS = 10.0  # Time before missing face is counted as sleeping

# Mobile Phone Detection (Multi-Evidence)
PHONE_CONFIDENCE_THRESHOLD = 0.3  # Lowered for classroom distance
PHONE_ASPECT_RATIO_MIN = 1.6  # Min aspect ratio for phone shape
PHONE_ASPECT_RATIO_MAX = 2.5  # Max aspect ratio for phone shape
PHONE_PROXIMITY_HORIZONTAL = 1.5  # Face width multiplier for horizontal proximity
PHONE_PROXIMITY_VERTICAL = 1.8  # Face height multiplier for vertical proximity
PHONE_TEMPORAL_FRAMES = 4  # Must detect in at least 4 frames (stricter)
PHONE_TEMPORAL_WINDOW = 4.0  # Within 4 seconds (3-4 sec requirement)

# Camera/Hardware Settings
FORCE_CPU_ONLY = True  # Ensure we don't accidentally crash trying to use GPU
RESIZE_FACTOR = 1.0  # Resize factor for camera frame (lower for performance)
