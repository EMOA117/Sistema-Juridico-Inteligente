"""Pruebas del filtro de lenguaje violento y pacífico en la sala de mediación."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from compartido.errores import ReglaNegocio
from modulos.odr.moderacion import contiene_lenguaje_violento, validar_lenguaje_pacifico


@pytest.mark.parametrize("frase", [
    "Te voy a matar si no me pagas.",
    "Eres un pendejo y no te daré nada.",
    "Te voy a partir la cara mañana.",
    "No seas idiota, firma ya.",
    "Eres un p3nd3j0 y una basura, eres una rata.",
    "Vete a la mierda con tu propuesta.",
    "Ojalá te mueras.",
    "Maaaaatarte sería poco.",
])
def test_detecta_amenazas_e_insultos(frase):
    assert contiene_lenguaje_violento(frase) is True
    with pytest.raises(ReglaNegocio):
        validar_lenguaje_pacifico(frase)


@pytest.mark.parametrize("frase", [
    "Reconozco la deuda y propongo tres pagos de $5,000 mensuales.",
    "La disputa inició cuando falló la computadora y se dañó mi reputación comercial.",
    "No se me puede imputar el daño del cuarto de basura del edificio.",
    "Solicito la devolución del anticipo de $15,000 o la reparación del inmueble.",
    "Propongo revisar juntos un calendario que funcione para ambas partes.",
])
def test_permite_lenguaje_juridico_y_respetuoso(frase):
    assert contiene_lenguaje_violento(frase) is False
    validar_lenguaje_pacifico(frase)


def test_api_bloquea_lenguaje_violento_en_chat_y_propuestas(negociacion):
    actor, otra, mid = negociacion()
    r_msg = actor.post(f"/mediaciones/{mid}/mensajes", {"texto": "Te voy a golpear si no pagas hoy"})
    assert r_msg.status_code == 422
    r_prop = otra.post(f"/mediaciones/{mid}/propuestas", {"texto": "Cero pesos, idiota"})
    assert r_prop.status_code == 422
    det = actor.get(f"/mediaciones/{mid}").json()
    assert det["mensajes"] == [] and det["propuestas"] == []
