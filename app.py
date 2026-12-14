"""Local Flask demo; uploaded files are processed in memory only."""
import base64
from pathlib import Path
from time import perf_counter

import cv2
from flask import Flask, render_template, request
from PIL import Image, UnidentifiedImageError

from scanner import load_photo, scan

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 8 * 1024 * 1024
EXAMPLES = {
    "clean": ("Clean scan", "Clean mock label"),
    "rescue": ("Rescue example", "Hard-to-read mock label"),
    "covered": ("Unreadable label", "Partially covered mock label"),
}


def png_data(image):
    ok, encoded = cv2.imencode(".png", image)
    if not ok:
        raise ValueError("Could not show the image.")
    return "data:image/png;base64," + base64.b64encode(encoded.tobytes()).decode("ascii")


@app.route("/", methods=["GET", "POST"])
def index():
    context = {"examples": EXAMPLES}
    if request.method == "GET":
        return render_template("index.html", **context)
    try:
        example = request.form.get("example")
        if example in EXAMPLES:
            data = (Path(__file__).parent / "examples" / f"{example}.png").read_bytes()
            title = EXAMPLES[example][1]
        else:
            photo = request.files.get("photo")
            if photo is None or not photo.filename:
                raise ValueError("Choose a JPG or PNG photo first.")
            data = photo.read()
            title = "Uploaded photo"
        image = load_photo(data)
        start = perf_counter()
        result = scan(image)
        return render_template("index.html", **context, title=title,
                               result=result, original=png_data(image),
                               elapsed=round((perf_counter() - start) * 1000, 1),
                               corrected=png_data(result.crop) if result.crop is not None else None)
    except (OSError, UnidentifiedImageError, Image.DecompressionBombError, cv2.error):
        return render_template("index.html", **context,
                               error="Could not read this image. Choose a valid JPG or PNG."), 400
    except ValueError as exc:
        return render_template("index.html", **context, error=str(exc)), 400


@app.errorhandler(413)
def upload_too_large(_):
    return render_template("index.html", examples=EXAMPLES,
                           error="Photo is too large. Use a JPG or PNG under 8 MB."), 413
