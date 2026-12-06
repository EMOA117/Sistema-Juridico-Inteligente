"""Moderación de lenguaje para mantener la sala de mediación como un espacio pacífico y sin agresiones."""
import re
import unicodedata

from compartido.errores import ReglaNegocio

MENSAJE_RECHAZO = (
    "Se detectó lenguaje violento, amenazante u ofensivo. La sala de mediación es un espacio "
    "pacífico y libre de agresiones; por favor reformula tu mensaje de manera respetuosa."
)

_LEET = str.maketrans({"0": "o", "1": "i", "3": "e", "4": "a", "@": "a", "5": "s", "7": "t", "$": "s", "*": "u"})

_PATRONES = [
    # Amenazas directas y violencia física
    re.compile(
        r"\b(?:(?:te|les)\s+)?(?:voy\s+a|vamos\s+a|juro\s+que\s+(?:te\s+)?voy\s+a)\s+"
        r"(?:matar|golpear|pegar|madrear|partir|romper|destrozar|quebrar|quemar|apunalar|balear|hundir|arruinar|chingar|joder)\b"
    ),
    re.compile(
        r"\b(?:matar(?:te|lo|la|los|las)?|golpear(?:te|lo|la)?|madrear(?:te|lo|la)?|apunalar(?:te)?|"
        r"balear(?:te)?|linchar(?:te)?|ahorcar(?:te)?|estrangular(?:te)?|descuartizar(?:te)?)\b"
    ),
    re.compile(r"\b(?:muerete|ojala\s+te\s+mueras|pudrete)\b"),
    re.compile(
        r"\b(?:partir(?:te)?|romper(?:te)?|quebrar(?:te)?|reventar(?:te)?)\s+"
        r"(?:la\s+cara|la\s+madre|el\s+hocico|los\s+dientes|los\s+huesos|la\s+cabeza|el\s+alma)\b"
    ),
    re.compile(r"\b(?:dar(?:te)?\s+una\s+(?:paliza|golpiza|putiza|madriza))\b"),
    re.compile(
        r"\b(?:hacerte\s+dano|te\s+va\s+a\s+pesar|te\s+vas\s+a\s+arrepentir|"
        r"atente\s+a\s+las\s+consecuencias|se\s+donde\s+vives|ya\s+veras\s+lo\s+que\s+te\s+pasa)\b"
    ),
    # Insultos, groserías y descalificaciones agresivas
    re.compile(
        r"\b(?:pendej[oa]s?|pendejad[oa]s?|idiot[oa]s?|imbecil(?:es)?|estupid[oa]s?|"
        r"tarad[oa]s?|babos[oa]s?|cretin[oa]s?)\b"
    ),
    re.compile(
        r"\b(?:chinga(?:r|da|do|s|n|te)?|chingadera(?:s)?|put[oa]s?|putear|puteria|"
        r"zorra(?:s)?|prostituta(?:s)?)\b"
    ),
    re.compile(
        r"\b(?:mierda(?:s)?|verga(?:s)?|vergazo(?:s)?|culer[oa]s?|cabron(?:a|es|as)?|"
        r"pinche(?:s)?|mamada(?:s)?|no\s+mames|jodete|joder|carajo)\b"
    ),
    re.compile(
        r"\b(?:maldit[oa]s?|desgraciad[oa]s?|miserable(?:s)?|asqueros[oa]s?|"
        r"infeliz|inutil(?:es)?|cobarde(?:s)?|rater[oa]s?|sinverguenza(?:s)?)\b"
    ),
    re.compile(
        r"\b(?:hij[oa]s?\s+de\s+(?:la\s+)?(?:puta|chingada)|hdp|ctm|"
        r"vete\s+a\s+la\s+(?:mierda|verga|chingada)|"
        r"eres\s+una?\s+(?:basura|rata|escoria|ladron|ladrona|parasito|estafador|estafadora))\b"
    ),
]


def _sin_acentos(texto: str) -> str:
    normalizado = unicodedata.normalize("NFD", texto.lower())
    limpio = "".join(ch for ch in normalizado if unicodedata.category(ch) != "Mn")
    # Colapsa letras repetidas 3+ veces (ej. "peeeendejooo" -> "pendejo")
    limpio = re.sub(r"([a-z])\1{2,}", r"\1", limpio)
    return limpio


def _decodificar_ofuscado(texto: str) -> str:
    def _token(match: re.Match[str]) -> str:
        palabra = match.group(0)
        if any(c.isalpha() for c in palabra) and any(c in "013457@$*" for c in palabra):
            decodificada = palabra.translate(_LEET)
            return re.sub(r"([a-z])\1{2,}", r"\1", decodificada)
        return palabra

    return re.sub(r"[a-z0-9@$*]+", _token, texto)


def contiene_lenguaje_violento(texto: str) -> bool:
    if not texto or not texto.strip():
        return False
    base = _sin_acentos(texto)
    variantes = (
        re.sub(r"[^a-z0-9\s]", " ", base),
        re.sub(r"[^a-z0-9\s]", " ", _decodificar_ofuscado(base)),
    )
    return any(patron.search(v) for v in variantes for patron in _PATRONES)


def validar_lenguaje_pacifico(texto: str) -> None:
    if contiene_lenguaje_violento(texto):
        raise ReglaNegocio(MENSAJE_RECHAZO)
