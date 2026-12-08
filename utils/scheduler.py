"""
Scheduler Module
Handles period-based timing, attendance windows, and break detection
"""

from datetime import datetime, time
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class Scheduler:
    """Manages college timetable and attendance windows"""

    # Period timings (start_time, end_time)
    PERIODS = {
        1: (time(8, 30), time(9, 20)),
        2: (time(9, 20), time(10, 10)),
        3: (time(10, 25), time(11, 15)),
        4: (time(11, 15), time(12, 5)),
        5: (time(12, 45), time(13, 35)),
        6: (time(13, 35), time(14, 25)),
        7: (time(14, 25), time(15, 15)),
    }

    # Break timings
    TEA_BREAK = (time(10, 10), time(10, 25))
    LUNCH_BREAK = (time(12, 5), time(12, 45))

    # Attendance window duration (minutes)
    ATTENDANCE_WINDOW_MINUTES = 30
    PRESENT_WINDOW_MINUTES = 15
    LATE_WINDOW_MINUTES = 15

    def __init__(self):
        pass

    def get_current_period(self):
        """
        Get current period number (1-7) or None if outside period hours
        Returns: int or None
        """
        current_time = datetime.now().time()

        for period_num, (start, end) in self.PERIODS.items():
            if start <= current_time < end:
                return period_num

        return None

    def get_elapsed_minutes(self):
        """Get minutes elapsed since current period started"""
        period = self.get_current_period()
        if period is None:
            return -1

        start_time = self.PERIODS[period][0]
        now = datetime.now()
        start_datetime = datetime.combine(now.date(), start_time)

        elapsed = (now - start_datetime).total_seconds() / 60
        return elapsed

    def get_attendance_status(self):
        """
        Get attendance status based on elapsed time
        Returns: str ("Present", "Late Entry", "Absent")
        """
        elapsed = self.get_elapsed_minutes()

        if elapsed < 0:
            return "Absent"
        elif elapsed <= self.PRESENT_WINDOW_MINUTES:
            return "Present"
        elif elapsed <= (self.PRESENT_WINDOW_MINUTES + self.LATE_WINDOW_MINUTES):
            return "Late Entry"
        else:
            return "Absent"

    def is_attendance_window(self):
        """
        Check if current time is within attendance window (first 30 minutes of period)
        Returns: bool
        """
        elapsed = self.get_elapsed_minutes()
        return 0 <= elapsed < self.ATTENDANCE_WINDOW_MINUTES

    def is_break_time(self):
        """
        Check if current time is during a break
        Returns: bool
        """
        current_time = datetime.now().time()

        # Check tea break
        if self.TEA_BREAK[0] <= current_time < self.TEA_BREAK[1]:
            return True

        # Check lunch break
        if self.LUNCH_BREAK[0] <= current_time < self.LUNCH_BREAK[1]:
            return True

        return False

    def should_camera_run(self):
        """
        Determine if camera should be running
        Returns: bool (False during breaks, True during attendance windows)
        """
        if self.is_break_time():
            return False

        return self.is_attendance_window()

    def get_next_period_time(self):
        """
        Get the start time of the next period
        Returns: datetime or None
        """
        current_time = datetime.now().time()

        for period_num in sorted(self.PERIODS.keys()):
            start_time = self.PERIODS[period_num][0]
            if current_time < start_time:
                return datetime.combine(datetime.today(), start_time)

        return None

    def get_period_name(self, period_num):
        """
        Get formatted period name
        Returns: str
        """
        if period_num is None:
            return "No Period"

        if 1 <= period_num <= 7:
            start, end = self.PERIODS[period_num]
            return f"Period {period_num} ({start.strftime('%H:%M')}-{end.strftime('%H:%M')})"

        return "Invalid Period"

    def get_current_status(self):
        """
        Get current schedule status
        Returns: dict with status information
        """
        current_period = self.get_current_period()
        is_window = self.is_attendance_window()
        is_break = self.is_break_time()

        status = {
            "period": current_period,
            "period_name": self.get_period_name(current_period),
            "is_attendance_window": is_window,
            "is_break": is_break,
            "should_run_camera": self.should_camera_run(),
        }

        return status
