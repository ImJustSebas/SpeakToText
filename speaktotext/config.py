import json
from pathlib import Path

RUTA = Path(__file__).resolve().parent.parent / "ajustes.json"


def cargar() -> dict:
    try:
        return json.loads(RUTA.read_text(encoding="utf-8"))
    except Exception:
        return {}


def guardar(d: dict) -> None:
    try:
        RUTA.write_text(json.dumps(d, ensure_ascii=False, indent=2),
                        encoding="utf-8")
    except OSError:
        pass
