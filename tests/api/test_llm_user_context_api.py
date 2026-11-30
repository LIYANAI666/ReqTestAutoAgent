"""P1-1 请求级用户模型上下文绑定测试。"""


def test_request_binds_user_model_context(client, monkeypatch):
    calls = []
    import services.llm_config_resolver as resolver

    monkeypatch.setattr(
        resolver,
        "resolve_user_llm_settings",
        lambda user_id: calls.append(user_id) or None,
    )

    # BugService 在初始化时构建 Agent，Agent 初始化即调用 get_llm_client()
    client.post(
        "/api/v1/bugs/correlate",
        json={"requirement_id": "REQ-NOT-EXIST", "historical_bug_ids": []},
    )

    assert "test-user-001" in calls
