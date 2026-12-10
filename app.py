import base64
import glob
import os
import sys

from flask import Flask, jsonify, request, send_from_directory

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.append(AQUI)
sys.setrecursionlimit(20000)

from servicio import a_lilypond, a_midi, ejecutar  # noqa: E402

app = Flask(__name__, static_folder=os.path.join(AQUI, "static"), static_url_path="/static")


@app.get("/")
def index():
  # La página puede estar en static/index.html o suelta en la raíz del repo
  for carpeta in (os.path.join(AQUI, "static"), AQUI):
    if os.path.exists(os.path.join(carpeta, "index.html")):
      return send_from_directory(carpeta, "index.html")
  return "Falta index.html", 404


@app.get("/salud")
def salud():
  return jsonify({"estado": "ok", "version": "1.0"})


@app.get("/api/ejemplos")
def ejemplos():
  lista = []
  # Los ejemplos pueden estar en ejemplos/ o sueltos en la raíz del repo
  rutas = glob.glob(os.path.join(AQUI, "ejemplos", "*.bzl")) + glob.glob(
      os.path.join(AQUI, "*.bzl")
  )
  rutas = [r for r in rutas if os.path.basename(r) != "temp_cloud.bzl"]
  for ruta in sorted(rutas, key=os.path.basename):
    with open(ruta, encoding="utf-8") as f:
      lista.append(
          {"nombre": os.path.splitext(os.path.basename(ruta))[0], "codigo": f.read()}
      )
  return jsonify(lista)


@app.post("/api/ejecutar")
def api_ejecutar():
  datos = request.get_json(silent=True)
  if not isinstance(datos, dict) or not isinstance(datos.get("codigo"), str):
    return jsonify({"ok": False, "error": "Envía un JSON con el campo «codigo»."}), 400
  entrada = datos.get("entrada", "")
  if not isinstance(entrada, str):
    return jsonify({"ok": False, "error": "El campo «entrada» debe ser texto."}), 400
  resultado = ejecutar(datos["codigo"], entrada=entrada)
  resultado["lilypond"] = a_lilypond(resultado) if resultado["canales"] else ""
  resultado["midi_b64"] = (
      base64.b64encode(a_midi(resultado)).decode("ascii") if resultado["canales"] else ""
  )
  return jsonify(resultado)


if __name__ == "__main__":
  app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)), debug=False)
