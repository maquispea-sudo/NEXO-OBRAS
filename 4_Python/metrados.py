"""NEXO OBRA (NO) · Metrados de estructuras a partir de metrados_<modelo>.json (escrito por NexoMetrados en Revit).

Clasifica cada elemento en una partida (zapatas, columnas, placas, vigas, losas, ...) y calcula:
concreto (m3), encofrado (m2), base para acero (m3 x cuantía) y otros metrados (solado, excavación, ladrillo).

REGLAS POR OBRA (fase 1): las palabras clave, cuantías, f'c por defecto y los criterios de "no presupuestar" se leen
de 4_Python/reglas/<modelo>.json. Si el modelo no tiene archivo propio se usa reglas/_generica.json, que es prudente:
lo que no tiene evidencia de concreto estructural queda como NO PRESUPUESTADO (por revisar) en vez de cobrarse.
calcular() aplica esas reglas a las constantes del módulo (ESP_ALIGERADO, LADRILLO_M2, COTA_TERRENO, ...) porque
presupuesto_s10.py, cronograma_nexo.py y auditar_redondeos.py las leen después de llamarla.

Uso: python metrados.py <metrados_modelo.json> [reglas.json]
"""
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

CARPETA_REGLAS = Path(__file__).parent / "reglas"

# Valores por defecto (los reemplaza el archivo de reglas de cada obra en aplicar_reglas)
ESP_ALIGERADO = 0.0875      # m3 de concreto por m2 de aligerado h=0.20 (ladrillo 15x30x30)
LADRILLO_M2 = 8.33          # ladrillos de techo por m2
E_LOSA = 0.20               # espesor de losa para descontar encofrado lateral de vigas
FC_DEFECTO = 280            # f'c cuando ni el tipo ni el material lo indican
COTA_TERRENO = 0.00         # nivel de terreno natural asumido (m)
ESPONJAMIENTO = 1.25
SEP_ANCLAJE = 2.5
REGLAS = {}                 # reglas vigentes (las carga calcular)
SUPUESTOS = []


def cargar_reglas(modelo, ruta=None):
    """reglas/<modelo>.json o, si no existe, reglas/_generica.json. Devuelve (reglas, ruta usada)."""
    p = Path(ruta) if ruta else CARPETA_REGLAS / f"{modelo}.json"
    if not p.exists():
        p = CARPETA_REGLAS / "_generica.json"
    return json.loads(p.read_text(encoding="utf-8-sig")), p


def aplicar_reglas(r, ruta):
    global ESP_ALIGERADO, LADRILLO_M2, E_LOSA, FC_DEFECTO, COTA_TERRENO, ESPONJAMIENTO, SEP_ANCLAJE, REGLAS, SUPUESTOS
    ESP_ALIGERADO, LADRILLO_M2, E_LOSA = r["esp_aligerado"], r["ladrillo_m2"], r["e_losa"]
    FC_DEFECTO, COTA_TERRENO, ESPONJAMIENTO, SEP_ANCLAJE = r["fc_defecto"], r["cota_terreno"], r["esponjamiento"], r["sep_anclaje"]
    REGLAS = {**r, "_archivo": Path(ruta).name}
    np_ = r["no_presupuestar"]
    SUPUESTOS = [
        ("Reglas de metrado", f"Archivo {Path(ruta).name} (4_Python/reglas): palabras clave, cuantías y criterios de esta obra"),
        ("Concreto en losa aligerada h=0.20", f"{ESP_ALIGERADO} m3/m2 (ladrillo de techo 15x30x30), no el volumen sólido del modelo"),
        ("Ladrillo de techo", f"{LADRILLO_M2} und/m2"),
        ("Encofrado de vigas", f"Fondo + caras laterales x (h - {E_LOSA}) / h; las vigas de h=0.20 (chatas/viguetas) solo fondo"),
        ("Encofrado de columnas, placas y muros", "Caras laterales del sólido de Revit (incluye cabezas); no descuenta contactos entre elementos"),
        ("Encofrado de losas", "Cara inferior + bordes del sólido"),
        ("f'c sin dato", f"Si el tipo o material no indica f'c se asume {FC_DEFECTO} kg/cm2 y el elemento se lista en la hoja Validación"),
    ]
    if r.get("fc_columnas_por_material"):
        SUPUESTOS.append(("f'c de columnas", f"Se toma del material estructural de cada columna (criterio del Power BI), no del nombre del tipo; "
                                             f"material sin f'c = {FC_DEFECTO} kg/cm2"))
    if r.get("volumen_rampas_parametro"):
        SUPUESTOS.append(("Concreto de rampas vehiculares", f"Parámetro {r['volumen_rampas_parametro'][2:]} de cada rampa (criterio del Power BI); "
                                                            "la categoría Rampas de Revit no trae volumen. Si falta, el sólido del modelo"))
    if np_["materiales"] or np_["tipos"] or np_["espesor_minimo_m"] or np_["exigir_concreto_en"]:
        SUPUESTOS.append(("No presupuestado (por revisar)",
                          f"Material principal o tipo de acabado/relleno, muros y losas de menos de {np_['espesor_minimo_m']:.2f} m, "
                          "y muros/losas sin evidencia de concreto: no se cobran; se listan en la hoja Validación"))
    SUPUESTOS += [
        ("Terreno natural", f"Cota {COTA_TERRENO:+.2f} m; excavación masiva = huella del sótano x (terreno - fondo de cimentación)"),
        ("Esponjamiento", f"{ESPONJAMIENTO} para eliminación de material"),
        ("Acero de refuerzo", "Cuantías kg/m3 por tipo de elemento (hoja Supuestos, editables; valores iniciales del archivo de reglas)"),
        ("Excavación masiva por capas", "Cada sótano se excava hasta su nivel - 0.10 m (falso piso), con la huella de los elementos de ese sótano"),
        ("Excavación manual", "Cimentaciones (zapatas, cimientos, losas de cimentación y cisterna, subzapatas) por debajo del fondo de la excavación masiva, + 0.10 m de solado"),
        ("Encofrado de muros anclados", "Una sola cara (el muro se vacía contra el terreno)"),
        ("Anclajes postensados", f"Uno cada {SEP_ANCLAJE} m de muro anclado por nivel (largo de muros del modelo); precio de subcontrato a cotizar"),
        ("Aligerado con bovedillas genéricas", f"Las bovedillas del modelo se convierten a m2 de aligerado ({LADRILLO_M2} und/m2)"),
        ("Excluido", "Calzaduras, juntas sísmicas, tanque elevado y caja de ascensor no modelados, instalaciones, acabados"),
    ]


