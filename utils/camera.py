"""
Camera Manager Module
Handles camera initialization, frame capture, and safe cleanup
"""

import cv2
import threading
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class CameraManager:
    """Manages camera operations with thread-safe access"""
    
    def __init__(self, camera_index=0):
        self.camera_index = camera_index
        self.capture = None
        self.lock = threading.Lock()
        self.is_running = False
        
    def initialize(self):
        """Initialize camera with error handling and USB preference"""
        try:
            with self.lock:
                if self.capture is not None:
                    logger.warning("Camera already initialized")
                    return True
                
                # Camera indices to try: preference for external (1, 2) then internal (0)
                # Usually 0 is internal, 1/2 are external USB
                indices_to_try = [1, 2, 0]
                
                # Backends to try on Windows
                backends = [cv2.CAP_DSHOW, cv2.CAP_ANY]
                
                for index in indices_to_try:
                    for backend in backends:
                        try:
                            logger.info(f"Trying camera index {index} with backend {backend}...")
                            cap = cv2.VideoCapture(index, backend)
                            
                            if cap.isOpened():
                                # Verify we can actually read a frame
                                ret, frame = cap.read()
                                if ret and frame is not None:
                                    logger.info(f"Successfully opened camera {index}")
                                    self.capture = cap
                                    self.camera_index = index
                                    
                                    # Set camera properties for better performance
                                    self.capture.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
                                    self.capture.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
                                    self.capture.set(cv2.CAP_PROP_FPS, 30)
                                    
                                    self.is_running = True
                                    return True
                                else:
                                    cap.release()
                        except Exception as e:
                            logger.warning(f"Failed to open index {index}: {e}")
                            if 'cap' in locals() and cap is not None:
                                cap.release()
                                
                logger.error("Failed to open any camera")
                return False
                
        except Exception as e:
            logger.error(f"Camera initialization error: {e}")
            return False
    
    def read_frame(self):
        """Read a frame from camera with validation"""
        try:
            with self.lock:
                if self.capture is None or not self.is_running:
                    return None
                
                ret, frame = self.capture.read()
                
                if not ret or frame is None:
                    logger.warning("Failed to read frame")
                    return None
                
                return frame
                
        except Exception as e:
            logger.error(f"Frame read error: {e}")
            return None
    
    def release(self):
        """Safely release camera resources"""
        try:
            with self.lock:
                if self.capture is not None:
                    self.capture.release()
                    self.capture = None
                    self.is_running = False
                    logger.info("Camera released successfully")
                    
        except Exception as e:
            logger.error(f"Camera release error: {e}")
    
    def is_active(self):
        """Check if camera is active"""
        with self.lock:
            return self.is_running and self.capture is not None
    
    def __del__(self):
        """Cleanup on object destruction"""
        self.release()
