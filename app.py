"""App entry and routes for the pomo-typing home prototype."""
from __future__ import annotations

from typing import Iterable

from flask import Flask, abort, redirect, render_template, request, url_for
from flask_migrate import Migrate

from models import Post, Tag, db


# アプリ初期化
# アプリの生成と設定
def create_app() -> Flask:
    app = Flask(__name__)

    # DB接続の設定（固定の接続文字列）
    app.config["SQLALCHEMY_DATABASE_URI"] = (
        "mysql+pymysql://pomo_user:pomo_pass@localhost/pomo_typing"
    )
    app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

    # SQLAlchemyの初期化とマイグレーション紐づけ
    db.init_app(app)
    Migrate(app, db)

    return app


app = create_app()

FIXED_TAGS = ["#Python", "#JavaScript", "#記事執筆"]


# 投稿本文の文字数制限
# 投稿本文を最大500字に制限
def _clamp_body(text: str) -> str:
    return text[:500]


# タグ一覧の取得
# 指定タグのレコード取得
def _load_tags(tag_names: Iterable[str]) -> list[Tag]:
    if not tag_names:
        return []

    names = list(tag_names)
    existing = Tag.query.filter(Tag.name.in_(names)).all()
    existing_names = {tag.name for tag in existing}

    # DBに無い固定タグは作成して補完する
    for name in names:
        if name not in existing_names:
            new_tag = Tag(name=name)
            db.session.add(new_tag)
            existing.append(new_tag)

    db.session.commit()
    return existing


@app.get("/")
# ホーム画面表示
# ホーム画面の表示
def home() -> str:
    # 選択タグが未指定、または固定外なら既定タグを使う
    selected_tag = request.args.get("tag") or FIXED_TAGS[0]
    if selected_tag not in FIXED_TAGS:
        selected_tag = FIXED_TAGS[0]

    # フォローTLは全投稿を表示する
    follow_posts = Post.query.order_by(Post.created_at.desc()).all()

    # タグTLは選択タグの付いた投稿だけを表示する
    tag_posts = (
        Post.query.join(Post.tags)
        .filter(Tag.name == selected_tag)
        .order_by(Post.created_at.desc())
        .all()
    )

    return render_template(
        "home.html",
        follow_posts=follow_posts,
        tag_posts=tag_posts,
        fixed_tags=FIXED_TAGS,
        selected_tag=selected_tag,
    )


@app.post("/post")
# 投稿作成
# 自分の投稿を作成
def create_post():
    body = (request.form.get("body") or "").strip()
    raw_tags = request.form.getlist("tags")
    current_tag = request.form.get("current_tag") or FIXED_TAGS[0]

    # 空投稿は作らずに戻す
    if not body:
        return redirect(url_for("home", tag=current_tag))

    # 固定タグのみ許可して保存する
    allowed_tags = [t for t in raw_tags if t in FIXED_TAGS]
    tags = _load_tags(allowed_tags)

    # 画像は扱わず、テキストのみで投稿を作成する
    post = Post(
        author_name="自分",
        body=_clamp_body(body),
        image_path=None,
        is_seed=False,
        is_own=True,
    )
    post.tags = tags

    # 1トランザクションで保存とタグ関連付けを確定する
    db.session.add(post)
    db.session.commit()

    return redirect(url_for("home", tag=current_tag))


@app.post("/delete")
# 投稿削除
# 自分の投稿を削除
def delete_post():
    post_id = request.form.get("post_id")
    current_tag = request.form.get("current_tag") or FIXED_TAGS[0]

    if not post_id or not post_id.isdigit():
        return redirect(url_for("home", tag=current_tag))

    post = Post.query.get(int(post_id))
    if not post:
        return redirect(url_for("home", tag=current_tag))

    # seed投稿や自分以外の投稿は削除不可にする
    if post.is_seed or not post.is_own:
        abort(403)

    # 削除はDB側で確定させる
    db.session.delete(post)
    db.session.commit()

    return redirect(url_for("home", tag=current_tag))

if __name__ == "__main__":
    app.run(debug=True)