aplicar_reglas(*cargar_reglas("REP0-MOD2-R02"))   # valores iniciales al importar el módulo


def P(clave):
    """Palabras clave (en mayúsculas) de las reglas vigentes."""
    return [w.upper() for w in REGLAS["palabras"][clave]]


def hay(texto, palabras):
    return any(w in texto for w in palabras)


def capas_excavacion(D, filas):
    """Capas de excavación masiva: un sótano por capa (huella de sus elementos y fondo = nivel - 0.10)."""
    niv = {l["nombre"]: l["cota"] for l in D["niveles"]}
    capas = []
    for n in sorted((n for n, c in niv.items() if c < COTA_TERRENO), key=lambda n: -niv[n]):
        s = [f for f in filas if f["nivel"] == n and f["caja"]]
        if not s:
            continue
        x0, y0 = min(f["caja"][0] for f in s), min(f["caja"][1] for f in s)
        x1, y1 = max(f["caja"][3] for f in s), max(f["caja"][4] for f in s)
        capas.append({"nivel": n, "caja": (x0, y0, x1, y1), "area": (x1 - x0) * (y1 - y0), "fondo": round(niv[n] - 0.10, 3)})
    return capas


def fc_de(e, g=None):
    """(f'c, encontrado). Columnas: solo el material estructural si así lo dicen las reglas (criterio del Power BI)."""
    mats = [m["material"] or "" for m in e["materiales"]]
    textos = mats if (g == "COL" and REGLAS.get("fc_columnas_por_material")) else [e.get("tipo") or ""] + mats
    for t in textos:
        m = re.search(r"f'?c\s*=?\s*(\d{3})", t, re.I)
        if m:
            return int(m.group(1)), True
    return FC_DEFECTO, False


def vol_param(s):
    """'15.00 m³' -> 15.0 (0 si no hay número)."""
    m = re.search(r"-?\d+(?:[.,]\d+)?", str(s or ""))
    return float(m.group().replace(",", ".")) if m else 0.0


def bh_de(tipo):
    m = re.search(r"\(\s*(\d+(?:\.\d+)?)\s*x\s*(\d+(?:\.\d+)?)", tipo or "")
    return (float(m.group(1)), float(m.group(2))) if m else (None, None)


def material_principal(e):
    ms = [m for m in e["materiales"] if m.get("material")]
    if ms:
        return max(ms, key=lambda m: m.get("volumen_m3") or 0)["material"]
    p = e.get("parametros") or {}
    v = p.get("I:Material estructural") or p.get("T:Material estructural") or ""
    return "" if v.startswith("<") else v


