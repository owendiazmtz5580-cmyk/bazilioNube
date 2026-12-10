"""Canales, clave de Fa, silencios, tempo e instrumento para Bazilio.

No cambia la gramática: son procedimientos integrados que el intérprete
reconoce al ejecutar una invocación:

  Canal n          cambia a la voz n (1 a 16); cada voz tiene su propio tiempo
  ClaveSol         la voz actual se escribe en clave de Sol (por defecto)
  ClaveFa          la voz actual se escribe en clave de Fa
  Instrumento n    programa MIDI 0 a 127 de la voz actual
  Tempo n          negras por minuto (20 a 300)
  Silencio [n]     silencio de n tiempos (1 si no se indica)
"""
import io

import bazilio
from bazilio import ErrorBazilio, Interprete

INTEGRADOS = {
    "Canal": 1, "ClaveSol": 0, "ClaveFa": 0, "Instrumento": 1, "Tempo": 1,
}
TEMPO_INICIAL = 120
DIVISION = 480  # ticks MIDI por negra


class InterpreteMusical(Interprete):

  def __init__(self, entrada=None, salida=None):
    super().__init__(entrada=entrada, salida=salida)
    self.tempo = TEMPO_INICIAL
    self.actual = 1
    self.voces = {}  # número de canal -> {"clave", "instrumento", "cursor", "eventos"}

  def _voz(self):
    if self.actual not in self.voces:
      self.voces[self.actual] = {
          "clave": "sol", "instrumento": 0, "cursor": 0, "eventos": []
      }
    return self.voces[self.actual]

  def cargar(self, arbol):
    for proc in arbol.procedimiento():
      nombre = proc.PROC_ID().getText()
      if nombre in INTEGRADOS or nombre == "Silencio":
        raise ErrorBazilio(
            f"El nombre {nombre} está reservado para una instrucción musical."
        )
    super().cargar(arbol)

  def _llamar(self, nombre, valores):
    if nombre == "Silencio":
      if len(valores) > 1:
        raise ErrorBazilio("Silencio recibe a lo más un parámetro (tiempos).")
      n = valores[0] if valores else 1
      if not isinstance(n, int) or n < 1:
        raise ErrorBazilio("Silencio necesita un número entero de tiempos (1 o más).")
      self._voz()["cursor"] += n
      return
    if nombre in INTEGRADOS:
      if len(valores) != INTEGRADOS[nombre]:
        raise ErrorBazilio(
            f"{nombre} espera {INTEGRADOS[nombre]} parámetro(s) y recibió"
            f" {len(valores)}."
        )
      self._integrado(nombre, valores)
      return
    super()._llamar(nombre, valores)

  def _integrado(self, nombre, valores):
    if nombre == "ClaveSol":
      self._voz()["clave"] = "sol"
      return
    if nombre == "ClaveFa":
      self._voz()["clave"] = "fa"
      return
    n = valores[0]
    if not isinstance(n, int):
      raise ErrorBazilio(f"{nombre} necesita un número entero.")
    if nombre == "Canal":
      if not 1 <= n <= 16:
        raise ErrorBazilio("Canal debe estar entre 1 y 16.")
      self.actual = n
      self._voz()
    elif nombre == "Instrumento":
      if not 0 <= n <= 127:
        raise ErrorBazilio("Instrumento debe estar entre 0 y 127.")
      self._voz()["instrumento"] = n
    elif nombre == "Tempo":
      if not 20 <= n <= 300:
        raise ErrorBazilio("Tempo debe estar entre 20 y 300 negras por minuto.")
      self.tempo = n

  def visitReproduccion(self, ctx):
    valor = self.visit(ctx.expr())
    voz = self._voz()
    for nota in valor if isinstance(valor, list) else [valor]:
      if not bazilio.NOTA_MIN <= nota <= bazilio.NOTA_MAX:
        raise ErrorBazilio(
            f"Se intentó tocar el valor {nota}, fuera del rango del piano (0 a"
            " 51)."
        )
      voz["eventos"].append({
          "inicio": voz["cursor"], "dur": 1, "nota": nota,
          "midi": bazilio.valor_a_midi(nota),
      })
      voz["cursor"] += 1
      self.partitura.append(nota)

  def canales(self):
    return [
        {"canal": n, "clave": v["clave"], "instrumento": v["instrumento"],
         "eventos": v["eventos"]}
        for n, v in sorted(self.voces.items()) if v["eventos"]
    ]


# ---------------------------------------------------------------- MIDI

def _vlq(n):
  piezas = [n & 0x7F]
  n >>= 7
  while n:
    piezas.append((n & 0x7F) | 0x80)
    n >>= 7
  return bytes(reversed(piezas))


def _pista(datos):
  return b"MTrk" + len(datos).to_bytes(4, "big") + datos


def a_midi(resultado):
  """MIDI formato 1: una pista de tempo y una pista por canal."""
  canales = resultado.get("canales", [])
  tempo = resultado.get("tempo", TEMPO_INICIAL)
  micros = int(60_000_000 / tempo)
  pistas = [_pista(
      b"\x00\xff\x51\x03" + micros.to_bytes(3, "big") + b"\x00\xff\x2f\x00"
  )]
  libres = [0, 1, 2, 3, 4, 5, 6, 7, 8, 10, 11, 12, 13, 14, 15]  # el 9 es percusión
  for i, ch in enumerate(canales):
    mc = libres[i % len(libres)]
    movimientos = []
    for e in ch["eventos"]:
      ini = e["inicio"] * DIVISION
      fin = (e["inicio"] + e["dur"]) * DIVISION
      movimientos.append((ini, 1, bytes([0x90 | mc, e["midi"], 80])))
      movimientos.append((fin, 0, bytes([0x80 | mc, e["midi"], 0])))
    movimientos.sort(key=lambda m: (m[0], m[1]))
    datos = b"\x00" + bytes([0xC0 | mc, ch.get("instrumento", 0)])
    ultimo = 0
    for tick, _, msg in movimientos:
      datos += _vlq(tick - ultimo) + msg
      ultimo = tick
    datos += b"\x00\xff\x2f\x00"
    pistas.append(_pista(datos))
  cabecera = (
      b"MThd" + (6).to_bytes(4, "big") + (1).to_bytes(2, "big")
      + len(pistas).to_bytes(2, "big") + DIVISION.to_bytes(2, "big")
  )
  return cabecera + b"".join(pistas)


# ------------------------------------------------------------ LilyPond

def a_lilypond(resultado):
  tempo = resultado.get("tempo", TEMPO_INICIAL)
  bloques = []
  for i, ch in enumerate(resultado.get("canales", [])):
    notas, cursor = [], 0
    for e in ch["eventos"]:
      notas += ["r4"] * (e["inicio"] - cursor)
      notas.append(bazilio.nota_a_lilypond(e["nota"]))
      cursor = e["inicio"] + e["dur"]
    renglones = "\n".join(
        "        " + " ".join(notas[k:k + 8]) for k in range(0, len(notas), 8)
    )
    clave = "bass" if ch["clave"] == "fa" else "treble"
    marca = f"      \\tempo 4 = {tempo}\n" if i == 0 else ""
    bloques.append(
        f'    \\new Staff = "canal{ch["canal"]}" {{\n'
        f"      \\clef {clave}\n{marca}"
        f"      \\absolute {{\n{renglones}\n      }}\n"
        f"    }}\n"
    )
  return (
      f'\\version "{bazilio.version_lilypond()}"\n'
      "\\score {\n  <<\n" + "".join(bloques) + "  >>\n"
      "  \\layout {}\n  \\midi {}\n}\n"
  )
