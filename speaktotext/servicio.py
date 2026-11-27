from __future__ import annotations

import ctypes
import threading
import time
from pathlib import Path
from typing import Callable

from . import exportar, post
from .engine import Cancelado, Opciones, Transcriptor


def no_dormir(activo: bool) -> None:
    try:
        ctypes.windll.kernel32.SetThreadExecutionState(
            0x80000001 if activo else 0x80000000)
    except Exception:
        pass


def procesar_cola(motor: Transcriptor, trabajos: list[tuple[int, Path]],
                  op: Opciones, guardar: bool, formatos: list[str],
                  salida: Path, mate: bool, glosario: str,
                  cancelar: threading.Event, emit: Callable[..., None]) -> None:
    no_dormir(True)
    try:
        for n, (i, ruta) in enumerate(trabajos, 1):
            if cancelar.is_set():
                emit("estado_item", i, "cancelado")
                continue
            tag = f"[{n}/{len(trabajos)}] {ruta.name}"
            emit("estado_item", i, "procesando")
            t0 = time.time()
            try:
                def on_prog(frac, seg, i=i, t0=t0, tag=tag):
                    emit("prog", i, frac, seg, time.time() - t0, tag)
                res = motor.transcribir(
                    ruta, op, lambda m, tag=tag: emit("msg", f"{tag} · {m}"),
                    on_prog, cancelar)
                if guardar and formatos:
                    salida.mkdir(parents=True, exist_ok=True)
                    final = post.aplicar(res, mate, glosario)
                    for f in formatos:
                        exportar.guardar(final, salida / ruta.stem, f)
                emit("fin", i, res)
            except Cancelado:
                emit("estado_item", i, "cancelado")
            except Exception as e:
                emit("error", i, f"{type(e).__name__}: {e}")
    finally:
        no_dormir(False)
        emit("cola_fin")
