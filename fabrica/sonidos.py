"""Los efectos y la música, desde la carpeta sonidos/: grabaciones reales libres de derechos (ver sonidos/LICENCIAS.md).

Todos están emparejados: a volumen 1 un papel no suena más fuerte que un golpe. Un efecto puede traer varias tomas
(golpe-1, golpe-2...) y se turnan, para que el mismo sonido no se oiga idéntico dos veces.
Para cambiar uno basta con poner otro archivo con el mismo nombre. Si falta, la fábrica usa el que hace por código."""
import functools
import subprocess
from pathlib import Path

import numpy as np

SR = 44100
FUERZA = 1.8            # los archivos se guardan con aire para no tronar; aquí suben a su lugar contra la voz
CARPETA = Path(__file__).resolve().parent.parent / "sonidos"


@functools.lru_cache(maxsize=None)
def _leer(ruta):
    crudo = subprocess.run(["ffmpeg", "-v", "error", "-i", str(ruta), "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"], capture_output=True, check=True).stdout
    x = np.frombuffer(crudo, np.float32).astype(np.float64)
    x.flags.writeable = False                              # se comparte: quien lo cambie, que lo copie
    return x


@functools.lru_cache(maxsize=None)
def tomas(nombre):
    return sorted(CARPETA.glob(f"{nombre}-[0-9].flac"))


def efecto(nombre, vez=0):
    """La grabación de un efecto (la toma que le toca a esa vez), o None si no hay."""
    t = tomas(nombre)
    try:
        return _leer(t[vez % len(t)]) * FUERZA if t else None
    except (OSError, subprocess.CalledProcessError):
        return None


def musica(nombre, total):
    """`total` segundos de una música que da la vuelta sin que se note, o None si no hay."""
    try:
        x = _leer(CARPETA / f"musica-{nombre}.flac")
    except (OSError, subprocess.CalledProcessError):
        return None
    return np.resize(x, int(SR * total)) if len(x) else None


def callar(x, silencios, baja=0.08, sube=0.05):
    """Apaga `x` en cada silencio [desde, hasta] con una bajada cortita, para que no truene."""
    x, n = np.array(x), len(x)
    puerta = np.ones(n)
    for a, b in silencios:
        i, j = max(0, int(a * SR)), min(n, int(b * SR))
        if j <= i:
            continue
        k = min(j - i, int(baja * SR))
        puerta[i:i + k] = np.minimum(puerta[i:i + k], 0.5 + 0.5 * np.cos(np.linspace(0, np.pi, k)))
        puerta[i + k:j] = 0
        k = min(n - j, int(sube * SR))
        puerta[j:j + k] = np.minimum(puerta[j:j + k], np.linspace(0, 1, k))
    return x * puerta


def bajar(x, tramos, suave=1 / 12):
    """Multiplica `x` por un factor en cada tramo (desde, hasta, factor), entrando y saliendo poco a poco para que no se note."""
    puerta = np.ones(len(x))
    for a, b, cuanto in tramos:
        puerta[max(0, int(a * SR)):max(0, int(b * SR))] = cuanto
    k = int(SR * suave)
    s = np.cumsum(np.pad(puerta, (k // 2 + 1, k - k // 2 - 1), mode="edge"))
    s = np.concatenate(([0.0], s))
    return x * ((s[k:] - s[:-k]) / k)[1:len(x) + 1]


def ceder(x, frases, cuanto=0.55):
    """Baja los efectos mientras alguien habla, para que no tapen lo que dice. `frases` son [desde, hasta] en segundos."""
    return bajar(x, [(a - 0.04, b + 0.1, cuanto) for a, b in frases])     # entre palabra y palabra no vuelve a subir
