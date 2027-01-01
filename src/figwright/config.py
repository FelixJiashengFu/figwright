"""Settings: where things live, which model providers are configured.

Everything is local. Settings are one JSON file (``~/.figwright/config.json``,
mode 0600); API keys never leave the machine except in requests to the
provider they belong to, are never logged, and are only ever shown masked.
"""

from __future__ import annotations

import contextlib
import ipaddress
import json
import os
import socket
import tempfile
import threading
import time
from collections.abc import Callable
from copy import deepcopy
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

ROLES = ("text", "vision", "image")
LOCAL_PROVIDERS = frozenset({"ollama", "lmstudio"})
_ANTHROPIC_DEFAULT_BASE_URL = "https://api.anthropic.com"
# Held while the file is read or replaced: Windows refuses to replace a file that is open.
_CONFIG_LOCK = threading.RLock()

# The provider catalogue. "type" selects the client implementation; everything
# marked "openai" speaks the OpenAI-compatible chat/completions dialect.
# Model ids are intentionally not baked in (they go stale): the settings page
# has a "list models" button that asks the provider what it currently offers.
PRESETS: dict[str, dict[str, Any]] = {
    "mock": {"label": {"zh": "离线演示（无需密钥）", "en": "Offline demo (no key needed)"}, "type": "mock", "base_url": "", "env": "", "needs_key": False, "roles": ["text", "vision", "image"]},
    "anthropic": {"label": {"zh": "Anthropic Claude", "en": "Anthropic Claude"}, "type": "anthropic", "base_url": "", "env": "ANTHROPIC_API_KEY", "needs_key": True, "roles": ["text", "vision"], "default_model": "claude-opus-5-5"},
    "openai": {"label": {"zh": "OpenAI", "en": "OpenAI"}, "type": "openai", "base_url": "https://api.openai.com/v1", "env": "OPENAI_API_KEY", "needs_key": True, "roles": ["text", "vision", "image"]},
    "gemini": {"label": {"zh": "Google Gemini", "en": "Google Gemini"}, "type": "gemini", "base_url": "https://generativelanguage.googleapis.com/v1beta", "env": "GEMINI_API_KEY", "needs_key": True, "roles": ["text", "vision", "image"]},
    "deepseek": {"label": {"zh": "DeepSeek", "en": "DeepSeek"}, "type": "openai", "base_url": "https://api.deepseek.com/v1", "env": "DEEPSEEK_API_KEY", "needs_key": True, "roles": ["text"]},
    "dashscope": {"label": {"zh": "阿里云百炼（通义千问）", "en": "Alibaba DashScope (Qwen)"}, "type": "openai", "base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1", "env": "DASHSCOPE_API_KEY", "needs_key": True, "roles": ["text", "vision"]},
    "moonshot": {"label": {"zh": "月之暗面 Kimi", "en": "Moonshot Kimi"}, "type": "openai", "base_url": "https://api.moonshot.cn/v1", "env": "MOONSHOT_API_KEY", "needs_key": True, "roles": ["text", "vision"]},
    "zhipu": {"label": {"zh": "智谱 GLM", "en": "Zhipu GLM"}, "type": "openai", "base_url": "https://open.bigmodel.cn/api/paas/v4", "env": "ZHIPU_API_KEY", "needs_key": True, "roles": ["text", "vision", "image"]},
    "siliconflow": {"label": {"zh": "硅基流动", "en": "SiliconFlow"}, "type": "openai", "base_url": "https://api.siliconflow.cn/v1", "env": "SILICONFLOW_API_KEY", "needs_key": True, "roles": ["text", "vision", "image"]},
    "tokenhub": {"label": {"zh": "腾讯 TokenHub（混元）", "en": "Tencent TokenHub (Hunyuan)"}, "type": "openai", "base_url": "https://tokenhub.tencentmaas.com/v1", "env": "TOKENHUB_API_KEY", "needs_key": True, "roles": ["text", "vision"]},
    "qianfan": {"label": {"zh": "百度千帆（文心）", "en": "Baidu Qianfan (ERNIE)"}, "type": "openai", "base_url": "https://qianfan.baidubce.com/v2", "env": "QIANFAN_API_KEY", "needs_key": True, "roles": ["text", "vision"]},
    "openrouter": {"label": {"zh": "OpenRouter", "en": "OpenRouter"}, "type": "openai", "base_url": "https://openrouter.ai/api/v1", "env": "OPENROUTER_API_KEY", "needs_key": True, "roles": ["text", "vision", "image"]},
    "xai": {"label": {"zh": "xAI Grok", "en": "xAI Grok"}, "type": "openai", "base_url": "https://api.x.ai/v1", "env": "XAI_API_KEY", "needs_key": True, "roles": ["text", "vision", "image"]},
    "mistral": {"label": {"zh": "Mistral", "en": "Mistral"}, "type": "openai", "base_url": "https://api.mistral.ai/v1", "env": "MISTRAL_API_KEY", "needs_key": True, "roles": ["text", "vision"]},
    "groq": {"label": {"zh": "Groq", "en": "Groq"}, "type": "openai", "base_url": "https://api.groq.com/openai/v1", "env": "GROQ_API_KEY", "needs_key": True, "roles": ["text", "vision"]},
    "ollama": {"label": {"zh": "Ollama（本机）", "en": "Ollama (local)"}, "type": "openai", "base_url": "http://localhost:11434/v1", "env": "", "needs_key": False, "roles": ["text", "vision"]},
    "lmstudio": {"label": {"zh": "LM Studio（本机）", "en": "LM Studio (local)"}, "type": "openai", "base_url": "http://localhost:1234/v1", "env": "", "needs_key": False, "roles": ["text", "vision"]},
    "custom": {"label": {"zh": "自定义（OpenAI 兼容）", "en": "Custom (OpenAI-compatible)"}, "type": "openai", "base_url": "", "env": "FIGWRIGHT_CUSTOM_API_KEY", "needs_key": False, "roles": ["text", "vision", "image"]},
}

