"""Cómo se acomodan Pugberto y su cliente en el lugar. Se turnan de un video a otro (ver variedad.py) para que no salga siempre
lo mismo, y casi nunca hay alguien subido en algo. Un guion puede pedir la suya con "puesta".

De cada quien: (x, y, giro); x crece a la derecha, y se aleja de la cámara. "banco" = quién está subido en el banquito del lugar;
"cosa" = dónde va la mesita con lo que enseñan; "mueble" = el escritorio de Pugberto y su centro."""

PUESTAS = {
    "lado": dict(tepalcate=(-0.98, -0.70, 0.30), terco=(0.98, -0.70, -0.30), cosa=(0.0, -2.15), peso=3),
    "espejo": dict(tepalcate=(0.98, -0.70, -0.30), terco=(-0.98, -0.70, 0.30), cosa=(0.0, -2.15), peso=3),
    "escritorio": dict(tepalcate=(0.62, 0.80, -0.12), terco=(-1.02, -1.30, 0.42), mueble=(0.62, -0.28), cosa=(1.02, -0.32), peso=3),
    "atras": dict(tepalcate=(-0.88, -1.25, 0.32), terco=(0.98, 0.35, -0.25), cosa=(0.12, -2.05), peso=2),
    "frente": dict(tepalcate=(0.98, 0.35, -0.25), terco=(-0.88, -1.25, 0.32), cosa=(0.12, -2.05), peso=2),
    "banquito": dict(tepalcate=(-0.78, -1.15, 0.34), terco=(0.80, 0.85, -0.20), banco="terco", cosa=(0.62, -2.05), peso=1),
    "estrado": dict(tepalcate=(0.80, 0.85, -0.20), terco=(-0.78, -1.15, 0.34), banco="tepalcate", cosa=(0.62, -2.05), peso=1),
}
PESO = {k: v["peso"] for k, v in PUESTAS.items()}
SIEMPRE = "banquito"                 # la de antes: la de los videos viejos y la de las cosas grandes
ALTO_BANCO, ALTO_MUEBLE = 1.0, 0.66


def cual(plan):
    """El nombre de la puesta de este video."""
    p = (plan or {}).get("puesta")
    if p not in PUESTAS or (plan or {}).get("protagonista") != "pugberto":
        return SIEMPRE
    if any(tk.get("cosa") == "colchon" for tk in plan.get("tomas") or []) and p not in ("banquito", "atras"):
        return "atras"               # el colchón taparía a quien esté adelante
    return p


def de(plan):
    return PUESTAS[cual(plan)]


def altura(plan, quien):
    """Cuánto está subido alguien."""
    return ALTO_BANCO if de(plan).get("banco") == quien else 0.0
