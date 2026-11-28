

import os
import json
import time
import threading
import traceback

from datetime import datetime

from database import sync_face_registration_from_model

TRAINER_FOLDER = "trainer"
REQUEST_FILE = os.path.join(TRAINER_FOLDER, "training_request.json")
STATUS_FILE = os.path.join(TRAINER_FOLDER, "training_status.json")
LABELS_FILE = os.path.join(TRAINER_FOLDER, "labels.json")

WAIT_SECONDS = 60
CHECK_INTERVAL = 3

_worker_started = False
_worker_lock = threading.Lock()


def save_status(status, message):
    os.makedirs(TRAINER_FOLDER, exist_ok=True)

    data = {
        "status": status,
        "message": message,
        "updated_at": datetime.now().strftime(
            "%Y-%m-%d %H:%M:%S"
        )
    }

    temp_file = STATUS_FILE + ".tmp"

    with open(temp_file, "w") as file:
        json.dump(data, file, indent=4)

    os.replace(temp_file, STATUS_FILE)


def request_training():
    os.makedirs(TRAINER_FOLDER, exist_ok=True)

    request = {
        "requested_at": time.time()
    }

    temp_file = REQUEST_FILE + ".tmp"

    with open(temp_file, "w") as file:
        json.dump(request, file)

    os.replace(temp_file, REQUEST_FILE)

    save_status(
        "pending",
        "New face photos detected. Training is scheduled."
    )


def get_training_status():
    if not os.path.exists(STATUS_FILE):
        return {
            "status": "not_trained",
            "message": "No training information available."
        }

    try:
        with open(STATUS_FILE, "r") as file:
            return json.load(file)
    except Exception:
        return {
            "status": "unknown",
            "message": "Could not read training status."
        }


def training_worker():
    while True:
        try:
            if os.path.exists(REQUEST_FILE):

                with open(REQUEST_FILE, "r") as file:
                    request = json.load(file)

                requested_at = request.get(
                    "requested_at", time.time()
                )

                if time.time() - requested_at >= WAIT_SECONDS:

                    processing_file = REQUEST_FILE + ".processing"

                    try:
                        os.replace(REQUEST_FILE, processing_file)
                    except FileNotFoundError:
                        time.sleep(CHECK_INTERVAL)
                        continue

                    save_status(
                        "training",
                        "Automatic face model training is running."
                    )

                    try:
                        from train_model import train_model

                        train_model()

                        if not os.path.exists(LABELS_FILE):
                            raise RuntimeError(
                                "Trained labels file not found."
                            )
                        train_model()

                        if not os.path.exists(os.path.join(TRAINER_FOLDER, "trainer.yml")):
                          raise RuntimeError("Trained face model file not found.")

                        if os.path.getsize(os.path.join(TRAINER_FOLDER, "trainer.yml")) == 0:
                          raise RuntimeError("Trained face model file is empty.")
                        with open(LABELS_FILE, "r") as file:
                            label_names = json.load(file)

                        if not label_names:
                            raise RuntimeError(
                                "No students found in trained model."
                            )

                        sync_face_registration_from_model(
                            label_names
                        )

                        save_status(
                            "success",
                            "Face model updated and registration status synchronized."
                        )

                    except Exception as error:
                        save_status(
                            "failed",
                            f"Training failed: {error}"
                        )
                        traceback.print_exc()

                    finally:
                        if os.path.exists(processing_file):
                            os.remove(processing_file)

        except Exception:
            traceback.print_exc()

        time.sleep(CHECK_INTERVAL)


def start_training_worker():
    global _worker_started

    with _worker_lock:
        if _worker_started:
            return

        worker = threading.Thread(
            target=training_worker,
            daemon=True,
            name="FaceModelTrainingWorker"
        )

        worker.start()
        _worker_started = True
