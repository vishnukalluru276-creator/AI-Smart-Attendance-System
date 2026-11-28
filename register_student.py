
import streamlit as st
import pandas as pd
import io

from datetime import date, timedelta
from io import BytesIO

from database import (
    connect_db,
    create_tables,
    get_students,
    get_face_registration_status
)
from auth import (
    verify_user,
    create_user,
    create_users_table,
    create_all_student_accounts,
    update_password,
    provision_admin
)

from mobile_camera import (
    mobile_face_capture,
    mobile_face_attendance

)
from auto_training import (
    start_training_worker,
    get_training_status
)
# ---------------- PAGE SETTINGS ----------------
st.set_page_config(
    page_title="AI Smart Attendance",
    page_icon="🎓",
    layout="wide"
)
start_training_worker()

create_tables()

# ---------------- LOGIN AND ACCESS CONTROL ----------------



create_users_table()
if "admin" in st.secrets:
    provision_admin(
        st.secrets["admin"]["username"].strip(),
        st.secrets["admin"]["password"]
    )

if "logged_in" not in st.session_state:
    st.session_state.logged_in = False

if "login_type" not in st.session_state:
    st.session_state.login_type = None


if not st.session_state.logged_in:

    st.title("🎓 AI Smart Attendance")
    st.subheader("Welcome! Select your login type")

    col1, col2 = st.columns(2)

    with col1:
        st.button(
            "🔐 Admin Login",
            key="admin_login_button",
            width="stretch",
            on_click=lambda: st.session_state.update(
                login_type="admin"
            )
        )

    with col2:
        st.button(
            "🎓 Student Login",
            key="student_login_button",
            width="stretch",
            on_click=lambda: st.session_state.update(
                login_type="student"
            )
        )

    if st.session_state.login_type == "admin":
        st.subheader("🔐 Admin Login")

    elif st.session_state.login_type == "student":
        st.subheader("🎓 Student Login")

    else:
        st.info("Please select Admin Login or Student Login.")

    if st.session_state.login_type in ["admin", "student"]:

        with st.form("login_form"):

            username = st.text_input("Username")
            password = st.text_input(
                "Password",
                type="password"
            )

            login_button = st.form_submit_button("Login")

            if login_button:

                user = verify_user(username.strip(), password)

                if user:

                    if user["role"] != st.session_state.login_type:
                        st.error("Wrong login type selected.")

                    else:
                        st.session_state.logged_in = True
                        st.session_state.user = user
                        st.rerun()

                else:
                    st.error("Invalid username or password.")

    st.stop()


# ---------------- LOGGED-IN USER ----------------

user = st.session_state.user

# First login password change for students

if (
    user["role"] == "student"
    and user.get("must_change_password", 0) == 1
):

    st.title("🔐 Change Your Password")

    st.info("Please change your temporary password before continuing.")

    with st.form("first_password_change"):

        new_password = st.text_input(
            "New Password",
            type="password"
        )

        confirm_password = st.text_input(
            "Confirm New Password",
            type="password"
        )

        submitted = st.form_submit_button("Update Password")

        if submitted:

            if len(new_password) < 10:
                st.error("Password must have at least 10 characters.")

            elif new_password != confirm_password:
                st.error("Passwords do not match.")

            else:
                success = update_password(
                    user["username"],
                    new_password
                )

                if success:
                    st.session_state.user["must_change_password"] = 0
                    st.success("Password changed successfully!")
                    st.rerun()
                else:
                    st.error("Password update failed.")

    st.stop()


st.sidebar.success(f"Logged in: {user['username']}")
st.sidebar.caption(f"Role: {user['role'].upper()}")

if st.sidebar.button("Logout"):

    st.session_state.logged_in = False
    st.session_state.pop("user", None)
    st.session_state.login_type = None

    st.rerun()



# ---------------- STUDENT DASHBOARD ----------------

