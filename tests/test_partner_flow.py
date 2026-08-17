from sqlalchemy import select

from culturemate.extensions import db
from culturemate.models import PartnerRequest, User

from .conftest import post_with_csrf, set_profile


def make_user(app, client, auth, username, email, display_name, native, learning):
    auth.register(username=username, email=email, display_name=display_name)
    set_profile(app, client, native=native, learning=learning, display_name=display_name)
    with app.app_context():
        user_id = db.session.scalar(select(User.id).where(User.username == username))
    return user_id


def test_exact_complement_is_prioritized_and_explained(app, client, auth):
    make_user(app, client, auth, "alice", "alice@example.com", "Alice", ("zh",), ("en",))
    auth.logout()
    make_user(app, client, auth, "haru", "haru@example.com", "Haru", ("ja",), ("zh",))
    auth.logout()
    make_user(app, client, auth, "emma", "emma@example.com", "Emma", ("en",), ("zh",))
    auth.logout()
    auth.login(identity="alice")
    page = client.get("/partners/discover").get_data(as_text=True)
    assert "互补匹配" in page
    assert "TA 会说英语，并正在学习你会的中文" in page
    assert page.index("Emma") < page.index("Haru")


def test_language_filter(app, client, auth):
    make_user(app, client, auth, "alice", "alice@example.com", "Alice", ("zh",), ("en",))
    auth.logout()
    make_user(app, client, auth, "emma", "emma@example.com", "Emma", ("en",), ("zh",))
    auth.logout()
    make_user(app, client, auth, "haru", "haru@example.com", "Haru", ("ja",), ("zh",))
    auth.logout()
    auth.login(identity="alice")
    page = client.get("/partners/discover?native=en").get_data(as_text=True)
    assert "Emma" in page
    assert "Haru" not in page


def test_complete_invitation_acceptance_flow(app, client, auth):
    alice_id = make_user(app, client, auth, "alice", "alice@example.com", "Alice", ("zh",), ("en",))
    auth.logout()
    emma_id = make_user(app, client, auth, "emma", "emma@example.com", "Emma", ("en",), ("zh",))
    auth.logout()
    auth.login(identity="alice")
    response = post_with_csrf(client, f"/users/{emma_id}/invite", {"message": "每周交换一个电影话题。"})
    assert response.status_code == 302
    with app.app_context():
        invitation = db.session.scalar(select(PartnerRequest))
        request_id = invitation.id
        assert invitation.status == "PENDING"
    auth.logout()
    auth.login(identity="emma")
    inbox = client.get("/invitations").get_data(as_text=True)
    assert "Alice" in inbox and "等待处理" in inbox
    post_with_csrf(client, f"/invitations/{request_id}/accept")
    assert "Alice" in client.get("/partners").get_data(as_text=True)
    auth.logout()
    auth.login(identity="alice")
    assert "Emma" in client.get("/partners").get_data(as_text=True)
    with app.app_context():
        assert db.session.get(PartnerRequest, request_id).status == "ACCEPTED"


def test_self_invitation_and_reverse_pending_are_blocked(app, client, auth):
    alice_id = make_user(app, client, auth, "alice", "alice@example.com", "Alice", ("zh",), ("en",))
    response = post_with_csrf(client, f"/users/{alice_id}/invite")
    assert "不能向自己" in client.get(response.headers["Location"]).get_data(as_text=True)
    auth.logout()
    emma_id = make_user(app, client, auth, "emma", "emma@example.com", "Emma", ("en",), ("zh",))
    post_with_csrf(client, f"/users/{alice_id}/invite")
    auth.logout()
    auth.login(identity="alice")
    response = post_with_csrf(client, f"/users/{emma_id}/invite")
    assert "已有待处理邀请" in client.get(response.headers["Location"]).get_data(as_text=True)
    with app.app_context():
        assert db.session.scalar(select(db.func.count(PartnerRequest.id))) == 1


