"""
Cliente principal do provedor OpenRouter.

Integra autenticação, transporte HTTP, conversação,
visão computacional e gerenciamento de modelos.
"""

import logging
from typing import Optional

from .authentication import load_api_key
from .chat import OpenRouterChat
from .model import TEXT_MODELS, VISION_MODELS
from .rate_limit import RateLimitManager
from .transport import OpenRouterTransport
from .vision import OpenRouterVision


logger = logging.getLogger("openrouter_client")


class OpenRouterClient:
    """Interface principal de comunicação com o OpenRouter."""

    def __init__(self) -> None:
        self.api_key = load_api_key()

        self._headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": "https://github.com/mark-xxv",
            "X-Title": "Electron-tree",
        }

        self.rate_limit = RateLimitManager()

        self.transport = OpenRouterTransport(
            self._headers,
            self.rate_limit,
        )

        self.chat_service = OpenRouterChat(self.transport)
        self.vision_service = OpenRouterVision(self.transport)

    def chat(
        self,
        prompt: str,
        system: str = (
            "Você é um componente do Electron-tree, "
            "um assistente de IA. Seja conciso, prestativo e preciso."
        ),
        model: Optional[str] = None,
        max_tokens: int = 4096,
        temperature: float = 0.7,
    ) -> str:
        """Executa uma conversa convencional."""

        return self.chat_service.chat(
            prompt, system, model, max_tokens, temperature
        )

    def chat_json(
        self,
        prompt: str,
        system: str = (
            "Retorne APENAS JSON válido. "
            "Sem blocos de markdown, sem texto extra, sem explicações."
        ),
        model: Optional[str] = None,
        max_tokens: int = 4096,
    ) -> dict:
        """Executa uma conversa com retorno JSON."""

        return self.chat_service.chat_json(
            prompt, system, model, max_tokens
        )

    def vision(
        self,
        prompt: str,
        image_b64: str,
        mime: str = "image/png",
        system: str = (
            "Analise a imagem e descreva o que você vê "
            "de forma clara e concisa."
        ),
        model: Optional[str] = None,
        max_tokens: int = 1024,
    ) -> str:
        """Analisa uma imagem em Base64."""

        return self.vision_service.vision(
            prompt, image_b64, mime, system, model, max_tokens
        )

    def vision_from_file(
        self,
        prompt: str,
        image_path: str,
        system: str = (
            "Analise a imagem e descreva o que você vê "
            "de forma clara e concisa."
        ),
        model: Optional[str] = None,
        max_tokens: int = 1024,
    ) -> str:
        """Analisa uma imagem armazenada localmente."""

        return self.vision_service.vision_from_file(
            prompt, image_path, system, model, max_tokens
        )

    def multi_turn(
        self,
        messages: list[dict],
        model: Optional[str] = None,
        max_tokens: int = 4096,
        temperature: float = 0.7,
    ) -> str:
        """Executa uma conversa com múltiplas mensagens."""

        return self.chat_service.multi_turn(
            messages, model, max_tokens, temperature
        )

    def available_models(self) -> dict:
        """Retorna informações sobre os modelos disponíveis."""

        return {
            "text_models": TEXT_MODELS,
            "vision_models": VISION_MODELS,
            "rate_limited": self.rate_limit.available_models(),
            "total_text": len(TEXT_MODELS),
            "total_vision": len(VISION_MODELS),
        }