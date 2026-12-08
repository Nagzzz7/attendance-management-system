"""
Reports Generation Module
Handles Excel and PDF report creation
"""

import os
import logging
from datetime import datetime
from openpyxl import Workbook
from openpyxl.styles import Font, Alignment, PatternFill
from reportlab.lib.pagesizes import letter, A4
from reportlab.lib import colors
from reportlab.lib.units import inch
from reportlab.platypus import (
    SimpleDocTemplate,
    Table,
    TableStyle,
    Paragraph,
    Spacer,
    PageBreak,
)
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_LEFT

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class ReportGenerator:
    """Generate Excel and PDF attendance reports"""

    def __init__(
        self, excel_dir="attendance/excel_reports", pdf_dir="attendance/pdf_reports"
    ):
        self.excel_dir = excel_dir
        self.pdf_dir = pdf_dir

        # Create directories if they don't exist
        os.makedirs(self.excel_dir, exist_ok=True)
        os.makedirs(self.pdf_dir, exist_ok=True)

    def generate_excel(
        self, attendance_data, date, period, mode="auto", behaviour_data=None
    ):
        """
        Generate Excel report
        attendance_data: list of tuples (name, roll, date, period, time, status)
        behaviour_data: list of tuples (roll, name, period, time, behaviour)
        Returns: file path
        """
        try:
            # Create workbook
            wb = Workbook()
            ws = wb.active
            ws.title = "Attendance"

            # Add title
            ws.merge_cells("A1:F1")
            title_cell = ws["A1"]
            title_cell.value = f"SMART ATTENDANCE SYSTEM - Team aegisAI"
            title_cell.font = Font(size=14, bold=True)
            title_cell.alignment = Alignment(horizontal="center", vertical="center")
            title_cell.fill = PatternFill(
                start_color="4472C4", end_color="4472C4", fill_type="solid"
            )
            title_cell.font = Font(size=14, bold=True, color="FFFFFF")

            # Add subtitle
            ws.merge_cells("A2:F2")
            subtitle_cell = ws["A2"]
            # Display "Manual" for manual mode, period number for auto mode
            period_display = (
                "Manual" if mode.lower() == "manual" else f"Period {period}"
            )
            subtitle_cell.value = (
                f"Date: {date} | {period_display} | Mode: {mode.upper()}"
            )
            subtitle_cell.font = Font(size=11)
            subtitle_cell.alignment = Alignment(horizontal="center")

            # Add headers
            headers = ["Name", "Roll Number", "Date", "Period", "Time", "Status"]
            ws.append([])  # Empty row
            ws.append(headers)

            # Style headers
            header_row = ws[4]
            for cell in header_row:
                cell.font = Font(bold=True, color="FFFFFF")
                cell.fill = PatternFill(
                    start_color="70AD47", end_color="70AD47", fill_type="solid"
                )
                cell.alignment = Alignment(horizontal="center", vertical="center")

            # Add data (replace period timestamp with "Manual" for manual mode)
            if attendance_data:
                for record in attendance_data:
                    # record format: (name, roll, date, period, time, status)
                    name, roll, rec_date, rec_period, time, status = record
                    # Display "Manual" instead of timestamp for manual mode
                    period_display = (
                        "Manual" if mode.lower() == "manual" else rec_period
                    )
                    ws.append((name, roll, rec_date, period_display, time, status))
            else:
                ws.append(["No records found", "", "", "", "", ""])

            # Auto-adjust column widths
            from openpyxl.utils import get_column_letter

            for col_num in range(1, 7):  # Columns A-F (1-6)
                max_length = 0
                column_letter = get_column_letter(col_num)

                for row in ws.iter_rows(min_col=col_num, max_col=col_num):
                    for cell in row:
                        try:
                            if cell.value and not isinstance(
                                cell, type(ws["A1"]).__bases__[0]
                            ):  # Skip merged cells
                                cell_length = len(str(cell.value))
                                if cell_length > max_length:
                                    max_length = cell_length
                        except:
                            pass

                adjusted_width = min(max_length + 2, 50) if max_length > 0 else 15
                ws.column_dimensions[column_letter].width = adjusted_width

            # ----------------------------------------------------------------
            # BEHAVIOUR SECTION (APPEND ONLY) - COMPREHENSIVE FORMAT
            # ----------------------------------------------------------------
            if behaviour_data:
                current_row = ws.max_row + 3

                # Title
                ws.merge_cells(f"A{current_row}:J{current_row}")
                b_title = ws[f"A{current_row}"]
                b_title.value = "CLASSROOM BEHAVIOUR MONITORING REPORT"
                b_title.font = Font(size=14, bold=True, color="FFFFFF")
                b_title.fill = PatternFill(
                    start_color="C00000", end_color="C00000", fill_type="solid"
                )
                b_title.alignment = Alignment(horizontal="center")

                current_row += 1

                # Headers - Comprehensive Format
                b_headers = [
                    "Roll No",
                    "Student Name",
                    "Period",
                    "Behaviour Type",
                    "Detection Method",
                    "Confidence",
                    "Start Time",
                    "Duration (s)",
                    "Frames",
                    "Remarks",
                ]
                for col_num, header in enumerate(b_headers, 1):
                    cell = ws.cell(row=current_row, column=col_num)
                    cell.value = header
                    cell.font = Font(bold=True, size=10)
                    cell.fill = PatternFill(
                        start_color="D9D9D9", end_color="D9D9D9", fill_type="solid"
                    )
                    cell.alignment = Alignment(horizontal="center", vertical="center")

                current_row += 1

                # Data - behaviour_data is list of tuples/dicts
                for item in behaviour_data:
                    # item: (roll, name, period, time, behaviour, method, confidence, duration, frames, remarks)
                    ws.append(item)
                    # Styling for new row
                    last_row = ws.max_row
                    for col in range(1, 11):
                        cell = ws.cell(row=last_row, column=col)
                        cell.alignment = Alignment(
                            horizontal="center", vertical="center"
                        )
                        cell.font = Font(size=9)

                # Academic Disclaimer
                current_row = ws.max_row + 2
                ws.merge_cells(f"A{current_row}:J{current_row}")
                disclaimer = ws[f"A{current_row}"]
                disclaimer.value = (
                    "Note: Behaviour detection is based on visual inference from live classroom video feeds. "
                    "Results may vary depending on camera angle, lighting, and occlusion. "
                    "This report is intended for academic monitoring and analytics purposes only."
                )
                disclaimer.font = Font(size=8, italic=True)
                disclaimer.alignment = Alignment(horizontal="left", wrap_text=True)
                ws.row_dimensions[current_row].height = 30

            # Generate filename
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = (
                f"attendance_{date.replace('-', '')}_{mode}_P{period}_{timestamp}.xlsx"
            )
            filepath = os.path.join(self.excel_dir, filename)

            # Save workbook
            wb.save(filepath)
            logger.info(f"Excel report generated: {filepath}")

            return filepath

        except Exception as e:
            logger.error(f"Error generating Excel report: {e}")
            return None

    def generate_pdf(
        self, attendance_data, date, period, mode="auto", behaviour_data=None
    ):
        """
        Generate PDF report
        attendance_data: list of tuples (name, roll, date, period, time, status)
        behaviour_data: list of tuples (roll, name, period, time, behaviour)
        Returns: file path
        """
        try:
            # Generate filename
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = (
                f"attendance_{date.replace('-', '')}_{mode}_P{period}_{timestamp}.pdf"
            )
            filepath = os.path.join(self.pdf_dir, filename)

            # Create PDF
            doc = SimpleDocTemplate(filepath, pagesize=A4)
            elements = []

            # Styles
            styles = getSampleStyleSheet()
            title_style = ParagraphStyle(
                "CustomTitle",
                parent=styles["Heading1"],
                fontSize=16,
                textColor=colors.HexColor("#4472C4"),
                spaceAfter=30,
                alignment=TA_CENTER,
            )

            # Add title
            title = Paragraph("SMART ATTENDANCE SYSTEM", title_style)
            elements.append(title)

            subtitle = Paragraph(f"Team aegisAI", styles["Normal"])
            subtitle.alignment = TA_CENTER
            elements.append(subtitle)
            elements.append(Spacer(1, 0.3 * inch))

            # Add info
            period_display = (
                "Manual" if mode.lower() == "manual" else f"Period {period}"
            )
            info_text = f"<b>Date:</b> {date} | <b>{period_display}</b> | <b>Mode:</b> {mode.upper()}"
            info = Paragraph(info_text, styles["Normal"])
            info.alignment = TA_CENTER
            elements.append(info)
            elements.append(Spacer(1, 0.3 * inch))

            # Create table data
            table_data = [["Name", "Roll Number", "Date", "Period", "Time", "Status"]]

            if attendance_data:
                for record in attendance_data:
                    # record format: (name, roll, date, period, time, status)
                    name, roll, rec_date, rec_period, time, status = record
                    # Display "Manual" instead of timestamp for manual mode
                    period_display = (
                        "Manual" if mode.lower() == "manual" else rec_period
                    )
                    table_data.append(
                        [name, roll, rec_date, period_display, time, status]
                    )
            else:
                table_data.append(["No records found", "", "", "", "", ""])

            # Create table
            table = Table(table_data, repeatRows=1)

            # Style table
            table.setStyle(
                TableStyle(
                    [
                        # Header
                        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#70AD47")),
                        ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                        ("FONTSIZE", (0, 0), (-1, 0), 10),
                        ("BOTTOMPADDING", (0, 0), (-1, 0), 12),
                        # Data
                        ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
                        ("FONTSIZE", (0, 1), (-1, -1), 9),
                        ("GRID", (0, 0), (-1, -1), 1, colors.black),
                        (
                            "ROWBACKGROUNDS",
                            (0, 1),
                            (-1, -1),
                            [colors.white, colors.HexColor("#F2F2F2")],
                        ),
                    ]
                )
            )

            elements.append(table)
            elements.append(Spacer(1, 0.3 * inch))

            # ----------------------------------------------------------------
            # BEHAVIOUR SECTION (APPEND ONLY) - COMPREHENSIVE FORMAT
            # ----------------------------------------------------------------
            if behaviour_data:
                elements.append(Spacer(1, 0.3 * inch))

                # Section Title
                b_title = Paragraph(
                    "CLASSROOM BEHAVIOUR MONITORING REPORT", styles["Heading2"]
                )
                elements.append(b_title)
                elements.append(Spacer(1, 0.15 * inch))

                # Table Data - Comprehensive Format
                b_table_data = [
                    [
                        "Roll",
                        "Name",
                        "Period",
                        "Behaviour",
                        "Method",
                        "Conf.",
                        "Time",
                        "Dur.(s)",
                        "Frames",
                        "Remarks",
                    ]
                ]

                if behaviour_data:
                    for item in behaviour_data:
                        # item: (roll, name, period, behaviour, method, confidence, time, duration, frames, remarks)
                        b_table_data.append(list(item))
                else:
                    b_table_data.append(
                        ["-", "-", "-", "-", "-", "-", "-", "-", "-", "No incidents"]
                    )

                # Create Table
                b_table = Table(
                    b_table_data,
                    repeatRows=1,
                    colWidths=[
                        0.5 * inch,
                        1 * inch,
                        0.6 * inch,
                        0.9 * inch,
                        0.9 * inch,
                        0.6 * inch,
                        0.7 * inch,
                        0.6 * inch,
                        0.6 * inch,
                        1.6 * inch,
                    ],
                )

                # Style
                b_table.setStyle(
                    TableStyle(
                        [
                            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#C00000")),
                            ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                            ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                            ("FONTSIZE", (0, 0), (-1, 0), 8),
                            ("BOTTOMPADDING", (0, 0), (-1, 0), 10),
                            ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
                            ("FONTSIZE", (0, 1), (-1, -1), 7),
                            ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                            (
                                "ROWBACKGROUNDS",
                                (0, 1),
                                (-1, -1),
                                [colors.white, colors.HexColor("#F9F9F9")],
                            ),
                        ]
                    )
                )

                elements.append(b_table)
                elements.append(Spacer(1, 0.2 * inch))

                # Academic Disclaimer
                disclaimer_style = ParagraphStyle(
                    "Disclaimer",
                    parent=styles["Normal"],
                    fontSize=8,
                    textColor=colors.HexColor("#666666"),
                    italic=True,
                    alignment=TA_LEFT,
                )
                disclaimer_text = (
                    "<b>Note:</b> Behaviour detection is based on visual inference from live classroom video feeds. "
                    "Results may vary depending on camera angle, lighting, and occlusion. "
                    "This report is intended for academic monitoring and analytics purposes only."
                )
                disclaimer = Paragraph(disclaimer_text, disclaimer_style)
                elements.append(disclaimer)
                elements.append(Spacer(1, 0.3 * inch))

            # Add footer
            footer_text = (
                f"Generated on: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
            )
            footer = Paragraph(footer_text, styles["Normal"])
            footer.alignment = TA_CENTER
            elements.append(footer)

            # Build PDF
            doc.build(elements)
            logger.info(f"PDF report generated: {filepath}")

            return filepath

        except Exception as e:
            logger.error(f"Error generating PDF report: {e}")
            return None

    def generate_both_reports(self, attendance_data, date, period, mode="auto"):
        """Keep for backward compatibility"""
        return self.generate_both_reports_with_behaviour(
            attendance_data, date, period, None, mode
        )

    def generate_both_reports_with_behaviour(
        self, attendance_data, date, period, behaviour_data, mode="auto"
    ):
        """
        Generate both Excel and PDF reports with behaviour data
        Returns: (excel_path, pdf_path)
        """
        excel_path = self.generate_excel(
            attendance_data, date, period, mode, behaviour_data
        )
        pdf_path = self.generate_pdf(
            attendance_data, date, period, mode, behaviour_data
        )

        return excel_path, pdf_path

    def generate_both_reports_with_behaviour(
        self, attendance_data, date, period, behaviour_data, mode="auto"
    ):
        """
        Generate both Excel and PDF reports with behaviour data
        attendance_data: list of tuples (name, roll, date, period, time, status)
        behaviour_data: list of tuples (roll, name, period, time, behaviour)
        """
        try:
            # Generate Excel with behaviour
            excel_path = self.generate_excel(
                attendance_data, date, period, mode, behaviour_data
            )

            # Generate PDF with behaviour
            pdf_path = self.generate_pdf(
                attendance_data, date, period, mode, behaviour_data
            )

            logger.info(f"Excel report generated: {excel_path}")
            logger.info(f"PDF report generated: {pdf_path}")

            return excel_path, pdf_path

        except Exception as e:
            logger.error(f"Error generating reports with behaviour: {e}")
            return None, None
