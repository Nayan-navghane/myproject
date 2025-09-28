from flask import Flask, render_template, request, redirect, url_for, flash, session
import sqlite3
from datetime import datetime
import os

app = Flask(__name__)
app.secret_key = 'school_management_secret_key'

# Database setup
def init_db():
    conn = sqlite3.connect('school.db')
    c = conn.cursor()
    
    # Students table
    c.execute('''CREATE TABLE IF NOT EXISTS students (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        roll_number TEXT UNIQUE,
        grade TEXT,
        email TEXT,
        phone TEXT,
        address TEXT,
        admission_date DATE,
        status TEXT DEFAULT 'active',
        deleted BOOLEAN DEFAULT FALSE
    )''')
    
    # Teachers table
    c.execute('''CREATE TABLE IF NOT EXISTS teachers (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        employee_id TEXT UNIQUE,
        designation TEXT,
        email TEXT,
        phone TEXT,
        department TEXT,
        join_date DATE,
        status TEXT DEFAULT 'active',
        deleted BOOLEAN DEFAULT FALSE
    )''')
    
    # Admissions table
    c.execute('''CREATE TABLE IF NOT EXISTS admissions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        student_name TEXT,
        parent_name TEXT,
        grade TEXT,
        application_date DATE,
        status TEXT DEFAULT 'pending',
        deleted BOOLEAN DEFAULT FALSE
    )''')
    
    # Classes/Schedules table
    c.execute('''CREATE TABLE IF NOT EXISTS classes (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        class_name TEXT,
        teacher_id INTEGER,
        room TEXT,
        time_slot TEXT,
        day TEXT,
        deleted BOOLEAN DEFAULT FALSE,
        FOREIGN KEY (teacher_id) REFERENCES teachers (id)
    )''')
    
    # Attendance table
    c.execute('''CREATE TABLE IF NOT EXISTS attendance (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        student_id INTEGER,
        date DATE,
        status TEXT,  -- present/absent/late
        FOREIGN KEY (student_id) REFERENCES students (id)
    )''')
    
    # Papers/Exams table
    c.execute('''CREATE TABLE IF NOT EXISTS papers (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        subject TEXT,
        class_grade TEXT,
        exam_date DATE,
        questions TEXT,
        deleted BOOLEAN DEFAULT FALSE
    )''')
    
    # Report Cards table
    c.execute('''CREATE TABLE IF NOT EXISTS report_cards (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        student_id INTEGER,
        term TEXT,
        subjects TEXT,
        grades TEXT,
        comments TEXT,
        date_issued DATE,
        FOREIGN KEY (student_id) REFERENCES students (id)
    )''')
    
    # Staff Register (similar to teachers, but extended)
    c.execute('''CREATE TABLE IF NOT EXISTS staff (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT,
        role TEXT,
        contact TEXT,
        salary_scale TEXT,
        deleted BOOLEAN DEFAULT FALSE
    )''')
    
    # Fees table
    c.execute('''CREATE TABLE IF NOT EXISTS fees (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        student_id INTEGER,
        fee_type TEXT,
        amount REAL,
        paid_amount REAL DEFAULT 0,
        due_date DATE,
        payment_date DATE,
        method TEXT,
        receipt_number TEXT,
        status TEXT DEFAULT 'pending',
        FOREIGN KEY (student_id) REFERENCES students (id)
    )''')
    
    # Salaries table
    c.execute('''CREATE TABLE IF NOT EXISTS salaries (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        teacher_id INTEGER,
        month TEXT,
        base_salary REAL,
        allowances REAL DEFAULT 0,
        deductions REAL DEFAULT 0,
        net_salary REAL,
        payment_date DATE,
        method TEXT,
        status TEXT DEFAULT 'pending',
        FOREIGN KEY (teacher_id) REFERENCES teachers (id)
    )''')
    
    # Settings table
    c.execute('''CREATE TABLE IF NOT EXISTS settings (
        key TEXT PRIMARY KEY,
        value TEXT
    )''')
    
    # Insert default settings
    c.execute("INSERT OR IGNORE INTO settings (key, value) VALUES ('school_name', 'Default School')")
    c.execute("INSERT OR IGNORE INTO settings (key, value) VALUES ('theme', 'blue')")
    c.execute("INSERT OR IGNORE INTO settings (key, value) VALUES ('notifications', 'true')")
    
    # Recycle bin table (for soft deletes)
    c.execute('''CREATE TABLE IF NOT EXISTS recycle_bin (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        table_name TEXT,
        record_id INTEGER,
        deleted_at DATE,
        restored BOOLEAN DEFAULT FALSE
    )''')
    
    conn.commit()
    conn.close()