if user["role"] == "student":

    st.title("🎓 Student Dashboard")
    st.write("Welcome! Manage your face registration and attendance.")

    student_id = user["student_id"]

    face_status = get_face_registration_status(student_id)

    if face_status == "registered":
        st.success("Your face is registered successfully!")
    else:
        st.warning("Your face registration is not completed.")

    st.divider()

    student_action = st.radio(
        "Choose an option",
        [
            "Mark Attendance",
            "Register / Update Face"
        ],
        horizontal=True
    )

    if student_action == "Register / Update Face":

        st.subheader("📸 Face Registration")

        st.info(
            "Capture additional face photos to improve recognition. "
            "You can register more photos even if your face is already registered."
        )

        mobile_face_capture(student_id)

    elif student_action == "Mark Attendance":

        st.subheader("📱 Mark Attendance")

        if face_status == "registered":
            mobile_face_attendance(student_id)
        else:
            st.warning(
                "Please complete face registration and wait "
                "for model training before marking attendance."
            )

    st.divider()

    # STUDENT ATTENDANCE HISTORY
    st.subheader("📋 My Attendance History")

    student_id = user["student_id"]

    conn = connect_db()

    student = pd.read_sql_query(
        """
        SELECT student_id, name
        FROM students
        WHERE student_id = ?
        """,
        conn,
        params=(student_id,)
    )

    records = pd.read_sql_query(
        """
        SELECT attendance_date, attendance_time
        FROM attendance
        WHERE student_id = ?
        ORDER BY attendance_date DESC
        """,
        conn,
        params=(student_id,)
    )

    conn.close()

    if student.empty:

        st.error(
            "Your student account is not linked to a registered student."
        )

    else:

        st.subheader(f"Hello, {student.iloc[0]['name']}")

        total_days = len(records)

        col1, col2 = st.columns(2)

        col1.metric("Attendance Days", total_days)

        if total_days > 0:
            col2.metric(
                "Last Present",
                records.iloc[0]["attendance_date"]
            )
        else:
            col2.metric("Last Present", "Not available")

        st.divider()

        if records.empty:
            st.info("No attendance records found.")
        else:
            st.dataframe(
                records,
                use_container_width=True,
                hide_index=True
            )

    st.stop()


# ---------------- ADMIN ACCESS CONTROL ----------------

if user["role"] != "admin":
    st.error("Access denied.")
    st.stop()
    # Automatic Face Model Training Status

st.subheader("🤖 Automatic Face Model Training")

training_info = get_training_status()

training_status = training_info.get("status", "not_trained")
training_message = training_info.get(
    "message",
    "No training information available."
)

if training_status == "pending":
    st.warning("⏳ " + training_message)

elif training_status == "training":
    st.info("🔄 " + training_message)

elif training_status == "success":
    st.success("✅ " + training_message)

elif training_status == "failed":
    st.error("❌ " + training_message)

else:
    st.info(training_message)

st.caption(
    "Last update: "
    + training_info.get("updated_at", "Not available")
)


# ---------------- ADMIN DASHBOARD ----------------

# Keep your existing DESIGN, DATABASE FUNCTIONS,
# SIDEBAR MENU, DASHBOARD, REGISTRATION, ACCOUNTS,
# ATTENDANCE RECORDS AND REPORTS code below unchanged.

# ---------------- ADMIN ACCESS CONTROL ----------------

if user["role"] != "admin":

    st.error("Access denied.")

    st.stop()


# ---------------- ADMIN DASHBOARD ----------------

# Your existing Admin Dashboard code starts here.
# Keep your existing DESIGN, DATABASE FUNCTIONS,
# SIDEBAR MENU, DASHBOARD, REGISTRATION, ACCOUNTS,
# ATTENDANCE RECORDS AND REPORTS code unchanged.

# ---------------- DESIGN ----------------

