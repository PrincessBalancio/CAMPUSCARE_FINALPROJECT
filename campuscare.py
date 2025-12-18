from flask import Flask, render_template, request, redirect, url_for, session, jsonify, send_file
from datetime import date, datetime
from functools import wraps
import mysql.connector
from collections import defaultdict
import os
from werkzeug.utils import secure_filename
import csv
import tempfile
from typing import List, Dict, Any

app = Flask(__name__)
app.secret_key = "supersecretkey"

# ------------------ DATABASE CONNECTION ------------------
def get_db():
    try:
        conn = mysql.connector.connect(
            host="localhost",
            user="root",
            password="root",
            port=8889,
            database="campuscare_db"
        )
        return conn
    except mysql.connector.Error as e:
        print(f"❌ Database connection error: {e}")
        return None

# ------------------ DATABASE SETUP FUNCTION ------------------
def setup_database():
    conn = None
    cursor = None
    
    try:
        # Connect without database first
        conn = mysql.connector.connect(
            host="localhost",
            user="root",
            password="root",
            port=8889
        )
        cursor = conn.cursor()
        print("✅ Connected to MySQL")

        # Create database
        cursor.execute("CREATE DATABASE IF NOT EXISTS campuscare_db")
        cursor.execute("USE campuscare_db")
        print("Database 'campuscare_db' ready.")

        # Admins table
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS admins (
            id INT AUTO_INCREMENT PRIMARY KEY,
            username VARCHAR(50) NOT NULL,
            password VARCHAR(255) NOT NULL
        )
        """)

        # Check for default admin
        cursor.execute("SELECT * FROM admins WHERE username='admin'")
        if not cursor.fetchone():
            cursor.execute("INSERT INTO admins (username, password) VALUES ('admin','admin123')")
            print("✅ Default admin added")

        # Students table
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS students (
            student_id VARCHAR(20) PRIMARY KEY,
            name VARCHAR(100) NOT NULL,
            section VARCHAR(50),
            department VARCHAR(50),
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """)

        # Teachers table
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS teachers (
            teacher_id VARCHAR(20) PRIMARY KEY,
            name VARCHAR(100) NOT NULL,
            section VARCHAR(50),
            department VARCHAR(50),
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """)

        # Health Reports table
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS health_reports (
            id INT AUTO_INCREMENT PRIMARY KEY,
            user_id VARCHAR(50) NOT NULL,
            role VARCHAR(20) NOT NULL,
            temperature DECIMAL(4,2),
            symptoms TEXT,
            report_date DATE NOT NULL,
            department VARCHAR(100),
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            INDEX idx_user_id (user_id),
            INDEX idx_report_date (report_date),
            INDEX idx_role (role)
        )
        """)
        
        print("✅ Health Reports table created")

        conn.commit()
        print("✅ Database setup completed!")

    except mysql.connector.Error as e:
        print(f"⚠️ Database setup error: {e}")
        print("💡 Please ensure MySQL is running via MAMP on port 8889")
        print("📋 You can still test the app with sample data")

    finally:
        if cursor:
            cursor.close()
        if conn and conn.is_connected():
            conn.close()

# ------------------ INITIALIZE DATABASE ------------------
print("\n" + "="*60)
print("🚀 Starting CampusCare Health Monitoring System")
print("="*60)
setup_database()
print("="*60 + "\n")

# ------------------ DECORATOR ------------------
def admin_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if "admin_logged_in" not in session:
            return redirect(url_for("admin_login"))
        return f(*args, **kwargs)
    return decorated

# ------------------ CUSTOM JINJA2 FILTERS ------------------
def float_ge(value, compare_to):
    try:
        return float(value) >= float(compare_to)
    except (ValueError, TypeError):
        return False

def float_lt(value, compare_to):
    try:
        return float(value) < float(compare_to)
    except (ValueError, TypeError):
        return False

def float_le(value, compare_to):
    try:
        return float(value) <= float(compare_to)
    except (ValueError, TypeError):
        return False

def float_gt(value, compare_to):
    try:
        return float(value) > float(compare_to)
    except (ValueError, TypeError):
        return False