init_db()

# Helper to get db connection
def get_db():
    conn = sqlite3.connect('school.db')
    conn.row_factory = sqlite3.Row
    return conn

# Context processor for settings
@app.context_processor
def inject_settings():
    conn = get_db()
    c = conn.cursor()
    settings = dict(c.execute("SELECT * FROM settings").fetchall())
    conn.close()
    return dict(settings=settings)

# Dashboard
@app.route('/')
def dashboard():
    conn = get_db()
    c = conn.cursor()
    
    # Stats
    total_students = c.execute("SELECT COUNT(*) FROM students WHERE deleted = FALSE").fetchone()[0]
    total_teachers = c.execute("SELECT COUNT(*) FROM teachers WHERE deleted = FALSE").fetchone()[0]
    pending_admissions = c.execute("SELECT COUNT(*) FROM admissions WHERE status = 'pending' AND deleted = FALSE").fetchone()[0]
    pending_fees = c.execute("SELECT SUM(amount - paid_amount) FROM fees WHERE status = 'pending'").fetchone()[0] or 0
    
    conn.close()
    return render_template('dashboard.html', stats={
        'students': total_students,
        'teachers': total_teachers,
        'admissions': pending_admissions,
        'pending_fees': pending_fees
    })

# Students management
@app.route('/students')
def students():
    conn = get_db()
    c = conn.cursor()
    student_list = c.execute("SELECT * FROM students WHERE deleted = FALSE").fetchall()
    conn.close()
    return render_template('students.html', students=student_list)

@app.route('/students/add', methods=['GET', 'POST'])
def add_student():
    if request.method == 'POST':
        conn = get_db()
        c = conn.cursor()
        c.execute('''INSERT INTO students (name, roll_number, grade, email, phone, address, admission_date)
                     VALUES (?, ?, ?, ?, ?, ?, ?)''',
                  (request.form['name'], request.form['roll_number'], request.form['grade'],
                   request.form['email'], request.form['phone'], request.form['address'],
                   request.form['admission_date']))
        conn.commit()
        conn.close()
        flash('Student added successfully!')
        return redirect(url_for('students'))
    return render_template('add_student.html')

# Search students
@app.route('/students/search')
def search_students():
    query = request.args.get('q', '')
    conn = get_db()
    c = conn.cursor()
    students = c.execute("SELECT * FROM students WHERE name LIKE ? OR roll_number LIKE ? AND deleted = FALSE",
                         (f'%{query}%', f'%{query}%')).fetchall()
    conn.close()
    return render_template('students.html', students=students, query=query)

# Delete student (soft delete to recycle bin)
@app.route('/students/delete/<int:student_id>')
def delete_student(student_id):
    conn = get_db()
    c = conn.cursor()
    c.execute("UPDATE students SET deleted = TRUE WHERE id = ?", (student_id,))
    c.execute("INSERT INTO recycle_bin (table_name, record_id, deleted_at) VALUES ('students', ?, ?)",
              (student_id, datetime.now().date()))
    conn.commit()
    conn.close()
    flash('Student moved to recycle bin!')
    return redirect(url_for('students'))

# Similar routes for teachers, admissions, etc. (to be expanded)

# Teachers
@app.route('/teachers')
def teachers():
    conn = get_db()
    c = conn.cursor()
    teacher_list = c.execute("SELECT * FROM teachers WHERE deleted = FALSE").fetchall()
    conn.close()
    return render_template('teachers.html', teachers=teacher_list)

@app.route('/teachers/add', methods=['GET', 'POST'])
def add_teacher():
    if request.method == 'POST':
        conn = get_db()
        c = conn.cursor()
        c.execute('''INSERT INTO teachers (name, employee_id, designation, email, phone, department, join_date)
                     VALUES (?, ?, ?, ?, ?, ?, ?)''',
                  (request.form['name'], request.form['employee_id'], request.form['designation'],
                   request.form['email'], request.form['phone'], request.form['department'],
                   request.form['join_date']))
        conn.commit()
        conn.close()
        flash('Teacher added successfully!')
        return redirect(url_for('teachers'))
    return render_template('add_teacher.html')

# Admissions
@app.route('/admissions')
def admissions():
    conn = get_db()
    c = conn.cursor()
    admission_list = c.execute("SELECT * FROM admissions WHERE deleted = FALSE").fetchall()
    conn.close()
    return render_template('admissions.html', admissions=admission_list)