st.markdown("""
<style>
/* Main website background */
.stApp {
    background-color: #f5f8fc !important;
}

/* Main text colour */
.stApp,
.stApp p,
.stApp label,
.stApp span,
.stApp li,
.stMarkdown {
    color: #1e293b !important;
}

/* Sidebar */
[data-testid="stSidebar"] {
    background-color: #eaf2ff !important;
}

[data-testid="stSidebar"] * {
    color: #183b63 !important;
}

/* Headings */
h1, h2, h3, h4 {
    color: #183b63 !important;
}

/* Dashboard metrics */
[data-testid="stMetricLabel"],
[data-testid="stMetricValue"],
[data-testid="stMetricDelta"] {
    color: #183b63 !important;
}

/* Metric cards */
.metric-card {
    background-color: white !important;
    color: #183b63 !important;
    padding: 18px;
    border-radius: 12px;
    border: 1px solid #e0e8f2;
}

/* Input fields */
input, textarea {
    background-color: white !important;
    color: #1e293b !important;
}
</style>
""", unsafe_allow_html=True)

# ---------------- DATABASE FUNCTIONS ----------------
def get_students():
    conn = connect_db()
    df = pd.read_sql_query(
        "SELECT student_id, name, registration_date FROM students ORDER BY name",
        conn
    )
    conn.close()
    return df


def get_attendance():
    conn = connect_db()
    df = pd.read_sql_query("""
        SELECT
            students.student_id,
            students.name,
            attendance.attendance_date,
            attendance.attendance_time
        FROM attendance
        JOIN students
        ON students.student_id = attendance.student_id
        ORDER BY attendance.attendance_date DESC,
                 attendance.attendance_time DESC
    """, conn)
    conn.close()
    return df


# ---------------- SIDEBAR ----------------
st.sidebar.title("🎓 AI Smart Attendance")
st.sidebar.caption("Face Recognition Attendance System")

page = st.sidebar.radio(
    "MAIN MENU",
    [
        "Dashboard",
        "Register Student",
        "Bulk Registration",
        "Import Existing Students",
        "Student Directory",
        "Student Accounts",
        "Attendance Records",
        "Reports"
    ]
)
st.sidebar.divider()
st.sidebar.caption("AI Smart Attendance System | Python + OpenCV")


# ---------------- DASHBOARD ----------------
if page == "Dashboard":

    st.title("📊 Dashboard")
    st.write("Welcome to your AI Smart Attendance System.")

    students = get_students()
    attendance = get_attendance()

    selected_date = st.date_input(
        "Select attendance date",
        value=date.today()
    )

    selected_date_text = selected_date.strftime("%Y-%m-%d")

    today_records = attendance[
        attendance["attendance_date"] == selected_date_text
    ]

    total_students = len(students)
    present_students = today_records["student_id"].nunique()
    absent_students = max(total_students - present_students, 0)

    attendance_rate = (
        (present_students / total_students) * 100
        if total_students > 0 else 0
    )

    # Dashboard metrics
    col1, col2, col3, col4 = st.columns(4)

    col1.metric("Total Students", total_students)
    col2.metric("Present", present_students)
    col3.metric("Absent", absent_students)
    col4.metric("Attendance Rate", f"{attendance_rate:.1f}%")

    st.divider()

    left, right = st.columns(2)

    with left:
        st.subheader("Attendance Summary")

        summary = pd.DataFrame({
            "Status": ["Present", "Absent"],
            "Students": [present_students, absent_students]
        })

        if total_students > 0:
            st.bar_chart(
                summary.set_index("Status"),
                y="Students"
            )
        else:
            st.info("Register students to see attendance statistics.")

    with right:
        st.subheader("Recent Attendance")

        if not today_records.empty:
            st.dataframe(
                today_records[
                    ["student_id", "name", "attendance_time"]
                ],
                use_container_width=True,
                hide_index=True
            )
        else:
            st.info("No attendance records for this date.")

    st.divider()
    st.subheader("Last 7 Days Attendance")

    if not attendance.empty:
        attendance["attendance_date"] = pd.to_datetime(
            attendance["attendance_date"]
        )

        seven_days_ago = pd.Timestamp(date.today() - timedelta(days=6))

        recent = attendance[
            attendance["attendance_date"] >= seven_days_ago
        ]

        daily = (
            recent.groupby("attendance_date")["student_id"]
            .nunique()
            .reset_index(name="Present Students")
        )

        st.line_chart(
            daily.set_index("attendance_date"),
            y="Present Students"
        )
    else:
        st.info("Attendance history will appear here after students are marked present.")


