"""
LLM factory — returns the configured LLM based on LLM_PROVIDER env var.

Set in .env:
    LLM_PROVIDER=bedrock          # use AWS Bedrock (default, recommended)
    LLM_PROVIDER=openai           # use OpenAI

Bedrock env vars (uses ~/.aws/credentials or instance role — no key in .env):
    AWS_DEFAULT_REGION=us-east-1
    BEDROCK_MODEL=anthropic.claude-3-5-haiku-20241022-v1:0   # optional override

OpenAI env vars:
    OPENAI_API_KEY=sk-...
    OPENAI_MODEL=gpt-4o-mini                                  # optional override
"""

import os


def get_llm(temperature: float = 0.2):
    """
    Return a LangChain chat model based on LLM_PROVIDER env var.
    Defaults to Bedrock (Claude 3.5 Haiku) if LLM_PROVIDER is not set.

    Args:
        temperature: Sampling temperature passed to the model.

    Returns:
        A LangChain BaseChatModel instance.
    """
    provider = os.getenv("LLM_PROVIDER", "bedrock").lower()

    if provider == "openai":
        from langchain_openai import ChatOpenAI
        model = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
        return ChatOpenAI(model=model, temperature=temperature)

    # Default: AWS Bedrock — credentials come from ~/.aws/credentials or instance role
    from langchain_aws import ChatBedrockConverse
    model = os.getenv("BEDROCK_MODEL", "anthropic.claude-3-5-haiku-20241022-v1:0")
    region = os.getenv("AWS_DEFAULT_REGION", "us-east-1")
    return ChatBedrockConverse(model=model, temperature=temperature, region_name=region)
