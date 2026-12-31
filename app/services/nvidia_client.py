import logging
from functools import lru_cache

from openai import (
    APIConnectionError,
    APIStatusError,
    APITimeoutError,
    AsyncOpenAI,
    OpenAIError,
)

from app.core.config import get_settings


logger = logging.getLogger(__name__)


class NVIDIAConfigurationError(Exception):
    """Raised when NVIDIA API configuration is missing or invalid."""


class NVIDIAServiceError(Exception):
    """Raised when NVIDIA API generation fails."""


@lru_cache(maxsize=1)
def get_nvidia_client() -> AsyncOpenAI:
    settings = get_settings()

    if settings.nvidia_api_key is None:
        raise NVIDIAConfigurationError(
            "NVIDIA API key is not configured"
        )

    api_key = settings.nvidia_api_key.get_secret_value()

    if not api_key.strip():
        raise NVIDIAConfigurationError(
            "NVIDIA API key is empty"
        )

    return AsyncOpenAI(
        api_key=api_key,
        base_url=settings.nvidia_base_url,
        timeout=settings.nvidia_timeout_seconds,
        max_retries=settings.nvidia_max_retries,
    )


async def generate_text(
    system_prompt: str,
    user_prompt: str,
    max_tokens: int = 1500,
) -> str:
    settings = get_settings()

    try:
        client = get_nvidia_client()

        response = await client.chat.completions.create(
            model=settings.nvidia_model,
            messages=[
                {
                    "role": "system",
                    "content": system_prompt,
                },
                {
                    "role": "user",
                    "content": user_prompt,
                },
            ],
            max_tokens=max_tokens,
        )

        if not response.choices:
            raise NVIDIAServiceError(
                "NVIDIA returned an empty response"
            )

        content = response.choices[0].message.content

        if not content or not content.strip():
            raise NVIDIAServiceError(
                "NVIDIA returned empty generated content"
            )

        return content.strip()

    except NVIDIAConfigurationError:
        raise

    except NVIDIAServiceError:
        raise

    except (
        APIConnectionError,
        APITimeoutError,
        APIStatusError,
        OpenAIError,
    ) as exc:
        logger.exception("NVIDIA API request failed")

        raise NVIDIAServiceError(
            "AI generation failed. Please try again later."
        ) from exc