# ---------------- REGISTER STUDENT ----------------
elif page == "Register Student":

    st.title("➕ Register New Student")
    st.write("Add student details to the attendance database.")

    with st.form("student_registration_form"):

        student_id = st.text_input(
            "Student ID",
            placeholder="Example: STU002"
        ).strip().upper()

        student_name = st.text_input(
            "Student Name",
            placeholder="Enter full name"
        ).strip()

        submitted = st.form_submit_button(
            "Register Student",
            use_container_width=True
        )

        if submitted:

            if not student_id or not student_name:
                st.error("Please enter both Student ID and Student Name.")

            else:
                conn = connect_db()
                cursor = conn.cursor()

                try:
                    cursor.execute(
                        """
                        INSERT INTO students (student_id, name)
                        VALUES (?, ?)
                        """,
                        (student_id, student_name)
                    )

                    conn.commit()
                    st.success(
                        f"Student {student_name} registered successfully!"
                    )

                except Exception as error:
                    if "UNIQUE" in str(error):
                        st.error("This Student ID is already registered.")
                    else:
                        st.error(f"Registration failed: {error}")

                finally:
                    conn.close()

    st.info(
        "After registration, use capture_faces.py to capture the student's "
        "face images, then run train_model.py to update the recognition model."
    )


# ---------------- STUDENT DIRECTORY ----------------
elif page == "Student Directory":

    st.subheader("📤 Bulk Upload Students")

    uploaded_file = st.file_uploader(
        "Upload Student Excel File",
        type=["xlsx"]
    )

    if uploaded_file is not None:
        try:
            df = pd.read_excel(uploaded_file)

            required_columns = {"student_id", "name"}

            if not required_columns.issubset(df.columns):
                st.error("Excel must contain student_id and name columns.")
            else:
                if st.button("Register All Students"):
                    conn = connect_db()
                    cursor = conn.cursor()

                    inserted = 0
                    skipped = 0

                    for _, row in df.iterrows():
                        student_id = str(row["student_id"]).strip()
                        name = str(row["name"]).strip()

                        if not student_id or not name or student_id == "nan" or name == "nan":
                            skipped += 1
                            continue

                        cursor.execute(
                            """
                            INSERT OR IGNORE INTO students
                            (student_id, name, registration_date)
                            VALUES (?, ?, date('now'))
                            """,
                            (student_id, name)
                        )

                        if cursor.rowcount == 1:
                            inserted += 1
                        else:
                            skipped += 1

                    conn.commit()
                    conn.close()

                    st.success(f"{inserted} students registered successfully!")
                    st.warning(f"{skipped} duplicate or invalid records skipped.")

        except Exception as e:
            st.error(f"Error reading Excel file: {e}")


    st.title("👨‍🎓 Student Directory")

    students = get_students()

    search = st.text_input(
        "Search by Student ID or Name",
        placeholder="Enter student ID or name"
    )

    if search:
        students = students[
            students["student_id"].str.contains(
                search, case=False, na=False
            )
            | students["name"].str.contains(
                search, case=False, na=False
            )
        ]

    st.write(f"Students found: {len(students)}")

    st.dataframe(
    students,
    width="stretch",
    hide_index=True
)


