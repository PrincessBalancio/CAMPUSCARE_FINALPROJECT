import mysql.connector
from mysql.connector import Error

def setup_database():
    try:
        # Connect to MySQL (no database selected yet)
        conn = mysql.connector.connect(
            host="localhost",
            user="root",        # MAMP default
            password="root",    # MAMP default
            port=8889           # MAMP MySQL port
        )
        cursor = conn.cursor()
        print("Connected to MySQL.")

        # 1️⃣ Create database
        cursor.execute("CREATE DATABASE IF NOT EXISTS campuscare")
        cursor.execute("USE campuscare")
        print("Database 'campuscare' ready.")

        # 2️⃣ Admins table
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS admins (
            id INT AUTO_INCREMENT PRIMARY KEY,
            username VARCHAR(50) NOT NULL,
            password VARCHAR(255) NOT NULL
        )
        """)

        # Default admin
        cursor.execute("SELECT * FROM admins WHERE username='admin'")
        if cursor.fetchone() is None:
            cursor.execute("INSERT INTO admins (username, password) VALUES ('admin','admin123')")
            print("Default admin added.")

        # 3️⃣ Students table (for registration - NO SECTION)
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS students (
            student_id VARCHAR(20) PRIMARY KEY,
            name VARCHAR(100) NOT NULL,
            department VARCHAR(100),
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """)
        print("✅ Students table created (no section column)")

        # 4️⃣ Teachers table (for registration - NO SECTION)
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS teachers (
            teacher_id VARCHAR(20) PRIMARY KEY,
            name VARCHAR(100) NOT NULL,
            department VARCHAR(100),
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """)
        print("✅ Teachers table created (no section column)")

        # 5️⃣ Health Reports table - MAIN TABLE
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS health_reports (
            id INT AUTO_INCREMENT PRIMARY KEY,
            user_id VARCHAR(50) NOT NULL,
            name VARCHAR(100) NOT NULL,
            role VARCHAR(20) NOT NULL,
            department VARCHAR(100),
            temperature DECIMAL(4,2),
            symptoms TEXT,
            report_date DATE NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            INDEX idx_user_id (user_id),
            INDEX idx_report_date (report_date),
            INDEX idx_department (department),
            INDEX idx_role (role)
        )
        """)
        print("✅ Health Reports table created WITH department column")

        # 6️⃣ Create views for backward compatibility
        # Student Records view (combines students + health_reports)
        cursor.execute("""
        CREATE OR REPLACE VIEW student_records AS
        SELECT 
            hr.user_id AS id,
            hr.name,
            hr.department,
            hr.temperature,
            hr.symptoms,
            hr.report_date
        FROM health_reports hr
        WHERE hr.role = 'Student'
        """)
        print("✅ Student Records view created")

        # Teacher Records view (combines teachers + health_reports)
        cursor.execute("""
        CREATE OR REPLACE VIEW teacher_records AS
        SELECT 
            hr.user_id AS id,
            hr.name,
            hr.department,
            hr.temperature,
            hr.symptoms,
            hr.report_date
        FROM health_reports hr
        WHERE hr.role = 'Teacher'
        """)
        print("✅ Teacher Records view created")

        # 7️⃣ Add sample data for testing
        # Sample student
        cursor.execute("""
            INSERT IGNORE INTO students (student_id, name, department)
            VALUES ('S001', 'John Doe', 'Computer Science')
        """)
        
        # Sample teacher
        cursor.execute("""
            INSERT IGNORE INTO teachers (teacher_id, name, department)
            VALUES ('T001', 'Jane Smith', 'Mathematics')
        """)
        
        # Sample health reports
        cursor.execute("""
            INSERT IGNORE INTO health_reports (user_id, name, role, department, temperature, symptoms, report_date)
            VALUES 
            ('S001', 'John Doe', 'Student', 'Computer Science', 36.8, 'Cough, Fever', CURDATE()),
            ('T001', 'Jane Smith', 'Teacher', 'Mathematics', 37.2, 'Headache', CURDATE())
        """)

        conn.commit()
        print("\n" + "="*50)
        print("✅ DATABASE SETUP COMPLETED SUCCESSFULLY!")
        print("="*50)
        
        # Show table structure
        print("\n📊 DATABASE STRUCTURE:")
        cursor.execute("SHOW TABLES")
        tables = cursor.fetchall()
        
        for table in tables:
            table_name = table[0]
            print(f"\n┌─ Table: {table_name}")
            cursor.execute(f"DESCRIBE {table_name}")
            columns = cursor.fetchall()
            for col in columns:
                print(f"├── {col[0]:20} {col[1]:20} {col[2]}")
            print("└" + "─" * 50)

        # Show sample data
        print("\n📋 SAMPLE DATA IN health_reports:")
        cursor.execute("SELECT * FROM health_reports LIMIT 5")
        reports = cursor.fetchall()
        for report in reports:
            print(f"  ID: {report[0]}, User: {report[1]}, Role: {report[3]}, Dept: {report[4]}, Temp: {report[5]}°C")

        print("\n✅ Setup complete! Your database now has:")
        print("   1. Students table (with department, no section)")
        print("   2. Teachers table (with department, no section)")
        print("   3. Health Reports table (with department column)")
        print("   4. Backward-compatible views: student_records, teacher_records")

    except Error as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()

    finally:
        if conn.is_connected():
            cursor.close()
            conn.close()
            print("\n Connection closed.")

if __name__ == "__main__":
    setup_database()