def motivo_no_presupuestar(e):
    """Texto con el motivo si el elemento NO se presupuesta según las reglas de la obra; None si se presupuesta."""
    np_ = REGLAS["no_presupuestar"]
    b, tipo, fam = e["bic"], (e["tipo"] or "").upper(), (e["familia"] or "").upper()
    mat = material_principal(e).upper()
    w = next((x for x in np_["materiales"] if x.upper() in mat), None)
    if w:
        return f"material «{material_principal(e)}» (acabado, relleno o no estructural)"
    w = next((x for x in np_["tipos"] if x.upper() in tipo), None)
    if w:
        return f"tipo «{e['tipo']}» contiene «{w}»"
    if b in ("OST_Walls", "OST_Floors") and np_["espesor_minimo_m"]:
        vol = e["volumen_m3"] or e["volumen_solido_m3"]
        area = e["area_m2"] or e["caras_m2"]["inferior"] or 0
        esp = vol / area if area else 0
        if area and esp < np_["espesor_minimo_m"]:
            return f"espesor {esp:.3f} m < {np_['espesor_minimo_m']:.2f} m (contrapiso, acabado o tabique delgado)"
    if b in np_["exigir_concreto_en"]:
        texto = " ".join([tipo, fam, mat] + [(m["material"] or "").upper() for m in e["materiales"]])
        if not hay(texto, [x.upper() for x in np_["evidencia_concreto"]]):
            return "sin evidencia de concreto en el tipo, la familia o el material"
    return None


def grupo_de(e):
    """Código de grupo, o None si no se presupuesta (por regla de la obra o por categoría no estructural)."""
    if motivo_no_presupuestar(e):
        return None
    b, fam, tipo = e["bic"], (e["familia"] or "").upper(), (e["tipo"] or "").upper()
    mats = " ".join(m["material"] or "" for m in e["materiales"]).upper()
    if b == "OST_StructuralFoundation":
        if hay(tipo, P("subzapata")) or hay(mats, P("concreto_simple")):
            return "SUBZ"
        if hay(tipo, P("cimiento_muro_tipo")) or hay(fam, P("cimiento_muro_familia")):
            return "CIMM"
        if hay(fam, P("losa")) or hay(tipo, P("losa")):
            return "LOSC"
        return "ZAP"
    if b in ("OST_StructuralColumns", "OST_Columns"):
        return "PLA" if hay(fam, P("placa")) or hay(tipo, P("placa")) else "COL"
    if b == "OST_StructuralFraming":
        _, h = bh_de(e["tipo"])
        return "VCH" if h is not None and h <= E_LOSA + 1e-6 else "VIG"
    if b == "OST_Floors":
        return "ALI" if hay(tipo, P("aligerado")) else "LMA"
    if b == "OST_Walls":
        if hay(tipo, P("albanileria")) or hay(mats, P("albanileria")):
            return "ALB"
        return "PLA" if hay(tipo, P("placa")) else "MUR"
    if b == "OST_Stairs":
        return "ESC" if (e["volumen_solido_m3"] or e["volumen_m3"]) > 0 else None
    if b == "OST_Ramps":
        return "RAM"
    return None   # modelos genéricos (bovedillas, viguetas sueltas) no se presupuestan


def es_anclado(tipo):
    return hay((tipo or "").upper(), P("muro_anclado"))


def encofrado(e, g):
    c = e["caras_m2"]
    if g == "VIG":
        _, h = bh_de(e["tipo"])
        f = max(0.0, (h - E_LOSA) / h) if h else 1.0
        return c["inferior"] + c["laterales"] * f
    if g == "VCH":
        return c["inferior"]
    if g in ("LMA", "ALI", "ESC", "RAM"):
        return c["inferior"] + c["laterales"]
    if g == "MUR" and es_anclado(e["tipo"]):
        return e["area_m2"] or c["laterales"] / 2      # muro anclado: se vacía contra el terreno, encofrado por una cara
    if g in ("COL", "PLA", "MUR", "ZAP", "CIMM", "LOSC"):
        return c["laterales"]
    return 0.0


