from fpdf import FPDF
from PIL import Image
import datetime
import os
import sys
import tempfile


class Exportador:
    @staticmethod
    def _txt_seguro(texto):
        if texto is None:
            return ""
        return str(texto).encode("latin-1", "replace").decode("latin-1")

    @staticmethod
    def _directorio_base():
        if getattr(sys, "frozen", False):
            return os.path.dirname(sys.executable)
        return os.path.dirname(os.path.abspath(__file__))

    @staticmethod
    def _buscar_logo():
        base = Exportador._directorio_base()
        cwd = os.getcwd()
        carpetas = [base] if base == cwd else [base, cwd]
        nombres = [
            "logo.png",
            "logo.jpg",
            "logo.jpeg",
            "logo.webp",
            "logo.bmp",
            "logo.png.png",
        ]
        for carpeta in carpetas:
            for nombre in nombres:
                ruta = os.path.join(carpeta, nombre)
                if os.path.isfile(ruta):
                    return ruta
        return None

    @staticmethod
    def _preparar_logo_png_temporal(logo_path):
        """
        Convierte cualquier imagen a un PNG estándar temporal para que FPDF
        nunca falle al leer la cabecera.
        """
        with Image.open(logo_path) as im:
            w_px, h_px = im.size
            if im.mode not in ("RGB", "RGBA"):
                im = im.convert("RGBA")
            tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".png")
            tmp_path = tmp.name
            tmp.close()
            im.save(tmp_path, format="PNG")
        return tmp_path, w_px, h_px

    @staticmethod
    def _insertar_encabezado(pdf, empresa_info, titulo_doc, subtitulo_doc, fecha_emision):
        empresa_info = empresa_info or {}
        y_inicio = 12
        logo_path = Exportador._buscar_logo()

        if logo_path:
            tmp_png = None
            try:
                tmp_png, w_px, h_px = Exportador._preparar_logo_png_temporal(logo_path)
                max_w = 38.0
                max_h = 24.0
                ratio = min(max_w / float(w_px), max_h / float(h_px))
                w_mm = w_px * ratio
                h_mm = h_px * ratio
                x_logo = 200 - w_mm
                pdf.image(tmp_png, x=x_logo, y=y_inicio, w=w_mm, h=h_mm)
            except Exception as e:
                print(f"[AVISO PDF] No se pudo insertar el logo ({logo_path}): {e}")
            finally:
                if tmp_png and os.path.exists(tmp_png):
                    try:
                        os.remove(tmp_png)
                    except OSError:
                        pass

        nombre_emp = empresa_info.get("nombre", "").strip() or "Solicitante"
        direccion = empresa_info.get("direccion", "").strip()
        telefono = empresa_info.get("telefono", "").strip()
        correo = empresa_info.get("correo", "").strip()

        pdf.set_xy(10, y_inicio)
        pdf.set_font("Arial", "B", 14)
        pdf.set_text_color(25, 45, 75)
        pdf.cell(145, 7, txt=Exportador._txt_seguro(nombre_emp), ln=True)

        pdf.set_font("Arial", "", 9)
        pdf.set_text_color(70, 70, 70)
        if direccion:
            pdf.cell(145, 5, txt=Exportador._txt_seguro(f"Dirección: {direccion}"), ln=True)
        contacto_parts = []
        if telefono:
            contacto_parts.append(f"Tel: {telefono}")
        if correo:
            contacto_parts.append(f"Email: {correo}")
        if contacto_parts:
            pdf.cell(145, 5, txt=Exportador._txt_seguro("  |  ".join(contacto_parts)), ln=True)

        y_despues_header = max(pdf.get_y() + 4, y_inicio + 27)
        pdf.set_draw_color(30, 58, 95)
        pdf.set_line_width(0.6)
        pdf.line(10, y_despues_header, 200, y_despues_header)

        pdf.set_y(y_despues_header + 4)
        pdf.set_font("Arial", "B", 13)
        pdf.set_text_color(20, 20, 20)
        pdf.cell(120, 7, txt=Exportador._txt_seguro(titulo_doc), ln=False)

        pdf.set_font("Arial", "B", 10)
        pdf.set_text_color(50, 50, 50)
        pdf.cell(70, 7, txt=Exportador._txt_seguro(f"Fecha: {fecha_emision}"), ln=True, align="R")

        if subtitulo_doc:
            pdf.set_font("Arial", "B", 11)
            pdf.set_text_color(30, 58, 95)
            pdf.cell(190, 6, txt=Exportador._txt_seguro(subtitulo_doc), ln=True)

        pdf.ln(3)

    @staticmethod
    def _dividir_lineas(pdf, texto, ancho_max_mm):
        """
        Divide un texto en líneas que entren dentro de ancho_max_mm con la fuente actual.
        """
        texto = Exportador._txt_seguro(texto).strip()
        if not texto:
            return [""]

        palabras = texto.split()
        lineas = []
        actual = ""

        for palabra in palabras:
            candidato = f"{actual} {palabra}".strip()
            if pdf.get_string_width(candidato) <= ancho_max_mm:
                actual = candidato
            else:
                if actual:
                    lineas.append(actual)
                    actual = ""
                if pdf.get_string_width(palabra) > ancho_max_mm:
                    trozo = ""
                    for ch in palabra:
                        if pdf.get_string_width(trozo + ch) <= ancho_max_mm:
                            trozo += ch
                        else:
                            if trozo:
                                lineas.append(trozo)
                            trozo = ch
                    actual = trozo
                else:
                    actual = palabra

        if actual:
            lineas.append(actual)

        return lineas or [""]

    @staticmethod
    def _dibujar_cabecera_tabla_pedido(pdf):
        pdf.set_fill_color(30, 58, 95)
        pdf.set_text_color(255, 255, 255)
        pdf.set_font("Arial", "B", 9)
        pdf.cell(28, 8, txt="Código", border=1, fill=True, align="C")
        pdf.cell(92, 8, txt="Producto / Descripción", border=1, fill=True, align="L")
        pdf.cell(16, 8, txt="Cant.", border=1, fill=True, align="C")
        pdf.cell(54, 8, txt="Comentario", border=1, fill=True, align="L", ln=True)

    @staticmethod
    def generar_pdf(carrito, proximos_pedidos=None, empresa_info=None, ruta_salida="pedido_final.pdf", proveedor_filtro=None, fecha_emision=None):
        """
        Genera el PDF de la Orden de Pedido mostrando únicamente:
        Código, Producto, Cantidad y Comentario (sin precios ni totales).
        """
        if not fecha_emision:
            fecha_emision = datetime.datetime.now().strftime("%d/%m/%Y %H:%M")

        pdf = FPDF()
        pdf.set_auto_page_break(auto=True, margin=15)
        pdf.add_page()

        subtitulo = f"Proveedor: {proveedor_filtro}" if proveedor_filtro else "Pedido General"
        Exportador._insertar_encabezado(
            pdf,
            empresa_info=empresa_info,
            titulo_doc="ORDEN DE PEDIDO",
            subtitulo_doc=subtitulo,
            fecha_emision=fecha_emision
        )

        if proveedor_filtro:
            resumen, _ = carrito.obtener_resumen_por_proveedor(proveedor_filtro)
        else:
            resumen, _ = carrito.obtener_resumen()

        Exportador._dibujar_cabecera_tabla_pedido(pdf)

        w_cod = 28
        w_desc = 92
        w_cant = 16
        w_com = 54
        line_h = 5.5

        fill = False
        for item in resumen:
            pdf.set_font("Arial", "", 9)
            cod = Exportador._txt_seguro(item["Codigo"])
            cant = str(item["Cantidad"])
            lineas_desc = Exportador._dividir_lineas(pdf, item["Descripcion"], w_desc - 3)
            lineas_com = Exportador._dividir_lineas(pdf, item.get("Comentario", ""), w_com - 3)

            num_lineas = max(len(lineas_desc), len(lineas_com), 1)
            row_h = max(7.0, num_lineas * line_h + 1.5)

            if pdf.get_y() + row_h > pdf.page_break_trigger:
                pdf.add_page()
                Exportador._dibujar_cabecera_tabla_pedido(pdf)

            x_ini = 10
            y_ini = pdf.get_y()

            if fill:
                pdf.set_fill_color(245, 248, 252)
            else:
                pdf.set_fill_color(255, 255, 255)

            pdf.set_draw_color(200, 205, 212)
            pdf.set_text_color(20, 20, 20)

            pdf.rect(x_ini, y_ini, w_cod, row_h, style="DF")
            pdf.rect(x_ini + w_cod, y_ini, w_desc, row_h, style="DF")
            pdf.rect(x_ini + w_cod + w_desc, y_ini, w_cant, row_h, style="DF")
            pdf.rect(x_ini + w_cod + w_desc + w_cant, y_ini, w_com, row_h, style="DF")

            pdf.set_xy(x_ini, y_ini + (row_h - line_h) / 2.0)
            pdf.cell(w_cod, line_h, txt=cod, border=0, align="C")

            y_texto_desc = y_ini + (row_h - len(lineas_desc) * line_h) / 2.0
            for idx, linea in enumerate(lineas_desc):
                pdf.set_xy(x_ini + w_cod + 1.5, y_texto_desc + idx * line_h)
                pdf.cell(w_desc - 3, line_h, txt=linea, border=0, align="L")

            pdf.set_xy(x_ini + w_cod + w_desc, y_ini + (row_h - line_h) / 2.0)
            pdf.cell(w_cant, line_h, txt=cant, border=0, align="C")

            y_texto_com = y_ini + (row_h - len(lineas_com) * line_h) / 2.0
            for idx, linea in enumerate(lineas_com):
                pdf.set_xy(x_ini + w_cod + w_desc + w_cant + 1.5, y_texto_com + idx * line_h)
                pdf.cell(w_com - 3, line_h, txt=linea, border=0, align="L")

            pdf.set_xy(x_ini, y_ini + row_h)
            fill = not fill

        pdf.set_draw_color(0, 0, 0)
        pdf.output(ruta_salida)

    @staticmethod
    def generar_pdf_proximos_pedidos(proximos_pedidos, empresa_info=None, ruta_salida="proximos_pedidos.pdf", proveedor_filtro=None, fecha_emision=None):
        """
        Genera un PDF separado exclusivamente con los Artículos Pendientes (Próximos Pedidos).
        """
        if not fecha_emision:
            fecha_emision = datetime.datetime.now().strftime("%d/%m/%Y %H:%M")

        pdf = FPDF()
        pdf.set_auto_page_break(auto=True, margin=15)
        pdf.add_page()

        subtitulo = f"Proveedor: {proveedor_filtro}" if proveedor_filtro else "Todos los Proveedores"
        Exportador._insertar_encabezado(
            pdf,
            empresa_info=empresa_info,
            titulo_doc="ARTÍCULOS PENDIENTES (PRÓXIMOS PEDIDOS)",
            subtitulo_doc=subtitulo,
            fecha_emision=fecha_emision
        )

        if proveedor_filtro:
            pendientes = proximos_pedidos.obtener_lista_por_proveedor(proveedor_filtro)
        else:
            pendientes = proximos_pedidos.obtener_lista()

        pdf.set_fill_color(180, 95, 6)
        pdf.set_text_color(255, 255, 255)
        pdf.set_font("Arial", "B", 9)
        pdf.cell(35, 8, txt="Código", border=1, fill=True, align="C")
        pdf.cell(130, 8, txt="Descripción", border=1, fill=True, align="L")
        pdf.cell(25, 8, txt="Cant.", border=1, fill=True, align="C", ln=True)

        pdf.set_text_color(30, 30, 30)
        pdf.set_font("Arial", "", 9)
        for art in pendientes:
            cod = Exportador._txt_seguro(art["Codigo"])
            desc = Exportador._txt_seguro(art["Descripcion"])
            if len(desc) > 70:
                desc = desc[:67] + "..."
            pdf.cell(35, 7, txt=cod, border=1, align="C")
            pdf.cell(130, 7, txt=desc, border=1, align="L")
            pdf.cell(25, 7, txt=str(art["Cantidad"]), border=1, align="C", ln=True)

        pdf.output(ruta_salida)
