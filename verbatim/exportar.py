from __future__ import annotations

import json
import textwrap
from pathlib import Path

from .engine import Resultado


def ts(seg: float, sep: str = ",", horas: bool = True) -> str:
    ms = int(round(seg * 1000))
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    base = f"{h:02}:{m:02}:{s:02}" if horas or h else f"{m:02}:{s:02}"
    return base if sep == "" else f"{base}{sep}{ms:03}"


def parrafos(r: Resultado, pausa: float = 1.5, maximo: int = 700):
    actual: list = []
    for s in r.segmentos:
        if actual:
            largo = sum(len(x.texto) for x in actual)
            fin_frase = actual[-1].texto.rstrip()[-1:] in (".", "?", "!")
            if s.inicio - actual[-1].fin > pausa or (largo > maximo and fin_frase):
                yield actual
                actual = []
        actual.append(s)
    if actual:
        yield actual


def a_txt(r: Resultado, marcas: bool = False) -> str:
    if marcas:
        return "\n".join(f"[{ts(s.inicio, '')}] {s.texto}" for s in r.segmentos)
    return "\n\n".join(" ".join(s.texto for s in p) for p in parrafos(r))


def a_md(r: Resultado, titulo: str = "Transcripción") -> str:
    cab = (f"# {titulo}\n\n_Idioma: {r.idioma} · Duración: "
           f"{ts(r.duracion, '')}_\n\n")
    cuerpo = "\n\n".join(
        f"**[{ts(p[0].inicio, '')}]** " + " ".join(s.texto for s in p)
        for p in parrafos(r))
    return cab + cuerpo + "\n"


def _cues(r: Resultado, maxc: int = 80, linea: int = 42):
    for s in r.segmentos:
        trozos, act, n = [], [], 0
        for w in s.texto.split():
            if act and n + len(w) + 1 > maxc:
                trozos.append(act)
                act, n = [], 0
            act.append(w)
            n += len(w) + 1
            if w[-1] in ".?!" and n > 30:
                trozos.append(act)
                act, n = [], 0
        if act:
            trozos.append(act)
        total = sum(len(" ".join(t)) for t in trozos) or 1
        t0, dur = s.inicio, s.fin - s.inicio
        for t in trozos:
            txt = " ".join(t)
            d = dur * len(txt) / total
            yield t0, t0 + d, textwrap.fill(txt, linea)
            t0 += d


def a_srt(r: Resultado) -> str:
    return "\n".join(
        f"{i}\n{ts(a)} --> {ts(b)}\n{t}\n"
        for i, (a, b, t) in enumerate(_cues(r), 1))


def a_vtt(r: Resultado) -> str:
    return "WEBVTT\n\n" + "\n".join(
        f"{ts(a, '.')} --> {ts(b, '.')}\n{t}\n" for a, b, t in _cues(r))


def a_json(r: Resultado) -> str:
    return json.dumps({
        "idioma": r.idioma,
        "probabilidad_idioma": round(r.prob_idioma, 4),
        "duracion": round(r.duracion, 3),
        "segmentos": [{
            "inicio": round(s.inicio, 3), "fin": round(s.fin, 3),
            "texto": s.texto,
            "palabras": [{"inicio": round(w.inicio, 3), "fin": round(w.fin, 3),
                          "texto": w.texto.strip(), "confianza": round(w.prob, 3)}
                         for w in s.palabras],
        } for s in r.segmentos],
    }, ensure_ascii=False, indent=2)


FORMATOS = {
    "txt": lambda r: a_txt(r),
    "txt+tiempos": lambda r: a_txt(r, True),
    "md": a_md,
    "srt": a_srt,
    "vtt": a_vtt,
    "json": a_json,
}


def guardar(r: Resultado, destino: Path, formato: str) -> Path:
    ext = "txt" if formato.startswith("txt") else formato
    sufijo = "_tiempos" if formato == "txt+tiempos" else ""
    ruta = destino.with_name(destino.stem + sufijo + "." + ext)
    ruta.write_text(FORMATOS[formato](r), encoding="utf-8")
    return ruta
