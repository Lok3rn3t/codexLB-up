"""Keep client configuration examples in sync with the proxy catalog."""

import ast
import json
import tomllib
from pathlib import Path
from typing import TypedDict

import yaml

_ROOT = Path(__file__).resolve().parents[2]
_GUIDE = (_ROOT / "docs/client-setup.md").read_text(encoding="utf-8")
_BASE_URL = "http://127.0.0.1:2455/v1"


class _CatalogEntry(TypedDict):
    context_window: int
    input_modalities: list[str]
    supported_reasoning_levels: list[dict[str, str]]


def _example(section: str, language: str) -> str:
    block = _GUIDE.split(f"## {section}\n", 1)[1].split("\n## ", 1)[0]
    return block.split(f"```{language}\n", 1)[1].split("```", 1)[0]


def _catalog() -> dict[str, _CatalogEntry]:
    catalog = json.loads((_ROOT / "app/core/openai/codex_models_snapshot.json").read_text(encoding="utf-8"))
    return {model["slug"]: model for model in catalog["models"]}


def test_codex_download_and_quick_start_keep_proxy_credentials_separate() -> None:
    guide = tomllib.loads(_example("Codex CLI / IDE Extension", "toml"))
    for path in ("README.md", "README.zh-CN.md"):
        block = (_ROOT / path).read_text(encoding="utf-8").split("```toml\n", 1)[1].split("```", 1)[0]
        assert tomllib.loads(block) == guide
    download = tomllib.loads((_ROOT / "docs/examples/codex/config.toml").read_text(encoding="utf-8"))
    provider = guide["model_provider"]
    assert provider == "codex-lb"
    assert guide["model"] == download["model"] == "gpt-6.3-astra"
    assert guide["model_reasoning_effort"] == download["model_reasoning_effort"] == "xhigh"
    ordinary = guide["model_providers"][provider]
    assert ordinary == download["model_providers"][provider]
    assert ordinary["base_url"] == "http://127.0.0.1:2455/backend-api/codex"
    assert ordinary["wire_api"] == "responses" and ordinary["requires_openai_auth"] is False
    assert "env_key" not in ordinary and "http_headers" not in ordinary
    protected = tomllib.loads(_example("With API key auth", "toml"))["model_providers"][provider]
    assert protected == {**ordinary, "env_key": "CODEX_LB_API_KEY"}
    opt_in = tomllib.loads(_example("Daybreak Blue profile (Trusted Access)", "toml"))["model_providers"]
    assert opt_in == {"codex-lb-daybreak-blue": download["model_providers"]["codex-lb-daybreak-blue"]}


def test_openclaw_responses_models_and_thinking_levels() -> None:
    config = json.loads(_example("OpenClaw", "jsonc"))
    provider = config["models"]["providers"]["codex-lb"]
    assert provider["baseUrl"] == _BASE_URL and provider["api"] == "openai-responses"
    assert provider["apiKey"] == "${CODEX_LB_API_KEY}"
    defaults = config["agents"]["defaults"]
    assert defaults["model"]["primary"] in defaults["models"]
    assert set(defaults["models"]) == {f"codex-lb/{model['id']}" for model in provider["models"]}
    catalog = _catalog()
    for model in provider["models"]:
        entry = catalog[model["id"]]
        assert model["contextWindow"] == entry["context_window"]
        assert set(model["input"]).issubset(entry["input_modalities"])
        supported = {item["effort"] for item in entry["supported_reasoning_levels"]}
        assert model["compat"]["supportedReasoningEfforts"] == [
            effort for effort in ("low", "medium", "high", "xhigh", "max") if effort in supported
        ]


def test_hermes_fresh_profile_selects_the_named_responses_provider() -> None:
    config = yaml.safe_load(_example("Hermes Agent", "yaml"))
    provider = config["providers"]["codex-lb"]
    assert provider["api"] == _BASE_URL and provider["transport"] == "codex_responses"
    assert provider["key_env"] == "CODEX_LB_API_KEY"
    model = provider["default_model"]
    assert config["model"] == {"provider": "custom:codex-lb", "default": model}
    assert provider["models"][model]["context_length"] == _catalog()[model]["context_window"]
    assert f"hermes chat --model custom:codex-lb:{model}" in _GUIDE
    assert f"/model custom:codex-lb:{model}" in _GUIDE


def test_python_sdk_example_uses_the_proxy_key_and_responses_api() -> None:
    example = _example("OpenAI Python SDK", "python")
    calls = {ast.unparse(node.func): node for node in ast.walk(ast.parse(example)) if isinstance(node, ast.Call)}
    options = {kw.arg: kw.value for kw in calls["OpenAI"].keywords}
    assert ast.literal_eval(options["base_url"]) == _BASE_URL
    assert ast.unparse(options["api_key"]) == "os.environ['CODEX_LB_API_KEY']"
    request = {kw.arg: ast.literal_eval(kw.value) for kw in calls["client.responses.create"].keywords}
    model = _catalog()[request["model"]]
    assert request["reasoning"]["effort"] in {level["effort"] for level in model["supported_reasoning_levels"]}


def test_opencode_download_matches_guide_and_bundled_models() -> None:
    section = _GUIDE.split("## OpenCode\n", 1)[1].split("\n## ", 1)[0]
    example = _example("OpenCode", "json")
    config = json.loads((_ROOT / "docs/examples/opencode.json").read_text(encoding="utf-8"))
    assert config == json.loads(example)
    assert config["model"] == "codexlb/gpt-6.3-astra"
    provider = config["providers"]["codexlb"]
    assert provider["package"] == "@opencode/ai/providers/openai/responses"
    assert provider["settings"] == {
        "baseURL": _BASE_URL,
        "apiKey": "{env:CODEX_LB_API_KEY}",
    }
    models = _catalog()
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
