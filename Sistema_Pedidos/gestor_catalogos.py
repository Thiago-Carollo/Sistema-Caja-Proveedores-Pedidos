import datetime
import json
import os
import re
import sys
import unicodedata
import pandas as pd


def _directorio_base():
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


ARCHIVO_CATALOGO = os.path.join(_directorio_base(), "data_catalogo.csv")
ARCHIVO_PROVEEDORES = os.path.join(_directorio_base(), "proveedores_info.json")
ALICUOTA_IVA_DEFAULT = 21.0


class GestorCatalogos:
    def __init__(self):
        self.columnas = ["Codigo", "Descripcion", "Precio", "Proveedor"]
        self.proveedores_info = self._cargar_proveedores_info()
        self.catalogo = self._cargar_catalogo()

    def _cargar_catalogo(self):
        if not os.path.exists(ARCHIVO_CATALOGO):
            return pd.DataFrame(columns=self.columnas)
        try:
            df = pd.read_csv(
                ARCHIVO_CATALOGO,
                dtype={"Codigo": str, "Descripcion": str, "Proveedor": str},
                keep_default_na=False
            )
            for col in self.columnas:
                if col not in df.columns:
                    df[col] = "" if col != "Precio" else 0.0
            df = df[self.columnas].copy()
            df["Codigo"] = df["Codigo"].apply(self._limpiar_codigo)
            df["Descripcion"] = df["Descripcion"].astype(str).str.strip()
            df["Proveedor"] = df["Proveedor"].astype(str).str.strip()
            df["Precio"] = pd.to_numeric(df["Precio"], errors="coerce").fillna(0.0)

            # Reparar automáticamente filas sin código ('S/C') cargadas previamente
            hubo_cambios = False
            contadores_auto = {}
            nuevos_cods = []
            nuevas_descs = []

            for _, row in df.iterrows():
                cod = str(row["Codigo"]).strip()
                desc = str(row["Descripcion"]).strip()
                prov = str(row["Proveedor"]).strip()

                if not cod or cod.upper() == "S/C":
                    cod_ext, desc_limpia = self._extraer_codigo_de_descripcion(desc, cod)
                    if cod_ext != "S/C":
                        cod = cod_ext
                        desc = desc_limpia
                    else:
                        contadores_auto[prov] = contadores_auto.get(prov, 0) + 1
                        cod = f"GEN-{contadores_auto[prov]:04d}"
                    hubo_cambios = True

                nuevos_cods.append(cod)
                nuevas_descs.append(desc)

            if hubo_cambios:
                df["Codigo"] = nuevos_cods
                df["Descripcion"] = nuevas_descs
                df.to_csv(ARCHIVO_CATALOGO, index=False, encoding="utf-8")

            return df
        except Exception:
            return pd.DataFrame(columns=self.columnas)

    def _guardar_catalogo(self):
        self.catalogo.to_csv(ARCHIVO_CATALOGO, index=False, encoding="utf-8")

    def _cargar_proveedores_info(self):
        if not os.path.exists(ARCHIVO_PROVEEDORES):
            return {}
        try:
            with open(ARCHIVO_PROVEEDORES, "r", encoding="utf-8") as f:
                raw = json.load(f)
            normalizado = {}
            for prov, val in raw.items():
                if isinstance(val, dict):
                    normalizado[prov] = {
                        "fecha": str(val.get("fecha", "")),
                        "iva": str(val.get("iva", "Sin especificar"))
                    }
                else:
                    normalizado[prov] = {
                        "fecha": str(val),
                        "iva": "Sin especificar"
                    }
            return normalizado
        except Exception:
            return {}

    def _guardar_proveedores_info(self):
        with open(ARCHIVO_PROVEEDORES, "w", encoding="utf-8") as f:
            json.dump(self.proveedores_info, f, ensure_ascii=False, indent=4)

    def get_fecha_proveedor(self, proveedor):
        info = self.proveedores_info.get(str(proveedor).strip())
        if isinstance(info, dict):
            return info.get("fecha", "-")
        return str(info) if info else "-"

    def get_iva_proveedor(self, proveedor):
        info = self.proveedores_info.get(str(proveedor).strip())
        if isinstance(info, dict):
            return info.get("iva", "Sin especificar")
        return "Sin especificar"

    def set_iva_proveedor(self, proveedor, condicion_iva):
        proveedor = str(proveedor).strip()
        if not proveedor:
            return
        fecha_actual = self.get_fecha_proveedor(proveedor)
        if fecha_actual == "-":
            fecha_actual = datetime.datetime.now().strftime("%d/%m/%Y %H:%M")
        self.proveedores_info[proveedor] = {
            "fecha": fecha_actual,
            "iva": str(condicion_iva).strip() or "Sin especificar"
        }
        self._guardar_proveedores_info()

    @staticmethod
    def calcular_precios_iva(precio_lista, condicion_iva, alicuota_iva=ALICUOTA_IVA_DEFAULT):
        """
        Calcula (precio_sin_iva, precio_con_iva) con alícuota fija 21% según la condición de IVA de la lista.
        Si condicion_iva == 'Sin especificar', retorna (precio_lista, None).
        """
        p = float(precio_lista or 0.0)
        factor = 1.0 + (float(alicuota_iva) / 100.0)
        if factor <= 0:
            factor = 1.21

        cond = str(condicion_iva or "").strip()
        if cond == "IVA Incluido":
            con_iva = round(p, 2)
            sin_iva = round(p / factor, 2)
            return sin_iva, con_iva
        elif "Sin IVA" in cond:
            sin_iva = round(p, 2)
            con_iva = round(p * factor, 2)
            return sin_iva, con_iva
        else:
            return round(p, 2), None

    def obtener_precio_articulo(self, codigo, descripcion, proveedor, modo_precio="Precio de Lista", alicuota_iva=ALICUOTA_IVA_DEFAULT):
        """
        Busca un artículo en el catálogo y devuelve su precio unitario según el modo elegido
        ('Precio de Lista', 'Con IVA', 'Sin IVA').
        """
        if self.catalogo.empty:
            return 0.0

        cod_str = str(codigo).strip()
        desc_str = str(descripcion).strip()
        prov_str = str(proveedor).strip()

        df_prov = self.catalogo[self.catalogo["Proveedor"] == prov_str]
        if df_prov.empty:
            return 0.0

        match = df_prov[(df_prov["Codigo"] == cod_str) & (df_prov["Descripcion"] == desc_str)]
        if match.empty:
            match = df_prov[df_prov["Codigo"] == cod_str]
        if match.empty:
            desc_norm = self._normalizar_texto(desc_str)
            match = df_prov[df_prov["Descripcion"].apply(self._normalizar_texto) == desc_norm]
        if match.empty:
            return 0.0

        precio_lista = float(match.iloc[0]["Precio"])
        iva_cond = self.get_iva_proveedor(prov_str)
        sin_iva, con_iva = self.calcular_precios_iva(precio_lista, iva_cond, alicuota_iva=alicuota_iva)

        if modo_precio == "Con IVA":
            return float(con_iva) if con_iva is not None else sin_iva
        elif modo_precio == "Sin IVA":
            return sin_iva
        else:
            return float(con_iva) if (iva_cond == "IVA Incluido" and con_iva is not None) else sin_iva

    @staticmethod
    def _normalizar_texto(texto):
        if texto is None:
            return ""
        s = str(texto).strip().lower()
        s = unicodedata.normalize("NFD", s)
        s = "".join(c for c in s if unicodedata.category(c) != "Mn")
        s = re.sub(r"\s+", " ", s)
        return s

    @staticmethod
    def _limpiar_codigo(valor):
        if valor is None or (isinstance(valor, float) and pd.isna(valor)):
            return "S/C"
        s = str(valor).strip()
        if not s or s.lower() in ("nan", "none", "null", "n/a", "-", "s/c"):
            return "S/C"
        if re.match(r"^\d+\.0$", s):
            s = s[:-2]
        return s

    @staticmethod
    def _extraer_codigo_de_descripcion(desc, cod_actual="S/C"):
        desc = str(desc or "").strip()
        cod = str(cod_actual or "S/C").strip()
        if cod and cod.upper() != "S/C":
            return cod, desc

        # Caso 1: Código al final de la descripción (ej: "MARCA - MECHA MADERA - CORTA 3/16 991101")
        m_end = re.search(
            r'(?:^|[\s\-|:/(])(?:c[oó]d(?:igo)?\.?\s*[:\-]?\s*)?([A-Z]{0,4}\d{4,15}[A-Z]{0,3}|\d{3,15}[A-Z]{1,3}|[A-Z]{1,4}\d{3,12}[A-Z]{0,3})\)?\s*$',
            desc,
            flags=re.IGNORECASE
        )
        if m_end:
            candidato = m_end.group(1).upper()
            inicio = m_end.start(1)
            prefijo = desc[:inicio].rstrip()
            if not prefijo.endswith(("/", "x", "X", ".")):
                desc_limpia = re.sub(
                    r'[\s\-|:(]+(?:c[oó]d(?:igo)?\.?\s*[:\-]?\s*)?$',
                    '',
                    prefijo,
                    flags=re.IGNORECASE
                ).strip()
                if len(desc_limpia) >= 3:
                    return candidato, desc_limpia

        # Caso 2: Código al inicio de la descripción (ej: "991101 - MARCA - MECHA MADERA...")
        m_start = re.match(
            r'^(?:c[oó]d(?:igo)?\.?\s*[:\-]?\s*)?([A-Z]{0,4}\d{4,15}[A-Z]{0,3}|\d{3,15}[A-Z]{1,3}|[A-Z]{1,4}\d{3,12}[A-Z]{0,3})\s*(?:[\-|:]|\s+)\s*(.+)$',
            desc,
            flags=re.IGNORECASE
        )
        if m_start:
            candidato = m_start.group(1).upper()
            resto = m_start.group(2).strip()
            if len(resto) >= 4 and not re.match(
                r'^(mm|cm|m|mts|kg|g|gr|lt|lts|ml|cc|v|w|hp|psi|un|u|pza|pz)\b',
                resto,
                flags=re.IGNORECASE
            ):
                return candidato, resto

        return "S/C", desc

    @staticmethod
    def _parsear_precio(valor, permitir_cero=True):
        if valor is None or (isinstance(valor, float) and pd.isna(valor)):
            return None
        if isinstance(valor, (int, float)):
            val = float(valor)
            if permitir_cero:
                return val if val >= 0 else None
            return val if val > 0 else None

        s = str(valor).strip()
        if not s:
            return None

        s = re.sub(r"[^\d,.\-]", "", s)
        if not s or s in ("-", ".", ","):
            return None

        if "," in s and "." in s:
            if s.rfind(",") > s.rfind("."):
                s = s.replace(".", "").replace(",", ".")
            else:
                s = s.replace(",", "")
        elif "," in s:
            partes = s.split(",")
            if len(partes) == 2 and len(partes[1]) <= 2:
                s = s.replace(",", ".")
            else:
                s = s.replace(",", "")
        elif "." in s:
            partes = s.split(".")
            if len(partes) > 2 or (len(partes) == 2 and len(partes[1]) == 3 and len(partes[0]) >= 1):
                s = s.replace(".", "")

        try:
            val = float(s)
            if permitir_cero:
                return val if val >= 0 else None
            return val if val > 0 else None
        except ValueError:
            return None

    def _leer_hojas_excel(self, ruta):
        ext = os.path.splitext(ruta)[1].lower()
        if ext == ".xlsb":
            return pd.read_excel(ruta, sheet_name=None, header=None, engine="pyxlsb")
        elif ext == ".xls":
            try:
                return pd.read_excel(ruta, sheet_name=None, header=None, engine="xlrd")
            except Exception:
                return pd.read_excel(ruta, sheet_name=None, header=None, engine="openpyxl")
        else:
            return pd.read_excel(ruta, sheet_name=None, header=None, engine="openpyxl")

    def _detectar_iva_hojas(self, hojas):
        """
        Analiza los nombres de hojas y las primeras filas de cada hoja para detectar
        si la lista tiene IVA incluido o es Sin IVA (+ IVA).
        Retorna (estado_iva, texto_encontrado)
        """
        patrones_sin_iva = [
            "sin iva", "s/iva", "s/ iva", "mas iva", "más iva", "+ iva", "+iva",
            "no incluye iva", "iva no incluido", "neto sin iva", "precios netos",
            "precio neto", "antes de iva", "sin impuestos"
        ]
        patrones_con_iva = [
            "iva incluido", "iva incl", "con iva", "c/iva", "c/ iva",
            "incluye iva", "final con iva", "precios finales", "precio final",
            "consumidor final"
        ]

        for nombre_hoja, df_raw in hojas.items():
            hoja_norm = self._normalizar_texto(nombre_hoja)
            for pat in patrones_sin_iva:
                if self._normalizar_texto(pat) in hoja_norm:
                    return "Sin IVA (+ IVA)", f"Hoja '{nombre_hoja}'"
            for pat in patrones_con_iva:
                if self._normalizar_texto(pat) in hoja_norm:
                    return "IVA Incluido", f"Hoja '{nombre_hoja}'"

            if df_raw is None or df_raw.empty:
                continue

            max_filas = min(35, len(df_raw))
            for r_idx in range(max_filas):
                for val in df_raw.iloc[r_idx].tolist():
                    if val is None or (isinstance(val, float) and pd.isna(val)):
                        continue
                    txt_orig = str(val).strip()
                    if not txt_orig:
                        continue
                    txt_norm = self._normalizar_texto(txt_orig)
                    for pat in patrones_sin_iva:
                        if self._normalizar_texto(pat) in txt_norm:
                            return "Sin IVA (+ IVA)", txt_orig[:60]
                    for pat in patrones_con_iva:
                        if self._normalizar_texto(pat) in txt_norm:
                            return "IVA Incluido", txt_orig[:60]

        return "Sin especificar", ""

    def _resolver_columna_numerica_cercana(self, df_raw, fila_inicio, col_prec, cols_reservadas):
        """
        Si el encabezado de precio estaba en una celda combinada o junto a una columna con '$',
        verifica si los precios reales están en col_prec o en una columna adyacente.
        """
        num_cols = df_raw.shape[1]
        muestra = df_raw.iloc[fila_inicio:min(fila_inicio + 200, len(df_raw))]
        if muestra.empty:
            return col_prec

        def contar_precios_positivos(c):
            if c is None or c < 0 or c >= num_cols or c in cols_reservadas:
                return -1
            cnt = 0
            for v in muestra.iloc[:, c]:
                p = self._parsear_precio(v, permitir_cero=False)
                if p is not None and p > 0:
                    cnt += 1
            return cnt

        actual = contar_precios_positivos(col_prec)
        mejor_c = col_prec
        mejor_cnt = actual

        for delta in (1, -1, 2):
            cand = col_prec + delta
            cnt = contar_precios_positivos(cand)
            if cnt > mejor_cnt and (actual < 3 or cnt > actual * 1.5):
                mejor_cnt = cnt
                mejor_c = cand
        return mejor_c

    def _evaluar_candidato_columna_codigo(self, df_raw, fila_inicio, c_idx, col_desc, header_prio=0):
        """
        Puntúa una columna candidata a ser el código de producto analizando los valores reales:
        - Distingue códigos reales únicos (ej. 'C093A', 'TR20/3', 'A015A', '2242')
          de números de página, rubro, bulto o ítem repetidos (ej. '10', '55', '12').
        """
        muestra = df_raw.iloc[fila_inicio:min(fila_inicio + 250, len(df_raw))]
        if muestra.empty:
            return header_prio * 100.0

        vals = []
        n_alfanum_o_sep = 0
        n_solo_letras = 0
        n_moneda = 0

        for v in muestra.iloc[:, c_idx]:
            cod = self._limpiar_codigo(v)
            if cod == "S/C":
                continue
            if self._es_fila_encabezado_o_titulo("", cod):
                continue
            # Descartar textos largos de descripción
            if len(cod) > 25 or cod.count(" ") >= 2:
                continue

            s_raw = str(v).strip()
            if "$" in s_raw:
                n_moneda += 1

            vals.append(cod)
            tiene_digito = bool(re.search(r"\d", cod))
            tiene_letra = bool(re.search(r"[A-Za-z]", cod))
            tiene_sep_cod = bool(re.search(r"[/\-]", cod))

            if tiene_digito and (tiene_letra or tiene_sep_cod):
                n_alfanum_o_sep += 1
            elif not tiene_digito:
                n_solo_letras += 1

        n_total = len(vals)
        if n_total == 0:
            return -1e9

        # Si la mayoría son importes con '$' o textos puros sin dígitos (marcas/unidades), no es código
        if n_moneda > n_total * 0.3 or n_solo_letras > n_total * 0.5:
            return -1e9

        n_unicos = len(set(vals))
        ratio_unicidad = n_unicos / float(n_total)
        ratio_alfanum = n_alfanum_o_sep / float(n_total)

        # Penalizar fuertemente columnas de página/rubro/bulto donde el mismo número se repite muchas veces
        penalizacion_repetido = 0.0
        if n_total >= 8 and ratio_unicidad < 0.35:
            penalizacion_repetido = -600.0

        bonus_izquierda = 500.0 if c_idx < col_desc else 0.0
        bonus_adyacente = 60.0 if c_idx == col_desc - 1 else 0.0

        return (
            header_prio * 250.0
            + bonus_izquierda
            + bonus_adyacente
            + (ratio_unicidad * 400.0)
            + (ratio_alfanum * 220.0)
            + min(n_unicos, 120)
            + penalizacion_repetido
        )

    def _detectar_bloques_columnas_hoja(self, df_raw):
        """
        Detecta uno o múltiples bloques de columnas (col_cod, col_desc, col_prec)
        en una misma hoja para no omitir tablas lado a lado ni encabezados desplazados.
        Retorna lista de tuplas: [(fila_inicio, col_cod, col_desc, col_prec), ...]
        """
        if df_raw is None or df_raw.empty:
            return []

        kw_cod_alta = ("cod", "sku", "clave", "pieza", "modelo")
        kw_cod_media = ("art", "ref", "material")
        kw_cod_baja = ("item", "nro", "num", "id")
        kw_evitar_cod = ("pag", "pagina", "hoja", "rubro", "linea", "seccion", "bulto", "pack", "caja", "cant", "unid", "desc")

        kw_desc = ("desc", "detalle", "articulo", "producto", "nombre", "denominacion", "mercaderia", "concepto")
        kw_precio = (
            "precio", "lista", "importe", "valor", "unitario", "p.u", "pu",
            "costo", "final", "neto", "contado", "efectivo", "publico",
            "gremio", "mayorista", "distribuidor", "pvp", "c/iva", "s/iva"
        )
        kw_evitar_precio = ("cant", "bulto", "pack", "caja", "stock", "dto", "desc%", "porc", "alicuota", "envase", "unid")

        mejor_fila = None
        mejor_bloques = []
        mejor_puntaje = 0

        max_filas = min(80, len(df_raw))
        for r_idx in range(max_filas):
            fila = [self._normalizar_texto(v) for v in df_raw.iloc[r_idx].tolist()]
            bloques_fila = []
            puntaje_fila = 0

            col_cod = None
            prio_cod_actual = 0
            cands_cod_bloque = {}
            col_desc = None
            col_prec = None

            for c_idx, texto in enumerate(fila):
                if not texto:
                    continue

                evitar_cod = any(bad in texto for bad in kw_evitar_cod)
                prio_cod = 0
                if not evitar_cod:
                    if texto in ("c", "cod.", "codigo") or any(k in texto for k in kw_cod_alta):
                        prio_cod = 3
                    elif texto in ("art.", "art") or any(k in texto for k in kw_cod_media):
                        prio_cod = 2
                    elif any(k in texto for k in kw_cod_baja):
                        prio_cod = 1

                es_cod = prio_cod > 0
                es_desc = any(k in texto for k in kw_desc)
                tiene_kw_precio = any(k in texto for k in kw_precio)
                es_solo_alicuota_iva = (texto in ("iva", "iva %", "% iva", "iva 21", "iva 21%")) and not tiene_kw_precio
                es_prec = tiene_kw_precio and not es_solo_alicuota_iva and not any(bad in texto for bad in kw_evitar_precio)

                # Si ya tenemos un bloque completo (desc + prec) y empieza otro bloque en la misma fila
                if col_desc is not None and col_prec is not None and (es_cod or es_desc):
                    bloques_fila.append((col_cod, col_desc, col_prec, dict(cands_cod_bloque)))
                    col_cod, prio_cod_actual, cands_cod_bloque, col_desc, col_prec = None, 0, {}, None, None

                if es_cod:
                    cands_cod_bloque[c_idx] = prio_cod
                    if col_cod is None or prio_cod > prio_cod_actual:
                        col_cod = c_idx
                        prio_cod_actual = prio_cod
                        puntaje_fila += 2
                elif es_desc and col_desc is None:
                    col_desc = c_idx
                    puntaje_fila += 3
                elif es_prec:
                    if col_prec is None or "lista" in texto or "precio" in texto:
                        col_prec = c_idx
                        puntaje_fila += 3

            if col_desc is not None and col_prec is not None:
                bloques_fila.append((col_cod, col_desc, col_prec, dict(cands_cod_bloque)))

            if bloques_fila and puntaje_fila > mejor_puntaje:
                mejor_puntaje = puntaje_fila
                mejor_fila = r_idx + 1
                mejor_bloques = bloques_fila

        if mejor_bloques:
            resultado = []
            num_cols = df_raw.shape[1]
            columnas_usadas_otros_bloques = set()
            for c_cod, c_desc, c_prec, _ in mejor_bloques:
                columnas_usadas_otros_bloques.add(c_desc)
                columnas_usadas_otros_bloques.add(c_prec)

            for idx_b, (c_cod, c_desc, c_prec, cands_cod_bloque) in enumerate(mejor_bloques):
                # Limitar rango de columnas al bloque actual cuando hay tablas lado a lado
                col_min = 0 if idx_b == 0 else (mejor_bloques[idx_b - 1][2] + 1)
                col_max = num_cols if idx_b == len(mejor_bloques) - 1 else (mejor_bloques[idx_b + 1][1] if mejor_bloques[idx_b + 1][1] is not None else mejor_bloques[idx_b + 1][2])

                # Verificar con los datos reales si hay otra columna de código mejor dentro del bloque (ej. Pagina vs Codigo)
                mejor_c_cod = c_cod
                mejor_score_cod = -1e9
                for cand_c in range(col_min, col_max):
                    if cand_c in (c_desc, c_prec) or cand_c in columnas_usadas_otros_bloques:
                        continue
                    prio = cands_cod_bloque.get(cand_c, 0)
                    if prio == 0 and cand_c >= c_desc:
                        continue
                    score = self._evaluar_candidato_columna_codigo(df_raw, mejor_fila, cand_c, c_desc, header_prio=prio)
                    if score > mejor_score_cod:
                        mejor_score_cod = score
                        mejor_c_cod = cand_c

                if mejor_score_cod > 0:
                    c_cod = mejor_c_cod

                reservadas = {x for x in (c_cod, c_desc) if x is not None}
                c_prec_real = self._resolver_columna_numerica_cercana(df_raw, mejor_fila, c_prec, reservadas)
                resultado.append((mejor_fila, c_cod, c_desc, c_prec_real))
            return resultado

        # Heurística sin encabezados explícitos
        num_cols = df_raw.shape[1]
        if num_cols < 2:
            return []

        puntaje_texto = [0.0] * num_cols
        puntaje_precio_fuerte = [0] * num_cols
        puntaje_num_general = [0] * num_cols

        muestra = df_raw.head(min(150, len(df_raw)))
        for _, row in muestra.iterrows():
            for c_idx in range(num_cols):
                val = row.iloc[c_idx]
                if val is None or (isinstance(val, float) and pd.isna(val)):
                    continue
                s = str(val).strip()
                if not s or s == "$":
                    continue
                tiene_palabras = bool(re.search(r"[A-Za-zÁÉÍÓÚáéíóúÑñ]{2,}", s))
                if tiene_palabras:
                    if len(s) >= 6 and (" " in s or len(s) >= 12):
                        puntaje_texto[c_idx] += len(s)
                else:
                    p = self._parsear_precio(val, permitir_cero=False)
                    if p is not None and p > 0:
                        puntaje_num_general[c_idx] += 1
                        es_float_con_decimales = isinstance(val, float) and (abs(val - round(val)) > 1e-6)
                        if es_float_con_decimales or "$" in s or "," in s or "." in s:
                            puntaje_precio_fuerte[c_idx] += 1

        col_desc = max(range(num_cols), key=lambda i: puntaje_texto[i])
        if puntaje_texto[col_desc] == 0:
            return []

        candidatos_num = [i for i in range(num_cols) if i != col_desc and puntaje_num_general[i] > 0]
        if not candidatos_num:
            return []

        candidatos_fuerte = [i for i in candidatos_num if puntaje_precio_fuerte[i] > 0]
        if candidatos_fuerte:
            col_prec = max(candidatos_fuerte, key=lambda i: (puntaje_precio_fuerte[i], i))
        else:
            col_prec = max(candidatos_num, key=lambda i: (puntaje_num_general[i], i))

        # Evaluar todas las columnas restantes como posibles códigos reales (descartando páginas/rubros repetidos)
        col_cod = None
        mejor_score_cod = 0.0
        for i in range(num_cols):
            if i in (col_desc, col_prec):
                continue
            score = self._evaluar_candidato_columna_codigo(df_raw, 0, i, col_desc, header_prio=0)
            if score > mejor_score_cod:
                mejor_score_cod = score
                col_cod = i

        return [(0, col_cod, col_desc, col_prec)]

    @classmethod
    def _es_fila_encabezado_o_titulo(cls, desc, cod):
        d_norm = cls._normalizar_texto(desc)
        c_norm = cls._normalizar_texto(cod)

        if d_norm in (
            "nan", "none", "null", "descripcion", "detalle", "articulo",
            "producto", "nombre", "denominacion", "mercaderia", "concepto",
            "total", "sub total", "subtotal", "total general", "suma", "transporte"
        ):
            return True

        if re.match(r"^(sub\s*total|total(\s+general|\s+lista|\s+hoja)?|suma\s+total)\b", d_norm):
            return True

        if c_norm in (
            "codigo", "cod", "cod.", "art", "art.", "articulo", "sku",
            "rubro", "linea", "seccion", "categoria", "grupo", "familia",
            "marca", "pag", "pagina", "total", "subtotal"
        ):
            return True

        return False

    @staticmethod
    def _es_codigo_producto_valido(cod):
        """
        Determina si un código de celda corresponde a un artículo real (contiene algún dígito)
        y no a un título de rubro o sección en texto puro.
        """
        if not cod or cod == "S/C":
            return False
        s = str(cod).strip()
        if len(s) > 28:
            return False
        return bool(re.search(r"\d", s))

    def _extraer_articulos_excel(self, hojas, proveedor):
        articulos = []
        contador_auto = 0

        for _, df_raw in hojas.items():
            bloques = self._detectar_bloques_columnas_hoja(df_raw)
            if not bloques:
                continue

            num_cols = df_raw.shape[1]

            for fila_inicio, col_cod, col_desc, col_prec in bloques:
                cols_bloque = {x for x in (col_cod, col_desc, col_prec) if x is not None}

                for r_idx in range(fila_inicio, len(df_raw)):
                    row = df_raw.iloc[r_idx]

                    # 1. Leer descripción (con respaldo a columna adyacente por celdas combinadas)
                    raw_desc = row.iloc[col_desc] if col_desc < num_cols else None
                    if (raw_desc is None or (isinstance(raw_desc, float) and pd.isna(raw_desc)) or not str(raw_desc).strip()):
                        for delta in (1, -1):
                            alt_c = col_desc + delta
                            if 0 <= alt_c < num_cols and alt_c not in cols_bloque:
                                val_alt = row.iloc[alt_c]
                                if val_alt is not None and not (isinstance(val_alt, float) and pd.isna(val_alt)) and str(val_alt).strip():
                                    raw_desc = val_alt
                                    break

                    if raw_desc is None or (isinstance(raw_desc, float) and pd.isna(raw_desc)):
                        continue
                    desc = re.sub(r"\s+", " ", str(raw_desc).strip())
                    if not desc:
                        continue

                    # 2. Leer código (con respaldo a columna adyacente)
                    cod = "S/C"
                    if col_cod is not None and col_cod < num_cols:
                        cod = self._limpiar_codigo(row.iloc[col_cod])
                        if cod == "S/C":
                            for delta in (1, -1):
                                alt_c = col_cod + delta
                                if 0 <= alt_c < num_cols and alt_c not in cols_bloque:
                                    cod_alt = self._limpiar_codigo(row.iloc[alt_c])
                                    if cod_alt != "S/C":
                                        cod = cod_alt
                                        break

                    if self._es_fila_encabezado_o_titulo(desc, cod):
                        continue

                    # 3. Leer precio (incluyendo 0 o celdas combinadas adyacentes; no omitir artículos sin precio)
                    precio = None
                    raw_precio_txt = ""
                    if col_prec is not None and col_prec < num_cols:
                        raw_p_val = row.iloc[col_prec]
                        if raw_p_val is not None and not (isinstance(raw_p_val, float) and pd.isna(raw_p_val)):
                            raw_precio_txt = str(raw_p_val).strip()
                        precio = self._parsear_precio(raw_p_val, permitir_cero=True)
                        if precio is None:
                            for delta in (1, -1):
                                alt_c = col_prec + delta
                                if 0 <= alt_c < num_cols and alt_c not in cols_bloque:
                                    p_alt = self._parsear_precio(row.iloc[alt_c], permitir_cero=True)
                                    if p_alt is not None:
                                        precio = p_alt
                                        break

                    # Extraer código incrustado en la descripción si no venía en columna separada
                    if cod == "S/C":
                        cod, desc = self._extraer_codigo_de_descripcion(desc, cod)

                    # Si no tiene precio numérico válido: conservar con $0.00 solo si es un código de artículo real
                    # y la celda de precio no contiene un encabezado textual
                    if precio is None:
                        p_txt_norm = self._normalizar_texto(raw_precio_txt)
                        es_celda_precio_valida = (
                            not p_txt_norm
                            or p_txt_norm in ("-", "0", "0.00", "0,00", "consultar", "s/p", "sin precio", "a confirmar", "n/d")
                        )
                        if self._es_codigo_producto_valido(cod) and es_celda_precio_valida:
                            precio = 0.0
                        else:
                            continue

                    # Garantizar que SIEMPRE tenga un código asignado
                    if not cod or cod == "S/C":
                        contador_auto += 1
                        cod = f"GEN-{contador_auto:04d}"

                    articulos.append({
                        "Codigo": cod,
                        "Descripcion": desc,
                        "Precio": round(float(precio), 2),
                        "Proveedor": proveedor
                    })

        return articulos

    def cargar_excel(self, ruta, proveedor, condicion_iva_manual="Detectar del Excel"):
        proveedor = str(proveedor).strip()
        hojas = self._leer_hojas_excel(ruta)
        nuevos_articulos = self._extraer_articulos_excel(hojas, proveedor)
        if not nuevos_articulos:
            raise ValueError("No se encontraron artículos válidos en el archivo Excel.")

        iva_detectado, pista_iva = self._detectar_iva_hojas(hojas)
        if condicion_iva_manual and condicion_iva_manual != "Detectar del Excel":
            iva_final = condicion_iva_manual
            origen_iva = "Seleccionado manualmente"
        else:
            iva_final = iva_detectado
            origen_iva = f"Detectado en Excel ({pista_iva})" if pista_iva else "No especificado en la planilla"

        # Reemplazar el catálogo del proveedor con el 100% de los artículos de la nueva planilla
        # evitando duplicados obsoletos de cargas previas y conservando todos los demás proveedores
        df_otros = self.catalogo[self.catalogo["Proveedor"] != proveedor].copy() if not self.catalogo.empty else pd.DataFrame(columns=self.columnas)
        df_prov_final = pd.DataFrame(nuevos_articulos, columns=self.columnas)

        self.catalogo = pd.concat([df_otros, df_prov_final], ignore_index=True)
        self._guardar_catalogo()

        ahora = datetime.datetime.now().strftime("%d/%m/%Y %H:%M")
        self.proveedores_info[proveedor] = {
            "fecha": ahora,
            "iva": iva_final
        }
        self._guardar_proveedores_info()

        return {
            "cantidad": len(nuevos_articulos),
            "total_proveedor": len(df_prov_final),
            "iva": iva_final,
            "origen_iva": origen_iva
        }

    def eliminar_proveedor(self, proveedor):
        proveedor = str(proveedor).strip()
        if not self.catalogo.empty:
            self.catalogo = self.catalogo[self.catalogo["Proveedor"] != proveedor].reset_index(drop=True)
            self._guardar_catalogo()
        if proveedor in self.proveedores_info:
            del self.proveedores_info[proveedor]
            self._guardar_proveedores_info()

    def obtener_proveedores(self):
        provs_info = set(self.proveedores_info.keys())
        provs_cat = set(self.catalogo["Proveedor"].unique()) if not self.catalogo.empty else set()
        return sorted([p for p in (provs_info | provs_cat) if str(p).strip()])

    def buscar_y_comparar(self, termino="", proveedor_filtro="Todos", alicuota_iva=ALICUOTA_IVA_DEFAULT):
        if self.catalogo.empty:
            return []

        df = self.catalogo.copy()
        if proveedor_filtro and proveedor_filtro != "Todos":
            df = df[df["Proveedor"] == proveedor_filtro]

        termino_norm = self._normalizar_texto(termino)
        if termino_norm:
            tokens = termino_norm.split()
            cods_norm = df["Codigo"].apply(self._normalizar_texto)
            descs_norm = df["Descripcion"].apply(self._normalizar_texto)
            combinado = cods_norm + " " + descs_norm

            mascara = pd.Series(True, index=df.index)
            for tok in tokens:
                mascara = mascara & combinado.str.contains(re.escape(tok), regex=True)
            df = df[mascara]

        # Mostrar primero artículos con precio > 0 (ordenados de menor a mayor) y al final los de precio $0.00
        df["_sin_precio"] = df["Precio"] <= 0
        df = df.sort_values(by=["_sin_precio", "Precio", "Descripcion"], ascending=[True, True, True]).drop(columns=["_sin_precio"])

        registros = df.to_dict(orient="records")
        for r in registros:
            iva_cond = self.get_iva_proveedor(r["Proveedor"])
            sin_iva, con_iva = self.calcular_precios_iva(r["Precio"], iva_cond, alicuota_iva=alicuota_iva)
            r["IVA"] = iva_cond
            r["Precio_Sin_IVA"] = sin_iva
            r["Precio_Con_IVA"] = con_iva
        return registros
