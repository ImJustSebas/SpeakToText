PERFILES = {
    "General": {
        "mate": False,
        "es": "",
        "en": "",
        "terminos": "",
    },
    "Clase de matemáticas / cálculo": {
        "mate": True,
        "es": ("Clase de Cálculo I. El profesor explica límites, derivadas e "
               "integrales: f de x igual a x al cuadrado más 3x menos 2, el "
               "límite cuando x tiende a infinito, la regla de la cadena, el "
               "teorema fundamental del cálculo, la regla de L'Hôpital, "
               "épsilon y delta, seno, coseno, tangente, logaritmo natural, e "
               "elevado a la x, raíz cuadrada, valor absoluto, continuidad, "
               "asíntota."),
        "en": ("Calculus I lecture. The professor explains limits, derivatives "
               "and integrals: f of x equals x squared plus 3x minus 2, the "
               "limit as x approaches infinity, the chain rule, the "
               "fundamental theorem of calculus, L'Hôpital's rule, epsilon "
               "and delta, sine, cosine, tangent, natural logarithm."),
        "terminos": ("derivada, integral, límite, épsilon, delta, L'Hôpital, "
                     "logaritmo, asíntota, continuidad, teorema, función, "
                     "sucesión, serie, Taylor, Riemann"),
    },
    "Ciencias e ingeniería": {
        "mate": True,
        "es": ("Clase de ciencias e ingeniería. Se mencionan fórmulas, "
               "unidades, vectores, matrices, ecuaciones diferenciales, "
               "energía, fuerza, voltaje, corriente y constantes físicas."),
        "en": ("Science and engineering lecture with formulas, units, "
               "vectors, matrices, differential equations, energy, force, "
               "voltage and current."),
        "terminos": "vector, matriz, gradiente, newton, joule, voltio, amperio",
    },
    "Reunión o entrevista": {
        "mate": False,
        "es": ("Transcripción literal de una conversación entre varias "
               "personas, con puntuación y mayúsculas correctas."),
        "en": ("Verbatim transcript of a conversation between several "
               "people, with correct punctuation and capitalization."),
        "terminos": "",
    },
}


def prompt_para(perfil: str, idioma: str | None, vocabulario: str) -> tuple[str, str]:
    p = PERFILES.get(perfil, PERFILES["General"])
    base = p["en"] if idioma == "en" else p["es"]
    vocab = vocabulario.strip()
    if vocab:
        base = f"{base} Vocabulario: {vocab}.".strip()
    hot = ", ".join(x for x in (vocab, p["terminos"] if idioma != "en" else "") if x)
    return base, hot
