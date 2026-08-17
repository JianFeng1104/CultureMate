import pytest
from sqlalchemy import select

from culturemate.extensions import db
from culturemate.models import PartnerRequest, User

from .conftest import post_with_csrf, set_profile


def _make_user(app, client, auth, username, native, learning):
    auth.register(
        username=username,
        email=f"{username}@example.com",
        display_name=username.title(),
    )
    set_profile(app, client, native=native, learning=learning, display_name=username.title())
    with app.app_context():
        return db.session.scalar(select(User.id).where(User.username == username))


def _pending_pair(app, client, auth):
    alice_id = _make_user(app, client, auth, "alice", ("zh",), ("en",))
    auth.logout()
    emma_id = _make_user(app, client, auth, "emma", ("en",), ("zh",))
    auth.logout()
    auth.login(identity="alice")
    post_with_csrf(client, f"/users/{emma_id}/invite", {"message": "一起练习。"})
    with app.app_context():
        request_id = db.session.scalar(select(PartnerRequest.id))
    return alice_id, emma_id, request_id


def _accepted_pair(app, client, auth):
    alice_id, emma_id, request_id = _pending_pair(app, client, auth)
    auth.logout()
    auth.login(identity="emma")
    post_with_csrf(client, f"/invitations/{request_id}/accept")
    return alice_id, emma_id, request_id


def test_sender_can_cancel_pending_invitation(app, client, auth):
    _, _, request_id = _pending_pair(app, client, auth)
    response = post_with_csrf(client, f"/invitations/{request_id}/cancel")
    assert response.status_code == 302
    with app.app_context():
        invitation = db.session.get(PartnerRequest, request_id)
        assert invitation.status == "CANCELLED"
        assert invitation.handled_at is not None


def test_receiver_cannot_cancel_sender_invitation(app, client, auth):
    _, _, request_id = _pending_pair(app, client, auth)
    auth.logout()
    auth.login(identity="emma")

    assert post_with_csrf(client, f"/invitations/{request_id}/cancel").status_code == 403
    with app.app_context():
        assert db.session.get(PartnerRequest, request_id).status == "PENDING"


@pytest.mark.parametrize(
    ("action", "expected_status"),
    [("accept", "ACCEPTED"), ("reject", "REJECTED")],
)
def test_processed_invitation_cannot_be_cancelled(app, client, auth, action, expected_status):
    _, _, request_id = _pending_pair(app, client, auth)
    auth.logout()
    auth.login(identity="emma")
    post_with_csrf(client, f"/invitations/{request_id}/{action}")
    auth.logout()
    auth.login(identity="alice")

    response = post_with_csrf(client, f"/invitations/{request_id}/cancel")
    assert "只有等待处理的邀请可以取消" in client.get(
        response.headers["Location"]
    ).get_data(as_text=True)
    with app.app_context():
        assert db.session.get(PartnerRequest, request_id).status == expected_status


def test_cancelled_invitation_can_be_resent_without_duplicate(app, client, auth):
    alice_id, _, request_id = _pending_pair(app, client, auth)
    post_with_csrf(client, f"/invitations/{request_id}/cancel")
    auth.logout()
    auth.login(identity="emma")
    post_with_csrf(client, f"/users/{alice_id}/invite", {"message": "换个方向再邀请。"})

    with app.app_context():
        invitation = db.session.get(PartnerRequest, request_id)
        emma_id = db.session.scalar(select(User.id).where(User.username == "emma"))
        assert db.session.scalar(select(db.func.count(PartnerRequest.id))) == 1
        assert invitation.status == "PENDING"
        assert invitation.sender_id == emma_id
        assert invitation.receiver_id == alice_id
        assert invitation.message == "换个方向再邀请。"
        assert invitation.handled_at is None


def test_cancelled_invitation_cannot_be_accepted(app, client, auth):
    _, _, request_id = _pending_pair(app, client, auth)
    post_with_csrf(client, f"/invitations/{request_id}/cancel")
    auth.logout()
    auth.login(identity="emma")

    post_with_csrf(client, f"/invitations/{request_id}/accept")
    with app.app_context():
        assert db.session.get(PartnerRequest, request_id).status == "CANCELLED"


@pytest.mark.parametrize("remover", ["alice", "emma"])
def test_either_accepted_partner_can_remove_relationship(app, client, auth, remover):
    _, _, request_id = _accepted_pair(app, client, auth)
    if remover == "alice":
        auth.logout()
        auth.login(identity="alice")

    response = post_with_csrf(client, f"/partners/{request_id}/remove")
    assert response.status_code == 302
    with app.app_context():
        relationship = db.session.get(PartnerRequest, request_id)
        assert relationship.status == "REMOVED"
        assert relationship.handled_at is not None


def test_unrelated_user_cannot_remove_relationship(app, client, auth):
    _, _, request_id = _accepted_pair(app, client, auth)
    auth.logout()
    _make_user(app, client, auth, "outsider", ("ja",), ("en",))

    assert post_with_csrf(client, f"/partners/{request_id}/remove").status_code == 403
    with app.app_context():
        assert db.session.get(PartnerRequest, request_id).status == "ACCEPTED"


def test_pending_invitation_cannot_be_removed(app, client, auth):
    _, _, request_id = _pending_pair(app, client, auth)
    response = post_with_csrf(client, f"/partners/{request_id}/remove")
    assert "只有已建立的伙伴关系可以解除" in client.get(
        response.headers["Location"]
    ).get_data(as_text=True)
    with app.app_context():
        assert db.session.get(PartnerRequest, request_id).status == "PENDING"


def test_removed_partner_disappears_and_can_be_reinvited(app, client, auth):
    alice_id, _, request_id = _accepted_pair(app, client, auth)
    profile_link = f'href="/users/{alice_id}"'
    assert profile_link in client.get("/partners").get_data(as_text=True)
    post_with_csrf(client, f"/partners/{request_id}/remove")
    assert profile_link not in client.get("/partners").get_data(as_text=True)

    post_with_csrf(client, f"/users/{alice_id}/invite", {"message": "重新建立联系。"})
    with app.app_context():
        relationship = db.session.get(PartnerRequest, request_id)
        assert db.session.scalar(select(db.func.count(PartnerRequest.id))) == 1
        assert relationship.status == "PENDING"
        assert relationship.handled_at is None


def test_relationship_mutations_require_post(app, client, auth):
    _, _, request_id = _pending_pair(app, client, auth)
    assert client.get(f"/invitations/{request_id}/cancel").status_code == 405
    assert client.get(f"/partners/{request_id}/remove").status_code == 405
