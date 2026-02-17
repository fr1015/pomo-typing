"""Database models for the home timeline."""
from __future__ import annotations

from datetime import datetime

from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()

# 投稿とタグの多対多を表す中間テーブル
post_tags = db.Table(
    "post_tags",
    db.Column("post_id", db.Integer, db.ForeignKey("posts.id"), primary_key=True),
    db.Column("tag_id", db.Integer, db.ForeignKey("tags.id"), primary_key=True),
)


# 投稿モデル
# 投稿のデータモデル
class Post(db.Model):

    __tablename__ = "posts"

    id = db.Column(db.Integer, primary_key=True)
    author_name = db.Column(db.String(50), nullable=False)
    body = db.Column(db.String(500), nullable=False)
    image_path = db.Column(db.String(255), nullable=True)
    # seed投稿の削除制御に使うフラグ
    is_seed = db.Column(db.Boolean, nullable=False, default=False, index=True)
    # 自分投稿の削除制御に使うフラグ
    is_own = db.Column(db.Boolean, nullable=False, default=False, index=True)
    # タイムラインの並び順に使う時刻
    created_at = db.Column(
        db.DateTime,
        nullable=False,
        default=datetime.utcnow,
        index=True,
    )

    tags = db.relationship("Tag", secondary=post_tags, back_populates="posts")


# タグモデル
# タグのデータモデル
class Tag(db.Model):

    __tablename__ = "tags"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(30), nullable=False, unique=True)

    posts = db.relationship("Post", secondary=post_tags, back_populates="tags")
