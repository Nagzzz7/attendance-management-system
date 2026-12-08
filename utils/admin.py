"""
Admin Module
Handles authentication and student management
"""

import sqlite3
import os
import logging
import hashlib

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class AdminManager:
    """Admin authentication and student management"""

    def __init__(self, db_path="database/attendance.db", default_password="3"):
        self.db_path = db_path
        self.default_password = default_password
        self.is_authenticated = False

    def authenticate(self, password):
        """
        Authenticate admin user
        Returns: bool
        """
        if password == self.default_password:
            self.is_authenticated = True
            logger.info("Admin authenticated successfully")
            return True
        else:
            logger.warning("Admin authentication failed")
            return False

    def logout(self):
        """Logout admin"""
        self.is_authenticated = False
        logger.info("Admin logged out")

    def get_connection(self):
        """Get database connection"""
        return sqlite3.connect(self.db_path)

    def add_student(self, name, roll, face_image_path=None):
        """
        Add new student to database
        Returns: bool (success)
        """
        try:
            conn = self.get_connection()
            cursor = conn.cursor()

            # Check if roll already exists
            cursor.execute("SELECT roll FROM students WHERE roll = ?", (roll,))
            if cursor.fetchone():
                logger.warning(f"Student with roll {roll} already exists")
                conn.close()
                return False

            # Insert student
            cursor.execute(
                """
                INSERT INTO students (name, roll, created_at)
                VALUES (?, ?, ?)
            """,
                (name, roll, sqlite3.datetime.datetime.now()),
            )

            conn.commit()
            conn.close()

            logger.info(f"Student added: {name} ({roll})")
            return True

        except Exception as e:
            logger.error(f"Error adding student: {e}")
            return False

    def delete_student(self, roll):
        """
        Delete student from database and remove face image
        Returns: bool (success)
        """
        try:
            conn = self.get_connection()
            cursor = conn.cursor()

            # Check if student exists
            cursor.execute("SELECT name FROM students WHERE roll = ?", (roll,))
            result = cursor.fetchone()

            if not result:
                logger.warning(f"Student with roll {roll} not found")
                conn.close()
                return False

            # Delete from database
            cursor.execute("DELETE FROM students WHERE roll = ?", (roll,))
            cursor.execute("DELETE FROM attendance WHERE roll = ?", (roll,))

            conn.commit()
            conn.close()

            # Delete face image
            face_path = f"faces/known_faces/{roll}.jpg"
            if os.path.exists(face_path):
                os.remove(face_path)
                logger.info(f"Face image deleted: {face_path}")

            logger.info(f"Student deleted: {result[0]} ({roll})")
            return True

        except Exception as e:
            logger.error(f"Error deleting student: {e}")
            return False

    def update_student(self, roll, name=None):
        """
        Update student information
        Returns: bool (success)
        """
        try:
            conn = self.get_connection()
            cursor = conn.cursor()

            # Check if student exists
            cursor.execute("SELECT * FROM students WHERE roll = ?", (roll,))
            if not cursor.fetchone():
                logger.warning(f"Student with roll {roll} not found")
                conn.close()
                return False

            # Update name if provided
            if name:
                cursor.execute(
                    "UPDATE students SET name = ? WHERE roll = ?", (name, roll)
                )

            conn.commit()
            conn.close()

            logger.info(f"Student updated: {roll}")
            return True

        except Exception as e:
            logger.error(f"Error updating student: {e}")
            return False

    def list_students(self):
        """
        Get list of all students
        Returns: list of tuples (roll, name)
        """
        try:
            conn = self.get_connection()
            cursor = conn.cursor()

            cursor.execute("SELECT roll, name FROM students ORDER BY roll")
            students = cursor.fetchall()

            conn.close()

            return students

        except Exception as e:
            logger.error(f"Error listing students: {e}")
            return []

    def get_student_info(self, roll):
        """
        Get student information
        Returns: dict or None
        """
        try:
            conn = self.get_connection()
            cursor = conn.cursor()

            cursor.execute(
                "SELECT roll, name, created_at FROM students WHERE roll = ?", (roll,)
            )
            result = cursor.fetchone()

            conn.close()

            if result:
                return {"roll": result[0], "name": result[1], "created_at": result[2]}

            return None

        except Exception as e:
            logger.error(f"Error getting student info: {e}")
            return None

    def get_total_students(self):
        """
        Get total number of students
        Returns: int
        """
        try:
            conn = self.get_connection()
            cursor = conn.cursor()

            cursor.execute("SELECT COUNT(*) FROM students")
            count = cursor.fetchone()[0]

            conn.close()

            return count

        except Exception as e:
            logger.error(f"Error getting total students: {e}")
            return 0
