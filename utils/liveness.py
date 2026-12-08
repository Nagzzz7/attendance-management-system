"""
Liveness Detection Module
Lightweight anti-spoofing using head movement and eye aspect ratio
"""

import cv2
import numpy as np
import logging
from collections import deque

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class LivenessDetector:
    """Lightweight liveness detection without heavy models"""
    
    def __init__(self, movement_threshold=5, ear_threshold=0.2, history_size=10):
        self.movement_threshold = movement_threshold
        self.ear_threshold = ear_threshold
        self.history_size = history_size
        
        # Track face positions for movement detection
        self.position_history = deque(maxlen=history_size)
        
        # Track eye aspect ratios
        self.ear_history = deque(maxlen=history_size)
        
    def calculate_eye_aspect_ratio(self, eye_landmarks):
        """
        Calculate Eye Aspect Ratio (EAR)
        eye_landmarks: list of (x, y) coordinates for eye
        """
        try:
            # Vertical distances
            A = np.linalg.norm(np.array(eye_landmarks[1]) - np.array(eye_landmarks[5]))
            B = np.linalg.norm(np.array(eye_landmarks[2]) - np.array(eye_landmarks[4]))
            
            # Horizontal distance
            C = np.linalg.norm(np.array(eye_landmarks[0]) - np.array(eye_landmarks[3]))
            
            # EAR formula
            ear = (A + B) / (2.0 * C)
            return ear
            
        except Exception as e:
            logger.error(f"EAR calculation error: {e}")
            return 0.3  # Default value
    
    def detect_eye_blink(self, frame, face_location):
        """
        Detect eye blink using simple threshold
        Returns: bool (True if eyes are open)
        """
        try:
            # Simple approach: check brightness in eye region
            top, right, bottom, left = face_location
            
            # Extract eye regions (approximate)
            face_height = bottom - top
            face_width = right - left
            
            # Left eye region
            left_eye_y = top + int(face_height * 0.35)
            left_eye_x = left + int(face_width * 0.25)
            left_eye_region = frame[left_eye_y:left_eye_y+20, left_eye_x:left_eye_x+40]
            
            # Right eye region
            right_eye_y = top + int(face_height * 0.35)
            right_eye_x = left + int(face_width * 0.65)
            right_eye_region = frame[right_eye_y:right_eye_y+20, right_eye_x:right_eye_x+40]
            
            if left_eye_region.size == 0 or right_eye_region.size == 0:
                return True  # Assume open if can't detect
            
            # Convert to grayscale
            left_gray = cv2.cvtColor(left_eye_region, cv2.COLOR_BGR2GRAY)
            right_gray = cv2.cvtColor(right_eye_region, cv2.COLOR_BGR2GRAY)
            
            # Calculate average brightness
            left_brightness = np.mean(left_gray)
            right_brightness = np.mean(right_gray)
            
            avg_brightness = (left_brightness + right_brightness) / 2
            
            # Store in history
            self.ear_history.append(avg_brightness)
            
            # Check for variation (blink detection)
            if len(self.ear_history) >= 5:
                brightness_std = np.std(list(self.ear_history))
                # If there's variation, eyes are blinking (natural)
                return brightness_std > 5
            
            return True  # Default to true
            
        except Exception as e:
            logger.error(f"Eye blink detection error: {e}")
            return True  # Fail open
    
    def detect_head_movement(self, face_location):
        """
        Detect head movement by tracking face position
        Returns: bool (True if movement detected)
        """
        try:
            top, right, bottom, left = face_location
            
            # Calculate center point
            center_x = (left + right) // 2
            center_y = (top + bottom) // 2
            
            # Store position
            self.position_history.append((center_x, center_y))
            
            # Need at least 2 positions to detect movement
            if len(self.position_history) < 2:
                return False
            
            # Calculate movement
            positions = list(self.position_history)
            movements = []
            
            for i in range(1, len(positions)):
                prev_x, prev_y = positions[i-1]
                curr_x, curr_y = positions[i]
                
                distance = np.sqrt((curr_x - prev_x)**2 + (curr_y - prev_y)**2)
                movements.append(distance)
            
            # Check if any movement exceeds threshold
            max_movement = max(movements) if movements else 0
            
            return max_movement > self.movement_threshold
            
        except Exception as e:
            logger.error(f"Head movement detection error: {e}")
            return False
    
    def validate_liveness(self, frame, face_location):
        """
        Validate liveness using multiple checks
        Returns: bool (True if live person detected)
        """
        try:
            # Check 1: Head movement
            has_movement = self.detect_head_movement(face_location)
            
            # Check 2: Eye blink/openness
            eyes_open = self.detect_eye_blink(frame, face_location)
            
            # For lightweight detection, we're lenient
            # Pass if either check succeeds OR if we have enough history
            if len(self.position_history) < 5:
                # Still building history, be lenient
                return True
            
            # Both checks should show some activity
            return has_movement or eyes_open
            
        except Exception as e:
            logger.error(f"Liveness validation error: {e}")
            return True  # Fail open to avoid blocking legitimate users
    
    def reset(self):
        """Reset detection history"""
        self.position_history.clear()
        self.ear_history.clear()
    
    def get_liveness_score(self):
        """
        Get liveness confidence score
        Returns: float (0.0 to 1.0)
        """
        try:
            if len(self.position_history) < 5:
                return 0.5  # Neutral score
            
            # Calculate movement score
            positions = list(self.position_history)
            movements = []
            
            for i in range(1, len(positions)):
                prev_x, prev_y = positions[i-1]
                curr_x, curr_y = positions[i]
                distance = np.sqrt((curr_x - prev_x)**2 + (curr_y - prev_y)**2)
                movements.append(distance)
            
            avg_movement = np.mean(movements) if movements else 0
            movement_score = min(avg_movement / 10, 1.0)
            
            # Calculate eye variation score
            if len(self.ear_history) >= 5:
                ear_std = np.std(list(self.ear_history))
                eye_score = min(ear_std / 10, 1.0)
            else:
                eye_score = 0.5
            
            # Combined score
            liveness_score = (movement_score + eye_score) / 2
            
            return liveness_score
            
        except Exception as e:
            logger.error(f"Liveness score calculation error: {e}")
            return 0.5
