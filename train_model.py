
import cv2
import os
import json
import numpy as np

DATASET_PATH = "dataset"
TRAINER_PATH = "trainer"


def train_model():

    os.makedirs(TRAINER_PATH, exist_ok=True)

    if not hasattr(cv2, "face"):
        raise RuntimeError(
            "OpenCV face module is missing. "
            "Install opencv-contrib-python."
        )

    recognizer = cv2.face.LBPHFaceRecognizer_create()

    faces = []
    labels = []
    label_names = {}

    if not os.path.exists(DATASET_PATH):
        raise RuntimeError("Dataset folder does not exist.")

    student_folders = sorted(os.listdir(DATASET_PATH))
    current_label = 0

    for student_id in student_folders:

        folder = os.path.join(DATASET_PATH, student_id)

        if not os.path.isdir(folder):
            continue

        student_images = 0

        for image_name in sorted(os.listdir(folder)):

            image_path = os.path.join(folder, image_name)

            image = cv2.imread(
                image_path,
                cv2.IMREAD_GRAYSCALE
            )

            if image is None:
                continue

            image = cv2.resize(image, (200, 200))

            faces.append(image)
            labels.append(current_label)

            student_images += 1

        if student_images > 0:

            label_names[str(current_label)] = student_id

            print(
                f"{student_id}: {student_images} images"
            )

            current_label += 1

    if len(faces) == 0:
        raise RuntimeError(
            "No valid face images found in the dataset."
        )

    print("Face model training started...")

    recognizer.train(
        faces,
        np.array(labels)
    )

    temp_model = os.path.join(
        TRAINER_PATH,
        "trainer_temp.yml"
    )

    temp_labels = os.path.join(
        TRAINER_PATH,
        "labels_temp.json"
    )

    final_model = os.path.join(
        TRAINER_PATH,
        "trainer.yml"
    )

    final_labels = os.path.join(
        TRAINER_PATH,
        "labels.json"
    )

    try:

        recognizer.save(temp_model)

        with open(temp_labels, "w") as file:
            json.dump(
                label_names,
                file,
                indent=4
            )

        # Replace the old model after successful training.
        os.replace(temp_model, final_model)
        os.replace(temp_labels, final_labels)

        print("Face model training completed successfully.")
        print(f"Total students: {len(label_names)}")
        print(f"Total face images: {len(faces)}")

        return True

    finally:

        # Remove temporary files if they still exist.
        for path in (temp_model, temp_labels):
            if os.path.exists(path):
                os.remove(path)


if __name__ == "__main__":
    train_model()
