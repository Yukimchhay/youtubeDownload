from flask import Flask, render_template, request, jsonify, send_from_directory
import yt_dlp, os, threading, uuid

app = Flask(__name__)
DOWNLOAD_DIR = "downloads"
os.makedirs(DOWNLOAD_DIR, exist_ok=True)
USERNAME = "admin"
PASSWORD = "mypassword123"
# Store progress per download ID
progress_store = {}

def progress_hook(d, job_id):
    if d["status"] == "downloading":
        progress_store[job_id] = {
            "status": "downloading",
            "percent": d.get("_percent_str", "0%").strip(),
            "speed": d.get("_speed_str", ""),
            "eta": d.get("_eta_str", ""),
        }
    elif d["status"] == "finished":
        progress_store[job_id] = {"status": "merging"}

def do_download(url, quality, job_id):
    format_map = {
        "best":  "best[ext=mp4]/best",
        "1080p": "best[height<=1080][ext=mp4]/best[height<=1080]",
        "720p":  "best[height<=720][ext=mp4]/best[height<=720]",
        "480p":  "best[height<=480][ext=mp4]/best[height<=480]",
        "360p":  "best[height<=360][ext=mp4]/best[height<=360]",
        "audio": "bestaudio[ext=m4a]/bestaudio",
    }
    ydl_opts = {
        "format": format_map.get(quality, format_map["best"]),
        "outtmpl": f"{DOWNLOAD_DIR}/%(title)s.%(ext)s",
        "progress_hooks": [lambda d: progress_hook(d, job_id)],
        "quiet": True,
    }
    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=True)
            filename = ydl.prepare_filename(info)
            progress_store[job_id] = {
                "status": "done",
                "filename": os.path.basename(filename),
                "title": info.get("title"),
            }
    except Exception as e:
        progress_store[job_id] = {"status": "error", "message": str(e)}

@app.route("/")
def index():
    return render_template("index.html")

@app.route("/info", methods=["POST"])
def get_info():
    url = request.json.get("url")
    try:
        with yt_dlp.YoutubeDL({"quiet": True}) as ydl:
            info = ydl.extract_info(url, download=False)
            return jsonify({
                "title": info.get("title"),
                "thumbnail": info.get("thumbnail"),
                "duration": info.get("duration"),
                "uploader": info.get("uploader"),
                "view_count": info.get("view_count"),
            })
    except Exception as e:
        return jsonify({"error": str(e)}), 400

@app.route("/download", methods=["POST"])
def download():
    url     = request.json.get("url")
    quality = request.json.get("quality", "720p")
    job_id  = str(uuid.uuid4())
    progress_store[job_id] = {"status": "starting"}
    threading.Thread(target=do_download, args=(url, quality, job_id), daemon=True).start()
    return jsonify({"job_id": job_id})

@app.route("/progress/<job_id>")
def progress(job_id):
    return jsonify(progress_store.get(job_id, {"status": "unknown"}))

@app.route("/file/<filename>")
def serve_file(filename):
    return send_from_directory(DOWNLOAD_DIR, filename, as_attachment=True)

if __name__ == "__main__":
    app.run(debug=True)