import json
import os

ARCHIVO_ESTADO = "estado_sistema.json"
ARCHIVO_EMPRESA = "empresa_info.json"


class EstadoSistema:
    @staticmethod
    def guardar(carrito_items, proximos_items, historial):
        datos = {
            "carrito": [
                {
                    "codigo": k[0],
                    "descripcion": k[1],
                    "proveedor": k[2],
                    "precio": v["precio"],
                    "cantidad": v["cantidad"],
                    "comentario": v.get("comentario", "")
                }
                for k, v in carrito_items.items()
            ],
            "proximos": [
                {
                    "codigo": k[0],
                    "descripcion": k[1],
                    "proveedor": k[2],
                    "cantidad": v
                }
                for k, v in proximos_items.items()
            ],
            "historial": historial
        }
        with open(ARCHIVO_ESTADO, "w", encoding="utf-8") as f:
            json.dump(datos, f, ensure_ascii=False, indent=4)

    @staticmethod
    def cargar():
        if not os.path.exists(ARCHIVO_ESTADO):
            return {}, {}, []
        try:
            with open(ARCHIVO_ESTADO, "r", encoding="utf-8") as f:
                datos = json.load(f)

            carrito_items = {
                (i["codigo"], i["descripcion"], i["proveedor"]): {
                    "precio": float(i.get("precio", 0.0)),
                    "cantidad": int(i.get("cantidad", 1)),
                    "comentario": str(i.get("comentario", "") or "")
                }
                for i in datos.get("carrito", [])
            }
            proximos_items = {
                (i["codigo"], i["descripcion"], i["proveedor"]): int(i.get("cantidad", 1))
                for i in datos.get("proximos", [])
            }
            historial = datos.get("historial", [])
            return carrito_items, proximos_items, historial
        except Exception:
            return {}, {}, []

    @staticmethod
    def cargar_empresa():
        default = {
            "nombre": "Mi Empresa",
            "telefono": "",
            "correo": "",
            "direccion": ""
        }
        if not os.path.exists(ARCHIVO_EMPRESA):
            return default
        try:
            with open(ARCHIVO_EMPRESA, "r", encoding="utf-8") as f:
                data = json.load(f)
            for k in default:
                if k not in data:
                    data[k] = default[k]
            return data
        except Exception:
            return default

    @staticmethod
    def guardar_empresa(info):
        with open(ARCHIVO_EMPRESA, "w", encoding="utf-8") as f:
            json.dump(info, f, ensure_ascii=False, indent=4)
