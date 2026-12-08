"""
Analytics Module
Handles attendance analytics and statistics
"""

import sqlite3
import logging
from datetime import datetime, timedelta
from collections import defaultdict

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class Analytics:
    """Generate attendance analytics and statistics"""

    def __init__(self, db_path="database/attendance.db"):
        self.db_path = db_path

    def get_connection(self):
        """Get database connection"""
        return sqlite3.connect(self.db_path)

    def get_student_attendance_percentage(self, roll, start_date=None, end_date=None):
        """
        Calculate attendance percentage for a student
        Returns: float (percentage)
        """
        try:
            conn = self.get_connection()
            cursor = conn.cursor()

            # Build query (Present and Late Entry count as attending)
            query = """
                SELECT COUNT(*) as attend_count
                FROM attendance
                WHERE roll = ? AND (status = 'Present' OR status = 'Late Entry')
            """
            params = [roll]

            if start_date:
                query += " AND date >= ?"
                params.append(start_date)

            if end_date:
                query += " AND date <= ?"
                params.append(end_date)

            cursor.execute(query, params)
            attend_count = cursor.fetchone()[0]

            # Get total periods
            query_total = """
                SELECT COUNT(DISTINCT date || '-' || period) as total_periods
                FROM attendance
                WHERE date >= COALESCE(?, date) AND date <= COALESCE(?, date)
            """
            cursor.execute(
                query_total, [start_date or "1900-01-01", end_date or "2100-12-31"]
            )
            total_periods = cursor.fetchone()[0]

            conn.close()

            if total_periods == 0:
                return 0.0

            percentage = (attend_count / total_periods) * 100
            return round(percentage, 2)

        except Exception as e:
            logger.error(f"Error calculating attendance percentage: {e}")
            return 0.0

    def get_class_summary(self, date=None):
        """
        Get class summary for a specific date
        Returns: dict with present/late/absent counts
        """
        try:
            if date is None:
                date = datetime.now().strftime("%Y-%m-%d")

            conn = self.get_connection()
            cursor = conn.cursor()

            # Get present count
            cursor.execute(
                """
                SELECT COUNT(DISTINCT roll) 
                FROM attendance 
                WHERE date = ? AND status = 'Present'
            """,
                (date,),
            )
            present_count = cursor.fetchone()[0]

            # Get late count
            cursor.execute(
                """
                SELECT COUNT(DISTINCT roll) 
                FROM attendance 
                WHERE date = ? AND status = 'Late Entry'
            """,
                (date,),
            )
            late_count = cursor.fetchone()[0]

            # Get total students
            cursor.execute("SELECT COUNT(*) FROM students")
            total_students = cursor.fetchone()[0]

            conn.close()

            attending_count = present_count + late_count
            absent_count = total_students - attending_count

            return {
                "date": date,
                "total_students": total_students,
                "present": present_count,
                "late": late_count,
                "absent": absent_count,
                "attendance_rate": (
                    round((attending_count / total_students * 100), 2)
                    if total_students > 0
                    else 0
                ),
            }

        except Exception as e:
            logger.error(f"Error getting class summary: {e}")
            return {
                "date": date,
                "total_students": 0,
                "present": 0,
                "late": 0,
                "absent": 0,
                "attendance_rate": 0,
            }

    def get_attendance_breakdown(self, date=None):
        """Get breakdown for bar chart"""
        summary = self.get_class_summary(date)
        return {
            "Present": summary["present"],
            "Late Entry": summary["late"],
            "Absent": summary["absent"],
        }

    def get_monthly_summary(self, month=None, year=None):
        """
        Get monthly attendance summary
        Returns: list of daily summaries
        """
        try:
            if month is None:
                month = datetime.now().month
            if year is None:
                year = datetime.now().year

            conn = self.get_connection()
            cursor = conn.cursor()

            # Get all dates in month
            start_date = f"{year}-{month:02d}-01"
            if month == 12:
                end_date = f"{year + 1}-01-01"
            else:
                end_date = f"{year}-{month + 1:02d}-01"

            cursor.execute(
                """
                SELECT date, COUNT(DISTINCT roll) as present_count
                FROM attendance
                WHERE date >= ? AND date < ? AND status = 'Present'
                GROUP BY date
                ORDER BY date
            """,
                (start_date, end_date),
            )

            results = cursor.fetchall()
            conn.close()

            summary = []
            for date, present_count in results:
                summary.append({"date": date, "present": present_count})

            return summary

        except Exception as e:
            logger.error(f"Error getting monthly summary: {e}")
            return []

    def get_most_absent_students(self, limit=10, start_date=None, end_date=None):
        """
        Get students with lowest attendance
        Returns: list of tuples (roll, name, attendance_percentage)
        """
        try:
            conn = self.get_connection()
            cursor = conn.cursor()

            # Get all students
            cursor.execute("SELECT roll, name FROM students")
            students = cursor.fetchall()

            # Calculate attendance for each
            student_stats = []

            for roll, name in students:
                percentage = self.get_student_attendance_percentage(
                    roll, start_date, end_date
                )
                student_stats.append((roll, name, percentage))

            conn.close()

            # Sort by percentage (ascending)
            student_stats.sort(key=lambda x: x[2])

            return student_stats[:limit]

        except Exception as e:
            logger.error(f"Error getting most absent students: {e}")
            return []

    def get_period_wise_attendance(self, date=None):
        """
        Get attendance breakdown by period
        Returns: dict {period: present_count}
        """
        try:
            if date is None:
                date = datetime.now().strftime("%Y-%m-%d")

            conn = self.get_connection()
            cursor = conn.cursor()

            cursor.execute(
                """
                SELECT period, COUNT(DISTINCT roll) as present_count
                FROM attendance
                WHERE date = ? AND status = 'Present'
                GROUP BY period
                ORDER BY period
            """,
                (date,),
            )

            results = cursor.fetchall()
            conn.close()

            period_data = {}
            for period, count in results:
                period_data[period] = count

            return period_data

        except Exception as e:
            logger.error(f"Error getting period-wise attendance: {e}")
            return {}

    def get_student_history(self, roll, limit=30):
        """
        Get recent attendance history for a student
        Returns: list of tuples (date, period, status)
        """
        try:
            conn = self.get_connection()
            cursor = conn.cursor()

            cursor.execute(
                """
                SELECT date, period, status, time
                FROM attendance
                WHERE roll = ?
                ORDER BY date DESC, period DESC
                LIMIT ?
            """,
                (roll, limit),
            )

            results = cursor.fetchall()
            conn.close()

            return results

        except Exception as e:
            logger.error(f"Error getting student history: {e}")
            return []