DEFAULT_CONFIG: dict[str, Any] = {
    "providers": {},
    "roles": {"text": {"provider": "mock", "model": ""}, "vision": {"provider": "", "model": ""}, "image": {"provider": "mock", "model": ""}},
    "lang": "zh",
    "lang_chosen": False,  # until then the page may follow the browser's language
    "house_style": None,
}


class ConfigError(ValueError):
    """A setting is unusable; the message is safe to show to the user."""


def home() -> Path:
    return Path(os.environ.get("FIGWRIGHT_HOME") or (Path.home() / ".figwright"))


def config_path() -> Path:
    return home() / "config.json"


def projects_dir() -> Path:
    return home() / "projects"


def mask_key(key: str | None) -> str:
    """A hint that identifies a key without revealing it."""
    if not key:
        return ""
    k = str(key)
    return "•" * 6 if len(k) < 12 else f"{k[:3]}…{k[-4:]}"


def _url_origin(url: str) -> tuple[str, str, int | None] | None:
    u = (url or "").strip()
    if not u:
        return None
    parsed = urlparse(u)
    scheme = (parsed.scheme or "").lower()
    host = (parsed.hostname or "").lower().rstrip(".")
    if not scheme or not host:
        return None
    try:
        port = parsed.port
    except ValueError:
        return None
    if port is None:
        if scheme == "https":
            port = 443
        elif scheme == "http":
            port = 80
    return (scheme, host, port)


def _default_base_url(provider_id: str) -> str:
    preset = PRESETS.get(provider_id) or {}
    if preset.get("type") == "anthropic":
        return _ANTHROPIC_DEFAULT_BASE_URL
    return str(preset.get("base_url") or "").rstrip("/")


def _parse_ip(host: str) -> ipaddress.IPv4Address | ipaddress.IPv6Address | None:
    raw = host.strip("[]")
    if "%" in raw:
        raw = raw.split("%", 1)[0]
    try:
        ip = ipaddress.ip_address(raw)
    except ValueError:
        return None
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped is not None:
        return ip.ipv4_mapped
    return ip


