"""Flask app for the pomo-typing home prototype (no DB, in-memory only)."""
from __future__ import annotations

from flask import Flask, redirect, render_template, request, url_for

app = Flask(__name__)

# ダミー投稿と自分の投稿をメモリに保持する
FOLLOW_POSTS = [
    {
        "id": 1,
        "author": "Alice",
        "text": "朝のポモ集中。今日は25分×4セットでいきます。",
        "image_url": None,
        "tag": "tag1",
        "is_own": False,
    },
    {
        "id": 2,
        "author": "Bob",
        "text": "タイピング練習メモ。姿勢と呼吸を意識。",
        "image_url": "/static/seed_images/desk.jpg",
        "tag": "tag2",
        "is_own": False,
    },
    {
        "id": 3,
        "author": "Carol",
        "text": "集中BGMを流しながら作業中。",
        "image_url": None,
        "tag": "tag3",
        "is_own": False,
    },
]

# タグTL用のダミー投稿
TAG_POSTS = [
    {
        "id": 101,
        "author": "Duke",
        "text": "タグTL1向けの短文サンプル。",
        "image_url": "/static/seed_images/typing.jpg",
        "tag": "tag1",
        "is_own": False,
    },
    {
        "id": 102,
        "author": "Eve",
        "text": "タグTL2向けの短文サンプル。",
        "image_url": None,
        "tag": "tag2",
        "is_own": False,
    },
    {
        "id": 103,
        "author": "Frank",
        "text": "タグTL3向けの短文サンプル。",
        "image_url": None,
        "tag": "tag3",
        "is_own": False,
    },
]

# 自分の投稿をメモリ上に保持する
OWN_POSTS: list[dict] = []
_next_own_id = 1000


def _get_next_own_id() -> int:
    """自分の投稿IDを採番する。"""
    global _next_own_id
    _next_own_id += 1
    return _next_own_id


@app.get("/")
def home() -> str:
    """ホーム画面を表示する。"""
    current_tag = request.args.get("tag", "tag1")

    # タグTLは選択されたタグだけ表示する。
    tag_posts = [p for p in TAG_POSTS if p["tag"] == current_tag]

    return render_template(
        "home.html",
        follow_posts=FOLLOW_POSTS,
        tag_posts=tag_posts,
        own_posts=OWN_POSTS,
        current_tag=current_tag,
    )


@app.post("/post")
def create_post():
    """自分の投稿を追加する。"""
    text = (request.form.get("text") or "").strip()

    # 入力テキストを最大500字に制限する
    if text:
        clipped_text = text[:500]
        OWN_POSTS.insert(
            0,
            {
                "id": _get_next_own_id(),
                "author": "自分",
                "text": clipped_text,
                "image_url": None,
                "tag": None,
                "is_own": True,
            },
        )

    return redirect(url_for("home"))


@app.post("/delete")
def delete_post():
    """自分の投稿を削除する。"""
    raw_id = request.form.get("post_id")
    if raw_id and raw_id.isdigit():
        post_id = int(raw_id)

        # 自分の投稿リストから対象を削除する
        for i, post in enumerate(OWN_POSTS):
            if post["id"] == post_id:
                del OWN_POSTS[i]
                break

    return redirect(url_for("home"))


if __name__ == "__main__":
    app.run(debug=True)
