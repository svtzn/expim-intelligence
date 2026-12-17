"""One local, server-side LLM profile. Never serialize its credential to the UI."""

import json
import os
import tempfile
from ipaddress import ip_address
from pathlib import Path
from socket import gaierror, getaddrinfo
from typing import Literal

from openai import OpenAI, OpenAIError
from pydantic import BaseModel, ConfigDict, Field, HttpUrl, SecretStr

from .operations import Problem

LOCAL = {"lmstudio": 1234, "ollama": 11434}
CLOUD = {
    "openai": "https://api.openai.com/v1",
    "openrouter": "https://openrouter.ai/api/v1",
    "deepseek": "https://api.deepseek.com/v1",
}


class Endpoint(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    provider: Literal[
        "lmstudio", "ollama", "openai", "openrouter", "deepseek", "custom"
    ] = "custom"
    base_url: HttpUrl | None = None
    api_key: SecretStr = Field(default=SecretStr(""), max_length=4096)


class Connection(Endpoint):
    model: str = Field(min_length=1, max_length=250)


def local_url(provider):
    host = "host.docker.internal" if Path("/.dockerenv").exists() else "127.0.0.1"
    port = int(os.getenv(provider.upper() + "_PORT") or LOCAL[provider])
    return f"http://{host}:{port}/v1"


def is_local(config):
    return config.get("provider") in LOCAL


def endpoints():
    return {**CLOUD, **{name: local_url(name) for name in LOCAL}}


def location():
    return Path(os.getenv("EXPIM_SETTINGS_DIR", ".local-settings")) / "provider.json"


def current():
    path = location()
    if path.exists():
        cfg = json.loads(path.read_text(encoding="utf-8"))
        if is_local(cfg):
            cfg["base_url"] = local_url(cfg["provider"])
        return cfg
    return {
        k: os.getenv("LLM_" + k.upper(), "") for k in ("api_key", "model", "base_url")
    }


def status():
    cfg = current()
    local = location().exists()
    return dict(
        enabled=all(cfg.values()),
        provider=cfg.get("provider", "custom"),
        model=cfg["model"] or None,
        source="ui" if local else ("env" if all(cfg.values()) else None),
        base_url=cfg["base_url"] if local else None,
    )


def credentials(body):
    key = body.api_key.get_secret_value().strip()
    if key and (not key.isascii() or not key.isprintable()):
        raise Problem(422, "Проверьте формат ключа")
    if body.provider in LOCAL:
        return {
            "api_key": key or "local",
            "base_url": local_url(body.provider),
            "provider": body.provider,
        }
    if not key:
        raise Problem(422, "Введите API-ключ провайдера")
    if body.provider in CLOUD:
        return {
            "api_key": key,
            "base_url": CLOUD[body.provider],
            "provider": body.provider,
        }
    url = body.base_url
    if not url:
        raise Problem(422, "Укажите адрес API")
    if (
        url.scheme != "https"
        or url.username
        or url.password
        or url.query
        or url.fragment
        or url.port != 443
    ):
        raise Problem(422, "Укажите HTTPS-адрес API без параметров и учётных данных")
    try:
        hosts = getaddrinfo(url.host.strip("[]"), 443)
    except gaierror as exc:
        raise Problem(422, "Не удалось найти сервер API") from exc
    if not hosts or any(not ip_address(h[4][0]).is_global for h in hosts):
        raise Problem(422, "Для локального сервера используйте настройки .env")
    return {"api_key": key, "base_url": str(url).rstrip("/"), "provider": "custom"}


def list_models(body):
    cfg = credentials(body)
    try:
        with OpenAI(
            api_key=cfg["api_key"], base_url=cfg["base_url"], timeout=10, max_retries=0
        ) as client:
            items = client.models.list().data
            return {
                "models": sorted(
                    {m.id for m in items if m.id and "embedding" not in m.id.lower()}
                )
            }
    except (OpenAIError, ValueError, TypeError, AttributeError) as exc:
        if getattr(exc, "status_code", None) in (401, 403):
            raise Problem(
                422, "Проверьте ключ и разрешения на чтение списка моделей"
            ) from exc
        reason = (
            "Запустите локальный API-сервер и проверьте его порт"
            if is_local(cfg)
            else "Провайдер не вернул список. Введите ID модели вручную"
        )
        raise Problem(422, reason) from exc


def configure(body):
    config = credentials(body) | {"model": body.model}
    local = is_local(config)
    # Validate tool calling with a synthetic request before replacing the active profile.
    try:
        with OpenAI(
            api_key=config["api_key"],
            base_url=config["base_url"],
            timeout=180 if local else 30,
            max_retries=0,
        ) as client:
            response = client.chat.completions.create(
                model=body.model,
                messages=[{"role": "user", "content": "Call ping once."}],
                tools=[
                    {
                        "type": "function",
                        "function": {
                            "name": "ping",
                            "parameters": {"type": "object", "properties": {}},
                        },
                    }
                ],
                **({} if local else {"tool_choice": "required"}),
            )
            calls = response.choices[0].message.tool_calls
            if not calls or calls[0].function.name != "ping":
                raise Problem(
                    422, "Модель не подтвердила поддержку вызова инструментов"
                )
    except (OpenAIError, ValueError, AttributeError, IndexError, TypeError) as exc:
        code = getattr(exc, "status_code", None)
        reason = {
            401: "Ключ не принят",
            403: "Нет доступа к модели",
            429: "Исчерпан лимит запросов",
            404: "API или модель не найдены",
        }.get(code, "Проверьте адрес, модель и поддержку Tool Calling")
        raise Problem(422, reason) from exc
    path = location()
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        dir=path.parent, delete=False, mode="w", encoding="utf-8"
    ) as file:
        json.dump(config, file)
    os.replace(file.name, path)
    return status()


def remove():
    location().unlink(missing_ok=True)
    return status()