app.jinja_env.tests['float_ge'] = float_ge
app.jinja_env.tests['float_lt'] = float_lt
app.jinja_env.tests['float_le'] = float_le
app.jinja_env.tests['float_gt'] = float_gt

# ------------------ IMAGE UPLOAD CONFIG ------------------
UPLOAD_FOLDER = 'static/icons/custom'
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'svg'}

if not os.path.exists(UPLOAD_FOLDER):
    os.makedirs(UPLOAD_FOLDER)

app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

# ------------------ REPORTS HANDLER ------------------
class ReportsHandler:
    @staticmethod
    def filter_reports(reports_data: List[Dict[str, Any]], 
                      role: str = 'all',
                      department: str = 'all',
                      temperature: str = 'all',
                      symptoms: str = 'all',
                      search_term: str = '') -> List[Dict[str, Any]]:
        if not reports_data:
            return []
        
        filtered = []
        
        for report in reports_data:
            # Role filter
            if role != 'all' and report.get('role') != role:
                continue
            
            # Department filter
            if department != 'all' and report.get('department') != department:
                continue
            
            # Temperature filter
            if temperature != 'all':
                temp = report.get('temperature')
                temp_status = ReportsHandler._get_temperature_status(temp)
                if temp_status != temperature:
                    continue
            
            # Symptoms filter
            if symptoms != 'all':
                symptoms_text = report.get('symptoms', '')
                has_symptoms = bool(symptoms_text and str(symptoms_text).strip())
                
                if symptoms == 'with_symptoms' and not has_symptoms:
                    continue
                elif symptoms == 'no_symptoms' and has_symptoms:
                    continue
            
            # Search filter
            if search_term:
                search_lower = search_term.lower()
                searchable_fields = [
                    str(report.get('user_id', '')).lower(),
                    str(report.get('name', '')).lower(),
                    str(report.get('symptoms', '')).lower(),
                    str(report.get('department', '')).lower()
                ]
                if not any(search_lower in field for field in searchable_fields):
                    continue
            
            filtered.append(report)
        
        return filtered
    
    @staticmethod
    def _get_temperature_status(temperature) -> str:
        if temperature is None:
            return 'no_temp'
        try:
            temp = float(temperature)
            if temp >= 37.5:
                return 'high'
            elif temp >= 36.0:
                return 'normal'
            else:
                return 'low'
        except (ValueError, TypeError):
            return 'no_temp'
    
    @staticmethod
    def group_by_month(reports: List[Dict[str, Any]]) -> Dict[str, List[Dict[str, Any]]]:
        grouped = {}
        
        for report in reports:
            report_date = report.get('report_date')
            if report_date:
                if isinstance(report_date, str):
                    try:
                        date_obj = datetime.strptime(report_date, '%Y-%m-%d')
                        month_key = date_obj.strftime('%B %Y')
                    except:
                        month_key = 'No Date'
                elif isinstance(report_date, (datetime, date)):
                    month_key = report_date.strftime('%B %Y')
                else:
                    month_key = 'No Date'
            else:
                month_key = 'No Date'
            
            if month_key not in grouped:
                grouped[month_key] = []
            grouped[month_key].append(report)
        
        # Sort months chronologically (newest first)
        sorted_months = {}
        dated_items = {k: v for k, v in grouped.items() if k != 'No Date'}
        no_date_items = grouped.get('No Date', [])
        
        if dated_items:
            month_items = []
            for month_str, reports_list in dated_items.items():
                try:
                    date_obj = datetime.strptime(month_str, '%B %Y')
                    month_items.append((date_obj, month_str, reports_list))
                except:
                    month_items.append((datetime.min, month_str, reports_list))
            
            month_items.sort(key=lambda x: x[0], reverse=True)
            for _, month_str, reports_list in month_items:
                sorted_months[month_str] = reports_list
        
        if no_date_items:
            sorted_months['No Date'] = no_date_items
        
        return sorted_months

