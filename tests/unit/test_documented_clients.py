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


def test_codex_quick_starts_and_download_use_the_same_local_catalog() -> None:
    guide = tomllib.loads(_example("Codex CLI / IDE Extension", "toml"))
    for path in ("README.md", "README.zh-CN.md"):
        block = (_ROOT / path).read_text(encoding="utf-8").split("```toml\n", 1)[1].split("```", 1)[0]
        assert tomllib.loads(block) == guide
    download = tomllib.loads((_ROOT / "docs/examples/codex/config.toml").read_text(encoding="utf-8"))
    provider = guide["model_provider"]
    assert provider == download["model_provider"] == "codex-lb"
    assert guide["model"] == download["model"] == "gpt-6-astra"
    assert guide["model_reasoning_effort"] == download["model_reasoning_effort"] == "xhigh"
    assert guide["model_reasoning_effort"] in {
        level["effort"] for level in _catalog()[guide["model"]]["supported_reasoning_levels"]
    }
    assert guide["features"] == download["features"] == {"api_key_model_discovery": True}
    ordinary = guide["model_providers"][provider]
    assert ordinary == download["model_providers"][provider]
    assert ordinary["name"] == "openai"
    assert ordinary["base_url"] == "http://127.0.0.1:2455/backend-api/codex"
    assert ordinary["model_catalog_url"] == f"{ordinary['base_url']}/models"
    assert ordinary["wire_api"] == "responses"
    assert ordinary["supports_websockets"] is True
    assert ordinary["supports_standalone_web_search"] is True
    assert ordinary["requires_openai_auth"] is True
    assert "env_key" not in ordinary and "http_headers" not in ordinary


def test_codex_protected_providers_use_only_the_proxy_key() -> None:
    provider = "codex-lb"
    ordinary = tomllib.loads(_example("Codex CLI / IDE Extension", "toml"))["model_providers"][provider]
    protected = tomllib.loads(_example("With API key auth", "toml"))["model_providers"][provider]
    assert protected == {**ordinary, "env_key": "CODEX_LB_API_KEY", "requires_openai_auth": False}
    download = tomllib.loads((_ROOT / "docs/examples/codex/config.toml").read_text(encoding="utf-8"))
    opt_in = tomllib.loads(_example("Daybreak Blue profile (Trusted Access)", "toml"))["model_providers"]
    assert opt_in == {"codex-lb-daybreak-blue": download["model_providers"]["codex-lb-daybreak-blue"]}
    assert opt_in["codex-lb-daybreak-blue"]["env_key"] == "CODEX_LB_API_KEY"
    assert opt_in["codex-lb-daybreak-blue"]["requires_openai_auth"] is False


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
    config = json.loads((_ROOT / "docs/examples/opencode.json").read_text(encoding="utf-8"))
    assert config == json.loads(_example("OpenCode", "json"))
    assert config["model"] == "openai/gpt-6.3-astra"
    assert set(config["providers"]) == {"openai"}
    provider = config["providers"]["openai"]
    assert provider["env"] == ["CODEX_LB_API_KEY"]
    assert provider["settings"] == {"baseURL": _BASE_URL}
    models = provider["models"]
    assert len(models) == 9
    assert {key for key, entry in models.items() if "modelID" in entry} == {"gpt-6.3-astra-persistent"}
    catalog = _catalog()
    for name, entry in models.items():
        model = catalog[entry.get("modelID", name)]
        assert entry["limit"]["context"] == model["context_window"]
        assert entry["name"].endswith(" LB") and entry["name"].count(" LB") == 1
        assert not entry.get("disabled")
        if "modelID" in entry:
            continue
        supported = {level["effort"] for level in model["supported_reasoning_levels"]}
        efforts = [effort for effort in ("low", "medium", "high", "xhigh", "max") if effort in supported]
        assert entry["settings"]["reasoningEffort"] in efforts
        assert entry["settings"]["reasoningSummary"] == "detailed"
        assert entry["variants"] == [
            {"id": effort, "settings": {"reasoningEffort": effort, "reasoningSummary": "detailed"}}
            for effort in efforts
        ]


def test_opencode_launch_examples_isolate_saved_credentials_and_model_preferences() -> None:
    section = _GUIDE.split("## OpenCode\n", 1)[1].split("\n## ", 1)[0]
    assert "~/.codexlb/config/opencode/opencode.json" in section
    for language, prefix in (("powershell", "$env:"), ("sh", "export ")):
        script = _example("OpenCode", language)
        for directory in ("config", "data", "state"):
            assignment = f'{prefix}XDG_{directory.upper()}_HOME="$HOME/.codexlb/{directory}"'
            assert assignment in script.replace(" = ", "=")
        assert script.strip().endswith("opencode --standalone")


def test_opencode_persistent_requires_the_native_variant_and_bare_model_id() -> None:
    section = _GUIDE.split("## OpenCode\n", 1)[1].split("\n## ", 1)[0]
    models = json.loads(_example("OpenCode", "json"))["providers"]["openai"]["models"]
    astra = "gpt-6.3-astra"
    assert models[astra]["name"] == "GPT-6.3 Astra LB"
    assert models[astra]["settings"]["reasoningEffort"] == "xhigh"
    assert "gpt-6.3-astra-max" not in models
    profile = models["gpt-6.3-astra-persistent"]
    assert profile["name"] == "GPT-6.3 Astra Persistent LB"
    assert profile["modelID"] == astra
    for display_name in (models[astra]["name"], profile["name"]):
        assert f"| {display_name} |" in section
    assert profile["variants"] == [
        {
            "id": "persistent",
            "settings": {
                "reasoningEffort": "disabled",
                "reasoningSummary": "auto",
                "include": ["reasoning.encrypted_content"],
            },
        }
    ]
    assert "settings" not in profile
    efforts = {level["effort"] for level in _catalog()[astra]["supported_reasoning_levels"]}
    assert {"xhigh", "max", "persistent"} <= efforts
    for selection in (f"{astra}#xhigh", f"{astra}#max", f"{astra}-persistent#persistent"):
        assert f'opencode run --standalone --model "openai/{selection}"' in section
