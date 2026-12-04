"""Descarga los precios oficiales del Ministerio y los añade a data.json.

Solo usa la librería estándar de Python. Lo ejecuta GitHub Actions cada día.
"""
import json
import sys
import time
import unicodedata
import urllib.request
from datetime import datetime
from zoneinfo import ZoneInfo

# Estaciones terrestres de la provincia de Barcelona (código 08)
URL = ("https://sedeaplicaciones.minetur.gob.es/ServiciosRESTCarburantes/"
       "PreciosCarburantes/EstacionesTerrestres/FiltroProvincia/08")
FICHERO = "data.json"


def norm(texto):
    texto = unicodedata.normalize("NFD", str(texto or ""))
    texto = "".join(c for c in texto if unicodedata.category(c) != "Mn")
    return texto.upper().strip()


def precio(valor):
    try:
        v = float(str(valor).replace(",", "."))
    except ValueError:
        return None
    return round(v, 3) if 0.3 < v < 5 else None


def descargar():
    cabeceras = {
        "Accept": "application/json",
        "User-Agent": "Mozilla/5.0 (compatible; gasolineras-personal/1.0)",
    }
    ultimo_error = None
    for intento in range(1, 7):
        try:
            peticion = urllib.request.Request(URL, headers=cabeceras)
            with urllib.request.urlopen(peticion, timeout=60) as r:
                return json.loads(r.read().decode("utf-8-sig"))
        except Exception as e:  # el servidor del Ministerio a veces falla
            ultimo_error = e
            print(f"Intento {intento} fallido: {e}")
            time.sleep(10 * intento)
    raise SystemExit(f"No se pudo descargar la API del Ministerio: {ultimo_error}")


def buscar(lista, m):
    candidatas = []
    for e in lista:
        if (m["rotulo"] in norm(e.get("Rótulo"))
                and m["direccion"] in norm(e.get("Dirección"))
                and m["municipio"] in norm(e.get("Municipio"))):
            candidatas.append(e)
    # preferimos la que publica los dos precios
    candidatas.sort(key=lambda e: (precio(e.get("Precio Gasolina 95 E5")) is None,
                                   precio(e.get("Precio Gasoleo A")) is None))
    return candidatas[0] if candidatas else None


def main():
    with open(FICHERO, encoding="utf-8") as f:
        datos = json.load(f)

    api = descargar()
    lista = api.get("ListaEESSPrecio", [])
    print(f"Estaciones recibidas: {len(lista)} (fecha API: {api.get('Fecha')})")

    ahora = datetime.now(ZoneInfo("Europe/Madrid"))
    hoy = ahora.strftime("%Y-%m-%d")
    actualizadas = 0

    for s in datos["stations"]:
        e = buscar(lista, s["match"])
        if not e:
            print(f"AVISO: no encuentro '{s['name']}' en la API")
            continue
        p95 = precio(e.get("Precio Gasolina 95 E5"))
        pd = precio(e.get("Precio Gasoleo A"))
        print(f"{s['name']}: 95={p95} diésel={pd} ({e.get('Dirección')})")
        if p95 is not None:
            s["g95"][hoy] = p95
        if pd is not None:
            s["d"][hoy] = pd
        if p95 is not None or pd is not None:
            actualizadas += 1

    if not actualizadas:
        raise SystemExit("No se actualizó ninguna gasolinera; revisa los datos de 'match'.")

    datos["updated"] = ahora.isoformat(timespec="seconds")
    with open(FICHERO, "w", encoding="utf-8") as f:
        json.dump(datos, f, ensure_ascii=False, indent=1)
    print("data.json actualizado.")


if __name__ == "__main__":
    sys.exit(main())