class ReportsExporter:
    @staticmethod
    def export_to_csv(reports: List[Dict[str, Any]], filename: str) -> str:
        """Export reports to CSV file"""
        if not reports:
            raise ValueError("No reports to export")
        
        try:
            with open(filename, 'w', newline='', encoding='utf-8') as csvfile:
                fieldnames = ['user_id', 'name', 'role', 'department', 'section', 
                             'temperature', 'temperature_status', 'symptoms', 
                             'has_symptoms', 'report_date']
                writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
                
                writer.writeheader()
                for report in reports:
                    # Handle temperature status
                    temp = report.get('temperature')
                    temp_status = ReportsHandler._get_temperature_status(temp)
                    
                    # Handle symptoms
                    symptoms = report.get('symptoms', '')
                    has_symptoms = 'Yes' if symptoms and str(symptoms).strip() else 'No'
                    
                    writer.writerow({
                        'user_id': report.get('user_id', ''),
                        'name': report.get('name', ''),
                        'role': report.get('role', ''),
                        'department': report.get('department', ''),
                        'section': report.get('section', ''),
                        'temperature': temp,
                        'temperature_status': temp_status,
                        'symptoms': symptoms,
                        'has_symptoms': has_symptoms,
                        'report_date': report.get('report_date', '')
                    })
            
            return filename
        except Exception as e:
            raise Exception(f"Error exporting to CSV: {str(e)}")
    
    @staticmethod
    def print_to_console(reports: List[Dict[str, Any]]) -> str:
        """Print reports to console with proper formatting"""
        if not reports:
            return "No reports to print"
        
        print("\n" + "="*90)
        print("CAMPUSCARE - FILTERED HEALTH REPORTS")
        print("="*90)
        print(f"📅 Printed on: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print(f"📊 Total records: {len(reports)}")
        print("-"*90)
        
        # Calculate statistics
        stats = {
            'students': 0,
            'teachers': 0,
            'high_temp': 0,
            'normal_temp': 0,
            'low_temp': 0,
            'no_temp': 0,
            'with_symptoms': 0
        }
        
        for report in reports:
            # Count roles
            role = report.get('role', '')
            if role == 'Student':
                stats['students'] += 1
            elif role == 'Teacher':
                stats['teachers'] += 1
            
            # Count temperature
            temp = report.get('temperature')
            temp_status = ReportsHandler._get_temperature_status(temp)
            if temp_status == 'high':
                stats['high_temp'] += 1
            elif temp_status == 'normal':
                stats['normal_temp'] += 1
            elif temp_status == 'low':
                stats['low_temp'] += 1
            else:
                stats['no_temp'] += 1
            
            # Count symptoms
            symptoms = report.get('symptoms', '')
            if symptoms and str(symptoms).strip():
                stats['with_symptoms'] += 1
        
        # Print statistics
        print("\n📈 FILTERED REPORT STATISTICS:")
        print(f"   👨‍🎓 Students: {stats['students']}")
        print(f"   👩‍🏫 Teachers: {stats['teachers']}")
        print(f"   🔴 High Temp (≥37.5°C): {stats['high_temp']}")
        print(f"   🟢 Normal Temp (36-37.4°C): {stats['normal_temp']}")
        print(f"   🔵 Low Temp (<36°C): {stats['low_temp']}")
        print(f"   ⚪ No Temperature: {stats['no_temp']}")
        print(f"   🤒 With Symptoms: {stats['with_symptoms']}")
        
        # Print detailed records
        print("\n" + "-"*90)
        print("📋 DETAILED RECORDS:")
        print("-"*90)
        
        # Table headers
        headers = ["No.", "ID", "Name", "Role", "Department", "Temp", "Symptoms", "Date"]
        col_widths = [4, 12, 20, 10, 15, 8, 20, 12]
        
        # Print header
        header_line = ""
        for i, header in enumerate(headers):
            header_line += f"{header:<{col_widths[i]}}"
        print(header_line)
        print("-"*90)
        
        # Print each record
        for i, report in enumerate(reports, 1):
            user_id = str(report.get('user_id', ''))
            if len(user_id) > 10:
                user_id = user_id[:8] + ".."
            
            name = str(report.get('name', ''))
            if len(name) > 18:
                name = name[:16] + ".."
            
            role = str(report.get('role', ''))[:8]
            
            dept = str(report.get('department', ''))
            if len(dept) > 13:
                dept = dept[:11] + ".."
            
            temp = report.get('temperature')
            temp_str = f"{temp}°C" if temp else "-"
            
            symptoms = str(report.get('symptoms', ''))
            if len(symptoms) > 18:
                symptoms = symptoms[:16] + ".."
            if not symptoms or symptoms == 'None':
                symptoms = "-"
            
            date_str = str(report.get('report_date', ''))[:10]
            
            # Format the row
            row_data = [
                str(i),
                user_id,
                name,
                role,
                dept,
                temp_str,
                symptoms,
                date_str
            ]
            
            row_line = ""
            for j, data in enumerate(row_data):
                row_line += f"{data:<{col_widths[j]}}"
            
            print(row_line)
        
        print("="*90)
        print(f"✅ Successfully printed {len(reports)} records")
        print("="*90 + "\n")
        
        return f"✅ Successfully printed {len(reports)} records to console"

# ------------------ ROUTES ------------------
@app.route("/")
def home():
    return render_template("index.html")

@app.route("/admin_login", methods=["GET", "POST"])
def admin_login():
    if request.method == "POST":
        username = request.form.get("username")
        password = request.form.get("password")

        db = get_db()
        if db:
            try:
                cur = db.cursor(dictionary=True)
                cur.execute("SELECT * FROM admins WHERE username=%s AND password=%s", (username, password))
                admin = cur.fetchone()
                cur.close()
                db.close()

                if admin:
                    session["admin_logged_in"] = True
                    return redirect(url_for("admin_dashboard"))
            except:
                pass
        
        # If no database or error, use hardcoded admin
        if username == "admin" and password == "admin123":
            session["admin_logged_in"] = True
            return redirect(url_for("admin_dashboard"))
        
        return render_template("admin_login.html", error="Invalid credentials")

    return render_template("admin_login.html")

@app.route("/admin_logout")
def admin_logout():
    session.pop("admin_logged_in", None)
    return redirect(url_for("admin_login"))

@app.route("/admin_dashboard")
@admin_required
def admin_dashboard():
    db = get_db()
    
    total_students = 0
    total_teachers = 0
    students = []
    teachers = []
    
    if db:
        try:
            cur = db.cursor(dictionary=True)
            
            cur.execute("SELECT COUNT(*) AS total_students FROM students")
            result = cur.fetchone()
            total_students = result["total_students"] if result else 0
            
            cur.execute("SELECT COUNT(*) AS total_teachers FROM teachers")
            result = cur.fetchone()
            total_teachers = result["total_teachers"] if result else 0

            today = date.today().isoformat()
            
            cur.execute("""
                SELECT s.student_id, s.name, s.section, s.department, 
                       h.temperature, h.symptoms
                FROM students s
                LEFT JOIN health_reports h ON s.student_id = h.user_id AND h.role = 'Student' AND h.report_date = %s
                WHERE h.report_date IS NOT NULL
                ORDER BY h.id DESC
            """, (today,))
            students = cur.fetchall() or []
            
            cur.execute("""
                SELECT t.teacher_id, t.name, t.section, t.department, 
                       h.temperature, h.symptoms
                FROM teachers t
                LEFT JOIN health_reports h ON t.teacher_id = h.user_id AND h.role = 'Teacher' AND h.report_date = %s
                WHERE h.report_date IS NOT NULL
                ORDER BY h.id DESC
            """, (today,))
            teachers = cur.fetchall() or []
            
            cur.close()
            db.close()
        except Exception as e:
            print(f"Dashboard error: {e}")
    
    # Notification logic
    high_temp_students = [s for s in students if s.get('temperature') and float(s['temperature'] or 0) >= 37.5]
    high_temp_teachers = [t for t in teachers if t.get('temperature') and float(t['temperature'] or 0) >= 37.5]
    total_high_temp_reports = len(high_temp_students) + len(high_temp_teachers)
    
    notification = None
    if total_high_temp_reports >= 5:
        notification = f"⚠️ HIGH ALERT: {total_high_temp_reports} high temperature reports today!"
    elif total_high_temp_reports >= 3:
        notification = f"⚠️ NOTICE: {total_high_temp_reports} high temperature reports detected today."

    return render_template(
        "admin_dashboard.html",
        total_students=total_students,
        total_teachers=total_teachers,
        students=students,
        teachers=teachers,
        current_date=date.today().isoformat(),
        notification=notification,
        high_temp_students_count=len(high_temp_students),
        high_temp_teachers_count=len(high_temp_teachers),
        total_high_temp_reports=total_high_temp_reports
    )

@app.route("/register_student", methods=["GET", "POST"])
def register_student():
    if request.method == "POST":
        sid = request.form.get("student_id")
        name = request.form.get("name")
        section = request.form.get("section")
        department = request.form.get("department")

        db = get_db()
        if db:
            try:
                cur = db.cursor()
                cur.execute("""
                    INSERT INTO students (student_id, name, section, department)
                    VALUES (%s, %s, %s, %s)
                """, (sid, name, section, department))
                db.commit()
                cur.close()
                db.close()
            except:
                pass
        
        return redirect(url_for("update_health_status", role="student", user_id=sid))

    return render_template("register_student.html")

@app.route("/register_teacher", methods=["GET", "POST"])
def register_teacher():
    if request.method == "POST":
        tid = request.form.get("teacher_id")
        name = request.form.get("name")
        section = request.form.get("section")
        department = request.form.get("department")

        db = get_db()
        if db:
            try:
                cur = db.cursor()
                cur.execute("""
                    INSERT INTO teachers (teacher_id, name, section, department)
                    VALUES (%s, %s, %s, %s)
                """, (tid, name, section, department))
                db.commit()
                cur.close()
                db.close()
            except:
                pass
        
        return redirect(url_for("update_health_status", role="teacher", user_id=tid))

    return render_template("register_teacher.html")

@app.route("/update_health_status/<role>/<user_id>", methods=["GET", "POST"])
def update_health_status(role, user_id):
    db = get_db()
    
    # Default user data
    user = {
        'student_id' if role == "student" else 'teacher_id': user_id,
        'name': '',
        'section': '',
        'department': ''
    }
    
    if db:
        try:
            cur = db.cursor(dictionary=True)
            table = "students" if role=="student" else "teachers"
            id_field = "student_id" if role=="student" else "teacher_id"

            cur.execute(f"SELECT * FROM {table} WHERE {id_field}=%s", (user_id,))
            db_user = cur.fetchone()
            if db_user:
                user = db_user
            cur.close()
        except:
            pass
    
    if request.method=="POST":
        temp = request.form.get("temperature")
        symptoms = request.form.get("symptoms")
        report_date = request.form.get("report_date", date.today().isoformat())
        
        department = user.get('department', 'General')

        if db:
            try:
                cur = db.cursor(dictionary=True)
                
                # Check if report exists
                cur.execute("""
                    SELECT id FROM health_reports 
                    WHERE user_id=%s AND role=%s AND report_date=%s
                """, (user_id, role.capitalize(), report_date))
                existing_report = cur.fetchone()
                
                if existing_report:
                    # Update
                    cur.execute("""
                        UPDATE health_reports 
                        SET temperature=%s, symptoms=%s, department=%s 
                        WHERE id=%s
                    """, (temp, symptoms, department, existing_report['id']))
                else:
                    # Insert
                    cur.execute("""
                        INSERT INTO health_reports (user_id, role, department, temperature, symptoms, report_date)
                        VALUES (%s, %s, %s, %s, %s, %s)
                    """, (user_id, role.capitalize(), department, temp, symptoms, report_date))
                
                db.commit()
                cur.close()
            except:
                pass
        
        user["temperature"] = temp
        user["symptoms"] = symptoms
        user["report_date"] = report_date
    
    if not user.get("temperature") or request.method != "POST":
        if db:
            try:
                cur = db.cursor(dictionary=True)
                cur.execute("""
                    SELECT temperature, symptoms, report_date 
                    FROM health_reports 
                    WHERE user_id=%s AND role=%s 
                    ORDER BY id DESC LIMIT 1
                """, (user_id, role.capitalize()))
                latest_report = cur.fetchone()
                cur.close()
                
                if latest_report:
                    user["temperature"] = latest_report["temperature"]
                    user["symptoms"] = latest_report["symptoms"]
                    user["report_date"] = latest_report["report_date"]
            except:
                pass
    
    if db:
        db.close()

    temp_val = float(user.get("temperature") or 0)
    if temp_val >= 37.5:
        health_status = "HIGH TEMPERATURE"
        health_status_class = "high-risk"
        health_status_desc = "Please consult the clinic immediately."
    elif temp_val >= 36:
        health_status = "NORMAL TEMPERATURE"
        health_status_class = "normal"
        health_status_desc = "You are healthy today."
    else:
        health_status = "LOW TEMPERATURE"
        health_status_class = "low"
        health_status_desc = "Check your health data."

    return render_template(
        "update_health_status.html",
        user=user,
        role=role,
        current_date=date.today().isoformat(),
        health_status=health_status,
        health_status_class=health_status_class,
        health_status_desc=health_status_desc
    )

@app.route("/student_reports")
@admin_required
def student_reports():
    today = date.today().isoformat()
    students = []
    
    db = get_db()
    if db:
        try:
            cur = db.cursor(dictionary=True)
            cur.execute("""
                SELECT s.student_id, s.name, s.section, s.department, 
                       h.temperature, h.symptoms
                FROM students s
                LEFT JOIN health_reports h ON s.student_id = h.user_id 
                WHERE h.report_date = %s AND h.role = 'Student'
                ORDER BY h.id DESC
            """, (today,))
            students = cur.fetchall() or []
            cur.close()
            db.close()
        except:
            pass
    
    return render_template(
        "student_reports.html", 
        students=students,
        today_date=date.today().strftime("%B %d, %Y")
    )

@app.route("/teacher_reports")
@admin_required
def teacher_reports():
    today = date.today().isoformat()
    teachers = []
    
    db = get_db()
    if db:
        try:
            cur = db.cursor(dictionary=True)
            cur.execute("""
                SELECT t.teacher_id, t.name, t.section, t.department, 
                       h.temperature, h.symptoms
                FROM teachers t
                LEFT JOIN health_reports h ON t.teacher_id = h.user_id 
                WHERE h.report_date = %s AND h.role = 'Teacher'
                ORDER BY h.id DESC
            """, (today,))
            teachers = cur.fetchall() or []
            cur.close()
            db.close()
        except:
            pass
    
    return render_template(
        "teacher_reports.html", 
        teachers=teachers,
        today_date=date.today().strftime("%B %d, %Y")
    )

@app.route("/health_reports")
@admin_required
def health_reports():
    reports_data = []
    departments = []
    
    db = get_db()
    if db:
        try:
            cur = db.cursor(dictionary=True)
            
            # Fetch all health reports
            cur.execute("""
                SELECT hr.*, 
                       CASE 
                           WHEN hr.role = 'Student' THEN s.name
                           WHEN hr.role = 'Teacher' THEN t.name
                       END as name,
                       CASE 
                           WHEN hr.role = 'Student' THEN s.section
                           WHEN hr.role = 'Teacher' THEN t.section
                       END as section,
                       CASE 
                           WHEN hr.role = 'Student' THEN s.department
                           WHEN hr.role = 'Teacher' THEN t.department
                       END as department
                FROM health_reports hr
                LEFT JOIN students s ON hr.user_id = s.student_id AND hr.role = 'Student'
                LEFT JOIN teachers t ON hr.user_id = t.teacher_id AND hr.role = 'Teacher'
                ORDER BY hr.report_date DESC, hr.id DESC
            """)
            reports_data = cur.fetchall() or []
            
            # Get unique departments
            cur.execute("""
                SELECT DISTINCT department FROM students WHERE department IS NOT NULL AND department != ''
                UNION 
                SELECT DISTINCT department FROM teachers WHERE department IS NOT NULL AND department != ''
                ORDER BY department
            """)
            departments_result = cur.fetchall()
            departments = [row['department'] for row in departments_result if row['department']]
            
            cur.close()
            db.close()
        except Exception as e:
            print(f"Health reports error: {e}")
    
    
    # Group by month
    grouped_reports = ReportsHandler.group_by_month(reports_data)
    
    return render_template(
        "health_reports.html", 
        reports=reports_data,
        departments=departments,
        grouped_reports=grouped_reports,
        total_reports=len(reports_data)
    )

@app.route("/export_reports", methods=["POST"])
@admin_required
def export_reports():
    """Export filtered reports to CSV"""
    try:
        filters = {
            'role': request.form.get("role", "all"),
            'department': request.form.get("department", "all"),
            'temperature': request.form.get("temperature", "all"),
            'symptoms': request.form.get("symptoms", "all"),
            'search': request.form.get("search", "")
        }
        
        # Fetch data from database
        reports_data = []
        db = get_db()
        if db:
            try:
                cur = db.cursor(dictionary=True)
                cur.execute("""
                    SELECT hr.*, 
                           CASE 
                               WHEN hr.role = 'Student' THEN s.name
                               WHEN hr.role = 'Teacher' THEN t.name
                           END as name,
                           CASE 
                               WHEN hr.role = 'Student' THEN s.section
                               WHEN hr.role = 'Teacher' THEN t.section
                           END as section,
                           CASE 
                               WHEN hr.role = 'Student' THEN s.department
                               WHEN hr.role = 'Teacher' THEN t.department
                           END as department
                    FROM health_reports hr
                    LEFT JOIN students s ON hr.user_id = s.student_id AND hr.role = 'Student'
                    LEFT JOIN teachers t ON hr.user_id = t.teacher_id AND hr.role = 'Teacher'
                    ORDER BY hr.report_date DESC, hr.id DESC
                """)
                reports_data = cur.fetchall() or []
                cur.close()
                db.close()
            except:
                pass
        
    
        
        # Apply filters
        filtered_reports = ReportsHandler.filter_reports(
            reports_data,
            role=filters['role'],
            department=filters['department'],
            temperature=filters['temperature'],
            symptoms=filters['symptoms'],
            search_term=filters['search']
        )
        
        if not filtered_reports:
            return jsonify({'success': False, 'error': 'No records found matching the filters'})
        
        # Generate filename
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"health_reports_{timestamp}.csv"
        filepath = os.path.join('temp_exports', filename)
        
        # Create temp directory if needed
        if not os.path.exists('temp_exports'):
            os.makedirs('temp_exports')
        
        # Export to CSV
        ReportsExporter.export_to_csv(filtered_reports, filepath)
        
        return jsonify({
            'success': True,
            'message': f'✅ Exported {len(filtered_reports)} records to CSV',
            'filename': filename,
            'download_url': f'/download_export/{filename}',
            'count': len(filtered_reports)
        })
        
    except Exception as e:
        print(f"Export error: {e}")
        return jsonify({'success': False, 'error': str(e)})

@app.route("/download_export/<filename>")
@admin_required
def download_export(filename):
    """Download exported CSV file"""
    try:
        filepath = os.path.join('temp_exports', filename)
        if not os.path.exists(filepath):
            return "File not found", 404
        
        return send_file(filepath, as_attachment=True)
    except Exception as e:
        print(f"Download error: {e}")
        return "Error downloading file", 500

@app.route("/print_reports", methods=["POST"])
@admin_required
def print_reports():
    """Print filtered reports to console"""
    try:
        filters = {
            'role': request.form.get("role", "all"),
            'department': request.form.get("department", "all"),
            'temperature': request.form.get("temperature", "all"),
            'symptoms': request.form.get("symptoms", "all"),
            'search': request.form.get("search", "")
        }
        
        # Fetch data
        reports_data = []
        db = get_db()
        if db:
            try:
                cur = db.cursor(dictionary=True)
                cur.execute("""
                    SELECT hr.*, 
                           CASE 
                               WHEN hr.role = 'Student' THEN s.name
                               WHEN hr.role = 'Teacher' THEN t.name
                           END as name,
                           CASE 
                               WHEN hr.role = 'Student' THEN s.section
                               WHEN hr.role = 'Teacher' THEN t.section
                           END as section,
                           CASE 
                               WHEN hr.role = 'Student' THEN s.department
                               WHEN hr.role = 'Teacher' THEN t.department
                           END as department
                    FROM health_reports hr
                    LEFT JOIN students s ON hr.user_id = s.student_id AND hr.role = 'Student'
                    LEFT JOIN teachers t ON hr.user_id = t.teacher_id AND hr.role = 'Teacher'
                    ORDER BY hr.report_date DESC, hr.id DESC
                """)
                reports_data = cur.fetchall() or []
                cur.close()
                db.close()
            except:
                pass
        
    
        
        # Apply filters
        filtered_reports = ReportsHandler.filter_reports(
            reports_data,
            role=filters['role'],
            department=filters['department'],
            temperature=filters['temperature'],
            symptoms=filters['symptoms'],
            search_term=filters['search']
        )
        
        if not filtered_reports:
            return jsonify({'success': False, 'error': 'No records found matching the filters'})
        
        # Print to console
        result = ReportsExporter.print_to_console(filtered_reports)
        
        return jsonify({
            'success': True,
            'message': result,
            'count': len(filtered_reports)
        })
        
    except Exception as e:
        print(f"Print error: {e}")
        return jsonify({'success': False, 'error': str(e)})

@app.route("/student_records")
@admin_required
def student_records():
    records = []
    
    db = get_db()
    if db:
        try:
            cur = db.cursor(dictionary=True)
            cur.execute("""
                SELECT s.student_id AS id, s.name, s.section, s.department, 
                       h.temperature, h.symptoms, h.report_date
                FROM students s
                LEFT JOIN health_reports h
                ON s.student_id = h.user_id AND h.role='Student'
                WHERE h.report_date IS NOT NULL
                ORDER BY h.report_date DESC, h.id DESC
            """)
            records = cur.fetchall() or []
            cur.close()
            db.close()
        except:
            pass

    student_records_by_month = defaultdict(list)
    for r in records:
        if r.get("report_date"):
            if isinstance(r["report_date"], (datetime, date)):
                month = r["report_date"].strftime("%B %Y")
            else:
                month = "No Date"
        else:
            month = "No Reports"
        student_records_by_month[month].append(r)

    return render_template("student_records.html", student_records_by_month=student_records_by_month)

@app.route("/teacher_records")
@admin_required
def teacher_records():
    records = []
    
    db = get_db()
    if db:
        try:
            cur = db.cursor(dictionary=True)
            cur.execute("""
                SELECT t.teacher_id AS id, t.name, t.section, t.department, 
                       h.temperature, h.symptoms, h.report_date
                FROM teachers t
                LEFT JOIN health_reports h
                ON t.teacher_id = h.user_id AND h.role='Teacher'
                WHERE h.report_date IS NOT NULL
                ORDER BY h.report_date DESC, h.id DESC
            """)
            records = cur.fetchall() or []
            cur.close()
            db.close()
        except:
            pass

    teacher_records_by_month = defaultdict(list)
    for r in records:
        if r.get("report_date"):
            if isinstance(r["report_date"], (datetime, date)):
                month = r["report_date"].strftime("%B %Y")
            else:
                month = "No Date"
        else:
            month = "No Reports"
        teacher_records_by_month[month].append(r)

    return render_template("teacher_records.html", teacher_records_by_month=teacher_records_by_month)

# ------------------ RUN ------------------
if __name__ == "__main__":
    # Clean up temp files
    temp_dir = 'temp_exports'
    if os.path.exists(temp_dir):
        import shutil
        shutil.rmtree(temp_dir)
    os.makedirs(temp_dir, exist_ok=True)
    
    print(f"📊 Application URL: http://127.0.0.1:5001")
    print(f"🔑 Admin login: admin / admin123")
    print("="*60)
    
    app.run(debug=True, port=5001)