"""Una calificación: el mismo formato para todos los revisores, en las dos fábricas. Con esto aprende."""


def nota(revisor, clave, valor, detalle="", mal=0.0, bien=10.0, limite=None, crudo=None, unidad=None, escena=None, segundo=None, pasa=None):
    """De una medida saca una nota de 0 a 10: `mal` vale 0 y `bien` vale 10 (pueden ir al revés: menos es mejor).
    `limite` es lo peor que se acepta. Con valor None el revisor no pudo opinar: sin nota y sin castigo."""
    q = {"revisor": revisor, "clave": clave, "nota": None, "pasa": None, "valor": None, "unidad": unidad,
         "escena": escena["nombre"] if isinstance(escena, dict) else escena, "segundo": None if segundo is None else round(float(segundo), 2), "detalle": " ".join(str(detalle).split())}
    if valor is None:
        return q
    valor = float(valor)
    q["nota"] = round(10 * min(1.0, max(0.0, (valor - mal) / (bien - mal))), 1)
    q["valor"] = round(float(valor if crudo is None else crudo), 3)
    q["pasa"] = bool(pasa) if pasa is not None else True if limite is None else bool(valor >= limite - 1e-9 if bien > mal else valor <= limite + 1e-9)
    return q
