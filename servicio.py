"""Puente entre el intérprete Bazilio y la web (Actividad 3).

ejecutar() corre un programa y devuelve un diccionario listo para JSON.
a_midi() y a_lilypond() (en musica.py) arman los archivos a partir de él.
"""
import io
import os
import sys

from antlr4 import InputStream

sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from bazilio import ErrorBazilio, parsear  # noqa: E402
from musica import InterpreteMusical, a_lilypond, a_midi  # noqa: E402,F401


def ejecutar(codigo, entrada="", inicio="Main"):
  salida = []
  resultado = {"ok": True, "salida": salida, "tempo": 120, "canales": []}
  try:
    arbol = parsear(InputStream(codigo))
    interprete = InterpreteMusical(
        entrada=io.StringIO(entrada or ""), salida=salida.append
    )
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
  resultado["tempo"] = interprete.tempo
  resultado["canales"] = interprete.canales()
  return resultado
