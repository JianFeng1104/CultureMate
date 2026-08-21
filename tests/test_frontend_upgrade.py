def test_landing_exposes_final_product_value_proposition(client):
    page = client.get("/").get_data(as_text=True)

    assert "Find Your Language" in page
    assert "Language Matching" in page
    assert "Interest Matching" in page
    assert "Read-only Match Assistant" in page


def test_landing_uses_local_community_image(client):
    page = client.get("/").get_data(as_text=True)

    assert "/static/img/cafe-conversation.jpg" in page
    assert "CONVERSATION / 001" in page


def test_product_shell_includes_accessible_mobile_navigation(client):
    page = client.get("/").get_data(as_text=True)

    assert 'data-nav-toggle' in page
    assert 'aria-controls="primary-nav"' in page
    assert 'id="main-content"' in page


def test_assistant_preserves_accessible_progressive_thinking_ui(auth, client):
    auth.register()
    page = client.get("/match-assistant").get_data(as_text=True)

    assert 'aria-live="polite"' in page
    assert 'aria-busy="false"' in page
    assert 'data-thinking-text' in page
    assert "正在查询真实数据" in page
