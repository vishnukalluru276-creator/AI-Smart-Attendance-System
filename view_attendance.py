
from database import connect_db

conn = connect_db()
cursor = conn.cursor()

cursor.execute("""
    SELECT
        students.student_id,
        students.name,
        attendance.attendance_date,
        attendance.attendance_time
    FROM attendance
    JOIN students
    ON students.student_id = attendance.student_id
    ORDER BY attendance.id DESC
""")

records = cursor.fetchall()

print("\n===== ATTENDANCE REPORT =====")

if records:
    for record in records:
        print("Student ID:", record[0])
        print("Name:", record[1])
        print("Date:", record[2])
        print("Time:", record[3])
        print("-------------------------")
else:
    print("No attendance records found.")

conn.close()
