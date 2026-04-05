def test_pipeline_routes_validate_required_name_and_steps(api):
    admin = api.register("admin", "Admin123!")
    assert admin.status_code == 201
    token = admin.json()["token"]

    missing_name = api.post_json(
        "/api/pipelines/",
        {"steps": [], "enabled": 1},
        token=token,
    )
    assert missing_name.status_code == 400
    assert "name is required" in missing_name.json()["error"]

    bad_steps = api.post_json(
        "/api/pipelines/",
        {"name": "Broken", "steps": "not-a-list", "enabled": 1},
        token=token,
    )
    assert bad_steps.status_code == 400
    assert "steps must be a list" in bad_steps.json()["error"]


def test_pipeline_update_validates_required_name_and_steps(api):
    admin = api.register("admin", "Admin123!")
    assert admin.status_code == 201
    token = admin.json()["token"]

    created = api.post_json(
        "/api/pipelines/",
        {"name": "Valid Pipe", "steps": [], "enabled": 1},
        token=token,
    )
    assert created.status_code == 201
    pipeline_id = created.json()["id"]

    missing_name = api.put_json(
        f"/api/pipelines/{pipeline_id}",
        {"steps": [], "enabled": 1},
        token=token,
    )
    assert missing_name.status_code == 400
    assert "name is required" in missing_name.json()["error"]

    bad_steps = api.put_json(
        f"/api/pipelines/{pipeline_id}",
        {"name": "Still Valid", "steps": {"job_id": 1}, "enabled": 1},
        token=token,
    )
    assert bad_steps.status_code == 400
    assert "steps must be a list" in bad_steps.json()["error"]
