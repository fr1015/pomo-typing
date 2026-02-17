"""Seed initial tags and posts into the database."""
from __future__ import annotations

from app import create_app
from models import Post, Tag, db

# seed画像のパスは static/seed_image 配下を参照する
SEED_POSTS = [
    {
        "author_name": "SeedUser",
        "body": "画像付きseed投稿：タイピング練習のメモ。",
        "image_path": "/static/seed_image/image01.png",
        "tags": ["#Python"],
    },
    {
        "author_name": "SeedUser",
        "body": "画像付きseed投稿：作業環境のスナップ。",
        "image_path": "/static/seed_image/image02.png",
        "tags": ["#JavaScript", "#記事執筆"],
    },
]

FIXED_TAGS = ["#Python", "#JavaScript", "#記事執筆"]


# タグ作成
# 固定タグの作成
def _ensure_tags() -> list[Tag]:
    tags = []
    for name in FIXED_TAGS:
        tag = Tag.query.filter_by(name=name).first()
        if not tag:
            tag = Tag(name=name)
            db.session.add(tag)
        tags.append(tag)
    db.session.commit()
    return tags


# seed投稿投入
# seed投稿の投入
def _seed_posts(tags: list[Tag]) -> None:
    tag_map = {tag.name: tag for tag in tags}

    for seed in SEED_POSTS:
        # 同じ本文のseed投稿がある場合は追加しない
        exists = Post.query.filter_by(body=seed["body"], is_seed=True).first()
        if exists:
            continue

        post = Post(
            author_name=seed["author_name"],
            body=seed["body"],
            image_path=seed["image_path"],
            is_seed=True,
            is_own=False,
        )
        # 画像はseed専用、ユーザー投稿では使わない
        post.tags = [tag_map[name] for name in seed["tags"] if name in tag_map]

        db.session.add(post)

    db.session.commit()


# seed実行
# seed処理の実行
def run() -> None:
    app = create_app()
    with app.app_context():
        tags = _ensure_tags()
        _seed_posts(tags)


if __name__ == "__main__":
    run()
