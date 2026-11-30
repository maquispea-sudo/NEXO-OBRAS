"""Fase 1 · reglas de metrado por obra (4_Python/reglas).

Prueba de paso:
  1. REP0-MOD2-R02 con su archivo de reglas da EXACTAMENTE los metrados del presupuesto v4 (CD S/ 2,445,382.48).
  2. Un modelo sin reglas propias (PROYECTO BIM FINAL) usa _generica.json y deja fuera acabados, rellenos y
     contrapisos como NO PRESUPUESTADO, con su motivo, en lugar de cobrarlos como concreto.
"""
import sys
import unittest
from collections import defaultdict
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "4_Python"))
import metrados as M  # noqa: E402

DATOS = RAIZ / "3_Modelo_y_parametros"


def por_grupo(filas):
    t = defaultdict(float)
    for f in filas:
        t[(f["g"], f["fc"])] += f["conc"]
    return {k: round(v, 2) for k, v in t.items()}


class ReglasPorObra(unittest.TestCase):
    def test_rep0_igual_al_presupuesto_v4(self):
        D, filas, X = M.calcular(DATOS / "metrados_REP0-MOD2-R02.json")
        v = X["validacion"]
        self.assertEqual(v["reglas"], "REP0-MOD2-R02.json")
        self.assertEqual(v["presupuestados"], 1266)
        self.assertEqual(v["no_presupuestados"], 0)
        self.assertAlmostEqual(sum(f["conc"] for f in filas), 1220.9656, places=3)
        self.assertAlmostEqual(sum(f["enc"] for f in filas), 9758.4424, places=3)
        g = por_grupo(filas)
        self.assertEqual(g[("RAM", 280)], 68.20)          # rampas con 04_VOLUMEN (criterio Power BI)
        self.assertEqual(g[("COL", 280)], 15.21)          # f'c de columnas por material
        self.assertEqual(g[("COL", 350)], 33.53)
        self.assertEqual(g[("ALI", 280)], 187.14)         # aligerado neto 0.0875 m3/m2
        self.assertEqual(M.REGLAS["cuantias"]["COL"], 160)

    def test_modelo_sin_reglas_no_cobra_acabados_ni_rellenos(self):
        D, filas, X = M.calcular(DATOS / "metrados_PROYECTO BIM FINAL.json")
        v = X["validacion"]
        self.assertEqual(v["reglas"], "_generica.json")
        fuera = defaultdict(int)
        for x in v["no_presupuestado"]:
            fuera[x["tipo"]] += 1
        self.assertEqual(fuera["Acabado 1cm"], 1336)      # tarrajeo de mortero
        self.assertEqual(fuera["Suelo 5cm"], 100)         # contrapiso
        self.assertEqual(fuera["Solera - 8 cm"], 42)
        self.assertEqual(fuera[None], 84)                 # excavación y relleno modelados como cimentación
        self.assertNotIn("MUR", {f["g"] for f in filas})
        self.assertAlmostEqual(sum(f["conc"] for f in filas), 502.65, places=2)
        self.assertTrue(all(x["motivo"] for x in v["no_presupuestado"]))

    def test_modelo_desconocido_usa_reglas_genericas(self):
        r, ruta = M.cargar_reglas("NO-EXISTE-123")
        self.assertEqual(ruta.name, "_generica.json")
        self.assertGreater(r["no_presupuestar"]["espesor_minimo_m"], 0)


if __name__ == "__main__":
    unittest.main()
