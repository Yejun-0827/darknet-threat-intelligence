from flask import Flask, render_template
from pymongo import MongoClient

app = Flask(__name__)
client = MongoClient("mongodb://mongo:27017/")
db = client["darknet_crawler"]

def render_posts(coll):
    posts = list(db[coll].find().sort("collected_at", -1).limit(50))
    # analysis는 이미 문서에 포함되어 있다고 가정
    return render_template("index.html", posts=posts, active_tab=coll)

@app.route("/")
def home():
    return render_posts("darknetARMY")  # 기본 탭

@app.route("/darkleak")
def darkleak_page():
    return render_posts("darkleak")

@app.route("/lockbit")
def lockbit_page():
    return render_posts("lockbit")

@app.route("/darkforum")  # 필요 시 다른 수집원
def darkforum_page():
    return render_posts("darkforum")

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