# ---------------- ATTENDANCE RECORDS ----------------
elif page == "Attendance Records":

    st.title("📋 Attendance Records")

    attendance = get_attendance()

    if not attendance.empty:

        attendance["attendance_date"] = pd.to_datetime(
            attendance["attendance_date"]
        ).dt.date

        start_date = st.date_input(
            "From date",
            value=date.today() - timedelta(days=7),
            key="records_start"
        )

        end_date = st.date_input(
            "To date",
            value=date.today(),
            key="records_end"
        )

        if start_date > end_date:
            st.error("Start date cannot be after end date.")

        else:
            filtered = attendance[
                (attendance["attendance_date"] >= start_date)
                & (attendance["attendance_date"] <= end_date)
            ]

            st.write(f"Records found: {len(filtered)}")

            st.dataframe(
                filtered,
                use_container_width=True,
                hide_index=True
            )

    else:
        st.info("No attendance records found yet.")


# ---------------- STUDENT ACCOUNTS ----------------

elif page == "Student Accounts":

    st.title("🔐 Student Login Management")
    st.write("Only administrators can create student accounts.")

    # Show all registered students
    conn = connect_db()

    students = pd.read_sql_query(
        """
        SELECT student_id, name
        FROM students
        ORDER BY student_id ASC
        """,
        conn
    )

    conn.close()

    st.subheader("Create Accounts for All Students")

    st.write(
        "This creates login accounts only for students "
        "who do not already have an account."
    )

    if st.button("🚀 Create All Student Accounts"):

        accounts = create_all_student_accounts()

        st.session_state["new_student_accounts"] = accounts

        if accounts:
            st.success(
                f"{len(accounts)} student accounts created successfully!"
            )
        else:
            st.info("All registered students already have accounts.")

    # Display newly generated credentials
    if "new_student_accounts" in st.session_state:

        accounts = st.session_state["new_student_accounts"]

        if accounts:

            st.subheader("📥 Download Student Login Details")

            account_df = pd.DataFrame(accounts)

            st.dataframe(
                account_df,
                width="stretch",
                hide_index=True
            )

            excel_buffer = io.BytesIO()

            with pd.ExcelWriter(
                excel_buffer,
                engine="openpyxl"
            ) as writer:
                account_df.to_excel(
                    writer,
                    index=False,
                    sheet_name="Student Logins"
                )

            st.download_button(
                label="📥 Download Login Details (Excel)",
                data=excel_buffer.getvalue(),
                file_name="Student_Login_Details.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
            )

            st.warning(
                "Keep this Excel file private. "
                "It contains temporary student passwords."
            )

    st.divider()

    # Manual account creation
    st.subheader("Create Individual Student Account")

    if students.empty:

        st.info("Register students before creating login accounts.")

    else:

        with st.form("create_student_account"):

            student_id = st.selectbox(
                "Select Student",
                students["student_id"].tolist()
            )

            username = st.text_input(
                "Student Username",
                value=student_id
            ).strip()

            password = st.text_input(
                "Create Password",
                type="password"
            )

            confirm_password = st.text_input(
                "Confirm Password",
                type="password"
            )

            submitted = st.form_submit_button(
                "Create Student Account"
            )

            if submitted:

                if not username or len(password) < 10:
                    st.error(
                        "Username is required. Password must have at least 10 characters."
                    )

                elif password != confirm_password:
                    st.error("Passwords do not match.")

                else:

                    success = create_user(
                        username,
                        password,
                        "student",
                        student_id
                    )

                    if success:
                        st.success(
                            f"Login account created for {student_id}!"
                        )
                    else:
                        st.error(
                            "Username already exists. Choose another username."
                        )
