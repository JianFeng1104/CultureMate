from datetime import UTC, datetime

from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for
from sqlalchemy import delete, or_, select

from .extensions import db
from .models import Language, PartnerRequest, User, UserLanguage
from .services import calculate_match_score, get_public_partner_profile, search_partners
from .utils import clean_text, login_required, validate_csrf


bp = Blueprint("main", __name__)
LANGUAGE_LEVELS = (
    ("BEGINNER", "初级"),
    ("INTERMEDIATE", "中级"),
    ("ADVANCED", "高级"),
)
LEVEL_LABELS = dict(LANGUAGE_LEVELS)
DISCOVER_PAGE_SIZE = 12


@bp.get("/")
def home():
    if g.user:
        return redirect(url_for("main.discover"))
    return render_template("index.html")


@bp.route("/profile", methods=("GET", "POST"))
@login_required
def profile():
    languages = db.session.scalars(select(Language).order_by(Language.name_zh)).all()
    if request.method == "POST":
        validate_csrf()
        display_name = clean_text(request.form.get("display_name"))
        bio = clean_text(request.form.get("bio"))
        interests, interest_error = _normalize_interests(request.form.get("interests", ""))
        native_ids = _integer_set(request.form.getlist("native_languages"))
        learning_ids = _integer_set(request.form.getlist("learning_languages"))
        learning_levels = _learning_levels_from_form(learning_ids)
        valid_ids = {language.id for language in languages}
        error = _profile_error(
            display_name,
            bio,
            interest_error,
            native_ids,
            learning_ids,
            learning_levels,
            valid_ids,
        )
        if error:
            flash(error, "error")
        else:
            g.user.display_name = display_name
            g.user.bio = bio
            g.user.interests = interests
            db.session.execute(delete(UserLanguage).where(UserLanguage.user_id == g.user.id))
            db.session.add_all(
                [
                    UserLanguage(user_id=g.user.id, language_id=language_id, type="NATIVE")
                    for language_id in native_ids
                ]
                + [
                    UserLanguage(
                        user_id=g.user.id,
                        language_id=language_id,
                        type="LEARNING",
                        level=learning_levels[language_id],
                    )
                    for language_id in learning_ids
                ]
            )
            db.session.commit()
            flash("语言资料已保存，现在可以发现互补伙伴。", "success")
            return redirect(url_for("main.discover"))

    selected_native = (
        _integer_set(request.form.getlist("native_languages"))
        if request.method == "POST"
        else {entry.language_id for entry in g.user.native_entries}
    )
    selected_learning = (
        _integer_set(request.form.getlist("learning_languages"))
        if request.method == "POST"
        else {entry.language_id for entry in g.user.learning_entries}
    )
    selected_levels = (
        _learning_levels_from_form(selected_learning)
        if request.method == "POST"
        else {entry.language_id: entry.level for entry in g.user.learning_entries}
    )
    return render_template(
        "profile/edit.html",
        languages=languages,
        selected_native=selected_native,
        selected_learning=selected_learning,
        selected_levels=selected_levels,
        language_levels=LANGUAGE_LEVELS,
    )


@bp.get("/partners/discover")
@login_required
def discover():
    if not g.user.has_complete_language_profile:
        flash("请先设置至少一种母语和一种学习语言。", "info")
        return redirect(url_for("main.profile"))

    native_filter = clean_text(request.args.get("native"))
    learning_filter = clean_text(request.args.get("learning"))
    interest_filter = clean_text(request.args.get("interest"))
    languages = db.session.scalars(select(Language).order_by(Language.name_zh)).all()
    requested_page = request.args.get("page", 1, type=int) or 1
    try:
        result = search_partners(
            current_user_id=g.user.id,
            native_language=native_filter,
            learning_language=learning_filter,
            interests=interest_filter,
            page=requested_page,
            per_page=DISCOVER_PAGE_SIZE,
        )
    except ValueError:
        flash("筛选条件无效，已显示全部可发现的伙伴。", "error")
        native_filter = learning_filter = interest_filter = ""
        result = search_partners(current_user_id=g.user.id, per_page=DISCOVER_PAGE_SIZE)
    return render_template(
        "discover/list.html",
        result=result,
        languages=languages,
        native_filter=native_filter,
        learning_filter=learning_filter,
        interest_filter=interest_filter,
    )


