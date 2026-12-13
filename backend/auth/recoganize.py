import os
import time

import cv2


def _open_camera():
    for backend in (cv2.CAP_DSHOW, cv2.CAP_ANY):
        cam = cv2.VideoCapture(0, backend)
        if cam is not None and cam.isOpened():
            return cam
        if cam is not None:
            cam.release()
    return None


def AuthenticateFace(timeout_seconds=15, confidence_threshold=150):
    """
    Detects and recognizes a face using LBPH + Haar cascade.
    Returns 1 if recognized, 0 if not recognized, camera unavailable, or timeout.
    """
    flag = 0
    base_dir = os.path.dirname(os.path.abspath(__file__))
    trainer_path = os.path.join(base_dir, "trainer", "trainer.yml")
    cascade_path = os.path.join(base_dir, "haarcascade_frontalface_default.xml")

    try:
        recognizer = cv2.face.LBPHFaceRecognizer_create()
    except Exception as exc:
        print("OpenCV face module not available (cv2.face).", exc)
        return 0

    if not os.path.exists(trainer_path):
        print(f"Trainer file not found: {trainer_path}")
        return 0
    try:
        recognizer.read(trainer_path)
    except Exception as exc:
        print(f"Failed to read trainer file: {exc}")
        return 0

    face_cascade = cv2.CascadeClassifier(cascade_path)
    if face_cascade.empty():
        print(f"Haarcascade not loaded from {cascade_path}")
        return 0

    authorized_users = {
        0: "Prajwal",
    }

    cam = _open_camera()
    if cam is None:
        print("Camera could not be opened")
        return 0

    cam.set(cv2.CAP_PROP_FRAME_WIDTH, 320)
    cam.set(cv2.CAP_PROP_FRAME_HEIGHT, 240)

    width = cam.get(cv2.CAP_PROP_FRAME_WIDTH) or 320
    height = cam.get(cv2.CAP_PROP_FRAME_HEIGHT) or 240
    min_w = max(20, int(0.05 * width))
    min_h = max(20, int(0.05 * height))

    window_name = "Face Authentication"
    start_time = time.time()
    print("Starting face authentication. Press ESC to cancel.")

    try:
        while True:
            ret, img = cam.read()
            if not ret or img is None:
                print("Failed to grab frame")
                break

            gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
            faces = face_cascade.detectMultiScale(
                gray,
                scaleFactor=1.1,
                minNeighbors=3,
                minSize=(min_w, min_h),
            )

            if len(faces) == 0:
                cv2.putText(
                    img,
                    "Looking for face...",
                    (10, 30),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.7,
                    (0, 0, 255),
                    2,
                )

            for (x, y, w, h) in faces:
                cv2.rectangle(img, (x, y), (x + w, y + h), (0, 255, 0), 2)

                y1 = max(0, y)
                y2 = min(gray.shape[0], y + h)
                x1 = max(0, x)
                x2 = min(gray.shape[1], x + w)
                face_roi = gray[y1:y2, x1:x2]
                if face_roi.size == 0:
                    continue

                try:
                    user_id, confidence = recognizer.predict(face_roi)
                except Exception as exc:
                    print("Recognizer predict error:", exc)
                    confidence = 999.0
                    user_id = -1

                if confidence < confidence_threshold:
                    if user_id in authorized_users:
                        name = authorized_users[user_id]
                        flag = 1
                        cv2.putText(
                            img,
                            f"{name} (Authenticated)",
                            (x + 5, max(20, y - 5)),
                            cv2.FONT_HERSHEY_SIMPLEX,
                            0.7,
                            (0, 255, 0),
                            2,
                        )
                        print(f"Authenticated: {name}")
                        break
                    else:
                        cv2.putText(
                            img,
                            "Unauthorized User",
                            (x + 5, max(20, y - 5)),
                            cv2.FONT_HERSHEY_SIMPLEX,
                            0.7,
                            (0, 0, 255),
                            2,
                        )
                else:
                    cv2.putText(
                        img,
                        f"Unknown ({confidence:.1f})",
                        (x + 5, max(20, y - 5)),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.7,
                        (0, 0, 255),
                        2,
                    )

            cv2.imshow(window_name, img)
            try:
                cv2.setWindowProperty(window_name, cv2.WND_PROP_TOPMOST, 1)
            except Exception:
                pass

            k = cv2.waitKey(10) & 0xFF
            if k == 27 or flag == 1:
                break

            if time.time() - start_time > timeout_seconds:
                print("Timeout reached. No face recognized.")
                break
    finally:
        cam.release()
        cv2.destroyAllWindows()

    return flag
