"""Keep OpenCode's download and published examples in sync with the proxy catalog."""

import json
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[2]


def test_opencode_download_matches_guide_and_bundled_models() -> None:
    guide = (_ROOT / "docs/client-setup.md").read_text(encoding="utf-8")
    section = guide.split("## OpenCode\n", 1)[1].split("\n## ", 1)[0]
    example = section.split("```json\n", 1)[1].split("```", 1)[0]
    config = json.loads((_ROOT / "docs/examples/opencode.json").read_text(encoding="utf-8"))
    assert config == json.loads(example)
    assert config["model"] == "codexlb/gpt-6.3-astra"
    provider = config["providers"]["codexlb"]
    assert provider["package"] == "@opencode/ai/providers/openai/responses"
    assert provider["settings"] == {
        "baseURL": "http://127.0.0.1:2455/v1",
        "apiKey": "{env:CODEX_LB_API_KEY}",
    }
    catalog = json.loads((_ROOT / "app/core/openai/codex_models_snapshot.json").read_text(encoding="utf-8"))
    models = {model["slug"]: model for model in catalog["models"]}
    fixed = ("low", "medium", "high", "xhigh", "max")
    persistent = "gpt-6.3-astra-persistent"
    assert {key for key, entry in provider["models"].items() if "modelID" in entry} == {persistent}
    assert len(provider["models"]) == 9
    assert "gpt-6.3-astra-max" not in section
    assert 'opencode run --model "codexlb/gpt-6.3-astra#max"' in section
    for alias, options in provider["models"].items():
        model = models[options.get("modelID", alias)]
        assert options["limit"]["context"] == model["context_window"]
        efforts = {level["effort"] for level in model["supported_reasoning_levels"]}
        assert options["capabilities"]["reasoning"] == {"supported": True}
        assert "codexLB" in options["name"]
        if alias == persistent:
            assert "persistent" in efforts
            assert options["settings"]["reasoningEffort"] == "disabled"
            assert "variants" not in options
        else:
            assert options["settings"]["reasoningEffort"] in efforts.intersection(fixed)
            assert [variant["id"] for variant in options["variants"]] == [
                effort for effort in fixed if effort in efforts
            ]
            for variant in options["variants"]:
                assert variant["settings"] == {"reasoningEffort": variant["id"], "reasoningSummary": "detailed"}
    for suffix, effort in (("", "xhigh"), ("-persistent", "disabled")):
        alias = f"gpt-6.3-astra{suffix}"
        options = provider["models"][alias]
        assert options.get("modelID", alias) == "gpt-6.3-astra"
        assert options["settings"] == {"reasoningEffort": effort, "reasoningSummary": "detailed"}
        assert f"opencode run --model codexlb/{alias} " in section
