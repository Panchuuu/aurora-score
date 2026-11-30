"""Crea el tablero Trello de AURORA SCORE a partir de docs/tareas.csv.

Uso (PowerShell):
    $env:TRELLO_KEY   = "..."   # https://trello.com/power-ups/admin  -> API key
    $env:TRELLO_TOKEN = "..."   # enlace "Token" de esa misma pagina
    .venv\\Scripts\\python scripts\\crear_tablero_trello.py

Solo usa la biblioteca estandar + pandas. Imprime la URL del tablero al terminar.
"""
import json
import os
import sys
import urllib.parse
import urllib.request
from pathlib import Path

import pandas as pd

RAIZ = Path(__file__).resolve().parents[1]
KEY, TOKEN = os.environ.get("TRELLO_KEY"), os.environ.get("TRELLO_TOKEN")
if not KEY or not TOKEN:
    sys.exit("Faltan las variables de entorno TRELLO_KEY y TRELLO_TOKEN.")

COLUMNAS = ["Backlog", "Planificado Sprint", "En curso", "En revisión", "Hecho"]
# estado del CSV -> columna. Las tarjetas S3 van a Backlog.
COL_POR_ESTADO = {"Hecho": "Hecho", "Backlog": "Backlog"}
COLOR = {"S1": "blue", "S2": "green", "S3": "orange", "Agregada": "red", "Desviación": "yellow"}


def api(metodo, ruta, **params):
    params.update(key=KEY, token=TOKEN)
    url = f"https://api.trello.com/1{ruta}"
    datos = urllib.parse.urlencode(params).encode()
    req = urllib.request.Request(url, data=datos if metodo != "GET" else None, method=metodo)
    if metodo == "GET":
        req = urllib.request.Request(url + "?" + urllib.parse.urlencode(params))
    with urllib.request.urlopen(req) as r:
        return json.load(r)


t = pd.read_csv(RAIZ / "docs" / "tareas.csv", dtype=str, encoding="utf-8-sig").fillna("")

tablero = api("POST", "/boards/", name="AURORA SCORE · Vertex Financial Group",
              defaultLists="false", defaultLabels="false",
              desc="Prototipo de scoring con IA responsable. Datos sintéticos. Repo: https://github.com/Panchuuu/aurora-score")
bid = tablero["id"]

listas = {n: api("POST", "/lists", name=n, idBoard=bid, pos="bottom")["id"] for n in COLUMNAS}
etiquetas = {}


def etiqueta(nombre, color):
    if nombre not in etiquetas:
        etiquetas[nombre] = api("POST", "/labels", name=nombre, color=color, idBoard=bid)["id"]
    return etiquetas[nombre]


for _, f in t.iterrows():
    col = COL_POR_ESTADO.get(f.estado, "Hecho")
    tags = [f.sprint, "WBS " + f.wbs.split()[0]]
    if f.origen == "agregada (control de cambios)":
        tags.append("Agregada")
    if f.desviacion:
        tags.append("Desviación")
    ids = [etiqueta(x, COLOR.get(x, "sky")) for x in tags]
    desc = (
        f"{f.descripcion}\n\n"
        f"**Paquete WBS:** {f.wbs}\n**Requerimiento:** {f.requerimiento}\n"
        f"**Responsable:** {f.responsable}\n**Estimación:** {f.estimacion_h} h · **Real:** {f.real_h} h\n"
        + (f"**Desviación:** {f.desviacion} (ver docs/desviaciones.md)\n" if f.desviacion else "")
        + (f"**Evidencia:** `{f.evidencia}`" if f.evidencia else "")
    )
    c = api("POST", "/cards", idList=listas[col], name=f"{f.id} · {f.titulo}", desc=desc,
            idLabels=",".join(ids), pos="bottom")
    hecho = "complete" if f.estado == "Hecho" else "incomplete"
    cl = api("POST", "/checklists", idCard=c["id"], name="Criterios de cierre")
    for item in ["código en el repositorio", "resultado en reports/", "revisado por el otro integrante"]:
        api("POST", f"/checklists/{cl['id']}/checkItems", name=item,
            checked="true" if hecho == "complete" else "false")
    print("ok", f.id)

print("\nTablero:", tablero["url"])
print("Regenera el informe con:  python entregables/_build/build_informe.py --trello", tablero["shortUrl"])
