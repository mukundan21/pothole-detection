# 🚦 RoadWatch — Pothole Detection & Complaint System

A complete end-to-end system: detect potholes with AI (YOLOv4 Tiny) and let citizens raise complaints via a web app.

---

## 📁 Folder Structure

```
pothole_project/
│
├── camera_video.py          ← Enhanced detection script (Part 1)
├── app.py                   ← Flask web backend (Part 2)
├── requirements.txt         ← All dependencies
│
├── project_files/           ← YOLOv4 model files (YOU PROVIDE THESE)
│   ├── yolov4_tiny.weights
│   ├── yolov4_tiny.cfg
│   └── obj.names
│
├── saved_potholes/          ← Auto-created by detection script
│   ├── images/              ← Annotated pothole JPGs
│   └── metadata/            ← JSON metadata per detection
│
├── static/
│   └── uploads/             ← Complaint images from web UI
│
├── templates/
│   ├── index.html           ← Complaint submission page
│   ├── success.html         ← Confirmation page
│   └── admin.html           ← Admin dashboard
│
└── complaints.db            ← SQLite database (auto-created)
```

---

## ⚙️ Setup & Installation

### 1. Install dependencies
```bash
pip install -r requirements.txt
```

### 2. Add your model files
Place these 3 files inside `project_files/`:
- `yolov4_tiny.weights`
- `yolov4_tiny.cfg`
- `obj.names`

---

## 🔍 Part 1 — Run Pothole Detection

```bash
python camera_video.py
```

Choose a mode:
- `1` — Detect from a video file  
- `2` — Live webcam detection  
- `3` — Pick an image from file picker

**What gets saved:**
```
saved_potholes/
  images/
    pothole_20260310_143210_Large.jpg    ← annotated frame
  metadata/
    pothole_20260310_143210_Large.json   ← GPS + severity info
```

Each JSON looks like:
```json
{
  "image_name": "pothole_20260310_143210_Large.jpg",
  "latitude": 13.0827,
  "longitude": 80.2707,
  "severity": "Large",
  "timestamp": "2026-03-10 14:32:10",
  "source": "webcam"
}
```

---

## 🌐 Part 2 — Run Web Complaint System

```bash
python app.py
```

Open your browser:

| Page | URL |
|------|-----|
| Submit Complaint | http://127.0.0.1:5000/ |
| Admin Dashboard  | http://127.0.0.1:5000/admin |
| REST API (GET)   | http://127.0.0.1:5000/api/complaints |

---

## 🔌 REST API

### POST `/api/complaints`
Submit a complaint via JSON:
```bash
curl -X POST http://127.0.0.1:5000/api/complaints \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Arjun Kumar",
    "phone": "9876543210",
    "location": "Anna Salai, Chennai",
    "severity": "Large",
    "latitude": 13.0827,
    "longitude": 80.2707
  }'
```

### GET `/api/complaints`
```bash
curl http://127.0.0.1:5000/api/complaints
curl http://127.0.0.1:5000/api/complaints?status=Pending
curl http://127.0.0.1:5000/api/complaints?limit=10
```

---

## ✨ Key Features

| Feature | Details |
|---------|---------|
| Smart saving | Cooldown timer prevents saving duplicate frames |
| Unique filenames | `pothole_YYYYMMDD_HHMMSS_Severity.jpg` |
| JSON metadata | GPS coordinates, severity, source, timestamp |
| Auto-fill form | Web form pre-populates from latest detection JSON |
| Admin dashboard | Filter by Pending/Resolved, toggle status inline |
| Image thumbnails | Uploaded photos shown in admin complaint list |
| REST API | Full CRUD via `/api/complaints` |
| SQLite database | Zero-config, runs locally |
