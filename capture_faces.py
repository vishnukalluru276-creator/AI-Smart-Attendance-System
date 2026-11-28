
import cv2
import os
from database import connect_db

# Check whether the student is registered
student_id = input("Enter Student ID: ").strip()

conn = connect_db()
cursor = conn.cursor()

cursor.execute(
    "SELECT student_id, name FROM students WHERE student_id = ?",
    (student_id,)
)

student = cursor.fetchone()
conn.close()

if student is None:
    print("Student not found! Register the student first.")
    exit()

student_name = student[1]

print("Student:", student_name)
print("Opening webcam...")

# Create student dataset folder
save_folder = os.path.join("dataset", student_id)
os.makedirs(save_folder, exist_ok=True)

# Find the next image number if images already exist
existing = [
    f for f in os.listdir(save_folder)
    if f.lower().endswith((".jpg", ".png"))
]
image_count = len(existing)

# Load face detector
face_detector = cv2.CascadeClassifier(
    cv2.data.haarcascades +
    "haarcascade_frontalface_default.xml"
)

# Open webcam
camera = cv2.VideoCapture(0)

if not camera.isOpened():
    print("Webcam not detected!")
    exit()

print("Look at the camera.")
print("Press Q to stop capturing.")

captured = 0
frame_count = 0
target_images = 50

while captured < target_images:
    success, frame = camera.read()

    if not success:
        print("Cannot read webcam.")
        break

    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)

    faces = face_detector.detectMultiScale(
        gray,
        scaleFactor=1.2,
        minNeighbors=5,
        minSize=(80, 80)
    )

    for (x, y, w, h) in faces:
        cv2.rectangle(
            frame, (x, y), (x+w, y+h),
            (0, 255, 0), 2
        )

        frame_count += 1

        # Save one image every 5 detected frames
        if frame_count % 5 == 0:
            face_image = gray[y:y+h, x:x+w]
            face_image = cv2.resize(face_image, (200, 200))

            image_count += 1
            image_path = os.path.join(
                save_folder,
                f"{student_id}_{image_count}.jpg"
            )

            cv2.imwrite(image_path, face_image)
            captured += 1

    cv2.putText(
        frame,
        f"Images: {captured}/{target_images}",
        (20, 40),
        cv2.FONT_HERSHEY_SIMPLEX,
        1, (0, 255, 0), 2
    )

    cv2.imshow("AI Smart Attendance - Face Capture", frame)

    if cv2.waitKey(1) & 0xFF == ord("q"):
        break

camera.release()
cv2.destroyAllWindows()

print(f"Capture completed! Saved {captured} new images.")
print("Folder:", save_folder)
