

import sqlite3
import hashlib
import secrets
import hmac

DB_NAME = "attendance.db"


def create_users_table():
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            salt TEXT NOT NULL,
            role TEXT NOT NULL,
            student_id TEXT,
            must_change_password INTEGER NOT NULL DEFAULT 1
        )
    """)

    # Upgrade existing database safely
    cursor.execute("PRAGMA table_info(users)")
    columns = [row[1] for row in cursor.fetchall()]

    if "must_change_password" not in columns:
        cursor.execute("""
            ALTER TABLE users
            ADD COLUMN must_change_password INTEGER NOT NULL DEFAULT 1
        """)

    conn.commit()
    conn.close()


def hash_password(password, salt):
    return hashlib.pbkdf2_hmac(
        "sha256",
        password.encode(),
        bytes.fromhex(salt),
        200000
    ).hex()


def create_user(username, password, role, student_id=None):
    create_users_table()

    salt = secrets.token_hex(16)
    password_hash = hash_password(password, salt)

    must_change = 1 if role == "student" else 0

    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()

    try:
        cursor.execute("""
            INSERT INTO users
            (username, password_hash, salt, role,
             student_id, must_change_password)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (
            username, password_hash, salt,
            role, student_id, must_change
        ))

        conn.commit()
        return True

    except sqlite3.IntegrityError:
        return False

    finally:
        conn.close()


def verify_user(username, password):
    create_users_table()

    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()

    cursor.execute("""
        SELECT password_hash, salt, role,
               student_id, must_change_password
        FROM users
        WHERE username = ?
    """, (username,))

    user = cursor.fetchone()
    conn.close()

    if user is None:
        return None

    stored_hash, salt, role, student_id, must_change = user

    entered_hash = hash_password(password, salt)

    if hmac.compare_digest(stored_hash, entered_hash):
        return {
            "username": username,
            "role": role,
            "student_id": student_id,
            "must_change_password": must_change
        }

    return None


def update_password(username, new_password):
    create_users_table()

    salt = secrets.token_hex(16)
    password_hash = hash_password(new_password, salt)

    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()

    cursor.execute("""
        UPDATE users
        SET password_hash = ?,
            salt = ?,
            must_change_password = 0
        WHERE username = ?
    """, (password_hash, salt, username))

    conn.commit()
    success = cursor.rowcount == 1
    conn.close()

    return success


def create_all_student_accounts():
    create_users_table()

    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()

    cursor.execute("""
        SELECT s.student_id
        FROM students s
        LEFT JOIN users u
            ON s.student_id = u.student_id
            AND u.role = 'student'
        WHERE u.id IS NULL
        ORDER BY s.student_id ASC
    """)

    students = cursor.fetchall()
    created_accounts = []

    try:
        for (student_id,) in students:

            username = student_id
            password = secrets.token_urlsafe(10)
            salt = secrets.token_hex(16)
            password_hash = hash_password(password, salt)

            try:
                cursor.execute("""
                    INSERT INTO users
                    (username, password_hash, salt, role,
                     student_id, must_change_password)
                    VALUES (?, ?, ?, 'student', ?, 1)
                """, (
                    username, password_hash, salt, student_id
                ))

                created_accounts.append({
                    "student_id": student_id,
                    "username": username,
                    "temporary_password": password
                })

            except sqlite3.IntegrityError:
                continue

        conn.commit()

    finally:
        conn.close()

    return created_accounts

def provision_admin(username, password):
    """Create or securely update the cloud Admin account."""
    create_users_table()

    if not username or len(password) < 10:
        raise ValueError("Admin username or password is invalid.")

    salt = secrets.token_hex(16)
    password_hash = hash_password(password, salt)

    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()

    try:
        cursor.execute(
            "SELECT role FROM users WHERE username = ?",
            (username,)
        )
        existing = cursor.fetchone()

        if existing:
            if existing[0] != "admin":
                raise ValueError(
                    "This username already belongs to a non-admin account."
                )

            cursor.execute("""
                UPDATE users
                SET password_hash = ?, salt = ?,
                    must_change_password = 0
                WHERE username = ? AND role = 'admin'
            """, (password_hash, salt, username))

        else:
            cursor.execute("""
                INSERT INTO users
                (username, password_hash, salt, role,
                 student_id, must_change_password)
                VALUES (?, ?, ?, 'admin', NULL, 0)
            """, (username, password_hash, salt))

        conn.commit()
        return True

    finally:
        conn.close()