@bp.get("/users/<int:user_id>")
@login_required
def public_profile(user_id):
    try:
        profile_user = get_public_partner_profile(user_id)
    except LookupError:
        abort(404)
    relationship = None if user_id == g.user.id else _pair_request(g.user.id, user_id)
    match = None
    if (
        user_id != g.user.id
        and g.user.has_complete_language_profile
        and profile_user["native_languages"]
        and profile_user["learning_languages"]
    ):
        match = calculate_match_score(g.user.id, user_id)
    return render_template(
        "profile/public.html",
        profile_user=profile_user,
        relationship=relationship,
        match=match,
    )


@bp.post("/users/<int:user_id>/invite")
@login_required
def send_invitation(user_id):
    validate_csrf()
    receiver = db.get_or_404(User, user_id)
    message = clean_text(request.form.get("message"))
    if receiver.id == g.user.id:
        flash("不能向自己发送伙伴邀请。", "error")
    elif not g.user.has_complete_language_profile:
        flash("请先完成自己的语言资料，再发送邀请。", "error")
    elif not receiver.has_complete_language_profile:
        flash("对方尚未完成语言资料，暂时不能邀请。", "error")
    elif len(message) > 500:
        flash("邀请留言不能超过 500 个字符。", "error")
    else:
        existing = _pair_request(g.user.id, receiver.id)
        if existing and existing.status == "PENDING":
            flash("你们之间已有待处理邀请，请先等待对方处理。", "info")
        elif existing and existing.status == "ACCEPTED":
            flash("你们已经是语言伙伴。", "info")
        else:
            low_id, high_id = PartnerRequest.pair_ids(g.user.id, receiver.id)
            if existing:
                existing.sender_id = g.user.id
                existing.receiver_id = receiver.id
                existing.message = message
                existing.status = "PENDING"
                existing.created_at = datetime.now(UTC)
                existing.handled_at = None
            else:
                db.session.add(
                    PartnerRequest(
                        sender_id=g.user.id,
                        receiver_id=receiver.id,
                        pair_low_id=low_id,
                        pair_high_id=high_id,
                        message=message,
                    )
                )
            db.session.commit()
            flash(f"伙伴邀请已发送给 {receiver.display_name}。", "success")
    return redirect(url_for("main.public_profile", user_id=receiver.id))


@bp.get("/invitations")
@login_required
def invitations():
    received = db.session.scalars(
        select(PartnerRequest)
        .where(PartnerRequest.receiver_id == g.user.id)
        .order_by((PartnerRequest.status == "PENDING").desc(), PartnerRequest.created_at.desc())
    ).all()
    sent = db.session.scalars(
        select(PartnerRequest)
        .where(PartnerRequest.sender_id == g.user.id)
        .order_by(PartnerRequest.created_at.desc())
    ).all()
    return render_template("invitations/list.html", received=received, sent=sent)


@bp.post("/invitations/<int:request_id>/<action>")
@login_required
def handle_invitation(request_id, action):
    validate_csrf()
    if action not in {"accept", "reject"}:
        abort(404)
    invitation = db.get_or_404(PartnerRequest, request_id)
    if invitation.receiver_id != g.user.id:
        abort(403)
    if invitation.status != "PENDING":
        flash("该邀请已经处理，不能重复操作。", "info")
    else:
        invitation.status = "ACCEPTED" if action == "accept" else "REJECTED"
        invitation.handled_at = datetime.now(UTC)
        db.session.commit()
        if action == "accept":
            flash(f"你和 {invitation.sender.display_name} 已成为语言伙伴。", "success")
        else:
            flash(f"已拒绝 {invitation.sender.display_name} 的伙伴邀请。", "info")
    return redirect(url_for("main.invitations"))


