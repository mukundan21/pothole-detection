"""
Pothole Complaint Web Application — Flask Backend
Handles image uploads, complaint storage, admin dashboard, and REST API.
"""

import os
import json
import glob
from datetime import datetime
from flask import (
    Flask, request, jsonify, render_template,
    redirect, url_for, flash
)
from flask_sqlalchemy import SQLAlchemy
from werkzeug.utils import secure_filename

# ─────────────────────────────────────────
# App configuration
# ─────────────────────────────────────────
app = Flask(__name__)
app.secret_key = "pothole_secret_2026"

BASE_DIR    = os.path.abspath(os.path.dirname(__file__))
UPLOAD_DIR  = os.path.join(BASE_DIR, "static", "uploads")
DB_PATH     = os.path.join(BASE_DIR, "complaints.db")
METADATA_DIR = os.path.join(BASE_DIR, "saved_potholes", "metadata")

ALLOWED_EXTENSIONS = {"jpg", "jpeg", "png"}

app.config["SQLALCHEMY_DATABASE_URI"]        = f"sqlite:///{DB_PATH}"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
app.config["UPLOAD_FOLDER"]                  = UPLOAD_DIR
app.config["MAX_CONTENT_LENGTH"]             = 16 * 1024 * 1024  # 16 MB

os.makedirs(UPLOAD_DIR, exist_ok=True)

db = SQLAlchemy(app)


# ─────────────────────────────────────────
# Database model
# ─────────────────────────────────────────
class Complaint(db.Model):
    __tablename__ = "complaints"

    id             = db.Column(db.Integer, primary_key=True)
    name           = db.Column(db.String(100), nullable=False)
    phone          = db.Column(db.String(20),  nullable=False)
    location       = db.Column(db.String(255), nullable=False)
    severity       = db.Column(db.String(20),  nullable=False)   # Small/Medium/Large
    image_path     = db.Column(db.String(255), nullable=True)
    status         = db.Column(db.String(20),  default="Pending")  # Pending/Resolved
    date_submitted = db.Column(db.DateTime,    default=datetime.utcnow)
    latitude       = db.Column(db.Float,       nullable=True)
    longitude      = db.Column(db.Float,       nullable=True)

    def to_dict(self):
        return {
            "id":             self.id,
            "name":           self.name,
            "phone":          self.phone,
            "location":       self.location,
            "severity":       self.severity,
            "image_path":     self.image_path,
            "status":         self.status,
            "date_submitted": self.date_submitted.strftime("%Y-%m-%d %H:%M:%S"),
            "latitude":       self.latitude,
            "longitude":      self.longitude,
        }


# Create tables on startup
with app.app_context():
    db.create_all()


# ─────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────
def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


def load_latest_metadata():
    """
    Load the most recent JSON metadata file from saved_potholes/metadata/.
    Returns dict or None.
    """
    if not os.path.exists(METADATA_DIR):
        return None
    json_files = sorted(glob.glob(os.path.join(METADATA_DIR, "*.json")), reverse=True)
    if not json_files:
        return None
    with open(json_files[0], "r") as f:
        return json.load(f)


def generate_complaint_id(db_id):
    return f"PCH-{db_id:05d}"


# ─────────────────────────────────────────
# Web routes
# ─────────────────────────────────────────

@app.route("/")
def index():
    """Main complaint submission page."""
    metadata = load_latest_metadata()  # pre-fill from last detection
    return render_template("index.html", metadata=metadata)


