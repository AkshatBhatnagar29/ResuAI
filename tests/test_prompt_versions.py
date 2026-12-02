from evaluation.prompt_versions import DEFAULT_PROMPT_VERSION, get_prompt_version, get_prompt_versions


def test_prompt_version_selection():
    versions = get_prompt_versions()
    assert set(versions) >= {"v1", "v2", "v3"}
    assert DEFAULT_PROMPT_VERSION in versions

    prompt = get_prompt_version("v2")
    assert "placement" in prompt["description"].lower()
    assert "few-shot" not in prompt["text"].lower()

    v3 = get_prompt_version("v3")
    assert "few-shot" in v3["text"].lower() or "example" in v3["text"].lower()
