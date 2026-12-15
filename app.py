"""Step 4: the web dashboard (Flask). Type a place and a business type, press Find.

    python app.py      then open http://127.0.0.1:8000
"""
import threading
import time

from urllib.parse import urlencode

from flask import Flask, Response, jsonify, render_template, request, send_file

import charts
import database
import fetch
import notify
import pipeline

app = Flask(__name__)
COLUMNS = ["name", "category", "area", "phone", "website", "social", "rating"]


def businesses(place, kind):
    """The clean businesses of one search, from the SQLite database."""
    try:
        return database.load("SELECT * FROM businesses WHERE place = ? COLLATE NOCASE AND kind = ? COLLATE NOCASE ORDER BY name",
                             (place.strip(), kind.strip()))
    except Exception:
        return None


@app.get("/")
def home():
    place = request.args.get("place", "")
    kind = request.args.get("kind", "")
    result = None
    df = businesses(place, kind) if place else None
    if df is not None and len(df):
        result = {"total": len(df), "phone": int(df["phone"].notna().sum()),
                  "website": int(df["website"].notna().sum()), "downloaded": df["downloaded"].iloc[0],
                  "rows": df[COLUMNS].astype(object).where(df[COLUMNS].notna(), "").to_dict("records"),
                  "needs": charts.needs(df), "areas": charts.areas(df)}
    return render_template("index.html", place=place, kind=kind, suggestions=fetch.SUGGESTIONS, bot=notify.BOT_LINK,
                           result=result, error=request.args.get("error"))


# The search that is running now (one at a time). The page asks /status every second to show progress.
job = {"running": False, "text": "", "error": None, "url": None, "started": 0}


def search(place, kind):
    try:
        fetch.fetch(place, kind, progress=lambda text: job.update(text=text))   # 1. scrape
        job["text"] = "Cleaning and saving the data…"
        pipeline.run(place, kind)                                                # 2-5. clean, save, Telegram
        job["url"] = "/?" + urlencode({"place": place, "kind": kind})
    except Exception as error:
        job["error"] = str(error)
    job["running"] = False


@app.post("/find")
def find():
    place, kind = request.form["place"].strip(), request.form["kind"].strip().casefold()
    if not place or not kind:
        return jsonify(error="Type a place and choose a business.")
    if job["running"]:
        return jsonify(error="A search is already running. Please wait.")
    job.update(running=True, text="Opening Google Maps…", error=None, url=None, started=time.time())
    threading.Thread(target=search, args=(place, kind), daemon=True).start()
    return jsonify(ok=True)


@app.get("/status")
def status():
    return jsonify(running=job["running"], text=job["text"], error=job["error"], url=job["url"],
                   seconds=int(time.time() - job["started"]))


@app.get("/export")
def export():
    df = businesses(request.args["place"], request.args["kind"])
    csv = df[COLUMNS + ["address", "postcode"]].to_csv(index=False)
    name = "".join(c if c.isalnum() else "_" for c in request.args["place"])
    return Response(csv, mimetype="text/csv", headers={"Content-Disposition": f"attachment; filename={name}.csv"})


@app.get("/pipeline")
def pipeline_page():
    return send_file("pipeline.html")


if __name__ == "__main__":
    app.run(port=8000, debug=False)
