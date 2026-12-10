import asyncio
import os
from dotenv import load_dotenv
from anthropic import AsyncAnthropic
from openai import AsyncOpenAI

load_dotenv()

PROMPT = "¿Qué es la entropía?"


async def consultar_llm(prompt: str) -> str:
    provider = os.getenv("LLM_PROVIDER", "anthropic").strip().lower()

    if provider == "anthropic":
        api_key = os.getenv("ANTHROPIC_API_KEY")
        if not api_key:
            raise ValueError("Falta ANTHROPIC_API_KEY en el archivo .env")
        client = AsyncAnthropic(api_key=api_key)
        response = await client.messages.create(
            model="claude-haiku-4-5",
            max_tokens=200,
            messages=[{"role": "user", "content": prompt}],
        )
        return response.content[0].text

    if provider == "openai":
        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key:
            raise ValueError("Falta OPENAI_API_KEY en el archivo .env")
        client = AsyncOpenAI(api_key=api_key)
        response = await client.chat.completions.create(
            model="gpt-5.4-mini",
            max_tokens=200,
            messages=[{"role": "user", "content": prompt}],
        )
        return response.choices[0].message.content or ""

    if provider == "mock":
        return "[MOCK] La entropía es una medida del desorden o la incertidumbre en un sistema."

    raise ValueError(
        f"LLM_PROVIDER no reconocido: {provider!r} (usá 'anthropic', 'openai' o 'mock')"
    )


async def main():
    provider = os.getenv("LLM_PROVIDER", "anthropic").strip().lower()
    print(f"Probando proveedor: {provider}")
    print(f"Pregunta: {PROMPT}\n")
    respuesta = await consultar_llm(PROMPT)
    print(f"Respuesta:\n{respuesta}")


if __name__ == "__main__":
    asyncio.run(main())
