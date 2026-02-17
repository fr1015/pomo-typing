from flask import Flask
from flask_sqlalchemy import SQLAlchemy

app = Flask(__name__)

# MySQL接続（ユーザー/パス/DB名は上で作ったものに合わせる）
app.config["SQLALCHEMY_DATABASE_URI"] = "mysql+pymysql://pomo_user:pomo_pass@localhost/pomo_typing"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

db = SQLAlchemy(app)

@app.get("/")
def index():
    return "DB connection OK"

if __name__ == "__main__":
    app.run(debug=True)
