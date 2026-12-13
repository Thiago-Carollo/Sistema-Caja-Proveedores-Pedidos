from datetime import datetime
from fpdf import FPDF


def _txt_seguro(texto):
    if texto is None:
        return ""
    return str(texto).encode("latin-1", "replace").decode("latin-1")


class PDFProveedor(FPDF):
    def header(self):
        self.set_font('helvetica', 'B', 16)
        self.cell(0, 10, 'Resumen de Cuenta - Proveedor', border=False, align='C', new_x="LMARGIN", new_y="NEXT")
        self.ln(5)


def generar_pdf_proveedor(nombre_prov, saldo_actual_str, historial, nombre_archivo):
    pdf = PDFProveedor()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()

    pdf.set_font('helvetica', 'B', 12)
    pdf.cell(0, 10, _txt_seguro(f"Proveedor: {nombre_prov}"), new_x="LMARGIN", new_y="NEXT")
    pdf.set_font('helvetica', '', 12)
    pdf.cell(0, 10, _txt_seguro(f"Deuda Total Pendiente: {saldo_actual_str}"), new_x="LMARGIN", new_y="NEXT")
    pdf.cell(0, 10, _txt_seguro(f"Fecha de emision: {datetime.now().strftime('%d/%m/%Y %H:%M')}"), new_x="LMARGIN", new_y="NEXT")
    pdf.ln(5)

    pdf.set_font('helvetica', 'B', 10)
    pdf.set_fill_color(200, 200, 200)
    pdf.cell(25, 10, "Fecha", border=1, fill=True)
    pdf.cell(20, 10, "Tipo", border=1, fill=True)
    pdf.cell(25, 10, "Monto", border=1, fill=True)
    pdf.cell(90, 10, "Descripcion/Fact", border=1, fill=True)
    pdf.cell(30, 10, "Saldo Dia", border=1, fill=True, new_x="LMARGIN", new_y="NEXT")

    pdf.set_font('helvetica', '', 9)
    for h in historial:
        desc_fact = str(h.get('descripcion', ''))
        if h.get('factura', '-') != "-":
            desc_fact += f" (Fact: {h['factura']})"
        desc_fact = desc_fact[:50] + "..." if len(desc_fact) > 50 else desc_fact

        m_str = f"${float(h['monto']):,.2f}"
        if h['tipo'] == 'PAGO':
            m_str = f"- {m_str}"

        pdf.cell(25, 8, _txt_seguro(h['fecha'].split(' ')[0]), border=1)
        pdf.cell(20, 8, _txt_seguro(h['tipo']), border=1)
        pdf.cell(25, 8, _txt_seguro(m_str), border=1, align='R')
        pdf.cell(90, 8, _txt_seguro(desc_fact), border=1)
        pdf.cell(30, 8, _txt_seguro(f"${float(h['saldo_momento']):,.2f}"), border=1, align='R', new_x="LMARGIN", new_y="NEXT")

    pdf.output(nombre_archivo)


class PDFCierreCaja(FPDF):
    def header(self):
        self.set_font('helvetica', 'B', 15)
        self.cell(0, 10, 'Detalle de Cierre de Caja', border=False, align='C', new_x="LMARGIN", new_y="NEXT")
        self.ln(2)


def generar_pdf_cierre_caja(detalle_cierre, nombre_archivo):
    pdf = PDFCierreCaja()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()

    pdf.set_font('helvetica', 'B', 11)
    pdf.cell(0, 7, _txt_seguro(f"Cierre N°: {detalle_cierre['id']}"), new_x="LMARGIN", new_y="NEXT")
    pdf.set_font('helvetica', '', 10)
    pdf.cell(95, 6, _txt_seguro(f"Apertura: {detalle_cierre['fecha_apertura']}"))
    pdf.cell(95, 6, _txt_seguro(f"Cierre: {detalle_cierre['fecha_cierre']}"), new_x="LMARGIN", new_y="NEXT")
    pdf.ln(3)

    # Cuadro resumen
    pdf.set_fill_color(240, 244, 248)
    pdf.set_font('helvetica', 'B', 10)
    pdf.cell(47.5, 8, "Fondo Inicial", border=1, fill=True, align='C')
    pdf.cell(47.5, 8, "Total Ingresos", border=1, fill=True, align='C')
    pdf.cell(47.5, 8, "Total Egresos", border=1, fill=True, align='C')
    pdf.cell(47.5, 8, "Saldo Final", border=1, fill=True, align='C', new_x="LMARGIN", new_y="NEXT")

    pdf.set_font('helvetica', 'B', 11)
    pdf.cell(47.5, 9, _txt_seguro(f"${detalle_cierre['fondo_inicial']:,.2f}"), border=1, align='C')
    pdf.cell(47.5, 9, _txt_seguro(f"${detalle_cierre['total_ingresos']:,.2f}"), border=1, align='C')
    pdf.cell(47.5, 9, _txt_seguro(f"${detalle_cierre['total_egresos']:,.2f}"), border=1, align='C')
    pdf.cell(47.5, 9, _txt_seguro(f"${detalle_cierre['saldo_final']:,.2f}"), border=1, align='C', new_x="LMARGIN", new_y="NEXT")
    pdf.ln(5)

    # Desglose de ingresos por método
    pdf.set_font('helvetica', 'B', 10)
    pdf.cell(0, 7, "Ingresos del Turno por Metodo de Pago", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font('helvetica', '', 9.5)
    for metodo, total in detalle_cierre.get("ingresos_por_metodo", {}).items():
        pdf.cell(65, 6, _txt_seguro(f"- {metodo}"), border=1)
        pdf.cell(40, 6, _txt_seguro(f"${float(total):,.2f}"), border=1, align='R', new_x="LMARGIN", new_y="NEXT")
    pdf.ln(5)

    # Movimientos del turno
    pdf.set_font('helvetica', 'B', 10)
    pdf.cell(0, 7, "Movimientos del Turno", new_x="LMARGIN", new_y="NEXT")

    pdf.set_fill_color(210, 210, 210)
    pdf.set_font('helvetica', 'B', 8.5)
    pdf.cell(12, 8, "ID", border=1, fill=True, align='C')
    pdf.cell(30, 8, "Fecha/Hora", border=1, fill=True, align='C')
    pdf.cell(19, 8, "Tipo", border=1, fill=True, align='C')
    pdf.cell(24, 8, "Monto", border=1, fill=True, align='R')
    pdf.cell(35, 8, "Metodo", border=1, fill=True, align='C')
    pdf.cell(70, 8, "Descripcion / Estado", border=1, fill=True, align='L', new_x="LMARGIN", new_y="NEXT")

    pdf.set_font('helvetica', '', 8)
    for m in detalle_cierre.get("movimientos", []):
        desc = str(m.get("descripcion", ""))
        if m.get("anulado"):
            desc = f"[ANULADO] {desc}"
        desc = desc[:42] + "..." if len(desc) > 45 else desc
        monto_txt = f"${float(m['monto']):,.2f}"
        pdf.cell(12, 7, _txt_seguro(m['id']), border=1, align='C')
        pdf.cell(30, 7, _txt_seguro(m['fecha']), border=1, align='C')
        pdf.cell(19, 7, _txt_seguro(m['tipo']), border=1, align='C')
        pdf.cell(24, 7, _txt_seguro(monto_txt), border=1, align='R')
        pdf.cell(35, 7, _txt_seguro(m['metodo']), border=1, align='C')
        pdf.cell(70, 7, _txt_seguro(desc), border=1, align='L', new_x="LMARGIN", new_y="NEXT")

    pdf.output(nombre_archivo)
