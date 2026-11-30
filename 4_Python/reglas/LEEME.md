# Reglas de metrado por obra

`metrados.py` busca `reglas/<nombre del modelo>.json` (el nombre del modelo de Revit, sin `.rvt`).
Si no existe, usa `_generica.json`, que es prudente: lo que no tiene evidencia de concreto
estructural queda como **NO PRESUPUESTADO (por revisar)** y no se cobra.

## Obra nueva

1. Exporta el modelo con NexoMetrados (agrega su nombre en `metrados.config.json`).
2. Revisa qué haría la regla genérica:
   `python 4_Python\metrados.py "3_Modelo_y_parametros\metrados_<modelo>.json"`
3. Copia `_generica.json` como `<modelo>.json` y ajusta:
   - `palabras`: cómo se llaman en ese modelo las placas, el aligerado, los muros anclados, etc.
   - `cuantias`: kg de acero por m3 de cada grupo (son valores iniciales; luego se editan en el Excel).
   - `no_presupuestar`: materiales y tipos que no se cobran, espesor mínimo de muros y losas,
     y en qué categorías se exige evidencia de concreto.
4. Genera el presupuesto y revisa la hoja **Validación** antes de usarlo.

## Grupos

ZAP zapatas · CIMM cimientos de muros · LOSC losas de cimentación · SUBZ subzapatas · COL columnas ·
PLA placas · VIG vigas · VCH vigas chatas y viguetas · LMA losas macizas · ALI aligerados ·
MUR muros de concreto · ALB albañilería armada · ESC escaleras · RAM rampas

`REP0-MOD2-R02.json` reproduce exactamente el presupuesto v4. Si lo cambias, la prueba
`tests/test_reglas_por_obra.py` avisa.
