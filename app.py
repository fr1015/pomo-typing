"""App entry and routes for the pomo-typing home prototype."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Iterable
from sqlalchemy.orm import joinedload

from flask import Flask, abort, jsonify, redirect, render_template, request, url_for
from flask_migrate import Migrate

from models import Post, Tag, TimerSession, db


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
CURRENT_USER_ID = 1
LOG_FILTERS = {
    "all": None,
    "python": "#Python",
    "javascript": "#JavaScript",
    "writing": "#記事執筆",
    "none": "__NONE__",
}
TAG_ORDER = ["#Python", "#JavaScript", "#記事執筆", "未設定"]
TAG_COLORS = {
    "#Python": "#f04b2e",
    "#JavaScript": "#fb8b24",
    "#記事執筆": "#9a3412",
    "未設定": "#cbd5e1",
}
JST = timezone(timedelta(hours=9), name="Asia/Tokyo")
GRASS_LEVEL_COLORS = ["#ebedf0", "#c6e48b", "#7bc96f", "#239a3b", "#196127"]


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


# JST時刻変換
def _to_jst(dt):
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(JST)


# 秒数を時間と分に整形
def _format_total_duration(seconds: int) -> str:
    hours = seconds // 3600
    minutes = (seconds % 3600) // 60
    return f"{hours}時間 {minutes}分"


# タグフィルタ適用
def _apply_timer_tag_filter(query, tag_filter: str):
    mapped = LOG_FILTERS.get(tag_filter, None)
    if mapped is None:
        return query
    if mapped == "__NONE__":
        return query.filter(TimerSession.selected_tag.is_(None))
    return query.filter(TimerSession.selected_tag == mapped)


# タグ表示名変換
def _normalize_tag_name(selected_tag: str | None) -> str:
    return selected_tag if selected_tag is not None else "未設定"


# タグ別秒数集計
def _build_tag_seconds(sessions: list[TimerSession]) -> dict[str, int]:
    bucket = {key: 0 for key in TAG_ORDER}
    for session in sessions:
        bucket[_normalize_tag_name(session.selected_tag)] += session.duration_seconds
    return bucket


# 週次・月次の積み上げ集計
def _build_period_series(sessions: list[TimerSession]):
    week_bucket = {}
    month_bucket = {}

    for session in sessions:
        jst_dt = _to_jst(session.created_at)
        week_start = (jst_dt - timedelta(days=jst_dt.weekday())).date()
        week_key = week_start.strftime("%Y-%m-%d")
        month_key = jst_dt.strftime("%Y-%m")
        tag_name = _normalize_tag_name(session.selected_tag)

        if week_key not in week_bucket:
            week_bucket[week_key] = {key: 0 for key in TAG_ORDER}
        if month_key not in month_bucket:
            month_bucket[month_key] = {key: 0 for key in TAG_ORDER}

        week_bucket[week_key][tag_name] += session.duration_seconds
        month_bucket[month_key][tag_name] += session.duration_seconds

    week_keys = sorted(week_bucket.keys())
    month_keys = sorted(month_bucket.keys())

    week_series = {tag: [] for tag in TAG_ORDER}
    month_series = {tag: [] for tag in TAG_ORDER}

    for key in week_keys:
        for tag in TAG_ORDER:
            week_series[tag].append(round(week_bucket[key][tag] / 60, 2))
    for key in month_keys:
        for tag in TAG_ORDER:
            month_series[tag].append(round(month_bucket[key][tag] / 60, 2))

    return week_keys, week_series, month_keys, month_series


# 直近90日の草データ作成
def _build_grass_data() -> dict:
    end_date = datetime.now(JST).date()
    start_date = end_date - timedelta(days=89)

    daily_minutes = {}
    sessions = TimerSession.query.all()
    for session in sessions:
        session_date = _to_jst(session.created_at).date()
        if start_date <= session_date <= end_date:
            minutes = round(session.duration_seconds / 60)
            daily_minutes[session_date] = daily_minutes.get(session_date, 0) + minutes

    def to_level(minutes: int) -> int:
        if minutes <= 0:
            return 0
        if minutes <= 30:
            return 1
        if minutes <= 60:
            return 2
        if minutes <= 120:
            return 3
        return 4

    grid_start = start_date - timedelta(days=start_date.weekday())
    grid_end = end_date + timedelta(days=(6 - end_date.weekday()))

    cells = []
    cursor = grid_start
    while cursor <= grid_end:
        in_range = start_date <= cursor <= end_date
        minutes = daily_minutes.get(cursor, 0) if in_range else 0
        level = to_level(minutes)
        cells.append(
            {
                "date": cursor.strftime("%Y-%m-%d"),
                "minutes": minutes,
                "level": level,
                "color": GRASS_LEVEL_COLORS[level],
                "in_range": in_range,
            }
        )
        cursor += timedelta(days=1)

    weeks = [cells[i : i + 7] for i in range(0, len(cells), 7)]
    legend = [
        {"label": "0分", "color": GRASS_LEVEL_COLORS[0]},
        {"label": "1-30分", "color": GRASS_LEVEL_COLORS[1]},
        {"label": "31-60分", "color": GRASS_LEVEL_COLORS[2]},
        {"label": "61-120分", "color": GRASS_LEVEL_COLORS[3]},
        {"label": "121分以上", "color": GRASS_LEVEL_COLORS[4]},
    ]

    return {
        "weeks": weeks,
        "start_date": start_date.strftime("%Y-%m-%d"),
        "end_date": end_date.strftime("%Y-%m-%d"),
        "legend": legend,
    }


@app.get("/")
# ホーム画面表示
# ホーム画面の表示
def home() -> str:
    # フォローTLは全投稿を表示する
    follow_posts = (
        Post.query.options(joinedload(Post.user))
        .order_by(Post.created_at.desc())
        .all()
    )
    grass_data = _build_grass_data()

    return render_template(
        "home.html",
        follow_posts=follow_posts,
        fixed_tags=FIXED_TAGS,
        current_user_id=CURRENT_USER_ID,
        grass_weeks=grass_data["weeks"],
        grass_legend=grass_data["legend"],
        grass_start_date=grass_data["start_date"],
        grass_end_date=grass_data["end_date"],
    )


@app.get("/timer")
# タイマー画面表示
def timer() -> str:
    return render_template("timer.html")


@app.get("/logs")
# ログ統計画面表示
def logs() -> str:
    from plotly import graph_objects as go

    requested_filter = (request.args.get("tag") or "all").lower()
    active_filter = requested_filter if requested_filter in LOG_FILTERS else "all"

    base_query = TimerSession.query
    filtered_query = _apply_timer_tag_filter(base_query, active_filter)
    sessions = filtered_query.order_by(TimerSession.created_at.desc()).all()

    total_seconds = sum(s.duration_seconds for s in sessions)
    total_key_count = sum(s.key_count for s in sessions)
    session_count = len(sessions)
    total_duration_text = _format_total_duration(total_seconds)

    tag_seconds = _build_tag_seconds(sessions)
    pie_labels = TAG_ORDER
    pie_values = [tag_seconds[key] for key in pie_labels]

    if sum(pie_values) == 0:
        pie_html = '<div class="rounded border border-gray-200 p-8 text-center text-sm text-gray-500">データなし</div>'
    else:
        pie_fig = go.Figure(
            data=[
                go.Pie(
                    labels=pie_labels,
                    values=pie_values,
                    marker={"colors": [TAG_COLORS[label] for label in pie_labels]},
                    hole=0.35,
                )
            ]
        )
        pie_fig.update_layout(
            autosize=True,
            margin={"l": 20, "r": 20, "t": 20, "b": 20},
            legend={"orientation": "h"},
        )
        pie_html = pie_fig.to_html(
            full_html=False,
            include_plotlyjs=False,
            config={"responsive": True, "displayModeBar": False},
        )

    week_keys, week_series, month_keys, month_series = _build_period_series(sessions)

    if not week_keys:
        weekly_html = '<div class="rounded border border-gray-200 p-8 text-center text-sm text-gray-500">データなし</div>'
    else:
        weekly_fig = go.Figure()
        for tag in TAG_ORDER:
            weekly_fig.add_trace(
                go.Bar(
                    name=tag,
                    x=week_keys,
                    y=week_series[tag],
                    marker={"color": TAG_COLORS[tag]},
                )
            )
        weekly_fig.update_layout(
            autosize=True,
            barmode="stack",
            margin={"l": 30, "r": 20, "t": 20, "b": 20},
            yaxis_title="分",
        )
        weekly_html = weekly_fig.to_html(
            full_html=False,
            include_plotlyjs=False,
            config={"responsive": True, "displayModeBar": False},
        )

    if not month_keys:
        monthly_html = '<div class="rounded border border-gray-200 p-8 text-center text-sm text-gray-500">データなし</div>'
    else:
        monthly_fig = go.Figure()
        for tag in TAG_ORDER:
            monthly_fig.add_trace(
                go.Bar(
                    name=tag,
                    x=month_keys,
                    y=month_series[tag],
                    marker={"color": TAG_COLORS[tag]},
                )
            )
        monthly_fig.update_layout(
            autosize=True,
            barmode="stack",
            margin={"l": 30, "r": 20, "t": 20, "b": 20},
            yaxis_title="分",
        )
        monthly_html = monthly_fig.to_html(
            full_html=False,
            include_plotlyjs=False,
            config={"responsive": True, "displayModeBar": False},
        )

    display_logs = []
    for session in sessions:
        jst_dt = _to_jst(session.created_at)
        display_logs.append(
            {
                "datetime_text": jst_dt.strftime("%Y/%m/%d %H:%M"),
                "duration_minutes": round(session.duration_seconds / 60, 2),
                "key_count": session.key_count,
                "tag_text": _normalize_tag_name(session.selected_tag),
            }
        )
    grass_data = _build_grass_data()

    return render_template(
        "logs.html",
        active_filter=active_filter,
        total_duration_text=total_duration_text,
        total_key_count=total_key_count,
        session_count=session_count,
        pie_html=pie_html,
        weekly_html=weekly_html,
        monthly_html=monthly_html,
        logs=display_logs,
        grass_weeks=grass_data["weeks"],
        grass_legend=grass_data["legend"],
        grass_start_date=grass_data["start_date"],
        grass_end_date=grass_data["end_date"],
    )


@app.post("/api/timer_sessions")
# タイマー稼働ログ保存
def create_timer_session():
    payload = request.get_json(silent=True) or {}

    selected_tag = payload.get("selected_tag")
    duration_seconds = payload.get("duration_seconds")
    key_count = payload.get("key_count")

    if selected_tag == "":
        selected_tag = None
    if selected_tag is not None and selected_tag not in FIXED_TAGS:
        return jsonify({"ok": False, "error": "invalid selected_tag"}), 400

    if not isinstance(duration_seconds, int) or duration_seconds < 0:
        return jsonify({"ok": False, "error": "invalid duration_seconds"}), 400
    if not isinstance(key_count, int) or key_count < 0:
        return jsonify({"ok": False, "error": "invalid key_count"}), 400

    session = TimerSession(
        selected_tag=selected_tag,
        duration_seconds=duration_seconds,
        key_count=key_count,
    )
    db.session.add(session)
    db.session.commit()

    return jsonify({"ok": True, "id": session.id})


@app.post("/post")
# 投稿作成
# 自分の投稿を作成
def create_post():
    body = (request.form.get("body") or "").strip()
    raw_tags = request.form.getlist("tags")

    # 空投稿は作らずに戻す
    if not body:
        return redirect(url_for("home"))

    # 固定タグのみ許可して保存する
    allowed_tags = [t for t in raw_tags if t in FIXED_TAGS]
    tags = _load_tags(allowed_tags)

    # 画像は扱わず、テキストのみで投稿を作成する
    post = Post(
        user_id=CURRENT_USER_ID,
        body=_clamp_body(body),
        image_path=None,
    )
    post.tags = tags

    # 1トランザクションで保存とタグ関連付けを確定する
    db.session.add(post)
    db.session.commit()

    return redirect(url_for("home"))


@app.post("/delete")
# 投稿削除
# 自分の投稿を削除
def delete_post():
    post_id = request.form.get("post_id")

    if not post_id or not post_id.isdigit():
        return redirect(url_for("home"))

    post = Post.query.get(int(post_id))
    if not post:
        return redirect(url_for("home"))

    # 自分の投稿以外は削除不可にする
    if post.user_id != CURRENT_USER_ID:
        abort(403)

    # 削除はDB側で確定させる
    db.session.delete(post)
    db.session.commit()

    return redirect(url_for("home"))

if __name__ == "__main__":
    app.run(debug=True)
