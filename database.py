


import sqlite3
import pandas as pd

DB_NAME = "attendance.db"


def connect_db():
    return sqlite3.connect(DB_NAME)


def get_students():
    conn = connect_db()

    students = pd.read_sql_query(
        """
        SELECT student_id, name, registration_date
        FROM students
        ORDER BY student_id ASC
        """,
        conn
    )

    conn.close()
    return students


def create_tables():
    conn = connect_db()
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS students (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id TEXT UNIQUE NOT NULL,
            name TEXT NOT NULL,
            registration_date TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS attendance (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id TEXT NOT NULL,
            attendance_date TEXT NOT NULL,
            attendance_time TEXT NOT NULL,
            FOREIGN KEY (student_id)
                REFERENCES students(student_id),
            UNIQUE(student_id, attendance_date)
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS face_registration (
            student_id TEXT PRIMARY KEY,
            status TEXT NOT NULL DEFAULT 'not_registered',
            registered_at TEXT,
            updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (student_id)
                REFERENCES students(student_id)
        )
    """)

    conn.commit()
    conn.close()

    print("Database tables created successfully!")


def get_face_registration_status(student_id):
    conn = connect_db()
    cursor = conn.cursor()

    cursor.execute(
        """
        SELECT status
        FROM face_registration
        WHERE student_id = ?
        """,
        (student_id,)
    )

    result = cursor.fetchone()
    conn.close()

    return result[0] if result else "not_registered"


def set_face_registration_status(student_id, status):
    allowed_statuses = [
        "not_registered",
        "pending",
        "registered"
    ]

    if status not in allowed_statuses:
        raise ValueError("Invalid face registration status")

    conn = connect_db()
    cursor = conn.cursor()

    if status == "registered":
        cursor.execute(
            """
            INSERT INTO face_registration
            (student_id, status, registered_at, updated_at)
            VALUES (?, ?, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
            ON CONFLICT(student_id) DO UPDATE SET
                status = excluded.status,
                registered_at = CURRENT_TIMESTAMP,
                updated_at = CURRENT_TIMESTAMP
            """,
            (student_id, status)
        )
    else:
        cursor.execute(
            """
            INSERT INTO face_registration
            (student_id, status, registered_at, updated_at)
            VALUES (?, ?, NULL, CURRENT_TIMESTAMP)
            ON CONFLICT(student_id) DO UPDATE SET
                status = excluded.status,
                registered_at = NULL,
                updated_at = CURRENT_TIMESTAMP
            """,
            (student_id, status)
        )

    conn.commit()
    conn.close()


def sync_face_registration_from_model(label_names):
    """
    Mark only existing students found in the trained model
    as registered. Do not reset other students.
    """

    model_student_ids = set(label_names.values())

    conn = connect_db()
    cursor = conn.cursor()

    for student_id in model_student_ids:

        cursor.execute(
            """
            SELECT student_id
            FROM students
            WHERE student_id = ?
            """,
            (student_id,)
        )

        if cursor.fetchone():

            cursor.execute(
                """
                INSERT INTO face_registration
                (student_id, status, registered_at, updated_at)
                VALUES (?, 'registered', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
                ON CONFLICT(student_id) DO UPDATE SET
                    status = 'registered',
                    registered_at = CURRENT_TIMESTAMP,
                    updated_at = CURRENT_TIMESTAMP
                """,
                (student_id,)
            )

    conn.commit()
    conn.close()


if __name__ == "__main__":
    create_tables()