@app.route('/admissions/add', methods=['GET', 'POST'])
def add_admission():
    if request.method == 'POST':
        conn = get_db()
        c = conn.cursor()
        c.execute('''INSERT INTO admissions (student_name, parent_name, grade, application_date)
                     VALUES (?, ?, ?, ?)''',
                  (request.form['student_name'], request.form['parent_name'], request.form['grade'],
                   request.form['application_date']))
        conn.commit()
        conn.close()
        flash('Admission application added!')
        return redirect(url_for('admissions'))
    return render_template('add_admission.html')

# Classes/Scheduling
@app.route('/schedule')
def schedule():
    conn = get_db()
    c = conn.cursor()
    class_list = c.execute('''SELECT c.*, t.name as teacher_name 
                              FROM classes c 
                              LEFT JOIN teachers t ON c.teacher_id = t.id 
                              WHERE c.deleted = FALSE''').fetchall()
    conn.close()
    return render_template('schedule.html', classes=class_list)

@app.route('/schedule/add', methods=['GET', 'POST'])
def add_class():
    if request.method == 'POST':
        conn = get_db()
        c = conn.cursor()
        c.execute('''INSERT INTO classes (class_name, teacher_id, room, time_slot, day)
                     VALUES (?, ?, ?, ?, ?)''',
                  (request.form['class_name'], request.form['teacher_id'], request.form['room'],
                   request.form['time_slot'], request.form['day']))
        conn.commit()
        conn.close()
        flash('Class scheduled!')
        return redirect(url_for('schedule'))
    conn = get_db()
    teachers = conn.execute("SELECT id, name FROM teachers WHERE deleted = FALSE").fetchall()
    conn.close()
    return render_template('add_class.html', teachers=teachers)

# Attendance
@app.route('/attendance')
def attendance():
    conn = get_db()
    c = conn.cursor()
    att_list = c.execute("SELECT a.*, s.name FROM attendance a JOIN students s ON a.student_id = s.id WHERE s.deleted = FALSE").fetchall()
    conn.close()
    return render_template('attendance.html', attendance=att_list)

@app.route('/attendance/mark/<int:student_id>', methods=['POST'])
def mark_attendance(student_id):
    conn = get_db()
    c = conn.cursor()
    c.execute("INSERT INTO attendance (student_id, date, status) VALUES (?, ?, ?)",
              (student_id, datetime.now().date(), request.form['status']))
    conn.commit()
    conn.close()
    flash('Attendance marked!')
    return redirect(url_for('attendance'))

# Papers
@app.route('/papers')
def papers():
    conn = get_db()
    c = conn.cursor()
    paper_list = c.execute("SELECT * FROM papers WHERE deleted = FALSE").fetchall()
    conn.close()
    return render_template('papers.html', papers=paper_list)

@app.route('/papers/add', methods=['GET', 'POST'])
def add_paper():
    if request.method == 'POST':
        conn = get_db()
        c = conn.cursor()
        c.execute('''INSERT INTO papers (subject, class_grade, exam_date, questions)
                     VALUES (?, ?, ?, ?)''',
                  (request.form['subject'], request.form['class_grade'], request.form['exam_date'],
                   request.form['questions']))
        conn.commit()
        conn.close()
        flash('Paper created!')
        return redirect(url_for('papers'))
    return render_template('add_paper.html')

# Report Cards
@app.route('/reports')
def reports():
    conn = get_db()
    c = conn.cursor()
    report_list = c.execute("SELECT r.*, s.name FROM report_cards r JOIN students s ON r.student_id = s.id WHERE s.deleted = FALSE").fetchall()
    conn.close()
    return render_template('reports.html', reports=report_list)

@app.route('/reports/add/<int:student_id>', methods=['GET', 'POST'])
def add_report(student_id):
    if request.method == 'POST':
        conn = get_db()
        c = conn.cursor()
        c.execute('''INSERT INTO report_cards (student_id, term, subjects, grades, comments, date_issued)
                     VALUES (?, ?, ?, ?, ?, ?)''',
                  (student_id, request.form['term'], request.form['subjects'],
                   request.form['grades'], request.form['comments'], datetime.now().date()))
        conn.commit()
        conn.close()
        flash('Report card generated!')
        return redirect(url_for('reports'))
    return render_template('add_report.html')

# Staff Register
@app.route('/staff')
def staff():
    conn = get_db()
    c = conn.cursor()
    staff_list = c.execute("SELECT * FROM staff WHERE deleted = FALSE").fetchall()
    conn.close()
    return render_template('staff.html', staff=staff_list)

