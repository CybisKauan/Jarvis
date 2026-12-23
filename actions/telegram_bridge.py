"""Telegram remote channel for the existing JARVIS live session."""
from __future__ import annotations

import threading
import time
from typing import Callable

import requests


class TelegramBridge:
    def __init__(self, token: str, allowed_user_ids: list[int],
                 on_message: Callable[[str], None], logger=print):
        self.token = token.strip()
        self.allowed_user_ids = set(allowed_user_ids)
        self.on_message = on_message
        self.logger = logger
        self.base_url = f"https://api.telegram.org/bot{self.token}"
        self._stop = threading.Event()
        self._thread = None
        self._offset = 0
        self._chat_id = None
        self._http = requests.Session()

    def start(self):
        if self._thread and self._thread.is_alive():
            return
        self._thread = threading.Thread(target=self._poll, daemon=True,
                                        name="JARVIS-Telegram")
        self._thread.start()
        self.logger("[Telegram] Remote channel starting...")

    def stop(self):
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=3)
        self._http.close()

    def send_message(self, text: str):
        if not self._chat_id or not text:
            return
        for start in range(0, len(text), 4000):
            try:
                self._http.post(f"{self.base_url}/sendMessage", json={
                    "chat_id": self._chat_id,
                    "text": text[start:start + 4000],
                }, timeout=15).raise_for_status()
            except requests.RequestException as exc:
                self.logger(f"[Telegram] Send failed: {exc}")
                return

    def _poll(self):
        while not self._stop.is_set():
            try:
                response = self._http.get(f"{self.base_url}/getUpdates", params={
                    "offset": self._offset, "timeout": 25,
                    "allowed_updates": '["message"]',
                }, timeout=35)
                response.raise_for_status()
                payload = response.json()
                if not payload.get("ok"):
                    raise RuntimeError("Telegram API returned ok=false")
                for update in payload.get("result", []):
                    self._offset = update["update_id"] + 1
                    message = update.get("message") or {}
                    sender = message.get("from") or {}
                    user_id = sender.get("id")
                    chat_id = (message.get("chat") or {}).get("id")
                    text = (message.get("text") or "").strip()
                    if not user_id or not chat_id or not text:
                        continue
                    if text == "/id":
                        self._http.post(f"{self.base_url}/sendMessage", json={
                            "chat_id": chat_id,
                            "text": f"Seu Telegram User ID: {user_id}",
                        }, timeout=15)
                        continue
                    if user_id not in self.allowed_user_ids:
                        self._http.post(f"{self.base_url}/sendMessage", json={
                            "chat_id": chat_id,
                            "text": "Acesso não autorizado. Peça ao administrador para liberar seu User ID.",
                        }, timeout=15)
                        continue
                    self._chat_id = chat_id
                    if text == "/start":
                        self.send_message("JARVIS conectado. Envie uma mensagem para conversar.")
                    elif text == "/help":
                        self.send_message("Envie uma mensagem para conversar com o JARVIS. Use /id para consultar seu User ID.")
                    else:
                        self.on_message(text)
            except (requests.RequestException, ValueError, RuntimeError) as exc:
                if not self._stop.is_set():
                    self.logger(f"[Telegram] Connection error: {exc}")
                    self._stop.wait(5)
