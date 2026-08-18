import click
from flask import current_app
from flask.cli import with_appcontext
from sqlalchemy import select

from .extensions import db
from .models import Language, PartnerRequest, User, UserLanguage, ensure_languages


@click.command("seed-languages")
@with_appcontext
def seed_languages():
    """Ensure the fixed language catalog exists without changing the schema."""
    ensure_languages()
    click.echo("Language catalog is ready.")


@click.command("seed-demo")
@with_appcontext
def seed_demo():
    """Add a DEV/DEMO-only, repeatable portfolio dataset."""
    if current_app.config["APP_ENV"] not in {"development", "testing", "demo"}:
        raise click.ClickException("seed-demo is disabled in production.")
    ensure_languages()
    if db.session.scalar(select(User.id).limit(1)):
        click.echo("Database already contains users; demo data was not added.")
        return
    users = [
        User(username="xiaoyu", email="xiaoyu@example.test", display_name="小雨", bio="住在上海，喜欢电影、城市漫步和咖啡馆。", interests="电影,旅行,摄影"),
        User(username="emma", email="emma@example.test", display_name="Emma", bio="From London, curious about everyday life and food cultures in Asia.", interests="电影,美食,旅行"),
        User(username="haru", email="haru@example.test", display_name="Haru", bio="东京的设计学生，正在学习中文。", interests="设计,摄影,音乐"),
        User(username="amir", email="amir@example.test", display_name="Amir", bio="来自吉隆坡，喜欢徒步和国际电影。", interests="徒步,电影,语言"),
    ]
    for user in users:
        user.set_password("Demo123!")
    db.session.add_all(users)
    db.session.flush()
    languages = {item.code: item for item in db.session.scalars(select(Language)).all()}
    profiles = [
        (users[0], ("zh",), {"en": "INTERMEDIATE"}),
        (users[1], ("en",), {"zh": "INTERMEDIATE"}),
        (users[2], ("ja",), {"zh": "BEGINNER", "en": "ADVANCED"}),
        (users[3], ("ms", "en"), {"zh": "ADVANCED"}),
    ]
    for user, native_codes, learning_languages in profiles:
        for code in native_codes:
            db.session.add(UserLanguage(user_id=user.id, language_id=languages[code].id, type="NATIVE"))
        for code, level in learning_languages.items():
            db.session.add(UserLanguage(user_id=user.id, language_id=languages[code].id, type="LEARNING", level=level))
    low_id, high_id = PartnerRequest.pair_ids(users[0].id, users[1].id)
    db.session.add(
        PartnerRequest(
            sender_id=users[0].id,
            receiver_id=users[1].id,
            pair_low_id=low_id,
            pair_high_id=high_id,
            message="我们可以每周交换一个电影话题。",
            status="ACCEPTED",
        )
    )
    low_id, high_id = PartnerRequest.pair_ids(users[2].id, users[0].id)
    db.session.add(
        PartnerRequest(
            sender_id=users[2].id,
            receiver_id=users[0].id,
            pair_low_id=low_id,
            pair_high_id=high_id,
            message="想交流摄影，也希望练习日常中文。",
        )
    )
    db.session.commit()
    click.echo("Created 4 demo users, language profiles, one partnership and one invitation.")
    click.echo("DEMO ONLY password: Demo123!")
