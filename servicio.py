"""Puente entre el intérprete Bazilio y la web (Actividad 3).

ejecutar() corre un programa y devuelve un diccionario listo para JSON.
a_midi() y a_lilypond() arman los archivos a partir de ese diccionario.
"""
import io
import os
import sys
import tempfile

from antlr4 import InputStream

sys.path.append(os.path.dirname(os.path.abspath(__file__)))

import bazilio  # noqa: E402
from bazilio import ErrorBazilio, Interprete, parsear  # noqa: E402

TEMPO = 120


def ejecutar(codigo, entrada="", inicio="Main"):
  salida = []
  resultado = {"ok": True, "salida": salida, "tempo": TEMPO, "canales": []}
  try:
    arbol = parsear(InputStream(codigo))
    interprete = Interprete(entrada=io.StringIO(entrada or ""), salida=salida.append)
    interprete.cargar(arbol)
    interprete.ejecutar(inicio)
  except ErrorBazilio as e:
    resultado["ok"] = False
    resultado["error"] = str(e)
    return resultado
  except RecursionError:
    resultado["ok"] = False
    resultado["error"] = "Demasiadas llamadas anidadas (recursión muy profunda)."
    return resultado

  if interprete.partitura:
    eventos = [
        {
            "inicio": i,
            "dur": 1,
            "nota": v,
            "midi": bazilio.valor_a_midi(v),
        }
        for i, v in enumerate(interprete.partitura)
    ]
    resultado["canales"] = [
        {"canal": 1, "clave": "sol", "instrumento": 0, "eventos": eventos}
    ]
  return resultado


def _partitura(resultado):
  """Notas (valores 0..51) del primer canal, en orden."""
  if not resultado["canales"]:
    return []
  return [e["nota"] for e in resultado["canales"][0]["eventos"]]


def a_lilypond(resultado):
  return bazilio.texto_lilypond(_partitura(resultado), resultado.get("tempo", TEMPO))


def a_midi(resultado):
  with tempfile.TemporaryDirectory() as d:
    ruta = os.path.join(d, "salida.mid")
    bazilio.generar_midi_python(
        _partitura(resultado), ruta, resultado.get("tempo", TEMPO)
    )
    with open(ruta, "rb") as f:
      return f.read()
