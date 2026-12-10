"""Dibuja la partitura en PDF con reportlab (Python puro, sin LilyPond)."""
import io

from reportlab.lib.pagesizes import A4, landscape
from reportlab.pdfgen import canvas

ESPACIO = 8            # distancia entre líneas del pentagrama
MEDIO = ESPACIO / 2    # una posición diatónica (línea o espacio)
ANCHO_NOTA = 30
MARGEN_X = 50
INICIO_NOTAS = 95      # donde empiezan las notas, después de la clave
ALTO_SISTEMA = 130
# Posición diatónica de la línea de abajo: E4 en clave de Sol, G2 en clave de Fa
# (posición = 7 * octava + letra, con C = 0; el valor 0 del lenguaje es A0 = 5)
BASE = {"sol": 30, "fa": 18}
NOTAS_POR_COMPAS = 4


def _clave_sol(c, x, y):
  """Clave de Sol sencilla, dibujada con curvas; y = línea de abajo."""
  c.saveState()
  c.setLineWidth(1.6)
  c.setLineCap(1)
  p = c.beginPath()
  p.moveTo(x + 6, y - 8)
  p.curveTo(x + 14, y - 8, x + 14, y + 2, x + 6, y + 6)       # cola inferior
  p.curveTo(x - 4, y + 12, x - 2, y + 30, x + 8, y + 36)       # sube por la izquierda
  p.curveTo(x + 16, y + 42, x + 14, y + 56, x + 7, y + 56)     # arriba
  p.curveTo(x + 1, y + 56, x - 1, y + 42, x + 8, y + 24)       # baja por el centro
  p.curveTo(x + 14, y + 14, x + 20, y + 10, x + 20, y + 14)
  p.curveTo(x + 20, y + 22, x + 8, y + 24, x + 4, y + 18)      # rulo alrededor de la línea de Sol
  p.curveTo(x + 2, y + 12, x + 8, y + 8, x + 12, y + 12)
  c.drawPath(p, stroke=1, fill=0)
  c.restoreState()


def _clave_fa(c, x, y):
  """Clave de Fa sencilla; y = línea de abajo."""
  c.saveState()
  c.setLineWidth(1.6)
  c.setLineCap(1)
  p = c.beginPath()
  p.moveTo(x + 2, y + 24)
  p.curveTo(x + 10, y + 32, x + 22, y + 28, x + 20, y + 20)
  p.curveTo(x + 18, y + 8, x + 8, y + 2, x - 2, y - 6)
  c.drawPath(p, stroke=1, fill=0)
  c.setFillColorRGB(0, 0, 0)
  c.circle(x + 2, y + 24, 2.6, stroke=0, fill=1)
  c.circle(x + 26, y + 28, 1.6, stroke=0, fill=1)
  c.circle(x + 26, y + 20, 1.6, stroke=0, fill=1)
  c.restoreState()


def _pentagrama(c, x0, x1, y_base, clave):
  c.setLineWidth(0.7)
  for i in range(5):
    c.line(x0, y_base + i * ESPACIO, x1, y_base + i * ESPACIO)
  c.line(x0, y_base, x0, y_base + 4 * ESPACIO)
  (_clave_sol if clave == "sol" else _clave_fa)(c, x0 + 8, y_base)


def _nota(c, x, y_base, pos, base):
  """Dibuja una negra en la posición diatónica `pos`."""
  rel = pos - base                    # 0 = línea de abajo, 8 = línea de arriba
  y = y_base + rel * MEDIO
  c.setLineWidth(0.7)
  # líneas adicionales
  if rel < 0:
    for r in range(-2, rel - 1, -2):
      c.line(x - 8, y_base + r * MEDIO, x + 8, y_base + r * MEDIO)
  if rel > 8:
    for r in range(10, rel + 1, 2):
      c.line(x - 8, y_base + r * MEDIO, x + 8, y_base + r * MEDIO)
  c.saveState()
  c.translate(x, y)
  c.rotate(20)
  c.ellipse(-4.6, -3.2, 4.6, 3.2, stroke=0, fill=1)
  c.restoreState()
  c.setLineWidth(1)
  if rel < 4:                         # plica hacia arriba
    c.line(x + 4.2, y + 0.8, x + 4.2, y + 3.5 * ESPACIO)
  else:                               # plica hacia abajo
    c.line(x - 4.2, y - 0.8, x - 4.2, y - 3.5 * ESPACIO)