def _is_forbidden_ip(ip: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    """IP ranges that are never valid targets (link-local/metadata, multicast, unspecified, reserved)."""
    if ip.is_link_local or ip.is_multicast or ip.is_unspecified:
        return True
    # Python's ipaddress module marks ::1 as is_reserved=True; exempt loopback here.
    return bool(ip.is_reserved and not ip.is_loopback)


def _is_blocked_ip(ip: ipaddress.IPv4Address | ipaddress.IPv6Address, *, allow_local: bool = False) -> bool:
    if _is_forbidden_ip(ip):
        return True
    if not allow_local:
        return ip.is_loopback or ip.is_private or not ip.is_global
    return False


def _is_local(host: str) -> bool:
    h = host.strip().lower().rstrip(".")
    if h in ("localhost", "host.docker.internal") or h.endswith((".localhost", ".local")):
        return True
    ip = _parse_ip(h)
    if ip is None or _is_forbidden_ip(ip):
        return False
    return ip.is_loopback or ip.is_private


def check_base_url(url: str) -> str:
    """Validate a provider endpoint. Plain http is only allowed for this machine and the local network."""
    u = (url or "").strip().rstrip("/")
    if not u:
        return ""
    parsed = urlparse(u)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise ConfigError("The API address must start with https:// (or http:// for a server on this computer or local network).")
    if parsed.username or parsed.password:
        raise ConfigError("Do not put credentials in the API address; use the key field.")
    try:
        port = parsed.port or (443 if parsed.scheme == "https" else 80)
    except ValueError as exc:
        raise ConfigError("The API address has an invalid port.") from exc
    ip = _parse_ip(parsed.hostname)
    if ip is not None:
        if _is_forbidden_ip(ip):
            raise ConfigError("That IP address is in a blocked range (link-local, multicast, unspecified, or reserved).")
    else:
        try:
            infos = socket.getaddrinfo(parsed.hostname, port, type=socket.SOCK_STREAM)
        except OSError:
            infos = []
        for _family, _type, _proto, _canon, sockaddr in infos:
            resolved = _parse_ip(sockaddr[0])
            if resolved is not None and _is_forbidden_ip(resolved):
                raise ConfigError("That host resolves to a blocked IP address.")
    if parsed.scheme == "http" and not _is_local(parsed.hostname):
        raise ConfigError("Plain http:// would send your API key unencrypted. Use https://, or http:// only for a local server.")
    return u


def validate_egress_url(url: str, *, allow_local: bool = False, require_https: bool = False) -> None:
    """Resolve and validate an outbound HTTP(S) target before connecting."""
    parsed = urlparse(url)
    scheme = (parsed.scheme or "").lower()
    host = parsed.hostname
    if require_https and scheme != "https":
        raise ConfigError("Only https:// URLs are allowed here.")
    if scheme not in ("http", "https") or not host:
        raise ConfigError("The target URL is not a valid http(s) address.")
    if parsed.username or parsed.password:
        raise ConfigError("Credentials in URLs are not allowed.")
    if scheme == "http" and not (allow_local and _is_local(host)):
        raise ConfigError("Plain http:// is not allowed for this provider.")
    try:
        port = parsed.port or (443 if scheme == "https" else 80)
    except ValueError as exc:
        raise ConfigError("The target URL has an invalid port.") from exc
    ip = _parse_ip(host)
    if ip is not None:
        if _is_blocked_ip(ip, allow_local=allow_local):
            raise ConfigError(f"Requests to {host} are blocked by egress policy.")
        return
    infos = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    if not infos:
        raise OSError(f"No addresses returned for {host}")
    for _family, _type, _proto, _canon, sockaddr in infos:
        resolved = _parse_ip(sockaddr[0])
        if resolved is None or _is_blocked_ip(resolved, allow_local=allow_local):
            raise ConfigError(f"Requests to {host} are blocked by egress policy.")


def patiently(action: Callable[[], Any]) -> Any:
    """Open or replace a file that another program (a second copy, a virus scanner) may hold for a moment."""
    for wait in (0.02, 0.05, 0.1, 0.2, 0.4, None):
        try:
            return action()
        except PermissionError:
            if wait is None:
                raise
            time.sleep(wait)


def _patiently(action: Callable[[], Any]) -> Any:
    """The same for the settings file, which one thread at a time may touch."""
    def alone() -> Any:
        with _CONFIG_LOCK:
            return action()

    return patiently(alone)


def load_config(*, include_environment: bool = True, strict: bool = False) -> dict:
    cfg = deepcopy(DEFAULT_CONFIG)
    path = config_path()
    try:
        data = json.loads(_patiently(lambda: path.read_text(encoding="utf-8")))
    except FileNotFoundError:
        data = {}
    except (OSError, ValueError) as exc:
        if strict:
            raise ConfigError("The settings file could not be read (it may be damaged). Fix or remove it before saving changes.") from exc
        data = {}
    if not isinstance(data, dict):
        if strict:
            raise ConfigError("The settings file could not be read (it may be damaged). Fix or remove it before saving changes.")
        data = {}
    if isinstance(data.get("providers"), dict):
        cfg["providers"] = {str(k): v for k, v in data["providers"].items() if isinstance(v, dict) and k in PRESETS}
    if isinstance(data.get("roles"), dict):
        for role in ROLES:
            r = data["roles"].get(role)
            if isinstance(r, dict):
                cfg["roles"][role] = {"provider": str(r.get("provider") or ""), "model": str(r.get("model") or "")}
    if data.get("lang") in ("zh", "en"):
        cfg["lang"], cfg["lang_chosen"] = data["lang"], True
    if isinstance(data.get("house_style"), dict):
        cfg["house_style"] = data["house_style"]
    if not include_environment:
        return cfg
    # Environment overrides (handy for servers, CI and the MCP server).
    for role in ROLES:
        p = os.environ.get(f"FIGWRIGHT_{role.upper()}_PROVIDER")
        m = os.environ.get(f"FIGWRIGHT_{role.upper()}_MODEL")
        if p and p in PRESETS:
            cfg["roles"][role]["provider"] = p
        if m:
            cfg["roles"][role]["model"] = m
    return cfg


def save_config(cfg: dict) -> None:
    path = config_path()
    path.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
    data = {"providers": cfg.get("providers", {}), "roles": cfg.get("roles", {}), "house_style": cfg.get("house_style")}
    if cfg.get("lang_chosen", True):
        data["lang"] = cfg.get("lang", "zh")
    fd, tmp = tempfile.mkstemp(prefix="config-", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(data, fh, ensure_ascii=False, indent=2)
        with contextlib.suppress(OSError):
            os.chmod(tmp, 0o600)
        _patiently(lambda: os.replace(tmp, path))
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def provider_settings(cfg: dict, provider_id: str) -> dict:
    """Effective settings of one provider: preset, saved overrides, environment key."""
    if provider_id not in PRESETS:
        raise ConfigError(f"Unknown provider {provider_id!r}.")
    preset = PRESETS[provider_id]
    saved = cfg.get("providers", {}).get(provider_id, {})
    saved_base = saved.get("base_url") or ""
    preset_base = preset.get("base_url") or ""
    allow_env_key = True
    if saved_base:
        if preset["type"] == "anthropic":
            allow_env_key = _url_origin(saved_base) == _url_origin(_ANTHROPIC_DEFAULT_BASE_URL)
        elif preset_base:
            allow_env_key = _url_origin(saved_base) == _url_origin(preset_base)
    env_key = (os.environ.get(preset["env"]) if (allow_env_key and preset.get("env")) else "") or ""
    key = saved.get("api_key") or env_key
    base = saved_base or preset_base or ""
    if preset["type"] == "anthropic" and not saved_base:
        base = os.environ.get("ANTHROPIC_BASE_URL", "")
    return {
        "id": provider_id,
        "type": preset["type"],
        "base_url": base,
        "api_key": key,
        "key_from_env": bool(key) and not saved.get("api_key"),
        "needs_key": preset.get("needs_key", True),
        "default_model": preset.get("default_model", ""),
    }


def role_settings(cfg: dict, role: str) -> dict:
    """Provider + model for a role. ``vision`` falls back to ``text``; ``image`` has no fallback."""
    r = cfg.get("roles", {}).get(role) or {}
    pid, model = r.get("provider") or "", r.get("model") or ""
    if not pid and role == "vision":
        return role_settings(cfg, "text")
    if not pid:
        raise ConfigError("No image model is configured. Open Settings and choose a provider for images." if role == "image" else "No model is configured. Open Settings and choose a provider.")
    s = provider_settings(cfg, pid)
    s["model"] = model or s["default_model"]
    s["role"] = role
    return s


def public_config(cfg: dict) -> dict:
    """The configuration as shown to the browser: keys replaced by a masked hint."""
    providers = []
    for pid, preset in PRESETS.items():
        s = provider_settings(cfg, pid)
        saved = cfg.get("providers", {}).get(pid, {})
        providers.append(
            {
                "id": pid,
                "label": preset["label"],
                "type": preset["type"],
                "base_url": s["base_url"],
                "default_base_url": preset.get("base_url", ""),
                "base_url_overridden": bool(saved.get("base_url")),
                "needs_key": preset.get("needs_key", True),
                "key_set": bool(s["api_key"]),
                "key_hint": mask_key(s["api_key"]),
                "key_from_env": s["key_from_env"],
                "env": preset.get("env", ""),
                "roles": preset.get("roles", []),
                "default_model": preset.get("default_model", ""),
            }
        )
    return {"providers": providers, "roles": deepcopy(cfg.get("roles", {})), "lang": cfg.get("lang", "zh"), "house_style": cfg.get("house_style"), "config_path": str(config_path())}


def update_config(cfg: dict, patch: dict) -> dict:
    """Apply a settings change coming from the UI. Returns the new configuration (already saved)."""
    out = deepcopy(cfg)
    for key in ("providers", "roles"):
        if key in patch and patch[key] is not None and not isinstance(patch[key], dict):
            raise ConfigError(f"'{key}' must be a JSON object.")
    for pid, p in (patch.get("providers") or {}).items():
        if pid not in PRESETS or not isinstance(p, dict):
            continue
        cur = dict(out["providers"].get(pid, {}))
        if "base_url" in p:
            prev_origin = _url_origin(cur.get("base_url") or _default_base_url(pid))
            url = check_base_url(str(p.get("base_url") or ""))
            if url and url != PRESETS[pid].get("base_url", "").rstrip("/"):
                cur["base_url"] = url
            else:
                cur.pop("base_url", None)
            new_origin = _url_origin(cur.get("base_url") or _default_base_url(pid))
            if new_origin != prev_origin:
                cur.pop("api_key", None)
        if p.get("clear_key"):
            cur.pop("api_key", None)
        elif isinstance(p.get("api_key"), str) and p["api_key"].strip():
            key = p["api_key"].strip()
            if any(ch in key for ch in "\r\n\t ") or "•" in key or "…" in key:
                raise ConfigError("That does not look like an API key (it contains spaces or mask characters).")
            cur["api_key"] = key
        if cur:
            out["providers"][pid] = cur
        else:
            out["providers"].pop(pid, None)
    for role, r in (patch.get("roles") or {}).items():
        if role in ROLES and isinstance(r, dict):
            pid = str(r.get("provider") or "")
            if pid and pid not in PRESETS:
                raise ConfigError(f"Unknown provider {pid!r}.")
            out["roles"][role] = {"provider": pid, "model": str(r.get("model") or "").strip()[:200]}
    if patch.get("lang") in ("zh", "en"):
        out["lang"], out["lang_chosen"] = patch["lang"], True
    if "house_style" in patch:
        hs = patch["house_style"]
        out["house_style"] = hs if isinstance(hs, dict) else None
    save_config(out)
    return out


def patch_config(patch: dict) -> dict:
    """Serialize edits in this process and keep environment overrides off disk."""
    with _CONFIG_LOCK:
        update_config(load_config(include_environment=False, strict=True), patch)
        return load_config()