elif page == "Bulk Registration":

    st.title("📥 Bulk Student Registration")

    st.write("Upload an Excel file containing student details.")

    uploaded_file = st.file_uploader(
        "Upload students.xlsx",
        type=["xlsx"]
    )

    if uploaded_file is not None:

        try:
            df = pd.read_excel(uploaded_file, dtype=str)

            required_columns = ["student_id", "name"]

            if not all(col in df.columns for col in required_columns):
                st.error("Excel must contain student_id and name columns.")

            else:
                df = df[required_columns].fillna("")
                df["student_id"] = df["student_id"].str.strip()
                df["name"] = df["name"].str.strip()

                st.subheader("Preview Student Details")
                st.dataframe(df)

                if st.button("Register All Students"):

                    conn = connect_db()
                    cursor = conn.cursor()

                    added = 0
                    skipped = 0

                    for _, row in df.iterrows():

                        student_id = row["student_id"]
                        name = row["name"]

                        if not student_id or not name:
                            skipped += 1
                            continue

                        cursor.execute(
                            """
                            INSERT OR IGNORE INTO students
                            (student_id, name)
                            VALUES (?, ?)
                            """,
                            (student_id, name)
                        )

                        if cursor.rowcount == 1:
                            added += 1
                        else:
                            skipped += 1

                    conn.commit()
                    conn.close()

                    st.success(f"{added} students registered successfully!")
                    st.warning(f"{skipped} rows skipped (duplicates or empty details).")

        except Exception as e:
            st.error(f"Error: {e}")

# ---------------- REPORTS ----------------
elif page == "Reports":

    st.title("📈 Attendance Reports")
    st.write("Generate and download detailed attendance reports.")

    students = get_students()
    attendance = get_attendance()

    if students.empty:
        st.info("Register students before generating reports.")

    else:

        st.subheader("📅 Select Report Period")

        col1, col2 = st.columns(2)

        with col1:
            start_date = st.date_input(
                "From Date",
                value=date.today() - timedelta(days=7),
                key="report_start_date"
            )

        with col2:
            end_date = st.date_input(
                "To Date",
                value=date.today(),
                key="report_end_date"
            )

        student_options = ["All Students"] + students[
            "student_id"
        ].tolist()

        selected_student = st.selectbox(
            "Select Student",
            student_options,
            key="report_student"
        )

        if start_date > end_date:

            st.error("Start date cannot be after end date.")

        else:

            # Prepare dates
            dates = pd.date_range(
                start=start_date,
                end=end_date
            )

            # Filter students
            if selected_student == "All Students":
                report_students = students.copy()
            else:
                report_students = students[
                    students["student_id"] == selected_student
                ].copy()

            # Prepare attendance lookup
            attendance_keys = set(
                zip(
                    attendance["student_id"].astype(str),
                    attendance["attendance_date"].astype(str)
                )
            )

            # Generate Present and Absent records
            report_rows = []

            for current_date in dates:

                date_text = current_date.strftime("%Y-%m-%d")

                for _, student in report_students.iterrows():

                    sid = str(student["student_id"])

                    status = (
                        "Present"
                        if (sid, date_text) in attendance_keys
                        else "Absent"
                    )

                    report_rows.append({
                        "Student ID": sid,
                        "Student Name": student["name"],
                        "Date": date_text,
                        "Status": status
                    })

            report = pd.DataFrame(report_rows)

            st.divider()
            st.subheader("📋 Detailed Attendance Report")

            st.dataframe(
                report,
                use_container_width=True,
                hide_index=True
            )

            # Summary
            total_present = (
                report["Status"] == "Present"
            ).sum()

            total_absent = (
                report["Status"] == "Absent"
            ).sum()

            col1, col2, col3 = st.columns(3)

            col1.metric("Total Records", len(report))
            col2.metric("Present", int(total_present))
            col3.metric("Absent", int(total_absent))

            # Daily summary
            daily_summary = (
                report.groupby(["Date", "Status"])
                .size()
                .unstack(fill_value=0)
                .reset_index()
            )

            if "Present" not in daily_summary.columns:
                daily_summary["Present"] = 0

            if "Absent" not in daily_summary.columns:
                daily_summary["Absent"] = 0

            daily_summary["Total Students"] = (
                daily_summary["Present"]
                + daily_summary["Absent"]
            )

            st.divider()
            st.subheader("📊 Daily Summary")

            st.dataframe(
                daily_summary,
                use_container_width=True,
                hide_index=True
            )

            # CSV Download
            csv_data = report.to_csv(
                index=False
            ).encode("utf-8")

            st.download_button(
                "⬇️ Download CSV Report",
                data=csv_data,
                file_name="attendance_report.csv",
                mime="text/csv"
            )

            # Excel Download
            excel_buffer = BytesIO()

            with pd.ExcelWriter(
                excel_buffer,
                engine="openpyxl"
            ) as writer:

                report.to_excel(
                    writer,
                    sheet_name="Attendance Details",
                    index=False
                )

                daily_summary.to_excel(
                    writer,
                    sheet_name="Daily Summary",
                    index=False
                )

            st.download_button(
                "📥 Download Complete Excel Report",
                data=excel_buffer.getvalue(),
                file_name="AI_Smart_Attendance_Report.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
            )