def _silencio(c, x, y_base):
  """Silencio de negra, dibujado como un zigzag en el centro del pentagrama."""
  y = y_base + 2 * ESPACIO
  c.setLineWidth(1.6)
  c.setLineCap(1)
  p = c.beginPath()
  p.moveTo(x - 2, y + 11)
  p.lineTo(x + 3, y + 5)
  p.lineTo(x - 3, y - 1)
  p.lineTo(x + 3, y - 7)
  p.curveTo(x - 4, y - 6, x - 4, y - 13, x + 3, y - 12)
  c.drawPath(p, stroke=1, fill=0)
  c.setLineCap(0)


def a_pdf(resultado):
  """PDF (bytes): un pentagrama por canal, alineados por tiempo, compases de 4."""
  buf = io.BytesIO()
  ancho, alto = landscape(A4)
  c = canvas.Canvas(buf, pagesize=(ancho, alto))
  c.setTitle("Partitura Bazilio")
  tempo = resultado.get("tempo", 120)
  por_linea = max(1, int((ancho - MARGEN_X - INICIO_NOTAS - 20) // ANCHO_NOTA))
  por_linea = max(NOTAS_POR_COMPAS, por_linea - por_linea % NOTAS_POR_COMPAS)

  def encabezado():
    c.setFont("Helvetica-Bold", 16)
    c.drawString(MARGEN_X, alto - 45, "Partitura Bazilio")
    c.setFont("Helvetica", 10)
    c.drawString(MARGEN_X, alto - 60, "Tempo: negra = %s" % tempo)
    return alto - 120

  y_actual = encabezado()
  canales = resultado.get("canales") or []
  if not canales:
    c.setFont("Helvetica", 12)
    c.drawString(MARGEN_X, y_actual, "El programa no produjo notas.")

  fin_de = {ch["canal"]: max(e["inicio"] + e["dur"] for e in ch["eventos"]) for ch in canales}
  total = max(fin_de.values(), default=0)
  for inicio in range(0, total, por_linea):
    if y_actual - len(canales) * ALTO_SISTEMA < 40:
      c.showPage()
      y_actual = encabezado()
    largo = min(por_linea, total - inicio)
    for ch in canales:
      clave = ch.get("clave", "sol")
      base = BASE.get(clave, BASE["sol"])
      y_base = y_actual - 4 * ESPACIO - 40
      x_fin = INICIO_NOTAS + largo * ANCHO_NOTA + 10
      _pentagrama(c, MARGEN_X, MARGEN_X + x_fin, y_base, clave)
      c.setFont("Helvetica", 8)
      c.drawString(
          MARGEN_X, y_base + 4 * ESPACIO + 34,
          "Canal %s (clave de %s)" % (ch.get("canal", 1), "Fa" if clave == "fa" else "Sol"),
      )
      por_inicio = {e["inicio"]: e for e in ch["eventos"]}
      for t in range(inicio, min(inicio + largo, fin_de[ch["canal"]])):
        x = MARGEN_X + INICIO_NOTAS + (t - inicio) * ANCHO_NOTA
        if t in por_inicio:
          _nota(c, x, y_base, por_inicio[t]["nota"] + 5, base)
        else:
          _silencio(c, x, y_base)
      for t in range(inicio + 1, inicio + largo):      # barras de compás
        if t % NOTAS_POR_COMPAS == 0:
          xb = MARGEN_X + INICIO_NOTAS + (t - inicio) * ANCHO_NOTA - ANCHO_NOTA / 2
          c.setLineWidth(0.7)
          c.line(xb, y_base, xb, y_base + 4 * ESPACIO)
      if inicio + largo >= total:                       # barra final
        xf = MARGEN_X + x_fin
        c.setLineWidth(0.7)
        c.line(xf - 4, y_base, xf - 4, y_base + 4 * ESPACIO)
        c.setLineWidth(2.5)
        c.line(xf, y_base, xf, y_base + 4 * ESPACIO)
      y_actual -= ALTO_SISTEMA
    y_actual -= 15
  c.save()
  return buf.getvalue()
