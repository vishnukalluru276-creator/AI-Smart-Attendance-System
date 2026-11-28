# AI Smart Attendance System Using Face Recognition

## Project Overview
The AI Smart Attendance System is a Python-based application that uses face recognition technology to automate student attendance.

The system allows students to register their faces using a camera and mark attendance through facial recognition. It also provides separate Admin and Student dashboards.

## Features
- Admin and Student Login
- Student Registration and Management
- Face Registration Using Camera
- Automatic Face Model Training
- Face Recognition-Based Attendance
- Mobile Camera Support
- Duplicate Attendance Prevention
- Student Attendance History
- Admin Attendance Management
- Date-Range Attendance Reports
- CSV and Excel Report Downloads
- Password Hashing and Authentication

## Technologies Used
- Python
- Streamlit
- OpenCV (LBPH Face Recognizer)
- NumPy
- Pandas
- SQLite
- Pillow
- OpenPyXL

## Project Structure

```text
AI_Smart_Attendance/
│
├── register_student.py
├── auth.py
├── database.py
├── mobile_camera.py
├── auto_training.py
├── train_model.py
├── recognize_face.py
├── capture_faces.py
├── create_admin.py
├── view_attendance.py
├── requirements.txt
└── .gitignore
```

## Installation and Setup

### 1. Clone the Repository

```bash
git clone https://github.com/vishnukalluru276-creator/AI-Smart-Attendance-System.git
```

### 2. Open the Project Folder

```bash
cd AI-Smart-Attendance-System
```

### 3. Create a Virtual Environment

```bash
python -m venv venv
```

### 4. Activate the Virtual Environment

Windows:

```bash
venv\Scripts\activate
```

### 5. Install Required Packages

```bash
pip install -r requirements.txt
```

### 6. Create Admin Account

```bash
python create_admin.py
```

### 7. Run the Application

```bash
python -m streamlit run register_student.py
```

Open the local URL displayed in the terminal.

## How It Works

1. Admin creates and manages student accounts.
2. Students log in to their accounts.
3. Students register their face images.
4. The system automatically trains the face recognition model.
5. Students mark attendance using face recognition.
6. Admin can view attendance records and download reports.

## Security and Privacy

- Passwords are stored using PBKDF2-HMAC password hashing.
- Student face images and attendance database files are excluded from Git.
- Authentication is provided for Admin and Student users.

## Future Enhancements
- Improved face recognition accuracy.
- Liveness detection to prevent photo-based attendance.
- Cloud database integration.
- Advanced attendance analytics.

## Developer
Developed as a B.Tech final-year project.

**Project Name:** AI Smart Attendance System Using Face Recognition

**GitHub:** https://github.com/vishnukalluru276-creator/AI-Smart-Attendance-System
# AI-Smart-Attendance-System
Face Recognition Based Smart Attendance System using Python
