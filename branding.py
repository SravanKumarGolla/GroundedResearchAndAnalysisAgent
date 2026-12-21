"""Run with the project's .venv Python after installing or upgrading Streamlit."""
from pathlib import Path

APP_NAME = "Agentic Insurance Recommendation RAG"


def brand_startup():
    import streamlit

    env = Path(__file__).resolve().parent / ".venv"
    index = (Path(streamlit.__file__).parent / "static" / "index.html").resolve()
    if not index.is_relative_to(env.resolve()):
        raise RuntimeError("Use this project's .venv to avoid modifying a shared Streamlit installation.")
    original = b"<title>Streamlit</title>"
    branded = f"<title>{APP_NAME}</title>".encode()
    html = index.read_bytes()
    if branded in html:
        return
    if html.count(original) != 1:
        raise RuntimeError("Unexpected Streamlit startup HTML. No changes made.")
    index.write_bytes(html.replace(original, branded))


if __name__ == "__main__":
    brand_startup()
