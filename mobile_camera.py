
import cv2
import os
import json
import hashlib
import streamlit as st
import numpy as np
from auto_training import request_training
from datetime import datetime
from database import connect_db


MODEL_PATH = "trainer/trainer.yml"
LABELS_PATH = "trainer/labels.json"
CONFIDENCE_THRESHOLD = 45


def get_face_detector():
    return cv2.CascadeClassifier(
        cv2.data.haarcascades
        + "haarcascade_frontalface_default.xml"
    )


def get_face_from_photo(photo):
    image_bytes = photo.getvalue()

    image_array = np.frombuffer(
        image_bytes, dtype=np.uint8
    )

    frame = cv2.imdecode(
        image_array, cv2.IMREAD_COLOR
    )

    if frame is None:
        return None, None

    gray = cv2.cvtColor(
        frame, cv2.COLOR_BGR2GRAY
    )

    detector = get_face_detector()

    faces = detector.detectMultiScale(
        gray,
        scaleFactor=1.2,
        minNeighbors=5,
        minSize=(80, 80)
    )

    if len(faces) != 1:
        return None, None

    x, y, w, h = faces[0]

    face = gray[y:y+h, x:x+w]
    face = cv2.resize(face, (200, 200))

    return face, image_bytes



def mobile_face_capture(student_id):

    st.subheader("📸 Register Face Samples")
    st.write("Capture your face to improve recognition.")

    photo = st.camera_input(
        "Capture your face for registration",
        key="mobile_face_registration"
    )

    if photo is None:
        return

    face, image_bytes = get_face_from_photo(photo)

    if face is None:
        st.error(
            "Please capture a photo with exactly one visible face."
        )
        return

    photo_hash = hashlib.sha256(image_bytes).hexdigest()

    if "saved_mobile_photos" not in st.session_state:
        st.session_state.saved_mobile_photos = set()

    if photo_hash in st.session_state.saved_mobile_photos:
        st.info("This photo has already been saved.")
        return

    st.success("One face detected successfully.")

    if st.button("Save Face Photo", key="save_mobile_face"):

        folder = os.path.join(
            "dataset", str(student_id)
        )

        os.makedirs(folder, exist_ok=True)

        existing_numbers = []

        for filename in os.listdir(folder):
            if filename.lower().endswith(".jpg"):
                try:
                    number = int(
                        os.path.splitext(filename)[0].split("_")[-1]
                    )
                    existing_numbers.append(number)
                except ValueError:
                    pass

        image_number = (
            max(existing_numbers) + 1
            if existing_numbers else 1
        )

        image_path = os.path.join(
            folder,
            f"{student_id}_{image_number}.jpg"
        )

        if cv2.imwrite(image_path, face):

            st.session_state.saved_mobile_photos.add(
                photo_hash
            )

            # Schedule automatic face model training
            request_training()

            st.success("Face photo saved successfully!")

            st.info(
                "Automatic face model training scheduled. "
                "Training starts after 60 seconds without new uploads."
            )

        else:
            st.error("Could not save the face photo.")

def mobile_face_attendance(student_id):

    st.subheader("📱 Mark Attendance Using Mobile")
    st.write("Look directly at your mobile camera.")

    photo = st.camera_input(
        "Capture your face to mark attendance",
        key="mobile_attendance_camera"
    )

    if photo is None:
        return

    face, image_bytes = get_face_from_photo(photo)

    if face is None:
        st.error(
            "Please capture a photo with exactly one visible face."
        )
        return

    photo_hash = hashlib.sha256(image_bytes).hexdigest()

    st.success("Face detected. Ready for verification.")

    if st.button(
        "Verify Face & Mark Attendance",
        key="verify_mobile_" + photo_hash[:12]
    ):

        if not os.path.exists(MODEL_PATH):
            st.error("Trained face model not found. Contact admin.")
            return

        if not os.path.exists(LABELS_PATH):
            st.error("Student labels file not found. Contact admin.")
            return

        try:
            recognizer = cv2.face.LBPHFaceRecognizer_create()
            recognizer.read(MODEL_PATH)

            with open(LABELS_PATH, "r") as file:
                label_names = json.load(file)

            label, confidence = recognizer.predict(face)
            recognized_id = label_names.get(str(label))

            st.write("DEBUG INFORMATION")
            st.write("Predicted label:", label)
            st.write("Recognized student ID:", recognized_id)
            st.write("Logged-in student ID:", student_id)
            st.write("Confidence score:", round(float(confidence), 2))
            st.write("Allowed confidence:", CONFIDENCE_THRESHOLD)

            recognized_id = label_names.get(str(label))

            if (
                recognized_id is None
                or str(recognized_id) != str(student_id)
                or confidence > CONFIDENCE_THRESHOLD
            ):
                st.error(
                    "Face verification failed. "
                    "Your face does not match your logged-in account."
                )
                return

            conn = connect_db()
            cursor = conn.cursor()

            cursor.execute(
                """
                SELECT student_id, name
                FROM students
                WHERE student_id = ?
                """,
                (student_id,)
            )

            student = cursor.fetchone()

            if student is None:
                conn.close()
                st.error("Student account not found.")
                return

            student_name = student[1]

            today = datetime.now().strftime("%Y-%m-%d")
            current_time = datetime.now().strftime("%H:%M:%S")

            cursor.execute(
                """
                SELECT 1
                FROM attendance
                WHERE student_id = ?
                AND attendance_date = ?
                """,
                (student_id, today)
            )

            already_marked = cursor.fetchone()

            if already_marked:
                conn.close()
                st.warning(
                    "Your attendance is already marked for today."
                )
                return

            cursor.execute(
                """
                INSERT OR IGNORE INTO attendance
                (student_id, attendance_date, attendance_time)
                VALUES (?, ?, ?)
                """,
                (student_id, today, current_time)
            )

            inserted = cursor.rowcount == 1

            conn.commit()
            conn.close()

            if inserted:
                st.success(
                    f"Attendance marked successfully! "
                    f"Welcome, {student_name}."
                )
                st.write("Date:", today)
                st.write("Time:", current_time)
            else:
                st.warning(
                    "Attendance was already recorded."
                )

        except Exception as error:
            st.error(
                f"Attendance error: {error}"
            )