@bp.post("/invitations/<int:request_id>/cancel")
@login_required
def cancel_invitation(request_id):
    validate_csrf()
    invitation = db.get_or_404(PartnerRequest, request_id)
    if invitation.sender_id != g.user.id:
        abort(403)
    if invitation.status != "PENDING":
        flash("只有等待处理的邀请可以取消。", "info")
    else:
        invitation.status = "CANCELLED"
        invitation.handled_at = datetime.now(UTC)
        db.session.commit()
        flash("伙伴邀请已取消。", "success")
    return redirect(url_for("main.invitations"))


@bp.get("/partners")
@login_required
def partners():
    relationships = db.session.scalars(
        select(PartnerRequest)
        .where(
            PartnerRequest.status == "ACCEPTED",
            or_(
                PartnerRequest.sender_id == g.user.id,
                PartnerRequest.receiver_id == g.user.id,
            ),
        )
        .order_by(PartnerRequest.handled_at.desc())
    ).all()
    partner_cards = [
        {"relationship": item, "user": item.other_user(g.user.id)} for item in relationships
    ]
    return render_template("partners/list.html", partner_cards=partner_cards)


@bp.post("/partners/<int:request_id>/remove")
@login_required
def remove_partner(request_id):
    validate_csrf()
    relationship = db.get_or_404(PartnerRequest, request_id)
    if g.user.id not in {relationship.sender_id, relationship.receiver_id}:
        abort(403)
    if relationship.status != "ACCEPTED":
        flash("只有已建立的伙伴关系可以解除。", "info")
    else:
        other = relationship.other_user(g.user.id)
        relationship.status = "REMOVED"
        relationship.handled_at = datetime.now(UTC)
        db.session.commit()
        flash(f"已解除与 {other.display_name} 的伙伴关系。", "success")
    return redirect(url_for("main.partners"))


def _pair_request(first_id, second_id):
    low_id, high_id = PartnerRequest.pair_ids(first_id, second_id)
    return db.session.scalar(
        select(PartnerRequest).where(
            PartnerRequest.pair_low_id == low_id,
            PartnerRequest.pair_high_id == high_id,
        )
    )


def _integer_set(values):
    result = set()
    for value in values:
        try:
            result.add(int(value))
        except (TypeError, ValueError):
            continue
    return result


def _learning_levels_from_form(learning_ids):
    return {
        language_id: clean_text(request.form.get(f"learning_level_{language_id}")).upper()
        for language_id in learning_ids
    }


def _normalize_interests(value):
    raw_items = (value or "").replace("，", ",").split(",")
    items = []
    for raw in raw_items:
        item = clean_text(raw)
        if not item:
            continue
        if len(item) > 30:
            return "", "每个兴趣标签不能超过 30 个字符。"
        if item not in items:
            items.append(item)
    if len(items) > 10:
        return "", "兴趣标签最多填写 10 个。"
    normalized = ",".join(items)
    if len(normalized) > 300:
        return "", "兴趣标签总长度不能超过 300 个字符。"
    return normalized, None


def _profile_error(
    display_name,
    bio,
    interest_error,
    native_ids,
    learning_ids,
    learning_levels,
    valid_ids,
):
    if not 2 <= len(display_name) <= 40:
        return "昵称长度应为 2–40 个字符。"
    if len(bio) > 500:
        return "个人简介不能超过 500 个字符。"
    if interest_error:
        return interest_error
    if not native_ids or not learning_ids:
        return "请至少选择一种母语和一种正在学习的语言。"
    if not native_ids.issubset(valid_ids) or not learning_ids.issubset(valid_ids):
        return "语言选项无效，请重新选择。"
    if native_ids & learning_ids:
        return "同一种语言不能同时标记为母语和学习语言。"
    if len(native_ids) > 3 or len(learning_ids) > 5:
        return "母语最多选择 3 种，学习语言最多选择 5 种。"
    if any(learning_levels.get(language_id) not in LEVEL_LABELS for language_id in learning_ids):
        return "请为每一种学习语言选择有效的熟练程度。"
    return None
