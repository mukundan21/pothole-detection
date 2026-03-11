"""
Pothole Detection System
Detects potholes from:
  1. Image file
  2. Video file
Uses YOLOv4 Tiny + OpenCV. Saves annotated images and JSON metadata.
"""

import cv2 as cv
import time
import geocoder
import os
import json
from datetime import datetime
from tkinter import Tk
from tkinter.filedialog import askopenfilename

# ─────────────────────────────────────────
# Load class names
# ─────────────────────────────────────────
with open(os.path.join("project_files", "obj.names"), "r") as f:
    class_names = [cname.strip() for cname in f.readlines()]

# ─────────────────────────────────────────
# Load YOLOv4 Tiny model
# ─────────────────────────────────────────
net = cv.dnn.readNet(
    "project_files/yolov4_tiny.weights",
    "project_files/yolov4_tiny.cfg"
)
model = cv.dnn_DetectionModel(net)
model.setInputParams(size=(416, 416), scale=1 / 255, swapRB=True)

# ─────────────────────────────────────────
# Detection thresholds
# ─────────────────────────────────────────
CONF_THRESHOLD = 0.5
NMS_THRESHOLD  = 0.4

# ─────────────────────────────────────────
# Output folders
# ─────────────────────────────────────────
IMAGES_PATH   = os.path.join("saved_potholes", "images")
METADATA_PATH = os.path.join("saved_potholes", "metadata")
os.makedirs(IMAGES_PATH,   exist_ok=True)
os.makedirs(METADATA_PATH, exist_ok=True)

# ─────────────────────────────────────────
# Get GPS location once at startup
# ─────────────────────────────────────────
g = geocoder.ip("me")
lat, lng = g.latlng if g.latlng else [None, None]


# ─────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────
def estimate_severity(w, h, frame_width, frame_height):
    """Classify pothole size relative to the full frame."""
    ratio = (w * h) / (frame_width * frame_height)
    if ratio < 0.02:
        return "Small"
    elif ratio < 0.06:
        return "Medium"
    else:
        return "Large"


def save_detection(frame, severity, source):
    """Save annotated frame + JSON metadata. Returns image filename."""
    ts         = datetime.now().strftime("%Y%m%d_%H%M%S")
    img_name   = f"pothole_{ts}_{severity}.jpg"
    json_name  = f"pothole_{ts}_{severity}.json"

    cv.imwrite(os.path.join(IMAGES_PATH, img_name), frame)

    metadata = {
        "image_name": img_name,
        "latitude":   lat,
        "longitude":  lng,
        "severity":   severity,
        "timestamp":  datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "source":     source
    }
    with open(os.path.join(METADATA_PATH, json_name), "w") as f:
        json.dump(metadata, f, indent=4)

    print(f"  [SAVED] {img_name}  |  Severity: {severity}  |  Source: {source}")
    return img_name


def draw_annotations(frame, box, severity, direction):
    """Draw bounding box + labels onto frame."""
    x, y, w, h = box
    cv.rectangle(frame, (x, y), (x + w, y + h), (0, 255, 0), 2)
    cv.putText(frame, f"Pothole ({direction})",
               (x, y - 10), cv.FONT_HERSHEY_SIMPLEX, 0.55, (255, 0, 0), 2)
    cv.putText(frame, f"Severity: {severity}",
               (x, y + h + 22), cv.FONT_HERSHEY_SIMPLEX, 0.6, (0, 165, 255), 2)


def open_file_dialog(mode):
    """Open a GUI file picker. mode='image' or 'video'."""
    root = Tk()
    root.withdraw()
    root.lift()
    if mode == "image":
        filetypes = [("Image Files", "*.jpg *.jpeg *.png *.bmp")]
        title     = "Select a pothole image"
    else:
        filetypes = [("Video Files", "*.mp4 *.avi *.mov *.mkv")]
        title     = "Select a pothole video"
    path = askopenfilename(title=title, filetypes=filetypes)
    root.destroy()
    return path