def calcular(ruta_json, ruta_reglas=None):
    with open(ruta_json, encoding="utf-8") as fh:
        D = json.load(fh)
    aplicar_reglas(*cargar_reglas(D.get("modelo", ""), ruta_reglas))
    filas, no_pres, fc_asumido = [], [], []
    for e in D["elementos"]:
        motivo = motivo_no_presupuestar(e)
        if motivo:
            no_pres.append({"id": e["id"], "categoria": e["categoria"], "tipo": e["tipo"], "nivel": e["nivel"] or "(sin nivel)",
                            "vol": e["volumen_m3"] or e["volumen_solido_m3"], "motivo": motivo})
            continue
        g = grupo_de(e)
        if not g:
            continue
        vol = e["volumen_m3"] or e["volumen_solido_m3"]
        area = e["area_m2"] or e["caras_m2"]["inferior"]
        conc = ESP_ALIGERADO * area if g == "ALI" else vol
        if g == "RAM" and REGLAS.get("volumen_rampas_parametro"):   # rampas: parámetro (criterio del Power BI); si falta, el sólido
            v04 = vol_param((e.get("parametros") or {}).get(REGLAS["volumen_rampas_parametro"]))
            if v04 > 0:
                conc = v04
        fc = None
        if g not in ("SUBZ", "ALB"):
            fc, ok = fc_de(e, g)
            if not ok:
                fc_asumido.append({"id": e["id"], "g": g, "tipo": e["tipo"], "nivel": e["nivel"] or "(sin nivel)", "conc": conc})
        filas.append({
            "id": e["id"], "g": g, "fc": fc,
            "tipo": e["tipo"], "familia": e["familia"], "nivel": e["nivel"] or "(sin nivel)",
            "vol": vol, "conc": conc, "area": area, "enc": encofrado(e, g),
            "inf": e["caras_m2"]["inferior"], "caja": e["caja_m"], "largo": e["largo_m"],
        })
    # Huella del sótano y fondo de cimentación (para excavación masiva). Sin sótanos ni cimentación -> 0.
    cim = [f for f in filas if f["g"] in ("ZAP", "CIMM", "LOSC", "SUBZ") and f["caja"]]
    zmin = min((f["caja"][2] for f in cim), default=COTA_TERRENO)
    sot = [f for f in filas if f["caja"] and f["caja"][2] < -1.0]
    if sot:
        x0, y0 = min(f["caja"][0] for f in sot), min(f["caja"][1] for f in sot)
        x1, y1 = max(f["caja"][3] for f in sot), max(f["caja"][4] for f in sot)
    else:
        x0 = y0 = x1 = y1 = 0.0
    huella = (x1 - x0) * (y1 - y0)
    zap_fondo = sum(f["inf"] for f in cim)
    zap_prof = sum(f["inf"] * (f["caja"][5] - f["caja"][2] + 0.10) for f in cim if f["g"] in ("ZAP", "CIMM", "SUBZ"))

    # bovedillas genéricas -> m2 de aligerado
    nb = sum(1 for e in D["elementos"] if e["bic"] == "OST_GenericModel" and hay((e["tipo"] or "").upper(), P("bovedilla")))
    if nb:
        a = nb / LADRILLO_M2
        filas.append({"id": -1, "g": "ALI", "fc": FC_DEFECTO, "tipo": f"Aligerado con {nb} bovedillas genéricas", "familia": "",
                      "nivel": "(modelos genéricos)", "vol": 0, "conc": ESP_ALIGERADO * a, "area": a, "enc": a, "inf": a,
                      "caja": None, "largo": 0})

    capas = capas_excavacion(D, filas)

    def fondo_de(f):
        cx, cy = (f["caja"][0] + f["caja"][3]) / 2, (f["caja"][1] + f["caja"][4]) / 2
        z = COTA_TERRENO
        for c in capas:
            x0, y0, x1, y1 = c["caja"]
            if x0 <= cx <= x1 and y0 <= cy <= y1:
                z = min(z, c["fondo"])
        return z
    lin_exz = defaultdict(lambda: [0, 0.0])
    for f in cim:
        prof = fondo_de(f) - (f["caja"][2] - 0.10)
        if prof > 0:
            k = f"{f['tipo']} — {f['nivel']} (fondo masiva {fondo_de(f):.2f})"
            lin_exz[k][0] += 1; lin_exz[k][1] += f["inf"] * prof
    # falso piso: piso de cada capa no cubierto por la capa de abajo, menos losas de cimentación/cisterna
    lin_fp = []
    for i, c in enumerate(capas):
        deb = capas[i + 1]["area"] if i + 1 < len(capas) else 0.0
        if c["area"] - deb > 0.5:
            lin_fp.append((f"Piso de {c['nivel']} (huella {c['area']:.1f} - sótano inferior {deb:.1f})", 1, c["area"] - deb))
    losc = sum(f["inf"] for f in filas if f["g"] == "LOSC")
    lin_fp.append(("Menos losas de cimentación y cisterna (ya son piso)", 1, -losc))
    # anclajes
    E = {e["id"]: e for e in D["elementos"]}
    lar = defaultdict(float)
    for f in filas:
        if f["g"] == "MUR" and es_anclado(f["tipo"]):
            lar[f["nivel"]] += E[f["id"]]["largo_m"]
    lin_anc = [(f"Muro anclado {n}: {l:.2f} m / {SEP_ANCLAJE} m", 1, -(-l // SEP_ANCLAJE)) for n, l in sorted(lar.items())]
    extra = {
        "capas": capas, "lin_exz": sorted((k, v[0], v[1]) for k, v in lin_exz.items()), "lin_fp": lin_fp, "lin_anc": lin_anc,
        "huella_m2": huella, "dim_huella": (x1 - x0, y1 - y0), "fondo_cim": zmin,
        "excav_masiva": huella * (COTA_TERRENO - zmin - 0.0) if zmin < COTA_TERRENO else 0.0,
        "excav_local": zap_prof, "solado_m2": zap_fondo,
        "ladrillo_und": LADRILLO_M2 * sum(f["area"] for f in filas if f["g"] == "ALI"),
        "alb_m2": sum(f["area"] for f in filas if f["g"] == "ALB"),
        "acero_modelado_m": sum(b["largo_total_m"] for b in D.get("acero", [])),
        "validacion": validacion(D, filas, no_pres, fc_asumido),
    }
    return D, filas, extra


def validacion(D, filas, no_pres, fc_asumido):
    """Resumen para revisar ANTES de usar el presupuesto: qué se cobra, qué no y qué se asumió."""
    E = D["elementos"]
    reales = [f for f in filas if f["id"] >= 0]
    vol_tot = sum(e["volumen_m3"] or e["volumen_solido_m3"] for e in E)
    vol_pres = sum(f["vol"] for f in reales)
    sin_nivel = [f for f in reales if f["nivel"] == "(sin nivel)"]
    vol_cero = [f for f in reales if not f["conc"]]
    return {
        "reglas": REGLAS["_archivo"], "modelo": D.get("modelo", ""),
        "elementos": len(E), "presupuestados": len(reales), "no_presupuestados": len(no_pres),
        "otros_sin_partida": len(E) - len(reales) - len(no_pres),
        "volumen_modelo_m3": vol_tot, "volumen_presupuestado_m3": vol_pres,
        "volumen_no_presupuestado_m3": sum(x["vol"] for x in no_pres),
        "fc_asumido": fc_asumido, "sin_nivel": len(sin_nivel), "volumen_cero": len(vol_cero),
        "barras_modeladas": len(D.get("acero", [])),
        "no_presupuestado": no_pres,
    }


def imprimir_validacion(v):
    print(f"Reglas: {v['reglas']} · modelo {v['modelo']}")
    print(f"Elementos {v['elementos']}: presupuestados {v['presupuestados']}, NO presupuestados {v['no_presupuestados']}, "
          f"otros sin partida {v['otros_sin_partida']}")
    print(f"Volumen del modelo {v['volumen_modelo_m3']:.2f} m3 · presupuestado {v['volumen_presupuestado_m3']:.2f} · "
          f"no presupuestado {v['volumen_no_presupuestado_m3']:.2f}")
    print(f"f'c asumido {FC_DEFECTO} en {len(v['fc_asumido'])} elementos · sin nivel {v['sin_nivel']} · volumen 0: {v['volumen_cero']}")
    mot = defaultdict(lambda: [0, 0.0])
    for x in v["no_presupuestado"]:
        k = (x["categoria"], x["tipo"], x["motivo"]); mot[k][0] += 1; mot[k][1] += x["vol"]
    for (c, t, m), (n, vol) in sorted(mot.items(), key=lambda kv: -kv[1][1]):
        print(f"  NO: {n:5} · {vol:8.2f} m3 · {c} · {t} · {m}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    D, filas, x = calcular(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
    t = defaultdict(lambda: [0, 0.0, 0.0, 0.0])
    for f in filas:
        r = t[(f["g"], f["fc"])]; r[0] += 1; r[1] += f["conc"]; r[2] += f["enc"]; r[3] += f["area"]
    for k in sorted(t, key=str):
        r = t[k]; print(f"{k[0]:5} f'c={k[1]}  n={r[0]:4}  concreto={r[1]:9.2f} m3  encofrado={r[2]:9.2f} m2  area={r[3]:9.2f}")
    print({k: (round(v, 2) if isinstance(v, float) else v) for k, v in x.items() if k != "validacion"})
    print("Concreto total:", round(sum(f["conc"] for f in filas), 2))
    imprimir_validacion(x["validacion"])
