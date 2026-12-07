from flask import Flask, render_template, request, redirect, url_for, flash
import sqlite3
from pathlib import Path

app = Flask(__name__)
app.secret_key = "change-this-secret-key"

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "attendance.db"

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    with get_db() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS students (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                roll_number TEXT NOT NULL UNIQUE
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS attendance (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                student_id INTEGER NOT NULL,
                attendance_date TEXT NOT NULL,
                status TEXT NOT NULL CHECK(status IN ('Present', 'Absent')),
                UNIQUE(student_id, attendance_date),
                FOREIGN KEY(student_id) REFERENCES students(id)
            )
        """)

@app.route("/")
def index():
    with get_db() as conn:
        students = conn.execute("SELECT * FROM students ORDER BY roll_number").fetchall()
        records = conn.execute("""
            SELECT a.attendance_date, a.status, s.name, s.roll_number
            FROM attendance a
            JOIN students s ON s.id = a.student_id
            ORDER BY a.attendance_date DESC, s.roll_number
            LIMIT 20
        """).fetchall()
        total_students = conn.execute("SELECT COUNT(*) FROM students").fetchone()[0]
        present_count = conn.execute(
            "SELECT COUNT(*) FROM attendance WHERE status='Present'"
        ).fetchone()[0]
        absent_count = conn.execute(
            "SELECT COUNT(*) FROM attendance WHERE status='Absent'"
        ).fetchone()[0]
    return render_template(
        "index.html", students=students, records=records,
        total_students=total_students, present_count=present_count,
        absent_count=absent_count
    )

@app.route("/add-student", methods=["POST"])
def add_student():
    name = request.form.get("name", "").strip()
    roll_number = request.form.get("roll_number", "").strip()
    if not name or not roll_number:
        flash("Please enter both student name and roll number.", "error")
    else:
        try:
            with get_db() as conn:
                conn.execute(
                    "INSERT INTO students (name, roll_number) VALUES (?, ?)",
                    (name, roll_number)
                )
            flash("Student added successfully.", "success")
        except sqlite3.IntegrityError:
            flash("That roll number already exists.", "error")
    return redirect(url_for("index"))

@app.route("/mark-attendance", methods=["POST"])
def mark_attendance():
    student_id = request.form.get("student_id")
    attendance_date = request.form.get("attendance_date")
    status = request.form.get("status")
    if not student_id or not attendance_date or status not in ("Present", "Absent"):
        flash("Please complete all attendance fields.", "error")
    else:
        try:
            with get_db() as conn:
                conn.execute("""
                    INSERT INTO attendance (student_id, attendance_date, status)
                    VALUES (?, ?, ?)
                    ON CONFLICT(student_id, attendance_date)
                    DO UPDATE SET status=excluded.status
                """, (student_id, attendance_date, status))
            flash("Attendance saved successfully.", "success")
        except sqlite3.IntegrityError:
            flash("Could not save this attendance record.", "error")
    return redirect(url_for("index"))

@app.route("/delete-student/<int:student_id>", methods=["POST"])
def delete_student(student_id):
    with get_db() as conn:
        conn.execute("DELETE FROM attendance WHERE student_id=?", (student_id,))
        conn.execute("DELETE FROM students WHERE id=?", (student_id,))
    flash("Student and their attendance records deleted.", "success")
    return redirect(url_for("index"))

@app.route("/report")
def report():
    with get_db() as conn:
        report_rows = conn.execute("""
            SELECT s.id, s.name, s.roll_number,
                   SUM(CASE WHEN a.status='Present' THEN 1 ELSE 0 END) AS present_days,
                   SUM(CASE WHEN a.status='Absent' THEN 1 ELSE 0 END) AS absent_days,
                   COUNT(a.id) AS total_days
            FROM students s
            LEFT JOIN attendance a ON a.student_id=s.id
            GROUP BY s.id
            ORDER BY s.roll_number
        """).fetchall()
    return render_template("report.html", report_rows=report_rows)

if __name__ == "__main__":
    init_db()
    app.run(host="0.0.0.0", port=5000, debug=True)
