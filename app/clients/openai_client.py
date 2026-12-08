
import json
from typing import Any

from openai import AsyncOpenAI

from app.core.config import settings

#Retrieve the configured OpenAI API key.
def get_openai_api_key():

    api_key = settings.openai_api_key.get_secret_value()

    if not api_key:
        raise RuntimeError("OPENAI_API_KEY is not configured.")

    return api_key

#Execute an OpenAI Responses API request.
async def create_openai_response(
    *,
    instructions: str,
    input_data: str | list[dict[str, str]],
    response_format: dict[str, Any] | None = None,
):

    client = AsyncOpenAI(api_key=get_openai_api_key())

    try:
        request_arguments: dict[str, Any] = {
            "model": settings.openai_model,
            "instructions": instructions,
            "input": input_data,
        }

        if response_format is not None:
            request_arguments["text"] = {
                "format": response_format,
            }

        response = await client.responses.create(
            **request_arguments
        )

        output_text = response.output_text

        if not output_text or not output_text.strip():
            raise RuntimeError("OpenAI returned an empty response.")

        return output_text.strip()

    finally:
        await client.close()

#Generate and parse a structured JSON response.
async def create_openai_json_response(
    *,
    instructions: str,
    input_data: str | list[dict[str, str]],
    schema_name: str,
    schema: dict[str, Any],
):

    response_format = {
        "type": "json_schema",
        "name": schema_name,
        "strict": True,
        "schema": schema,
    }

    output_text = await create_openai_response(
        instructions=instructions,
        input_data=input_data,
        response_format=response_format,
    )

    try:
        result = json.loads(output_text)

    except json.JSONDecodeError as exc:
        raise RuntimeError(
            "OpenAI returned invalid structured JSON."
        ) from exc

    if not isinstance(result, dict):
        raise RuntimeError(
            "OpenAI structured response must be a JSON object."
        )

    return result

#Generate embeddings using the configured embedding model.
async def create_openai_embeddings(
    texts: list[str],
):

    if not texts:
        return []

    normalized_texts = [
        text.strip()
        for text in texts
    ]

    if any(not text for text in normalized_texts):
        raise ValueError(
            "Embedding input cannot contain empty text."
        )

    client = AsyncOpenAI(api_key=get_openai_api_key())

    try:
        response = await client.embeddings.create(
            model=settings.openai_embedding_model,
            input=normalized_texts,
            dimensions=settings.embedding_dimensions,
        )

        if len(response.data) != len(normalized_texts):
            raise RuntimeError(
                "Embedding response count does not match input count."
            )

        ordered_data = sorted(
            response.data,
            key=lambda item: item.index,
        )

        embeddings = [
            item.embedding
            for item in ordered_data
        ]

        if any(
            len(embedding) != settings.embedding_dimensions
            for embedding in embeddings
        ):
            raise RuntimeError(
                "Embedding dimensions do not match configuration."
            )

        return embeddings

    finally:
        await client.close()
