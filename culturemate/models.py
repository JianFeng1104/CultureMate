from datetime import UTC, datetime

from sqlalchemy import CheckConstraint, UniqueConstraint, select
from werkzeug.security import check_password_hash, generate_password_hash

from .extensions import db


LANGUAGE_CATALOG = (
    ("zh", "中文", "Chinese"),
    ("en", "英语", "English"),
    ("ms", "马来语", "Malay"),
    ("ja", "日语", "Japanese"),
    ("ko", "韩语", "Korean"),
    ("es", "西班牙语", "Spanish"),
    ("fr", "法语", "French"),
    ("de", "德语", "German"),
    ("ar", "阿拉伯语", "Arabic"),
    ("ru", "俄语", "Russian"),
)


def utcnow():
    return datetime.now(UTC)


class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(30), unique=True, nullable=False, index=True)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    display_name = db.Column(db.String(40), nullable=False)
    bio = db.Column(db.String(500), nullable=False, default="")
    interests = db.Column(db.String(300), nullable=False, default="")
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)

    language_entries = db.relationship(
        "UserLanguage", back_populates="user", cascade="all, delete-orphan", lazy="selectin"
    )
    sent_requests = db.relationship(
        "PartnerRequest",
        foreign_keys="PartnerRequest.sender_id",
        back_populates="sender",
        lazy="selectin",
    )
    received_requests = db.relationship(
        "PartnerRequest",
        foreign_keys="PartnerRequest.receiver_id",
        back_populates="receiver",
        lazy="selectin",
    )

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    @property
    def native_entries(self):
        return [entry for entry in self.language_entries if entry.type == "NATIVE"]

    @property
    def learning_entries(self):
        return [entry for entry in self.language_entries if entry.type == "LEARNING"]

    @property
    def has_complete_language_profile(self):
        return bool(self.native_entries and self.learning_entries)

    @property
    def interest_tags(self):
        return [item.strip() for item in self.interests.split(",") if item.strip()]


class Language(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(10), unique=True, nullable=False, index=True)
    name_zh = db.Column(db.String(30), nullable=False)
    name_en = db.Column(db.String(40), nullable=False)

    user_entries = db.relationship("UserLanguage", back_populates="language")


class UserLanguage(db.Model):
    __table_args__ = (
        UniqueConstraint("user_id", "language_id", "type", name="uq_user_language_type"),
        CheckConstraint("type IN ('NATIVE', 'LEARNING')", name="ck_user_language_type"),
        CheckConstraint(
            "level IS NULL OR level IN ('BEGINNER', 'INTERMEDIATE', 'ADVANCED')",
            name="ck_user_language_level",
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False, index=True)
    language_id = db.Column(db.Integer, db.ForeignKey("language.id"), nullable=False, index=True)
    type = db.Column(db.String(10), nullable=False, index=True)
    level = db.Column(db.String(20))

    user = db.relationship("User", back_populates="language_entries")
    language = db.relationship("Language", back_populates="user_entries", lazy="joined")


class PartnerRequest(db.Model):
    __table_args__ = (
        UniqueConstraint("pair_low_id", "pair_high_id", name="uq_partner_pair"),
        CheckConstraint("sender_id != receiver_id", name="ck_partner_not_self"),
        CheckConstraint("pair_low_id < pair_high_id", name="ck_partner_pair_order"),
        CheckConstraint(
            "status IN ('PENDING', 'ACCEPTED', 'REJECTED', 'CANCELLED', 'REMOVED')",
            name="ck_partner_request_status",
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    sender_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False, index=True)
    receiver_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False, index=True)
    pair_low_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False, index=True)
    pair_high_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False, index=True)
    message = db.Column(db.String(500), nullable=False, default="")
    status = db.Column(db.String(10), nullable=False, default="PENDING", index=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)
    handled_at = db.Column(db.DateTime(timezone=True))

    sender = db.relationship("User", foreign_keys=[sender_id], back_populates="sent_requests")
    receiver = db.relationship("User", foreign_keys=[receiver_id], back_populates="received_requests")

    def other_user(self, user_id):
        return self.receiver if self.sender_id == user_id else self.sender

    @classmethod
    def pair_ids(cls, first_id, second_id):
        return min(first_id, second_id), max(first_id, second_id)


def ensure_languages():
    existing = set(db.session.scalars(select(Language.code)).all())
    additions = [
        Language(code=code, name_zh=name_zh, name_en=name_en)
        for code, name_zh, name_en in LANGUAGE_CATALOG
        if code not in existing
    ]
    if additions:
        db.session.add_all(additions)
        db.session.commit()
