from __future__ import annotations

import re
from dataclasses import replace

from .engine import Resultado

_U = {"cero": 0, "uno": 1, "dos": 2, "tres": 3, "cuatro": 4, "cinco": 5,
      "seis": 6, "siete": 7, "ocho": 8, "nueve": 9, "diez": 10, "once": 11,
      "doce": 12, "trece": 13, "catorce": 14, "quince": 15,
      "dieciséis": 16, "diecisiete": 17, "dieciocho": 18, "diecinueve": 19,
      "veinte": 20, "veintiuno": 21, "veintiún": 21, "veintidós": 22,
      "veintitrés": 23, "veinticuatro": 24, "veinticinco": 25,
      "veintiséis": 26, "veintisiete": 27, "veintiocho": 28,
      "veintinueve": 29}
_D = {"treinta": 30, "cuarenta": 40, "cincuenta": 50, "sesenta": 60,
      "setenta": 70, "ochenta": 80, "noventa": 90}
_UNI = "uno|dos|tres|cuatro|cinco|seis|siete|ocho|nueve"
_NUM = re.compile(
    rf"\b(?:(?P<d>{'|'.join(_D)})(?:\s+y\s+(?P<u>{_UNI}))?"
    rf"|(?P<s>{'|'.join(sorted(_U, key=len, reverse=True))})|(?P<c>cien))\b",
    re.I)

_SUF = re.compile(r"\s+(?:[xyznkmt]\b|equis\b|más\b|menos\b|coma\b|"
                  rf"por\s+(?:\d|{'|'.join(_U)}|{'|'.join(_D)})\b|"
                  r"al\s+(?:cuadrado|cubo)\b|elevad[oa]\b|dividid[oa]\b|"
                  r"igual\b)", re.I)
_PRE = re.compile(r"(?:\bmás|\bmenos|\bigual a|\bentre|\bdividido entre|"
                  r"\bdividido por|\btiende a|\belevado a|"
                  r"\belevado a la) $", re.I)


def _num(m: re.Match) -> str:
    if m["d"]:
        return str(_D[m["d"].lower()] + (_U[m["u"].lower()] if m["u"] else 0))
    if m["c"]:
        return "100"
    return str(_U[m["s"].lower()])


_VAR = r"(?<![A-Za-zÁ-ÿ])[xyznkmthfguvw](?![A-Za-zÁ-ÿ'])"
_OPD_IZQ = rf"(?:\d+(?:[.,]\d+)?|{_VAR}|[π∞)\]²³ⁿ])"
_OPD_DER = rf"(?:\d+(?:[.,]\d+)?|{_VAR}|[+−]∞|[π∞(\[√])"

_SUP = str.maketrans("0123456789n-", "⁰¹²³⁴⁵⁶⁷⁸⁹ⁿ⁻")


def _binarios(t: str) -> str:
    for pal, sim in (("más", "+"), ("menos", "−"), ("por", "·"),
                     ("entre", "/"), ("dividido entre", "/"),
                     ("dividido por", "/"), ("igual a", "="),
                     ("es igual a", "="), ("tiende a", "→"),
                     ("es mayor o igual que", "≥"), ("es menor o igual que", "≤"),
                     ("mayor o igual que", "≥"), ("menor o igual que", "≤"),
                     ("es mayor que", ">"), ("es menor que", "<"),
                     ("mayor que", ">"), ("menor que", "<"),
                     ("distinto de", "≠"), ("diferente de", "≠")):
        t = re.sub(rf"({_OPD_IZQ})\s+{pal}\s+(?={_OPD_DER})",
                   lambda m, sim=sim: f"{m[1]} {sim} ", t, flags=re.I)
    return t


def matematica(t: str) -> str:
    t = _NUM.sub(lambda m: _num(m) if _ctx(t, m) else m[0], t)
    t = re.sub(r"\bequis\b", "x", t, flags=re.I)
    t = re.sub(r"(\d+) coma (\d+)", r"\1,\2", t)
    t = re.sub(r"(\d)\s+([xyzn])\b", r"\1\2", t)
    t = re.sub(rf"({_OPD_IZQ})\s+al\s+cuadrado\b", r"\1²", t, flags=re.I)
    t = re.sub(rf"({_OPD_IZQ})\s+al\s+cubo\b", r"\1³", t, flags=re.I)
    t = re.sub(
        rf"({_OPD_IZQ})\s+elevad[oa]\s+a\s+(?:la\s+)?(-?\d+|n)\b",
        lambda m: m[1] + m[2].lower().translate(_SUP), t, flags=re.I)
    t = re.sub(r"raíz cuadrada de (?=\S)", "√", t, flags=re.I)
    t = re.sub(r"\bmás infinito\b", "+∞", t, flags=re.I)
    t = re.sub(r"\bmenos infinito\b", "−∞", t, flags=re.I)
    t = re.sub(r"\binfinito\b", "∞", t, flags=re.I)
    t = re.sub(r"\bpi\b", "π", t)
    t = re.sub(r"\bépsilon\b", "ε", t, flags=re.I)
    t = re.sub(r"(\d)\s*por ciento", r"\1 %", t, flags=re.I)
    return _binarios(t)


def _ctx(texto: str, m: re.Match) -> bool:
    ini, fin = m.span()
    return bool(_SUF.match(texto, fin) or _PRE.search(texto[:ini]))


def parse_glosario(txt: str) -> list[tuple[re.Pattern, str]]:
    reglas = []
    for linea in txt.splitlines():
        if "=>" in linea:
            mal, bien = (x.strip() for x in linea.split("=>", 1))
            if mal:
                reglas.append((re.compile(rf"(?<!\w){re.escape(mal)}(?!\w)",
                                          re.I), bien))
    return reglas


def procesar(texto: str, mate: bool, reglas) -> str:
    for rx, bien in reglas:
        texto = rx.sub(bien, texto)
    return matematica(texto) if mate else texto


def aplicar(res: Resultado, mate: bool, glosario_txt: str) -> Resultado:
    reglas = parse_glosario(glosario_txt)
    if not mate and not reglas:
        return res
    return replace(res, segmentos=[
        replace(s, texto=procesar(s.texto, mate, reglas))
        for s in res.segmentos])