def test_only_receiver_can_handle_invitation(app, client, auth):
    alice_id = make_user(app, client, auth, "alice", "alice@example.com", "Alice", ("zh",), ("en",))
    auth.logout()
    emma_id = make_user(app, client, auth, "emma", "emma@example.com", "Emma", ("en",), ("zh",))
    auth.logout()
    auth.login(identity="alice")
    post_with_csrf(client, f"/users/{emma_id}/invite")
    with app.app_context():
        request_id = db.session.scalar(select(PartnerRequest.id))
    response = post_with_csrf(client, f"/invitations/{request_id}/accept")
    assert response.status_code == 403
    with app.app_context():
        assert db.session.get(PartnerRequest, request_id).status == "PENDING"


def test_rejected_pair_can_be_reinvited_without_duplicate(app, client, auth):
    alice_id = make_user(app, client, auth, "alice", "alice@example.com", "Alice", ("zh",), ("en",))
    auth.logout()
    emma_id = make_user(app, client, auth, "emma", "emma@example.com", "Emma", ("en",), ("zh",))
    auth.logout()
    auth.login(identity="alice")
    post_with_csrf(client, f"/users/{emma_id}/invite")
    with app.app_context():
        request_id = db.session.scalar(select(PartnerRequest.id))
    auth.logout()
    auth.login(identity="emma")
    post_with_csrf(client, f"/invitations/{request_id}/reject")
    response = post_with_csrf(client, f"/users/{alice_id}/invite", {"message": "换个话题再试试。"})
    assert response.status_code == 302
    with app.app_context():
        invitation = db.session.get(PartnerRequest, request_id)
        assert invitation.status == "PENDING"
        assert invitation.sender_id == emma_id
        assert invitation.receiver_id == alice_id
        assert db.session.scalar(select(db.func.count(PartnerRequest.id))) == 1


def test_processed_invitation_cannot_be_changed(app, client, auth):
    alice_id = make_user(app, client, auth, "alice", "alice@example.com", "Alice", ("zh",), ("en",))
    auth.logout()
    emma_id = make_user(app, client, auth, "emma", "emma@example.com", "Emma", ("en",), ("zh",))
    auth.logout()
    auth.login(identity="alice")
    post_with_csrf(client, f"/users/{emma_id}/invite")
    with app.app_context():
        request_id = db.session.scalar(select(PartnerRequest.id))
    auth.logout()
    auth.login(identity="emma")
    post_with_csrf(client, f"/invitations/{request_id}/accept")
    response = post_with_csrf(client, f"/invitations/{request_id}/reject")
    assert "已经处理" in client.get(response.headers["Location"]).get_data(as_text=True)


def test_accepted_partner_cannot_be_reinvited(app, client, auth):
    alice_id = make_user(app, client, auth, "alice", "alice@example.com", "Alice", ("zh",), ("en",))
    auth.logout()
    emma_id = make_user(app, client, auth, "emma", "emma@example.com", "Emma", ("en",), ("zh",))
    auth.logout()
    auth.login(identity="alice")
    post_with_csrf(client, f"/users/{emma_id}/invite")
    with app.app_context():
        request_id = db.session.scalar(select(PartnerRequest.id))
    auth.logout()
    auth.login(identity="emma")
    post_with_csrf(client, f"/invitations/{request_id}/accept")
    response = post_with_csrf(client, f"/users/{alice_id}/invite")
    assert "已经是语言伙伴" in client.get(response.headers["Location"]).get_data(as_text=True)
    with app.app_context():
        assert db.session.scalar(select(db.func.count(PartnerRequest.id))) == 1
        assert db.session.get(PartnerRequest, request_id).status == "ACCEPTED"


def test_seed_demo_is_repeatable(app, runner):
    first = runner.invoke(args=["seed-demo"])
    assert first.exit_code == 0
    assert "Created 4 demo users" in first.output
    second = runner.invoke(args=["seed-demo"])
    assert second.exit_code == 0
    assert "already contains users" in second.output
    with app.app_context():
        assert db.session.scalar(select(db.func.count(User.id))) == 4
        assert db.session.scalar(select(db.func.count(PartnerRequest.id))) == 2
