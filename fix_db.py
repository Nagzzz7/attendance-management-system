import sqlite3
import os

db_path = "database/attendance.db"

if not os.path.exists(db_path):
    print(f"Database not found at {db_path}")
    exit(1)

conn = sqlite3.connect(db_path)
cursor = conn.cursor()

# Get all attendance records
cursor.execute("SELECT id, roll FROM attendance")
records = cursor.fetchall()

updated_count = 0
for record_id, roll in records:
    if "_" in roll:
        new_roll = roll.split("_")[0]
        cursor.execute(
            "UPDATE attendance SET roll = ? WHERE id = ?", (new_roll, record_id)
        )
        updated_count += 1

conn.commit()
conn.close()

print(f"Updated {updated_count} attendance records with inconsistent roll numbers.")
