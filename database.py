# database.py

# ------------------ IN-MEMORY STORAGE ------------------
admins = {"admin": "admin123"}
students = []
teachers = []

# ------------------ ADMIN ------------------
def check_admin(username, password):
    return admins.get(username) == password

# ------------------ STUDENTS ------------------
def get_all_students():
    return students

def add_student(student):
    """
    Adds a student dict. Ensures 'id' exists.
    Initializes optional health fields to None.
    """
    if "id" not in student:
        student["id"] = student.get("student_id")
    student.setdefault("report_date", None)
    student.setdefault("temperature", None)
    student.setdefault("symptoms", None)
    students.append(student)

# ------------------ TEACHERS ------------------
def get_all_teachers():
    return teachers

def add_teacher(teacher):
    """
    Adds a teacher dict. Ensures 'id' exists.
    Initializes optional health fields to None.
    """
    if "id" not in teacher:
        teacher["id"] = teacher.get("teacher_id")
    teacher.setdefault("report_date", None)
    teacher.setdefault("temperature", None)
    teacher.setdefault("symptoms", None)
    teachers.append(teacher)

# ------------------ UPDATE HEALTH STATUS ------------------
def update_health(role, user_id, temp, symptoms, report_date):
    """
    Updates health info for a student or teacher.
    """
    users = students if role == "student" else teachers
    for u in users:
        if u["id"] == user_id:
            u["temperature"] = temp
            u["symptoms"] = symptoms
            u["report_date"] = report_date
            break
