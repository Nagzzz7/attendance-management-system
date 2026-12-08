"""
SMART ATTENDANCE SYSTEM
Team: aegisAI

Main application with Tkinter GUI
"""

import tkinter as tk
from tkinter import ttk, messagebox, simpledialog
import cv2
import face_recognition
import sqlite3
import os
import logging
from datetime import datetime
from PIL import Image, ImageTk
import threading
import time

# Import utility modules
from utils.camera import CameraManager
from utils.recognition import FaceRecognition
from utils.liveness import LivenessDetector
from utils.scheduler import Scheduler
from utils.telegram import TelegramNotifier
from utils.reports import ReportGenerator
from utils.analytics import Analytics
from utils.admin import AdminManager
from utils.behaviour import BehaviourDetector
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    handlers=[logging.FileHandler("attendance.log"), logging.StreamHandler()],
)
logger = logging.getLogger(__name__)


class SmartAttendanceSystem:
    """Main application class"""

    def __init__(self, root):
        self.root = root
        self.root.title("SMART ATTENDANCE SYSTEM - Team aegisAI")
        self.root.geometry("1000x700")  # Reduced from 1200x800 to fit laptops
        self.root.resizable(True, True)  # Allow resizing for flexibility

        # Initialize components
        self.camera_manager = CameraManager()
        self.face_recognition = FaceRecognition()
        self.liveness_detector = LivenessDetector()
        self.scheduler = Scheduler()
        self.telegram = TelegramNotifier()
        self.report_generator = ReportGenerator()
        self.analytics = Analytics()
        self.analytics = Analytics()
        self.admin = AdminManager()
        self.behaviour_detector = BehaviourDetector()

        # Behaviour data storage
        self.behaviour_events = []  # List of events for the report

        # State variables
        self.is_auto_mode = False
        self.is_manual_mode = False
        self.manual_timer = 0
        self.current_period = None
        self.frame_count = 0  # Counter for throttling
        self.marked_students = set()  # Track marked students for current period
        self.attendance_records = []  # Store attendance for current session

        # Frame skipping storage
        self.last_recognized_faces = []
        self.last_face_locations = []

        # Initialize database
        self.init_database()

        # Auto-import students from image filenames
        self.auto_import_from_images()

        # Load known faces
        self.load_faces()

        # Create GUI
        self.create_gui()

        # Start update loop
        self.update_loop()

        logger.info("Smart Attendance System initialized")

    def init_database(self):
        """Initialize SQLite database"""
        try:
            os.makedirs("database", exist_ok=True)
            conn = sqlite3.connect("database/attendance.db")
            cursor = conn.cursor()

            # Create students table
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS students (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    roll TEXT UNIQUE NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """
            )

            # Create attendance table
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS attendance (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    roll TEXT NOT NULL,
                    name TEXT NOT NULL,
                    date TEXT NOT NULL,
                    period INTEGER NOT NULL,
                    time TEXT NOT NULL,
                    status TEXT NOT NULL,
                    mode TEXT NOT NULL,
                    UNIQUE(roll, date, period)
                )
            """
            )

            # Create indexes
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_date ON attendance(date)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_roll ON attendance(roll)")
            cursor.execute(
                "CREATE INDEX IF NOT EXISTS idx_period ON attendance(period)"
            )

            conn.commit()
            conn.close()

            logger.info("Database initialized successfully")

        except Exception as e:
            logger.error(f"Database initialization error: {e}")
            messagebox.showerror(
                "Database Error", f"Failed to initialize database: {e}"
            )

    def auto_import_from_images(self):
        """Auto-import students from image filenames (format: roll_name.jpg)"""
        try:
            known_faces_dir = "faces/known_faces"
            if not os.path.exists(known_faces_dir):
                return

            # Get all image files
            image_files = [
                f
                for f in os.listdir(known_faces_dir)
                if f.lower().endswith((".jpg", ".jpeg", ".png"))
                and not f.startswith(".")
            ]

            if not image_files:
                return

            # Get existing students
            conn = sqlite3.connect("database/attendance.db")
            cursor = conn.cursor()
            cursor.execute("SELECT roll FROM students")
            existing_rolls = set(row[0] for row in cursor.fetchall())

            imported = 0
            for image_file in image_files:
                # Remove extension
                filename = os.path.splitext(image_file)[0]

                # Parse filename: roll_name format
                parts = filename.split("_")

                if len(parts) < 2:
                    continue  # Skip files without name (e.g., "107.jpg")

                roll = parts[0]
                name = " ".join(parts[1:]).title()  # Join and capitalize

                # Check if already exists
                if roll in existing_rolls:
                    continue

                # Add to database
                try:
                    cursor.execute(
                        "INSERT INTO students (name, roll) VALUES (?, ?)", (name, roll)
                    )
                    conn.commit()
                    logger.info(
                        f"Auto-imported: {name} (Roll: {roll}) from {image_file}"
                    )
                    imported += 1
                    existing_rolls.add(roll)
                except Exception as e:
                    logger.error(f"Failed to auto-import {image_file}: {e}")

            conn.close()

            if imported > 0:
                logger.info(f"Auto-imported {imported} students from image filenames")

        except Exception as e:
            logger.error(f"Error in auto-import: {e}")

    def load_faces(self):
        """Load known faces"""
        try:
            count = self.face_recognition.load_known_faces()

            # Update names from database
            conn = sqlite3.connect("database/attendance.db")
            cursor = conn.cursor()
            cursor.execute("SELECT roll, name FROM students")
            students = cursor.fetchall()
            conn.close()

            self.face_recognition.update_names_from_db(students)

            logger.info(f"Loaded {count} known faces")

        except Exception as e:
            logger.error(f"Error loading faces: {e}")

    def create_gui(self):
        """Create main GUI"""

        # Main container
        main_frame = tk.Frame(self.root, bg="#f0f0f0")
        main_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

        # Title
        title_label = tk.Label(
            main_frame,
            text="SMART ATTENDANCE SYSTEM",
            font=("Arial", 20, "bold"),
            bg="#4472C4",
            fg="white",
            pady=10,
        )
        title_label.pack(fill=tk.X)

        subtitle_label = tk.Label(
            main_frame,
            text="Team aegisAI",
            font=("Arial", 12),
            bg="#4472C4",
            fg="white",
            pady=5,
        )
        subtitle_label.pack(fill=tk.X)

        # Content area
        content_frame = tk.Frame(main_frame, bg="#f0f0f0")
        content_frame.pack(fill=tk.BOTH, expand=True, pady=10)

        # Left panel (Camera + Controls)
        left_panel = tk.Frame(content_frame, bg="white", relief=tk.RIDGE, borderwidth=2)
        left_panel.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(0, 5))

        # Camera feed
        camera_label = tk.Label(
            left_panel, text="Camera Feed", font=("Arial", 11, "bold"), bg="white"
        )
        camera_label.pack(pady=5)

        # Camera canvas with placeholder (reduced size for laptops)
        camera_frame = tk.Frame(left_panel, bg="black", width=480, height=360)
        camera_frame.pack(padx=10, pady=5)
        camera_frame.pack_propagate(False)  # Prevent frame from shrinking

        self.camera_canvas = tk.Label(
            camera_frame,
            text="Camera OFF\n\nClick 'Start Auto Mode' or 'Start Manual Mode'\nto begin attendance",
            font=("Arial", 12),
            bg="black",
            fg="white",
            justify=tk.CENTER,
        )
        self.camera_canvas.pack(fill=tk.BOTH, expand=True)

        # Control buttons
        button_frame = tk.Frame(left_panel, bg="white")
        button_frame.pack(pady=5)

        btn_style = {
            "font": ("Arial", 9, "bold"),
            "width": 14,
            "height": 1,
        }  # Reduced size

        self.btn_auto = tk.Button(
            button_frame,
            text="Start Auto Mode",
            bg="#70AD47",
            fg="white",
            command=self.start_auto_mode,
            **btn_style,
        )
        self.btn_auto.grid(row=0, column=0, padx=5, pady=5)

        self.btn_manual = tk.Button(
            button_frame,
            text="Start Manual Mode",
            bg="#4472C4",
            fg="white",
            command=self.start_manual_mode,
            **btn_style,
        )
        self.btn_manual.grid(row=0, column=1, padx=5, pady=5)

        self.btn_stop = tk.Button(
            button_frame,
            text="Stop Camera",
            bg="#C00000",
            fg="white",
            command=self.stop_camera,
            state=tk.DISABLED,
            **btn_style,
        )
        self.btn_stop.grid(row=0, column=2, padx=5, pady=5)

        self.btn_export_excel = tk.Button(
            button_frame,
            text="Export Excel",
            bg="#217346",
            fg="white",
            command=self.export_excel,
            **btn_style,
        )
        self.btn_export_excel.grid(row=1, column=0, padx=5, pady=5)

        self.btn_export_pdf = tk.Button(
            button_frame,
            text="Export PDF",
            bg="#C00000",
            fg="white",
            command=self.export_pdf,
            **btn_style,
        )
        self.btn_export_pdf.grid(row=1, column=1, padx=5, pady=5)

        self.btn_analytics = tk.Button(
            button_frame,
            text="View Analytics",
            bg="#FFC000",
            fg="black",
            command=self.view_analytics,
            **btn_style,
        )
        self.btn_analytics.grid(row=1, column=2, padx=5, pady=5)

        self.btn_admin = tk.Button(
            button_frame,
            text="Admin Login",
            bg="#7030A0",
            fg="white",
            command=self.admin_login,
            **btn_style,
        )
        self.btn_admin.grid(row=2, column=0, padx=5, pady=5)

        self.btn_exit = tk.Button(
            button_frame,
            text="Exit",
            bg="#808080",
            fg="white",
            command=self.exit_app,
            **btn_style,
        )
        self.btn_exit.grid(row=2, column=1, padx=5, pady=5)

        # Right panel (Status + Attendance Table + Logs)
        right_panel = tk.Frame(
            content_frame, bg="white", relief=tk.RIDGE, borderwidth=2
        )
        right_panel.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True, padx=(5, 0))

        # Status panel
        status_frame = tk.LabelFrame(
            right_panel, text="Status", font=("Arial", 11, "bold"), bg="white"
        )
        status_frame.pack(fill=tk.X, padx=10, pady=10)

        self.lbl_period = tk.Label(
            status_frame,
            text="Current Period: --",
            font=("Arial", 10),
            bg="white",
            anchor="w",
        )
        self.lbl_period.pack(fill=tk.X, padx=5, pady=2)

        self.lbl_present = tk.Label(
            status_frame,
            text="Present: 0",
            font=("Arial", 10),
            bg="white",
            fg="green",
            anchor="w",
        )
        self.lbl_present.pack(fill=tk.X, padx=5, pady=2)

        self.lbl_absent = tk.Label(
            status_frame,
            text="Absent: 0",
            font=("Arial", 10),
            bg="white",
            fg="red",
            anchor="w",
        )
        self.lbl_absent.pack(fill=tk.X, padx=5, pady=2)

        self.lbl_late = tk.Label(
            status_frame,
            text="Late: 0",
            font=("Arial", 10),
            bg="white",
            fg="orange",
            anchor="w",
        )
        self.lbl_late.pack(fill=tk.X, padx=5, pady=2)

        self.lbl_camera = tk.Label(
            status_frame, text="Camera: OFF", font=("Arial", 10), bg="white", anchor="w"
        )
        self.lbl_camera.pack(fill=tk.X, padx=5, pady=2)

        # Attendance table
        table_frame = tk.LabelFrame(
            right_panel, text="Live Attendance", font=("Arial", 11, "bold"), bg="white"
        )
        table_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

        # Create treeview
        columns = ("Name", "Roll", "Period", "Time", "Status")
        self.attendance_tree = ttk.Treeview(
            table_frame, columns=columns, show="headings", height=10
        )

        for col in columns:
            self.attendance_tree.heading(col, text=col)
            self.attendance_tree.column(col, width=100, anchor="center")

        # Scrollbar
        scrollbar = ttk.Scrollbar(
            table_frame, orient=tk.VERTICAL, command=self.attendance_tree.yview
        )
        self.attendance_tree.configure(yscroll=scrollbar.set)

        self.attendance_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        # Log panel
        log_frame = tk.LabelFrame(
            right_panel, text="System Logs", font=("Arial", 11, "bold"), bg="white"
        )
        log_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

        self.log_text = tk.Text(
            log_frame, height=8, font=("Consolas", 9), bg="#f5f5f5", state=tk.DISABLED
        )
        self.log_text.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

        log_scrollbar = ttk.Scrollbar(
            log_frame, orient=tk.VERTICAL, command=self.log_text.yview
        )
        self.log_text.configure(yscrollcommand=log_scrollbar.set)
        log_scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

    def log_message(self, message):
        """Add message to log panel"""
        self.log_text.configure(state=tk.NORMAL)
        timestamp = datetime.now().strftime("%H:%M:%S")
        self.log_text.insert(tk.END, f"[{timestamp}] {message}\n")
        self.log_text.see(tk.END)
        self.log_text.configure(state=tk.DISABLED)
        logger.info(message)

    def log_behaviour_event(self, event):
        """Log behaviour event securely"""
        # event: {roll, name, behaviour, time}
        # Deduplicate: Don't log same behaviour for same student in same minute?
        # Requirement: "If 5 students use phones -> log all 5"
        # "Log once per student per period"

        key = (event["roll"], event["behaviour"], self.current_period)

        # Check if already logged this session
        found = False
        for ex_event in self.behaviour_events:
            # ex_event is dict. stored key?
            if (
                ex_event["roll"] == event["roll"]
                and ex_event["behaviour"] == event["behaviour"]
                and ex_event.get("period") == self.current_period
            ):  # We'll add period to event
                found = True
                break

        if not found:
            event["period"] = self.current_period

            # Get name if missing (e.g. from sleeping detector)
            if "name" not in event or event["name"] == "Unknown":
                # query db or known faces?
                # We can try to use known_names from face_recognition module if accessible
                # or just look up in DB
                try:
                    conn = sqlite3.connect("database/attendance.db")
                    cursor = conn.cursor()
                    cursor.execute(
                        "SELECT name FROM students WHERE roll=?", (event["roll"],)
                    )
                    res = cursor.fetchone()
                    conn.close()
                    if res:
                        event["name"] = res[0]
                except:
                    pass

            self.behaviour_events.append(event)
            self.log_message(
                f"⚠ BEHAVIOUR: {event['name']} ({event['roll']}) - {event['behaviour']}"
            )

    def start_auto_mode(self):
        """Start automatic attendance mode"""
        if not self.admin.is_authenticated:
            messagebox.showwarning(
                "Authentication Required", "Please login as admin first"
            )
            return

        if self.is_manual_mode:
            messagebox.showwarning("Mode Active", "Manual mode is already running")
            return

        # Check if in attendance window
        status = self.scheduler.get_current_status()

        if not status["is_attendance_window"]:
            messagebox.showwarning(
                "Not Attendance Time",
                "Auto mode can only run during attendance windows (first 10 minutes of each period)",
            )
            return

        self.is_auto_mode = True
        self.current_period = status["period"]
        self.marked_students.clear()

        # Clear Live Attendance table for new session
        for item in self.attendance_tree.get_children():
            self.attendance_tree.delete(item)

        if self.camera_manager.initialize():
            self.btn_auto.config(state=tk.DISABLED)
            self.btn_manual.config(state=tk.DISABLED)
            self.btn_stop.config(state=tk.NORMAL)
            self.lbl_camera.config(text="Camera: ON (Auto Mode)", fg="green")
            self.log_message(f"Auto mode started for {status['period_name']}")
        else:
            messagebox.showerror("Camera Error", "Failed to initialize camera")
            self.is_auto_mode = False

    def start_manual_mode(self):
        """Start manual attendance mode (15 seconds)"""
        if not self.admin.is_authenticated:
            messagebox.showwarning(
                "Authentication Required", "Please login as admin first"
            )
            return

        if self.is_auto_mode:
            messagebox.showwarning("Mode Active", "Auto mode is already running")
            return

        self.is_manual_mode = True
        self.manual_timer = 5
        # Use timestamp as unique session ID for manual mode (allows multiple sessions per day)
        self.current_period = int(
            datetime.now().strftime("%H%M%S")
        )  # e.g., 124530 for 12:45:30
        self.marked_students.clear()
        self.attendance_records.clear()  # Clear previous records for fresh session

        # Clear Live Attendance table for new session
        for item in self.attendance_tree.get_children():
            self.attendance_tree.delete(item)

        if self.camera_manager.initialize():
            self.btn_auto.config(state=tk.DISABLED)
            self.btn_manual.config(state=tk.DISABLED)
            self.btn_stop.config(state=tk.NORMAL)
            self.lbl_camera.config(text="Camera: ON (Manual Mode - 5s)", fg="blue")
            self.log_message(f"Manual mode started (Session: {self.current_period})")
        else:
            messagebox.showerror("Camera Error", "Failed to initialize camera")
            self.is_manual_mode = False

    def stop_camera(self):
        """Stop camera and current mode"""
        self.camera_manager.release()

        # Generate reports if manual mode
        if self.is_manual_mode and len(self.attendance_records) > 0:
            self.generate_and_send_reports("manual")

        self.is_auto_mode = False
        self.is_manual_mode = False
        self.manual_timer = 0

        self.btn_auto.config(state=tk.NORMAL)
        self.btn_manual.config(state=tk.NORMAL)
        self.btn_stop.config(state=tk.DISABLED)
        self.lbl_camera.config(text="Camera: OFF", fg="black")

        # Restore placeholder text
        self.camera_canvas.config(
            image="",
            text="Camera OFF\n\nClick 'Start Auto Mode' or 'Start Manual Mode'\nto begin attendance",
        )
        self.camera_canvas.image = None

        self.log_message("Camera stopped")

    def mark_attendance(self, name, roll, confidence):
        """Mark attendance for a student"""
        try:
            # Check if already marked
            if roll in self.marked_students:
                return

            current_date = datetime.now().strftime("%Y-%m-%d")
            current_time = datetime.now().strftime("%H:%M:%S")
            mode = "auto" if self.is_auto_mode else "manual"
            period = self.current_period if self.current_period else 0

            # Determine status
            if self.is_auto_mode:
                status = self.scheduler.get_attendance_status()
            else:
                # Manual mode: Calculate elapsed time from START (not remaining time)
                # Timer counts DOWN from 5 to 0
                # So elapsed time = (initial_timer - current_timer)
                initial_timer = 5  # Your manual_timer starts at 5
                elapsed = initial_timer - self.manual_timer

                # 0-2s from start = Present
                # 2-4s from start = Late Entry
                # 4s+ from start = Absent
                if elapsed <= 2:
                    status = "Present"
                elif elapsed <= 4:
                    status = "Late Entry"
                else:
                    status = "Absent"

            # Insert into database
            conn = sqlite3.connect("database/attendance.db")
            cursor = conn.cursor()

            try:
                cursor.execute(
                    """
                    INSERT INTO attendance (roll, name, date, period, time, status, mode)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                    (roll, name, current_date, period, current_time, status, mode),
                )

                conn.commit()

                # Add to marked set
                self.marked_students.add(roll)

                # Add to attendance records
                self.attendance_records.append(
                    (name, roll, current_date, period, current_time, status)
                )

                # Update table
                self.attendance_tree.insert(
                    "", 0, values=(name, roll, period, current_time, status)
                )

                # Update counts
                self.update_counts()

                status_emoji = (
                    "✓"
                    if status == "Present"
                    else "⌚" if status == "Late Entry" else "✗"
                )
                self.log_message(
                    f"{status_emoji} Attendance marked: {name} ({roll}) - {status} - {confidence:.2%}"
                )

            except sqlite3.IntegrityError:
                self.log_message(f"⚠ Already marked: {name} ({roll})")

            conn.close()

        except Exception as e:
            logger.error(f"Error marking attendance: {e}")
            self.log_message(f"✗ Error marking attendance: {e}")

    def update_counts(self):
        """Update present/late/absent counts"""
        try:
            conn = sqlite3.connect("database/attendance.db")
            cursor = conn.cursor()

            # Get total students
            cursor.execute("SELECT COUNT(*) FROM students")
            total = cursor.fetchone()[0]

            # Today's date
            today = datetime.now().strftime("%Y-%m-%d")

            # Base queries
            query_present = "SELECT COUNT(DISTINCT roll) FROM attendance WHERE date = ? AND status = 'Present'"
            query_late = "SELECT COUNT(DISTINCT roll) FROM attendance WHERE date = ? AND status = 'Late Entry'"
            params = [today]

            # If mode active, filter by current period/session
            if (self.is_auto_mode or self.is_manual_mode) and self.current_period:
                query_present += " AND period = ?"
                query_late += " AND period = ?"
                params.append(self.current_period)

            cursor.execute(query_present, params)
            present = cursor.fetchone()[0]

            cursor.execute(query_late, params)
            late = cursor.fetchone()[0]

            conn.close()

            attending = present + late
            absent = total - attending

            self.lbl_present.config(text=f"Present: {present}")
            self.lbl_late.config(text=f"Late: {late}")
            self.lbl_absent.config(text=f"Absent: {absent}")

        except Exception as e:
            logger.error(f"Error updating counts: {e}")

    def update_loop(self):
        """Main update loop"""
        try:
            # Update period display
            status = self.scheduler.get_current_status()
            self.lbl_period.config(text=f"Current Period: {status['period_name']}")

            # Auto mode logic
            if self.is_auto_mode:
                # Check if still in attendance window
                if (
                    not status["is_attendance_window"]
                    or status["period"] != self.current_period
                ):
                    self.log_message("Attendance window ended")
                    self.stop_camera()
                    return

            # Manual mode timer
            if self.is_manual_mode:
                self.manual_timer -= 0.1
                self.lbl_camera.config(
                    text=f"Camera: ON (Manual Mode - {int(self.manual_timer)}s)"
                )

                if self.manual_timer <= 0:
                    self.log_message("Manual mode timer ended")
                    self.stop_camera()
                    return

            # Process camera frame
            if self.camera_manager.is_active():
                self.frame_count += 1
                frame = self.camera_manager.read_frame()

                if frame is not None:
                    # 1. Recognize ALL faces
                    recognized_faces = self.face_recognition.recognize_faces(frame)

                    # 2. Collect detected rolls
                    detected_rolls = {roll for _, roll, _ in recognized_faces if roll}

                    # 3. Validate consecutive frames
                    validated_rolls = self.face_recognition.validate_consecutive_frames(
                        detected_rolls
                    )

                    # 4. Process validated faces
                    rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                    face_locations = face_recognition.face_locations(rgb_frame)

                    for (name, roll, confidence), location in zip(
                        recognized_faces, face_locations
                    ):
                        if roll in validated_rolls:
                            # Liveness check (optional for attendance, not for behaviour)
                            is_live = self.liveness_detector.validate_liveness(
                                frame, location
                            )

                            if is_live:
                                self.mark_attendance(name, roll, confidence)
                            else:
                                self.log_message("⚠ Liveness check failed")
                                # Note: Behaviour detection still works even if liveness fails

                    # 5. Draw boxes + names / Unknown
                    frame = self.face_recognition.draw_face_boxes(
                        frame, recognized_faces
                    )

                    # 5. Draw boxes + names / Unknown
                    frame = self.face_recognition.draw_face_boxes(
                        frame, recognized_faces
                    )

                    # ------------------------------------------------------
                    # BEHAVIOUR DETECTION (ADD-ONLY EXTENSION)
                    # Works in both Auto Mode and Manual Mode
                    # ------------------------------------------------------
                    if self.is_auto_mode or self.is_manual_mode:
                        # Create active rolls dict for sleeping detection
                        active_rolls = {
                            roll: name for name, roll, _ in recognized_faces if roll
                        }

                        # Create face locations dict for phone proximity
                        face_loc_dict = {}
                        for (name, roll, _), loc in zip(
                            recognized_faces, face_locations
                        ):
                            if roll:
                                face_loc_dict[roll] = loc

                        # Run enhanced behaviour detection
                        events = self.behaviour_detector.detect_behaviour(
                            frame, active_rolls, face_loc_dict
                        )

                        # Log behaviour events
                        for event in events:
                            self.log_behaviour_event(event)

                        # VISUALIZATION: Draw red boxes around detected phones
                        detected_phones = self.behaviour_detector.get_detected_phones()
                        for phone_data in detected_phones:
                            px1, py1, px2, py2 = phone_data["box"]
                            roll = phone_data["roll"]
                            name = phone_data["name"]

                            # Draw red rectangle around phone
                            cv2.rectangle(
                                frame,
                                (int(px1), int(py1)),
                                (int(px2), int(py2)),
                                (0, 0, 255),  # Red color (BGR)
                                2,  # Thickness
                            )

                            # Add "MOBILE USAGE" label
                            label = "MOBILE USAGE"
                            label_y = int(py1) - 10 if int(py1) > 30 else int(py2) + 20
                            cv2.putText(
                                frame,
                                label,
                                (int(px1), label_y),
                                cv2.FONT_HERSHEY_SIMPLEX,
                                0.5,
                                (0, 0, 255),  # Red
                                2,
                            )

                    # 6. Display frame
                    self.display_frame(frame)

        except Exception as e:
            logger.error(f"Update loop error: {e}")

        finally:
            # Schedule next update
            self.root.after(100, self.update_loop)

    def display_frame(self, frame):
        """Display camera frame on canvas"""
        try:
            # Resize frame to match canvas size
            frame = cv2.resize(frame, (480, 360))

            # Convert to RGB
            frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)

            # Convert to PIL Image
            img = Image.fromarray(frame_rgb)

            # Convert to PhotoImage
            photo = ImageTk.PhotoImage(image=img)

            # Update canvas (clear text and show image)
            self.camera_canvas.config(image=photo, text="")
            self.camera_canvas.image = photo

        except Exception as e:
            logger.error(f"Error displaying frame: {e}")

    def generate_and_send_reports(self, mode):
        """Generate and send reports to Telegram"""
        try:
            current_date = datetime.now().strftime("%Y-%m-%d")
            current_time = datetime.now().strftime("%H:%M:%S")
            period = self.current_period if self.current_period else 0

            # Pass behaviour data to report generator - COMPREHENSIVE FORMAT
            behaviour_data = [
                (
                    e["roll"],
                    e["name"],
                    e.get("period", period),
                    e["behaviour"],
                    e.get("method", "N/A"),
                    e.get("confidence", "N/A"),
                    e["time"],
                    e.get("duration", "—"),
                    e.get("frames", "—"),
                    e.get("remarks", "—"),
                )
                for e in self.behaviour_events
                if mode == "manual"
                or e.get("period") == period  # Filter by period if auto
            ]

            # DEBUG: Log behaviour data
            logger.info(f"DEBUG: Total behaviour_events: {len(self.behaviour_events)}")
            logger.info(
                f"DEBUG: Filtered behaviour_data for report: {len(behaviour_data)}"
            )
            if behaviour_data:
                logger.info(f"DEBUG: First behaviour item: {behaviour_data[0]}")
            self.log_message(f"Behaviour events to report: {len(behaviour_data)}")

            # NOTE: Reports module needs update to accept behaviour_data
            self.report_generator.generate_both_reports_with_behaviour(
                self.attendance_records, current_date, period, behaviour_data, mode
            )

            if mode == "manual":
                messagebox.showinfo(
                    "Reports Generated",
                    "Attendance and Behaviour reports generated successfully.",
                )

            # Get all students from database
            conn = sqlite3.connect("database/attendance.db")
            cursor = conn.cursor()
            cursor.execute("SELECT roll, name FROM students ORDER BY roll")
            all_students = cursor.fetchall()

            # Get attendance records for this session from DATABASE (not memory)
            cursor.execute(
                """
                SELECT name, roll, date, period, time, status 
                FROM attendance 
                WHERE date = ? AND period = ?
                ORDER BY roll
            """,
                (current_date, period),
            )
            present_records = cursor.fetchall()
            conn.close()

            if len(all_students) == 0:
                self.log_message("No students in database to generate report")
                return

            # Create complete attendance records (present + absent)
            present_rolls = set(
                record[1] for record in present_records
            )  # record[1] is roll
            complete_records = []

            for roll, name in all_students:
                # Check if student was marked present in database
                if roll in present_rolls:
                    # Find the present record from database
                    for record in present_records:
                        if (
                            record[1] == roll
                        ):  # record format: (name, roll, date, period, time, status)
                            complete_records.append(record)
                            break
                else:
                    # Mark as absent
                    complete_records.append(
                        (name, roll, current_date, period, current_time, "Absent")
                    )

            self.log_message(
                f"Generating report with {len(present_rolls)} present, {len(all_students) - len(present_rolls)} absent"
            )

            # Prepare behaviour data - COMPREHENSIVE FORMAT
            behaviour_data = [
                (
                    e["roll"],
                    e["name"],
                    e.get("period", period),
                    e["behaviour"],
                    e.get("method", "N/A"),
                    e.get("confidence", "N/A"),
                    e["time"],
                    e.get("duration", "—"),
                    e.get("frames", "—"),
                    e.get("remarks", "—"),
                )
                for e in self.behaviour_events
                if mode == "manual" or e.get("period") == period
            ]

            # DEBUG: Log behaviour data
            logger.info(f"DEBUG: Total behaviour_events: {len(self.behaviour_events)}")
            logger.info(f"DEBUG: Filtered behaviour_data: {len(behaviour_data)}")
            self.log_message(f"Behaviour events in report: {len(behaviour_data)}")

            # Generate reports with complete data INCLUDING BEHAVIOUR
            excel_path, pdf_path = (
                self.report_generator.generate_both_reports_with_behaviour(
                    complete_records, current_date, period, behaviour_data, mode
                )
            )

            if excel_path and pdf_path:
                self.log_message("Reports generated successfully")

                # Send to Telegram
                if self.telegram.send_reports(excel_path, pdf_path, mode):
                    self.log_message("✓ Reports sent to Telegram")
                else:
                    self.log_message("⚠ Failed to send reports to Telegram")
            else:
                self.log_message("✗ Failed to generate reports")

        except Exception as e:
            logger.error(f"Error generating reports: {e}")
            self.log_message(f"✗ Error: {e}")

    def export_excel(self):
        """Export Excel report"""
        if not self.admin.is_authenticated:
            messagebox.showwarning(
                "Authentication Required", "Please login as admin first"
            )
            return

        # Get complete attendance data (present + absent)
        current_date = datetime.now().strftime("%Y-%m-%d")
        current_time = datetime.now().strftime("%H:%M:%S")
        period = self.current_period if self.current_period else 0
        mode = "auto" if self.is_auto_mode else "manual"

        # Get all students
        conn = sqlite3.connect("database/attendance.db")
        cursor = conn.cursor()
        cursor.execute("SELECT roll, name FROM students ORDER BY roll")
        all_students = cursor.fetchall()
        conn.close()

        if len(all_students) == 0:
            messagebox.showinfo("No Data", "No students in database")
            return

        # Create complete records
        present_rolls = set(record[1] for record in self.attendance_records)
        complete_records = []
        for roll, name in all_students:
            if roll in present_rolls:
                for record in self.attendance_records:
                    if record[1] == roll:
                        complete_records.append(record)
                        break
            else:
                complete_records.append(
                    (name, roll, current_date, period, current_time, "Absent")
                )

        excel_path = self.report_generator.generate_excel(
            complete_records, current_date, period, mode
        )

        if excel_path:
            messagebox.showinfo("Success", f"Excel report saved:\n{excel_path}")
            self.log_message(f"Excel exported: {excel_path}")
        else:
            messagebox.showerror("Error", "Failed to generate Excel report")

    def export_pdf(self):
        """Export PDF report"""
        if not self.admin.is_authenticated:
            messagebox.showwarning(
                "Authentication Required", "Please login as admin first"
            )
            return

        # Get complete attendance data (present + absent)
        current_date = datetime.now().strftime("%Y-%m-%d")
        current_time = datetime.now().strftime("%H:%M:%S")
        period = self.current_period if self.current_period else 0
        mode = "auto" if self.is_auto_mode else "manual"

        # Get all students
        conn = sqlite3.connect("database/attendance.db")
        cursor = conn.cursor()
        cursor.execute("SELECT roll, name FROM students ORDER BY roll")
        all_students = cursor.fetchall()
        conn.close()

        if len(all_students) == 0:
            messagebox.showinfo("No Data", "No students in database")
            return

        # Create complete records
        present_rolls = set(record[1] for record in self.attendance_records)
        complete_records = []
        for roll, name in all_students:
            if roll in present_rolls:
                for record in self.attendance_records:
                    if record[1] == roll:
                        complete_records.append(record)
                        break
            else:
                complete_records.append(
                    (name, roll, current_date, period, current_time, "Absent")
                )

        pdf_path = self.report_generator.generate_pdf(
            complete_records, current_date, period, mode
        )

        if pdf_path:
            messagebox.showinfo("Success", f"PDF report saved:\n{pdf_path}")
            self.log_message(f"PDF exported: {pdf_path}")
        else:
            messagebox.showerror("Error", "Failed to generate PDF report")

    def view_analytics(self):
        """View analytics dashboard with advanced graphs"""
        analytics_window = tk.Toplevel(self.root)
        analytics_window.title("Advanced Attendance Analytics")
        analytics_window.geometry("900x650")
        analytics_window.configure(bg="#f8f9fa")

        # Title
        title_label = tk.Label(
            analytics_window,
            text="ATTENDANCE ANALYTICS OVERVIEW",
            font=("Arial", 16, "bold"),
            bg="#343a40",
            fg="white",
            pady=10,
        )
        title_label.pack(fill=tk.X)

        # Main Scrollable Frame
        main_canvas = tk.Canvas(analytics_window, bg="#f8f9fa")
        scrollbar = ttk.Scrollbar(
            analytics_window, orient="vertical", command=main_canvas.yview
        )
        scrollable_frame = tk.Frame(main_canvas, bg="#f8f9fa")

        scrollable_frame.bind(
            "<Configure>",
            lambda e: main_canvas.configure(scrollregion=main_canvas.bbox("all")),
        )

        main_canvas.create_window((0, 0), window=scrollable_frame, anchor="nw")
        main_canvas.configure(yscrollcommand=scrollbar.set)

        main_canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        # Summary Frame (Numerical Data)
        summary = self.analytics.get_class_summary()

        info_frame = tk.Frame(
            scrollable_frame, bg="white", relief=tk.RIDGE, borderwidth=1
        )
        info_frame.pack(fill=tk.X, padx=20, pady=20)

        stats_text = (
            f"Date: {summary['date']}   |   "
            f"Total Students: {summary['total_students']}   |   "
            f"Attendance Rate: {summary['attendance_rate']}%"
        )
        tk.Label(
            info_frame, text=stats_text, font=("Arial", 11, "bold"), bg="white", pady=10
        ).pack()

        # Graphs Frame
        graphs_frame = tk.Frame(scrollable_frame, bg="#f8f9fa")
        graphs_frame.pack(fill=tk.BOTH, expand=True, padx=10)

        # 1. PIE CHART (Attendance Distribution)
        fig1, ax1 = plt.subplots(figsize=(5, 4))
        labels = ["Present", "Late Entry", "Absent"]
        sizes = [summary["present"], summary["late"], summary["absent"]]
        colors = ["#28a745", "#ffc107", "#dc3545"]

        # Filter out zero values to avoid empty slices in pie chart
        plot_labels = [l for l, s in zip(labels, sizes) if s > 0]
        plot_sizes = [s for s in sizes if s > 0]
        plot_colors = [c for c, s in zip(colors, sizes) if s > 0]

        if plot_sizes:
            ax1.pie(
                plot_sizes,
                labels=plot_labels,
                autopct="%1.1f%%",
                startangle=140,
                colors=plot_colors,
            )
            ax1.set_title("Today's Attendance Distribution")
        else:
            ax1.text(0.5, 0.5, "No Data Available", ha="center", va="center")

        canvas1 = FigureCanvasTkAgg(fig1, master=graphs_frame)
        canvas1.draw()
        canvas1.get_tk_widget().pack(side=tk.LEFT, padx=10, pady=10, expand=True)

        # 2. BAR CHART (Comparison)
        fig2, ax2 = plt.subplots(figsize=(5, 4))
        ax2.bar(labels, sizes, color=colors)
        ax2.set_ylabel("Number of Students")
        ax2.set_title("Attendance Category Breakdown")

        # Add labels on top of bars
        for i, v in enumerate(sizes):
            ax2.text(i, v + 0.1, str(v), ha="center", fontweight="bold")

        canvas2 = FigureCanvasTkAgg(fig2, master=graphs_frame)
        canvas2.draw()
        canvas2.get_tk_widget().pack(side=tk.LEFT, padx=10, pady=10, expand=True)

        # Period-wise Analysis (Line Graph)
        period_data = self.analytics.get_period_wise_attendance()
        if period_data:
            period_frame = tk.Frame(
                scrollable_frame, bg="white", relief=tk.RIDGE, borderwidth=1
            )
            period_frame.pack(fill=tk.X, padx=20, pady=20)

            fig3, ax3 = plt.subplots(figsize=(10, 3))
            periods = sorted(period_data.keys())
            counts = [period_data[p] for p in periods]

            ax3.plot(
                periods, counts, marker="o", linestyle="-", color="#007bff", linewidth=2
            )
            ax3.set_xticks(periods)
            ax3.set_xlabel("Period Number")
            ax3.set_ylabel("Students Present")
            ax3.set_title("Attendance Trend Across Periods")
            ax3.grid(True, linestyle="--", alpha=0.7)

            canvas3 = FigureCanvasTkAgg(fig3, master=period_frame)
            canvas3.draw()
            canvas3.get_tk_widget().pack(padx=10, pady=10, fill=tk.BOTH, expand=True)

    def admin_login(self):
        """Admin login dialog"""
        if self.admin.is_authenticated:
            # Show admin panel
            self.show_admin_panel()
        else:
            password = simpledialog.askstring(
                "Admin Login", "Enter admin password:", show="*"
            )

            if password:
                if self.admin.authenticate(password):
                    messagebox.showinfo("Success", "Admin authenticated successfully")
                    self.log_message("Admin logged in")
                    self.show_admin_panel()
                else:
                    messagebox.showerror("Error", "Invalid password")

    def show_admin_panel(self):
        """Show admin management panel"""
        admin_window = tk.Toplevel(self.root)
        admin_window.title("Admin Panel")
        admin_window.geometry("500x400")

        title = tk.Label(
            admin_window, text="Student Management", font=("Arial", 14, "bold")
        )
        title.pack(pady=10)

        # Add student button
        btn_add = tk.Button(
            admin_window,
            text="Add New Student",
            font=("Arial", 11, "bold"),
            bg="#70AD47",
            fg="white",
            command=self.add_student_dialog,
            width=20,
            height=2,
        )
        btn_add.pack(pady=10)

        # List students
        list_label = tk.Label(
            admin_window, text="Registered Students:", font=("Arial", 11, "bold")
        )
        list_label.pack(pady=10)

        # Create listbox
        listbox_frame = tk.Frame(admin_window)
        listbox_frame.pack(fill=tk.BOTH, expand=True, padx=20, pady=10)

        scrollbar = tk.Scrollbar(listbox_frame)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        student_listbox = tk.Listbox(
            listbox_frame, yscrollcommand=scrollbar.set, font=("Arial", 10)
        )
        student_listbox.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.config(command=student_listbox.yview)

        # Populate listbox
        students = self.admin.list_students()
        for roll, name in students:
            student_listbox.insert(tk.END, f"{roll} - {name}")

    def add_student_dialog(self):
        """Dialog to add new student"""
        add_window = tk.Toplevel(self.root)
        add_window.title("Add Student")
        add_window.geometry("400x300")

        # Name field
        tk.Label(add_window, text="Name:", font=("Arial", 11)).pack(pady=5)
        name_entry = tk.Entry(add_window, font=("Arial", 11), width=30)
        name_entry.pack(pady=5)

        # Roll field
        tk.Label(add_window, text="Roll Number:", font=("Arial", 11)).pack(pady=5)
        roll_entry = tk.Entry(add_window, font=("Arial", 11), width=30)
        roll_entry.pack(pady=5)

        # Capture face button
        self.captured_face = None
        capture_status = tk.Label(add_window, text="", font=("Arial", 10), fg="blue")
        capture_status.pack()

        def capture_face():
            capture_status.config(text="Opening camera...", fg="blue")
            add_window.update()  # Force UI update

            if self.camera_manager.initialize():
                # Capture multiple frames and use the best one
                frames = []
                for i in range(5):  # Capture 5 frames quickly
                    frame = self.camera_manager.read_frame()
                    if frame is not None:
                        frames.append(frame)
                    add_window.update()  # Keep UI responsive

                self.camera_manager.release()

                if frames:
                    self.captured_face = frames[-1]  # Use last frame (most stable)
                    capture_status.config(
                        text="✓ Face captured successfully!", fg="green"
                    )
                    messagebox.showinfo("Success", "Face captured successfully")
                else:
                    capture_status.config(text="✗ Failed to capture", fg="red")
                    messagebox.showerror("Error", "Failed to capture face")
            else:
                capture_status.config(text="✗ Camera error", fg="red")
                messagebox.showerror("Error", "Failed to open camera")

        btn_capture = tk.Button(
            add_window,
            text="Capture Face",
            font=("Arial", 11, "bold"),
            bg="#4472C4",
            fg="white",
            command=capture_face,
            width=15,
        )
        btn_capture.pack(pady=10)

        # Save button
        def save_student():
            name = name_entry.get().strip()
            roll = roll_entry.get().strip()

            if not name or not roll:
                messagebox.showwarning(
                    "Validation", "Please enter name and roll number"
                )
                return

            # Check if image already exists in known_faces folder
            existing_image_path = f"faces/known_faces/{roll}.jpg"
            image_exists = os.path.exists(existing_image_path)

            # If no captured face and no existing image, require capture
            if self.captured_face is None and not image_exists:
                messagebox.showwarning(
                    "Validation",
                    "Please capture face first OR place image in faces/known_faces/{roll}.jpg",
                )
                return

            # Show saving status
            capture_status.config(text="Saving student...", fg="blue")
            add_window.update()

            try:
                # Save face image only if newly captured
                if self.captured_face is not None:
                    os.makedirs("faces/known_faces", exist_ok=True)
                    face_path = f"faces/known_faces/{roll}.jpg"
                    cv2.imwrite(face_path, self.captured_face)
                    self.log_message(f"Face image saved: {face_path}")
                elif image_exists:
                    self.log_message(
                        f"Using existing face image: {existing_image_path}"
                    )

                # Add to database
                if self.admin.add_student(name, roll):
                    capture_status.config(
                        text="✓ Student saved successfully!", fg="green"
                    )
                    self.log_message(f"Student added to database: {name} ({roll})")

                    # Reload faces
                    self.load_faces()
                    self.log_message("Face database reloaded")

                    messagebox.showinfo(
                        "Success",
                        f"Student added successfully!\n\nName: {name}\nRoll: {roll}\nFace: {'Captured' if self.captured_face else 'Existing image used'}",
                    )
                    add_window.destroy()
                else:
                    capture_status.config(text="✗ Student already exists", fg="red")
                    messagebox.showerror(
                        "Error", f"Student with roll number {roll} already exists!"
                    )
            except Exception as e:
                capture_status.config(text=f"✗ Error: {str(e)}", fg="red")
                messagebox.showerror("Error", f"Failed to save student: {e}")
                self.log_message(f"Error saving student: {e}")

        btn_save = tk.Button(
            add_window,
            text="Save Student",
            font=("Arial", 11, "bold"),
            bg="#70AD47",
            fg="white",
            command=save_student,
            width=15,
        )
        btn_save.pack(pady=10)

    def exit_app(self):
        """Exit application"""
        if messagebox.askyesno("Exit", "Are you sure you want to exit?"):
            self.camera_manager.release()
            self.root.destroy()
            logger.info("Application closed")


def main():
    """Main entry point"""
    try:
        # Create directories
        os.makedirs("database", exist_ok=True)
        os.makedirs("attendance/daily_records", exist_ok=True)
        os.makedirs("attendance/excel_reports", exist_ok=True)
        os.makedirs("attendance/pdf_reports", exist_ok=True)
        os.makedirs("faces/known_faces", exist_ok=True)
        os.makedirs("assets", exist_ok=True)

        # Create root window
        root = tk.Tk()

        # Create application
        app = SmartAttendanceSystem(root)

        # Run main loop
        root.mainloop()

    except Exception as e:
        logger.error(f"Application error: {e}")
        messagebox.showerror("Fatal Error", f"Application failed to start:\n{e}")


if __name__ == "__main__":
    main()