# ---------------- IMPORT EXISTING STUDENTS ----------------

if page == "Import Existing Students":

    st.title("📥 Import Existing Students")
    st.write("Import student records from your local CSV file.")

    uploaded_file = st.file_uploader(
        "Upload students_export.csv",
        type=["csv"],
        key="existing_students_csv"
    )

    if uploaded_file is not None:

        try:
            import_data = pd.read_csv(
                uploaded_file,
                dtype=str
            ).fillna("")

            required_columns = [
                "student_id",
                "name",
                "registration_date"
            ]

            if not all(col in import_data.columns
                       for col in required_columns):
                st.error("CSV must contain student_id, name and registration_date.")
                st.stop()

            import_data = import_data[required_columns]

            import_data["student_id"] = (
                import_data["student_id"].str.strip()
            )
            import_data["name"] = import_data["name"].str.strip()

            import_data = import_data[
                (import_data["student_id"] != "") &
                (import_data["name"] != "")
            ]

            import_data = import_data.drop_duplicates(
                subset=["student_id"],
                keep="first"
            )

            st.subheader("Preview")
            st.dataframe(import_data, use_container_width=True)

            st.write("Students ready to import:", len(import_data))

            if st.button("Import Students to Cloud Database"):

                from database import create_tables

                create_tables()

                conn = connect_db()
                cursor = conn.cursor()

                inserted = 0

                try:
                    for _, student in import_data.iterrows():

                        if student["registration_date"]:
                            cursor.execute("""
                                INSERT OR IGNORE INTO students
                                (student_id, name, registration_date)
                                VALUES (?, ?, ?)
                            """, (
                                student["student_id"],
                                student["name"],
                                student["registration_date"]
                            ))
                        else:
                            cursor.execute("""
                                INSERT OR IGNORE INTO students
                                (student_id, name)
                                VALUES (?, ?)
                            """, (
                                student["student_id"],
                                student["name"]
                            ))

                        inserted += cursor.rowcount

                    conn.commit()

                finally:
                    conn.close()

                # Create login accounts for students without accounts
                new_accounts = create_all_student_accounts()

                st.success(
                    f"Import completed! {inserted} new student records added."
                )

                st.success(
                    f"{len(new_accounts)} new student login accounts created."
                )

                if new_accounts:

                    credentials = pd.DataFrame(new_accounts)

                    csv_data = credentials.to_csv(
                        index=False
                    ).encode("utf-8")

                    st.download_button(
                        "Download Student Login Credentials",
                        data=csv_data,
                        file_name="student_login_credentials.csv",
                        mime="text/csv"
                    )

                    st.warning(
                        "Save this credentials file securely. "
                        "Students should change their temporary passwords "
                        "when they first log in."
                    )

        except Exception as e:
            st.error(f"Import failed: {e}")