# ─────────────────────────────────────────
# Mode 1 — Detect from IMAGE
# ─────────────────────────────────────────
def detect_from_image(image_path):
    print(f"\n[IMAGE] Processing: {image_path}")

    img = cv.imread(image_path)
    if img is None:
        print("  ERROR: Cannot read image file.")
        return

    fh, fw = img.shape[:2]
    mid_x  = fw // 2

    classIds, scores, boxes = model.detect(img, CONF_THRESHOLD, NMS_THRESHOLD)
    pothole_count = 0

    for classId, score, box in zip(classIds, scores, boxes):
        x, y, w, h = box
        pothole_count += 1
        direction = "Left" if (x + w // 2) < mid_x else "Right"
        severity  = estimate_severity(w, h, fw, fh)

        draw_annotations(img, box, severity, direction)
        save_detection(img.copy(), severity, "image")

    # Counter overlay
    cv.putText(img, f"Potholes Detected: {pothole_count}",
               (20, 45), cv.FONT_HERSHEY_SIMPLEX, 1.1, (0, 0, 255), 3)

    # Save final annotated output
    out_path = "detected_image_output.jpg"
    cv.imwrite(out_path, img)
    print(f"\n  Total potholes: {pothole_count}")
    print(f"  Output saved  : {out_path}")
    print(f"  Metadata saved: saved_potholes/metadata/")

    cv.imshow("Pothole Detection — Image", img)
    cv.waitKey(0)
    cv.destroyAllWindows()


# ─────────────────────────────────────────
# Mode 2 — Detect from VIDEO
# ─────────────────────────────────────────
def detect_from_video(video_path):
    print(f"\n[VIDEO] Processing: {video_path}")

    cap = cv.VideoCapture(video_path)
    if not cap.isOpened():
        print("  ERROR: Cannot open video file.")
        return

    width  = int(cap.get(cv.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv.CAP_PROP_FRAME_HEIGHT))
    fps    = int(cap.get(cv.CAP_PROP_FPS)) or 20
    total_frames = int(cap.get(cv.CAP_PROP_FRAME_COUNT))
    mid_x  = width // 2

    # Output video writer
    out_writer = cv.VideoWriter(
        "detected_video_output.avi",
        cv.VideoWriter_fourcc(*"MJPG"),
        fps,
        (width, height)
    )

    SAVE_COOLDOWN_SEC = 3   # seconds between saves for same detection slot
    last_saved = {}         # {slot_idx: last_save_timestamp}

    frame_idx     = 0
    total_detected = 0

    print(f"  Resolution: {width}x{height}  |  FPS: {fps}  |  Frames: {total_frames}")
    print("  Press 'Q' to stop early.\n")

    while True:
        ret, frame = cap.read()
        if not ret:
            break

        frame_idx += 1
        classes, scores, boxes = model.detect(frame, CONF_THRESHOLD, NMS_THRESHOLD)

        pothole_count = 0
        now = time.time()

        for idx, (classid, score, box) in enumerate(zip(classes, scores, boxes)):
            x, y, w, h = box
            pothole_count += 1
            total_detected += 1

            direction = "Left" if (x + w // 2) < mid_x else "Right"
            severity  = estimate_severity(w, h, width, height)

            draw_annotations(frame, box, severity, direction)

            # Save with cooldown to avoid duplicate frames
            if now - last_saved.get(idx, 0) >= SAVE_COOLDOWN_SEC:
                save_detection(frame.copy(), severity, "video")
                last_saved[idx] = now

        # Frame counter + pothole overlay
        cv.putText(frame, f"Potholes: {pothole_count}",
                   (20, 45), cv.FONT_HERSHEY_SIMPLEX, 1.1, (0, 0, 255), 3)
        cv.putText(frame, f"Frame: {frame_idx}/{total_frames}",
                   (20, 85), cv.FONT_HERSHEY_SIMPLEX, 0.6, (200, 200, 200), 2)

        out_writer.write(frame)
        cv.imshow("Pothole Detection — Video (Q to quit)", frame)

        if cv.waitKey(1) & 0xFF == ord("q"):
            print("  Stopped early by user.")
            break

    cap.release()
    out_writer.release()
    cv.destroyAllWindows()

    print(f"\n  Total potholes detected : {total_detected}")
    print(f"  Output video saved      : detected_video_output.avi")
    print(f"  Annotated images saved  : saved_potholes/images/")
    print(f"  Metadata saved          : saved_potholes/metadata/")


# ─────────────────────────────────────────
# Main Menu
# ─────────────────────────────────────────
print()
print("╔══════════════════════════════════════╗")
print("║      POTHOLE DETECTION SYSTEM        ║")
print("║   YOLOv4-Tiny + OpenCV               ║")
print("╚══════════════════════════════════════╝")
print()
print("  1 — Detect from IMAGE file")
print("  2 — Detect from VIDEO file")
print()

try:
    mode = int(input("Enter mode (1 or 2): ").strip())
except ValueError:
    print("Invalid input. Please enter 1 or 2.")
    exit(1)

if mode == 1:
    print("\nOpening file picker for image...")
    path = open_file_dialog("image")
    if path:
        detect_from_image(path)
    else:
        print("No file selected.")

elif mode == 2:
    print("\nOpening file picker for video...")
    path = open_file_dialog("video")
    if path:
        detect_from_video(path)
    else:
        print("No file selected.")

else:
    print("Invalid option. Please run again and enter 1 or 2.")