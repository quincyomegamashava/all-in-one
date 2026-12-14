from pathlib import Path


def test_frontend_source_does_not_reference_the_provider_key():
    root = Path(__file__).resolve().parents[2] / "frontend"
    banned = ("CAIMEX_API_KEY", "sk-or-", "OPENAI_COMPATIBLE_API_KEY")
    for path in root.rglob("*"):
        if "node_modules" in path.parts or ".next" in path.parts:
            continue
        if path.suffix not in {".ts", ".tsx", ".js", ".css"}:
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        for token in banned:
            assert token not in text, f"{token} found in {path}"
