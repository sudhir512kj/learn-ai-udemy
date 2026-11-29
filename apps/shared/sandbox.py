"""
Modal sandbox wrapper for agent tool execution.

Set USE_MODAL=true in .env to run eligible tools in isolated Modal sandboxes.
Defaults to USE_MODAL=false — all tools run in-process (original behaviour).

Tools that write to st.session_state (create_workbook, create_networking_workbook,
query_postgres, execute_postgres) are intentionally excluded — they must run
in-process to access Streamlit session state.
"""

import os
import functools
from typing import Callable


_USE_MODAL = os.getenv("USE_MODAL", "false").lower() == "true"


def _build_modal_app():
    """Lazily build the Modal app and sandboxed image. Only called when USE_MODAL=true."""
    import modal  # noqa: PLC0415

    _image = (
        modal.Image.debian_slim(python_version="3.11")
        .pip_install(
            "langchain-core",
            "langchain-openai",
            "langchain-aws",
            "ipaddress",
        )
    )
    _app = modal.App("learn-ai-agent-tools")
    return _app, _image


def sandboxed(fn: Callable) -> Callable:
    """
    Decorator that runs a tool function inside a Modal sandbox when USE_MODAL=true.
    When USE_MODAL=false (default), the function runs in-process — zero overhead,
    zero Modal dependency, fully backward compatible.

    Usage:
        @tool
        @sandboxed
        def explain_sql(sql_query: str) -> str:
            ...

    The decorated function must:
    - Accept only JSON-serialisable arguments
    - Return a string (all LangChain tools return str)
    - NOT access st.session_state (use in-process tools for that)
    """
    if not _USE_MODAL:
        return fn  # passthrough — original behaviour preserved

    import modal  # noqa: PLC0415

    _app, _image = _build_modal_app()

    secrets = []
    provider = os.getenv("LLM_PROVIDER", "bedrock").lower()
    if provider == "openai":
        secrets.append(modal.Secret.from_name("openai-secret"))
    else:
        secrets.append(modal.Secret.from_name("aws-bedrock-secret"))

    @_app.function(
        image=_image,
        secrets=secrets,
        timeout=60,
        retries=1,
    )
    def _remote(**kwargs):
        return fn(**kwargs)

    @functools.wraps(fn)
    def _wrapper(*args, **kwargs):
        # Convert positional args to kwargs using the function signature
        import inspect
        sig = inspect.signature(fn)
        bound = sig.bind(*args, **kwargs)
        bound.apply_defaults()
        return _remote.remote(**bound.arguments)

    return _wrapper
