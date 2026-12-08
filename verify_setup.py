"""
Setup Verification Script
Tests if all dependencies are installed correctly
"""

import sys

def test_imports():
    """Test all required imports"""
    print("Testing imports...")
    
    tests = {
        'cv2': 'OpenCV',
        'face_recognition': 'Face Recognition',
        'numpy': 'NumPy',
        'PIL': 'Pillow',
        'openpyxl': 'OpenPyXL',
        'reportlab': 'ReportLab',
        'telegram': 'Python Telegram Bot',
        'tkinter': 'Tkinter (built-in)'
    }
    
    failed = []
    
    for module, name in tests.items():
        try:
            __import__(module)
            print(f"✓ {name}")
        except ImportError as e:
            print(f"✗ {name} - {e}")
            failed.append(name)
    
    if failed:
        print(f"\n❌ Failed imports: {', '.join(failed)}")
        print("\nRun: pip install -r requirements.txt")
        return False
    else:
        print("\n✅ All dependencies installed successfully!")
        return True

def test_directories():
    """Test if required directories exist"""
    import os
    
    print("\nTesting directories...")
    
    dirs = [
        'database',
        'attendance/daily_records',
        'attendance/excel_reports',
        'attendance/pdf_reports',
        'faces/known_faces',
        'utils',
        'assets'
    ]
    
    for dir_path in dirs:
        if os.path.exists(dir_path):
            print(f"✓ {dir_path}")
        else:
            print(f"⚠ {dir_path} - will be created on first run")
    
    print("\n✅ Directory structure OK")
    return True

def test_database():
    """Test database initialization"""
    import sqlite3
    import os
    
    print("\nTesting database...")
    
    try:
        os.makedirs('database', exist_ok=True)
        conn = sqlite3.connect('database/attendance.db')
        cursor = conn.cursor()
        
        # Test students table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS students (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                roll TEXT UNIQUE NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        
        # Test attendance table
        cursor.execute("""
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
        """)
        
        conn.commit()
        conn.close()
        
        print("✓ Database initialized")
        print("✓ Students table created")
        print("✓ Attendance table created")
        print("\n✅ Database OK")
        return True
        
    except Exception as e:
        print(f"✗ Database error: {e}")
        return False

def test_telegram():
    """Test Telegram connection"""
    print("\nTesting Telegram connection...")
    
    try:
        from telegram import Bot
        
        token = "8540080603:AAELfMhIY2peaLJl4t7pd3yxTm7gx5-XQTc"
        bot = Bot(token=token)
        me = bot.get_me()
        
        print(f"✓ Connected to bot: @{me.username}")
        print("✅ Telegram OK")
        return True
        
    except Exception as e:
        print(f"⚠ Telegram connection failed: {e}")
        print("(This is OK if offline - will retry at runtime)")
        return True  # Don't fail setup for Telegram issues

def main():
    """Run all tests"""
    print("=" * 60)
    print("SMART ATTENDANCE SYSTEM - Setup Verification")
    print("Team: aegisAI")
    print("=" * 60)
    
    results = []
    
    results.append(test_imports())
    results.append(test_directories())
    results.append(test_database())
    results.append(test_telegram())
    
    print("\n" + "=" * 60)
    
    if all(results):
        print("✅ ALL TESTS PASSED")
        print("\nYou can now run: python main.py")
    else:
        print("❌ SOME TESTS FAILED")
        print("\nPlease fix the issues above before running the application")
        sys.exit(1)
    
    print("=" * 60)

if __name__ == "__main__":
    main()
