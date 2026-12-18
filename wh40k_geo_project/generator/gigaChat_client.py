"""Клиент API GigaChat (Сбер) для генерации текстовых полей датасета.

Ключ авторизации НИКОГДА не хранится в репозитории: он читается из переменной
окружения GIGACHAT_AUTH_KEY (или файла .env, который добавлен в .gitignore).

Протокол:
  1) POST https://ngw.devices.sberbank.ru:9443/api/v2/oauth
     (Basic <auth_key>, scope=GIGACHAT_API_PERS) -> access_token
  2) POST https://api.giga.chat/v1/chat/completions
     (Bearer <access_token>) -> ответ модели

Если ключ не задан или API недоступен, клиент переключается в offline-режим:
тексты составляются из локальных шаблонов (см. generate.py), а в data/gigachat_cache.json
сохраняется признак источника ("gigachat" / "offline"). Это позволяет полностью
воспроизвести генерацию без сети, не меняя seed и структуру данных.
"""
from __future__ import annotations

import json
import os
import time
import uuid
from pathlib import Path

import requests

OAUTH_URL = "https://ngw.devices.sberbank.ru:9443/api/v2/oauth"
API_URL = "https://api.giga.chat/v1/chat/completions"


class GigaChatClient:
    def __init__(self, auth_key: str | None = None, model: str = "GigaChat-2",
                 cache_path: str | Path | None = None, verify_ssl: bool = True,
                 requests_per_minute: int = 12, enabled: bool = True):
        self.auth_key = auth_key or os.environ.get("GIGACHAT_AUTH_KEY", "").strip()
        self.model = model
        self.verify_ssl = verify_ssl
        self.enabled = enabled and bool(self.auth_key)
        self.requests_per_minute = requests_per_minute
        self._last_request = 0.0
        self._token = None
        self._token_expires = 0
        self.cache: dict[str, list[str]] = {}
        self.cache_path = Path(cache_path) if cache_path else None
        if self.cache_path and self.cache_path.exists():
            try:
                self.cache = json.loads(self.cache_path.read_text(encoding="utf-8"))
            except Exception:
                self.cache = {}

    # ------------------------------------------------------------------ auth
    def _get_token(self) -> str:
        if self._token and time.time() < self._token_expires - 60:
            return self._token
        resp = requests.post(
            OAUTH_URL,
            headers={"Authorization": f"Basic {self.auth_key}",
                     "RqUID": str(uuid.uuid4()),
                     "Content-Type": "application/x-www-form-urlencoded"},
            data={"scope": "GIGACHAT_API_PERS"},
            timeout=30, verify=self.verify_ssl,
        )
        resp.raise_for_status()
        payload = resp.json()
        self._token = payload["access_token"]
        # expires_at — миллисекунды epoch
        self._token_expires = payload.get("expires_at", (time.time() + 1800) * 1000) / 1000
        return self._token

    # --------------------------------------------------------------- request
    def _throttle(self):
        wait = 60.0 / max(self.requests_per_minute, 1) - (time.time() - self._last_request)
        if wait > 0:
            time.sleep(wait)
        self._last_request = time.time()

    def complete(self, prompt: str, max_tokens: int = 400, temperature: float = 0.8) -> str:
        """Один запрос к /chat/completions. Возвращает текст ответа модели."""
        if not self.enabled:
            raise RuntimeError("GigaChat disabled: GIGACHAT_AUTH_KEY is not set")
        self._throttle()
        token = self._get_token()
        resp = requests.post(
            API_URL,
            headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
            json={"model": self.model,
                  "messages": [{"role": "user", "content": prompt}],
                  "temperature": temperature, "max_tokens": max_tokens},
            timeout=120, verify=self.verify_ssl,
        )
        resp.raise_for_status()
        return resp.json()["choices"][0]["message"]["content"]

    def complete_json_list(self, key: str, prompt: str, expect: int) -> list[str]:
        """Запрос списка строк с кэшированием по ключу.

        Возвращает список строк и кэширует его в gigachat_cache.json, чтобы
        повторный запуск генерации не тратил токены и был детерминированным.
        """
        if key in self.cache and self.cache[key]:
            return self.cache[key]
        if not self.enabled:
            return []
        raw = self.complete(prompt)
        items = _parse_json_list(raw)
        if items:
            self.cache[key] = items[:expect] if expect else items
            self._save_cache()
        return self.cache.get(key, [])

    def _save_cache(self):
        if self.cache_path:
            self.cache_path.parent.mkdir(parents=True, exist_ok=True)
            self.cache_path.write_text(json.dumps(self.cache, ensure_ascii=False, indent=1),
                                       encoding="utf-8")


def _parse_json_list(raw: str) -> list[str]:
    raw = raw.strip()
    start, end = raw.find("["), raw.rfind("]")
    if start != -1 and end != -1:
        try:
            data = json.loads(raw[start:end + 1])
            if isinstance(data, list):
                return [str(x).strip() for x in data if str(x).strip()]
        except json.JSONDecodeError:
            pass
    # fallback: построчно, срезая маркеры списка
    out = []
    for line in raw.splitlines():
        line = line.strip().lstrip("-*•").strip()
        line = line.split(". ", 1)[-1] if line[:3].strip(".").isdigit() else line
        line = line.strip('"«» ')
        if line:
            out.append(line)
    return out