@app.route('/staff/add', methods=['GET', 'POST'])
def add_staff():
    if request.method == 'POST':
        conn = get_db()
        c = conn.cursor()
        c.execute('''INSERT INTO staff (name, role, contact, salary_scale)
                     VALUES (?, ?, ?, ?)''',
                  (request.form['name'], request.form['role'], request.form['contact'],
                   request.form['salary_scale']))
        conn.commit()
        conn.close()
        flash('Staff added!')
        return redirect(url_for('staff'))
    return render_template('add_staff.html')

# Settings
@app.route('/settings')
def settings():
    conn = get_db()
    c = conn.cursor()
    settings = dict(c.execute("SELECT * FROM settings").fetchall())
    conn.close()
    return render_template('settings.html', settings=settings)

@app.route('/settings/update', methods=['POST'])
def update_settings():
    conn = get_db()
    c = conn.cursor()
    for key, value in request.form.items():
        c.execute("INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)", (key, value))
    conn.commit()
    conn.close()
    flash('Settings updated!')
    return redirect(url_for('settings'))

# Recycle Bin
@app.route('/recycle')
def recycle_bin():
    conn = get_db()
    c = conn.cursor()
    bin_items = c.execute("SELECT * FROM recycle_bin WHERE restored = FALSE").fetchall()
    conn.close()
    return render_template('recycle.html', items=bin_items)

@app.route('/recycle/restore/<int:item_id>')
def restore_item(item_id):
    conn = get_db()
    c = conn.cursor()
    item = c.execute("SELECT * FROM recycle_bin WHERE id = ?", (item_id,)).fetchone()
    if item:
        # Restore logic (update deleted = FALSE in original table)
        table = item['table_name']
        record_id = item['record_id']
        c.execute(f"UPDATE {table} SET deleted = FALSE WHERE id = ?", (record_id,))
        c.execute("UPDATE recycle_bin SET restored = TRUE WHERE id = ?", (item_id,))
        conn.commit()
        flash('Item restored!')
    conn.close()
    return redirect(url_for('recycle_bin'))

# Fees Register
@app.route('/fees')
def fees():
    conn = get_db()
    c = conn.cursor()
    fee_list = c.execute('''SELECT f.*, s.name FROM fees f JOIN students s ON f.student_id = s.id 
                            WHERE s.deleted = FALSE''').fetchall()
    total_pending = c.execute("SELECT SUM(amount - paid_amount) FROM fees WHERE status = 'pending'").fetchone()[0] or 0
    conn.close()
    return render_template('fees.html', fees=fee_list, total_pending=total_pending)

@app.route('/fees/add/<int:student_id>', methods=['GET', 'POST'])
def add_fee(student_id):
    if request.method == 'POST':
        conn = get_db()
        c = conn.cursor()
        receipt_num = f"REC{datetime.now().strftime('%Y%m%d%H%M%S')}"
        c.execute('''INSERT INTO fees (student_id, fee_type, amount, due_date, payment_date, method, receipt_number, status)
                     VALUES (?, ?, ?, ?, ?, ?, ?, ?)''',
                  (student_id, request.form['fee_type'], float(request.form['amount']),
                   request.form['due_date'], request.form.get('payment_date', ''), request.form['method'],
                   receipt_num, 'paid' if request.form.get('paid_amount') else 'pending'))
        if request.form.get('paid_amount'):
            # Update paid_amount logic here if partial
            pass
        conn.commit()
        conn.close()
        flash('Fee recorded!')
        return redirect(url_for('fees'))
    return render_template('add_fee.html')

# Salary Management
@app.route('/salaries')
def salaries():
    conn = get_db()
    c = conn.cursor()
    salary_list = c.execute('''SELECT sal.*, t.name FROM salaries sal JOIN teachers t ON sal.teacher_id = t.id 
                               WHERE t.deleted = FALSE''').fetchall()
    conn.close()
    return render_template('salaries.html', salaries=salary_list)

@app.route('/salaries/process/<int:teacher_id>', methods=['GET', 'POST'])
def process_salary(teacher_id):
    if request.method == 'POST':
        conn = get_db()
        c = conn.cursor()
        month = request.form['month']
        base = float(request.form['base_salary'])
        allowances = float(request.form.get('allowances', 0))
        deductions = float(request.form.get('deductions', 0))
        net = base + allowances - deductions
        c.execute('''INSERT INTO salaries (teacher_id, month, base_salary, allowances, deductions, net_salary, payment_date, method, status)
                     VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)''',
                  (teacher_id, month, base, allowances, deductions, net,
                   request.form['payment_date'], request.form['method'], 'paid'))
        conn.commit()
        conn.close()
        flash('Salary processed!')
        return redirect(url_for('salaries'))
    return render_template('process_salary.html')

if __name__ == '__main__':
    app.run(debug=True, port=5000)
