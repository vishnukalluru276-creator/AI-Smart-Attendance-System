

import cv2
import os
import json
from datetime import datetime
from database import connect_db

MODEL_PATH = "trainer/trainer.yml"
LABELS_PATH = "trainer/labels.json"

# Check model files
if not os.path.exists(MODEL_PATH) or not os.path.exists(LABELS_PATH):
    print("Trained model not found!")
    raise SystemExit

# Load trained model
recognizer = cv2.face.LBPHFaceRecognizer_create()
recognizer.read(MODEL_PATH)

# Load student labels
with open(LABELS_PATH, "r") as file:
    label_names = json.load(file)

# Load student names from database
conn = connect_db()
cursor = conn.cursor()
cursor.execute("SELECT student_id, name FROM students")
student_names = dict(cursor.fetchall())

# Get students already marked present today
today = datetime.now().strftime("%Y-%m-%d")

cursor.execute(
    "SELECT student_id FROM attendance WHERE attendance_date = ?",
    (today,)
)
already_marked = {row[0] for row in cursor.fetchall()}
conn.close()

# Face detector
face_detector = cv2.CascadeClassifier(
    cv2.data.haarcascades +
    "haarcascade_frontalface_default.xml"
)

# Open webcam
camera = cv2.VideoCapture(0)

if not camera.isOpened():
    print("Webcam not detected!")
    raise SystemExit

CONFIDENCE_THRESHOLD = 45

# Require several consecutive detections before marking
confirmation_counts = {}
marked_this_session = set()

print("Automatic attendance started.")
print("Press Q to close the camera.")

while True:
    success, frame = camera.read()

    if not success:
        print("Cannot read webcam.")
        break

    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)

    detected_faces = face_detector.detectMultiScale(
        gray,
        scaleFactor=1.2,
        minNeighbors=5,
        minSize=(80, 80)
    )

    # Track students seen in this frame
    seen_students = set()

    for (x, y, w, h) in detected_faces:

        face_image = gray[y:y+h, x:x+w]
        face_image = cv2.resize(face_image, (200, 200))

        label, confidence = recognizer.predict(face_image)

        student_id = label_names.get(str(label))

        if (
            confidence <= CONFIDENCE_THRESHOLD
            and student_id in student_names
        ):
            student_name = student_names[student_id]
            seen_students.add(student_id)

            confirmation_counts[student_id] = (
                confirmation_counts.get(student_id, 0) + 1
            )

            display_text = f"{student_name} - Checking"
            box_color = (0, 255, 255)

            # Confirm recognition across multiple frames
            if confirmation_counts[student_id] >= 5:

                if (
                    student_id not in already_marked
                    and student_id not in marked_this_session
                ):
                    attendance_date = datetime.now().strftime("%Y-%m-%d")
                    attendance_time = datetime.now().strftime("%H:%M:%S")

                    conn = connect_db()
                    cursor = conn.cursor()

                    cursor.execute(
                        """
                        INSERT OR IGNORE INTO attendance
                        (student_id, attendance_date, attendance_time)
                        VALUES (?, ?, ?)
                        """,
                        (student_id, attendance_date, attendance_time)
                    )

                    was_inserted = cursor.rowcount == 1
                    conn.commit()
                    conn.close()

                    marked_this_session.add(student_id)
                    already_marked.add(student_id)

                    if was_inserted:
                        print(
                            f"Attendance marked: {student_name} "
                            f"({student_id}) at {attendance_time}"
                        )
                    else:
                        print(f"Already marked: {student_name}")

                display_text = f"{student_name} - Present"
                box_color = (0, 255, 0)

        else:
            display_text = "Unknown"
            box_color = (0, 0, 255)

        cv2.rectangle(
            frame,
            (x, y),
            (x + w, y + h),
            box_color,
            2
        )

        cv2.putText(
            frame,
            display_text,
            (x, y - 10),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.65,
            box_color,
            2
        )

    # Reset confirmation when a student is no longer detected
    for student_id in list(confirmation_counts.keys()):
        if student_id not in seen_students:
            confirmation_counts[student_id] = 0

    cv2.imshow("AI Smart Attendance System", frame)

    if cv2.waitKey(1) & 0xFF == ord("q"):
        break

camera.release()
cv2.destroyAllWindows()

print("Attendance system stopped.")
