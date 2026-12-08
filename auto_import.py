"""
Auto-Import Students from Images
Scans known_faces folder and imports students from filenames
"""

import os
import sqlite3
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def auto_import_from_images():
    """
    Auto-import students from image filenames
    Supported formats:
    - 107.jpg (roll only - will prompt for name)
    - 107_thoufikur.jpg (roll_name)
    - 107_thoufikur_rahman.jpg (roll_firstname_lastname)
    """
    
    known_faces_dir = "faces/known_faces"
    
    if not os.path.exists(known_faces_dir):
        logger.error(f"Directory not found: {known_faces_dir}")
        return
    
    # Get all image files
    image_files = [f for f in os.listdir(known_faces_dir) 
                   if f.lower().endswith(('.jpg', '.jpeg', '.png'))]
    
    if not image_files:
        logger.info("No images found in known_faces folder")
        return
    
    # Connect to database
    conn = sqlite3.connect("database/attendance.db")
    cursor = conn.cursor()
    
    # Get existing students
    cursor.execute("SELECT roll FROM students")
    existing_rolls = set(row[0] for row in cursor.fetchall())
    
    imported = 0
    skipped = 0
    
    for image_file in image_files:
        # Remove extension
        filename = os.path.splitext(image_file)[0]
        
        # Parse filename
        parts = filename.split('_')
        
        if len(parts) == 1:
            # Format: 107.jpg (roll only)
            roll = parts[0]
            name = None
        else:
            # Format: 107_thoufikur.jpg or 107_thoufikur_rahman.jpg
            roll = parts[0]
            name = ' '.join(parts[1:]).title()  # Join and capitalize
        
        # Check if already exists
        if roll in existing_rolls:
            logger.info(f"Skipped {image_file}: Roll {roll} already exists")
            skipped += 1
            continue
        
        # If no name, skip (user must add manually)
        if not name:
            logger.warning(f"Skipped {image_file}: No name in filename (use format: roll_name.jpg)")
            skipped += 1
            continue
        
        # Add to database
        try:
            cursor.execute(
                "INSERT INTO students (name, roll) VALUES (?, ?)",
                (name, roll)
            )
            conn.commit()
            logger.info(f"✓ Imported: {name} (Roll: {roll}) from {image_file}")
            imported += 1
            existing_rolls.add(roll)
        except Exception as e:
            logger.error(f"Failed to import {image_file}: {e}")
            skipped += 1
    
    conn.close()
    
    logger.info(f"\n=== Auto-Import Complete ===")
    logger.info(f"Imported: {imported}")
    logger.info(f"Skipped: {skipped}")
    logger.info(f"Total: {len(image_files)}")
    
    return imported, skipped


if __name__ == "__main__":
    print("=" * 60)
    print("AUTO-IMPORT STUDENTS FROM IMAGES")
    print("=" * 60)
    print("\nSupported filename formats:")
    print("  - 107_thoufikur.jpg")
    print("  - 107_thoufikur_rahman.jpg")
    print("  - 100_praveena.jpg")
    print("\nScanning known_faces folder...\n")
    
    auto_import_from_images()
    
    print("\n" + "=" * 60)
    print("Done! Restart the app to load new faces.")
    print("=" * 60)