@app.route("/submit", methods=["POST"])
def submit_complaint():
    """Handle complaint form submission."""
    name     = request.form.get("name", "").strip()
    phone    = request.form.get("phone", "").strip()
    location = request.form.get("location", "").strip()
    severity = request.form.get("severity", "").strip()
    lat      = request.form.get("latitude")
    lng      = request.form.get("longitude")

    # Basic validation
    if not all([name, phone, location, severity]):
        flash("All fields are required.", "error")
        return redirect(url_for("index"))

    # Handle image upload
    image_path = None
    file = request.files.get("image")
    if file and file.filename and allowed_file(file.filename):
        filename   = secure_filename(file.filename)
        timestamp  = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename   = f"{timestamp}_{filename}"
        save_path  = os.path.join(app.config["UPLOAD_FOLDER"], filename)
        file.save(save_path)
        image_path = f"uploads/{filename}"

    # Save to database
    complaint = Complaint(
        name      = name,
        phone     = phone,
        location  = location,
        severity  = severity,
        image_path= image_path,
        latitude  = float(lat) if lat else None,
        longitude = float(lng) if lng else None,
    )
    db.session.add(complaint)
    db.session.commit()

    complaint_id = generate_complaint_id(complaint.id)
    return render_template("success.html", complaint_id=complaint_id, complaint=complaint)


@app.route("/admin")
def admin_dashboard():
    """Admin view — all complaints."""
    status_filter = request.args.get("status", "all")
    query = Complaint.query.order_by(Complaint.date_submitted.desc())
    if status_filter != "all":
        query = query.filter_by(status=status_filter)
    complaints = query.all()
    total     = Complaint.query.count()
    pending   = Complaint.query.filter_by(status="Pending").count()
    resolved  = Complaint.query.filter_by(status="Resolved").count()
    return render_template(
        "admin.html",
        complaints=complaints,
        total=total, pending=pending, resolved=resolved,
        status_filter=status_filter
    )


@app.route("/admin/update/<int:complaint_id>", methods=["POST"])
def update_status(complaint_id):
    """Toggle complaint status between Pending and Resolved."""
    complaint = Complaint.query.get_or_404(complaint_id)
    new_status = request.form.get("status")
    if new_status in ("Pending", "Resolved"):
        complaint.status = new_status
        db.session.commit()
        flash(f"Complaint #{complaint_id} marked as {new_status}.", "success")
    return redirect(url_for("admin_dashboard"))


# ─────────────────────────────────────────
# REST API endpoints
# ─────────────────────────────────────────

@app.route("/api/complaints", methods=["POST"])
def api_create_complaint():
    """
    POST /api/complaints
    JSON body: { name, phone, location, severity, latitude?, longitude? }
    """
    data = request.get_json(force=True)
    required = ["name", "phone", "location", "severity"]
    missing  = [f for f in required if not data.get(f)]
    if missing:
        return jsonify({"error": f"Missing fields: {', '.join(missing)}"}), 400

    complaint = Complaint(
        name      = data["name"],
        phone     = data["phone"],
        location  = data["location"],
        severity  = data["severity"],
        latitude  = data.get("latitude"),
        longitude = data.get("longitude"),
    )
    db.session.add(complaint)
    db.session.commit()

    return jsonify({
        "message":      "Complaint submitted successfully.",
        "complaint_id": generate_complaint_id(complaint.id),
        "data":         complaint.to_dict()
    }), 201


@app.route("/api/complaints", methods=["GET"])
def api_get_complaints():
    """
    GET /api/complaints?status=Pending&limit=50
    Returns JSON list of all complaints.
    """
    status = request.args.get("status")
    limit  = int(request.args.get("limit", 100))
    query  = Complaint.query.order_by(Complaint.date_submitted.desc())
    if status:
        query = query.filter_by(status=status)
    complaints = query.limit(limit).all()
    return jsonify([c.to_dict() for c in complaints])


@app.route("/api/complaints/<int:complaint_id>", methods=["GET"])
def api_get_complaint(complaint_id):
    """GET /api/complaints/<id> — single complaint details."""
    complaint = Complaint.query.get_or_404(complaint_id)
    return jsonify(complaint.to_dict())


# ─────────────────────────────────────────
# Run
# ─────────────────────────────────────────
if __name__ == "__main__":
    print("\n🚦 Pothole Complaint System running at http://127.0.0.1:8080")
    print("📋 Admin Dashboard: http://127.0.0.1:8080/admin\n")
    app.run(debug=True, host="0.0.0.0", port=8080)