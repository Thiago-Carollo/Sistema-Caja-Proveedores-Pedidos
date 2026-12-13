import os
import re
import ctypes
from datetime import datetime, timedelta
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import customtkinter as ctk
from tkcalendar import Calendar

from database import init_db
from models import MetodoPago, MetodoPagoProveedor, CATEGORIAS_EGRESO
from pdf_report import generar_pdf_proveedor, generar_pdf_cierre_caja
from services import (
    agregar_proveedor,
    obtener_proveedores,
    obtener_proveedor,
    modificar_proveedor,
    eliminar_proveedor,
    registrar_pedido_proveedor,
    pagar_deuda_proveedor,
    obtener_historial_proveedor,
    modificar_pedido_proveedor,
    modificar_pago_proveedor,
    obtener_vencimientos_calendario,
    obtener_alertas_vencimiento,
    hacer_backup_base_datos,
    obtener_turno_abierto,
    abrir_caja,
    registrar_movimiento_caja,
    obtener_movimientos_turno_abierto,
    anular_movimiento_caja,
    cerrar_caja_actual,
    obtener_historial_cierres,
    obtener_detalle_cierre,
    obtener_resumen_financiero,
)

try:
    ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID('mycompany.controlcajaproveedores.1.0')
except Exception:
    pass

ctk.set_appearance_mode("Light")
ctk.set_default_color_theme("blue")


class InterfazProveedoresApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("Control de Caja")
        self.geometry("1280x760")
        self.minsize(1080, 660)
        self._aplicar_icono(self)

        init_db()

        self.style = ttk.Style(self)
        self.style.theme_use('clam')
        self._configurar_estilo_treeview("Light")

        self.vent_alertas = None

        self.tabview = ctk.CTkTabview(self, command=self._al_cambiar_tab)
        self.tabview.pack(fill="both", expand=True, padx=14, pady=(6, 12))

        self.tab_caja = self.tabview.add("Caja y Movimientos")
        self.tab_estadisticas = self.tabview.add("Estadisticas & Resumen")

        self.construir_tab_caja()
        self.construir_tab_estadisticas()

        self.refrescar_todo()


    @staticmethod
    def _aplicar_icono(ventana):
        try:
            ruta_icono = os.path.join(os.path.dirname(os.path.abspath(__file__)), "icono.ico")
            if os.path.isfile(ruta_icono):
                ventana.iconbitmap(ruta_icono)
        except Exception:
            pass

    def _configurar_estilo_treeview(self, modo):
        es_oscuro = str(modo).lower() == "dark"
        bg = "#2B2B2B" if es_oscuro else "#F7F7F7"
        fg = "#F2F2F2" if es_oscuro else "#111111"
        h_bg = "#3A3A3A" if es_oscuro else "#DCDCDC"
        h_fg = "#FFFFFF" if es_oscuro else "#111111"
        self.style.configure(
            "Treeview",
            background=bg,
            foreground=fg,
            rowheight=26,
            fieldbackground=bg,
            font=("Helvetica", 10),
        )
        self.style.map("Treeview", background=[("selected", "#2C74B3")], foreground=[("selected", "#FFFFFF")])
        self.style.configure(
            "Treeview.Heading",
            font=("Helvetica", 10, "bold"),
            background=h_bg,
            foreground=h_fg,
        )

    def _al_cambiar_tab(self):
        tab_actual = self.tabview.get()
        if tab_actual == "Caja y Movimientos":
            self.actualizar_vista_caja()
        elif tab_actual == "Estadisticas & Resumen":
            self.actualizar_estadisticas()

    def refrescar_todo(self):
        self.actualizar_vista_caja()
        self.actualizar_estadisticas()

    def marcar_error(self, entry_widget):
        entry_widget.configure(border_color="red")
        self.after(2000, lambda: entry_widget.configure(border_color=["#979DA2", "#565B5E"]))

    @staticmethod
    def _formatear_factura_corta(factura_str):
        fact = str(factura_str or "S/N").strip()
        if len(fact) <= 22:
            return fact
        partes = [p.strip() for p in re.split(r"[-/,;]+", fact) if p.strip()]
        if len(partes) > 1:
            return f"{partes[0]} (+{len(partes) - 1} más)"
        return f"{fact[:19]}..."

    # ==========================================================================
    # PESTAÑA 1: CAJA Y MOVIMIENTOS
    # ==========================================================================
    def construir_tab_caja(self):
        # Barra superior KPI (Fondo Fijo, Ingresos, Egresos, Saldo Total)
        kpi_bar = ctk.CTkFrame(self.tab_caja, corner_radius=10, fg_color=("#FFFFFF", "#232629"), height=68)
        kpi_bar.pack(fill="x", padx=8, pady=(6, 8))
        kpi_bar.pack_propagate(False)
        kpi_bar.grid_columnconfigure((0, 1, 2, 3), weight=1, uniform="kpi")

        self.lbl_kpi_fondo = ctk.CTkLabel(
            kpi_bar,
            text="Fondo Fijo: $0.00",
            font=ctk.CTkFont(size=17, weight="bold"),
            text_color=("gray30", "gray80"),
        )
        self.lbl_kpi_fondo.grid(row=0, column=0, sticky="ew", pady=18)

        self.lbl_kpi_ingresos = ctk.CTkLabel(
            kpi_bar,
            text="Ingresos: $0.00",
            font=ctk.CTkFont(size=17, weight="bold"),
            text_color="#1B9E3E",
        )
        self.lbl_kpi_ingresos.grid(row=0, column=1, sticky="ew", pady=18)

        self.lbl_kpi_egresos = ctk.CTkLabel(
            kpi_bar,
            text="Egresos: $0.00",
            font=ctk.CTkFont(size=17, weight="bold"),
            text_color="#DC3545",
        )
        self.lbl_kpi_egresos.grid(row=0, column=2, sticky="ew", pady=18)

        self.lbl_kpi_saldo = ctk.CTkLabel(
            kpi_bar,
            text="Saldo Total: $0.00",
            font=ctk.CTkFont(size=18, weight="bold"),
            text_color="#1A73E8",
        )
        self.lbl_kpi_saldo.grid(row=0, column=3, sticky="ew", pady=18)

        # Cuerpo dividido en panel izquierdo (controles) y derecho (tablas)
        body = ctk.CTkFrame(self.tab_caja, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=4, pady=(0, 4))

        sidebar = ctk.CTkFrame(body, width=215, fg_color="transparent")
        sidebar.pack(side="left", fill="y", padx=(4, 12), pady=4)
        sidebar.pack_propagate(False)

        self.btn_abrir_caja = ctk.CTkButton(
            sidebar,
            text="Abrir Caja (Fondo Inicial)",
            fg_color="#17a2b8",
            hover_color="#138496",
            height=34,
            font=ctk.CTkFont(size=12, weight="bold"),
            command=self.accion_abrir_caja,
        )
        self.btn_abrir_caja.pack(fill="x", pady=(4, 4))

        self.lbl_estado_caja = ctk.CTkLabel(
            sidebar,
            text="● Caja cerrada",
            font=ctk.CTkFont(size=11, weight="bold"),
            text_color="#DC3545",
        )
        self.lbl_estado_caja.pack(fill="x", pady=(0, 12))

        # Bloque INGRESO (Venta)
        ctk.CTkLabel(
            sidebar,
            text="Registrar INGRESO (Venta)",
            font=ctk.CTkFont(size=13, weight="bold"),
        ).pack(pady=(2, 6))

        self.entry_ing_monto = ctk.CTkEntry(sidebar, placeholder_text="Monto ($)", height=32)
        self.entry_ing_monto.pack(fill="x", pady=(0, 6))

        metodos_caja = [m.value for m in MetodoPago]
        self.combo_ing_metodo = ctk.CTkComboBox(sidebar, values=metodos_caja, state="readonly", height=32)
        self.combo_ing_metodo.set(MetodoPago.EFECTIVO.value)
        self.combo_ing_metodo.pack(fill="x", pady=(0, 6))

        self.entry_ing_desc = ctk.CTkEntry(sidebar, placeholder_text="Descripción (opcional)", height=30)
        self.entry_ing_desc.pack(fill="x", pady=(0, 8))

        ctk.CTkButton(
            sidebar,
            text="Guardar Ingreso",
            fg_color="#28a745",
            hover_color="#218838",
            height=34,
            font=ctk.CTkFont(weight="bold"),
            command=self.accion_guardar_ingreso,
        ).pack(fill="x", pady=(0, 18))

        # Bloque EGRESO (Gasto)
        ctk.CTkLabel(
            sidebar,
            text="Registrar EGRESO (Gasto)",
            font=ctk.CTkFont(size=13, weight="bold"),
        ).pack(pady=(2, 6))

        self.entry_egr_monto = ctk.CTkEntry(sidebar, placeholder_text="Monto ($)", height=32)
        self.entry_egr_monto.pack(fill="x", pady=(0, 6))

        self.combo_egr_cat = ctk.CTkComboBox(sidebar, values=CATEGORIAS_EGRESO, state="readonly", height=32)
        self.combo_egr_cat.set("Insumos")
        self.combo_egr_cat.pack(fill="x", pady=(0, 6))

        self.combo_egr_metodo = ctk.CTkComboBox(sidebar, values=metodos_caja, state="readonly", height=32)
        self.combo_egr_metodo.set(MetodoPago.EFECTIVO.value)
        self.combo_egr_metodo.pack(fill="x", pady=(0, 6))

        self.entry_egr_desc = ctk.CTkEntry(sidebar, placeholder_text="Descripción (opcional)", height=30)
        self.entry_egr_desc.pack(fill="x", pady=(0, 8))

        ctk.CTkButton(
            sidebar,
            text="Guardar Egreso",
            fg_color="#dc3545",
            hover_color="#c82333",
            height=34,
            font=ctk.CTkFont(weight="bold"),
            command=self.accion_guardar_egreso,
        ).pack(fill="x", pady=(0, 22))

        ctk.CTkButton(
            sidebar,
            text="CERRAR CAJA ACTUAL",
            fg_color="#2B2D30",
            hover_color="#1A1C1E",
            text_color="white",
            height=38,
            font=ctk.CTkFont(size=12, weight="bold"),
            command=self.accion_cerrar_caja,
        ).pack(fill="x", pady=(4, 6))

        # Panel derecho: Movimientos del turno abierto + Historial de cierres
        right_panel = ctk.CTkFrame(body, fg_color="transparent")
        right_panel.pack(side="left", fill="both", expand=True)

        # Superior: Movimientos del turno abierto
        hdr_mov = ctk.CTkFrame(right_panel, fg_color="transparent")
        hdr_mov.pack(fill="x", pady=(0, 4))

        ctk.CTkLabel(
            hdr_mov,
            text="Movimientos del Turno Abierto (Selecciona para Anular)",
            font=ctk.CTkFont(size=13, weight="bold"),
        ).pack(side="left")

        ctk.CTkButton(
            hdr_mov,
            text="Anular Seleccionado",
            fg_color="#dc3545",
            hover_color="#c82333",
            width=145,
            height=30,
            command=self.accion_anular_movimiento_caja,
        ).pack(side="right")

        frame_mov = ctk.CTkFrame(right_panel, fg_color="transparent")
        frame_mov.pack(fill="both", expand=True, pady=(0, 10))

        cols_mov = ("id", "fecha", "tipo", "monto", "metodo", "descripcion")
        self.tabla_mov_caja = ttk.Treeview(frame_mov, columns=cols_mov, show="headings", height=10)
        self.tabla_mov_caja.tag_configure("ingreso", foreground="#1B7A2C")
        self.tabla_mov_caja.tag_configure("egreso", foreground="#C82333")

        self.tabla_mov_caja.heading("id", text="ID")
        self.tabla_mov_caja.heading("fecha", text="Fecha/Hora")
        self.tabla_mov_caja.heading("tipo", text="Tipo")
        self.tabla_mov_caja.heading("monto", text="Monto")
        self.tabla_mov_caja.heading("metodo", text="Metodo")
        self.tabla_mov_caja.heading("descripcion", text="Descripcion")

        self.tabla_mov_caja.column("id", width=55, anchor="center")
        self.tabla_mov_caja.column("fecha", width=135, anchor="center")
        self.tabla_mov_caja.column("tipo", width=95, anchor="center")
        self.tabla_mov_caja.column("monto", width=115, anchor="e")
        self.tabla_mov_caja.column("metodo", width=140, anchor="center")
        self.tabla_mov_caja.column("descripcion", width=360, anchor="w")

        sb_mov = ttk.Scrollbar(frame_mov, orient="vertical", command=self.tabla_mov_caja.yview)
        self.tabla_mov_caja.configure(yscrollcommand=sb_mov.set)
        self.tabla_mov_caja.pack(side="left", fill="both", expand=True)
        sb_mov.pack(side="right", fill="y")

        # Inferior: Historial de Cierres de Caja
        ctk.CTkLabel(
            right_panel,
            text="Historial de Cierres de Caja (Doble clic para ver detalle)",
            font=ctk.CTkFont(size=13, weight="bold"),
        ).pack(pady=(2, 6))

        filtro_bar = ctk.CTkFrame(right_panel, fg_color="transparent")
        filtro_bar.pack(fill="x", pady=(0, 6))

        ctk.CTkLabel(filtro_bar, text="Desde (DD/MM/AAAA):").pack(side="left", padx=(0, 6))
        self.entry_cierre_desde = ctk.CTkEntry(filtro_bar, placeholder_text="Ej: 01/11/2026", width=120, height=30)
        self.entry_cierre_desde.pack(side="left", padx=(0, 12))

        ctk.CTkLabel(filtro_bar, text="Hasta:").pack(side="left", padx=(0, 6))
        self.entry_cierre_hasta = ctk.CTkEntry(filtro_bar, placeholder_text="Ej: 30/11/2026", width=120, height=30)
        self.entry_cierre_hasta.pack(side="left", padx=(0, 12))

        ctk.CTkButton(
            filtro_bar,
            text="Filtrar",
            width=85,
            height=30,
            fg_color="#2C74B3",
            hover_color="#1F5A8A",
            command=self.actualizar_tabla_cierres,
        ).pack(side="left", padx=(0, 6))

        ctk.CTkButton(
            filtro_bar,
            text="Limpiar",
            width=85,
            height=30,
            fg_color="gray50",
            hover_color="gray35",
            command=self.limpiar_filtro_cierres,
        ).pack(side="left")

        frame_cie = ctk.CTkFrame(right_panel, fg_color="transparent")
        frame_cie.pack(fill="both", expand=True)

        cols_cie = ("id", "fecha_cierre", "ingresos", "egresos", "saldo_final")
        self.tabla_cierres = ttk.Treeview(frame_cie, columns=cols_cie, show="headings", height=8)
        self.tabla_cierres.heading("id", text="ID")
        self.tabla_cierres.heading("fecha_cierre", text="Fecha de Cierre")
        self.tabla_cierres.heading("ingresos", text="Total Ingresos")
        self.tabla_cierres.heading("egresos", text="Total Egresos")
        self.tabla_cierres.heading("saldo_final", text="Saldo Final")

        self.tabla_cierres.column("id", width=65, anchor="center")
        self.tabla_cierres.column("fecha_cierre", width=210, anchor="center")
        self.tabla_cierres.column("ingresos", width=170, anchor="e")
        self.tabla_cierres.column("egresos", width=170, anchor="e")
        self.tabla_cierres.column("saldo_final", width=180, anchor="e")

        self.tabla_cierres.bind("<Double-1>", self.accion_ver_detalle_cierre)

        sb_cie = ttk.Scrollbar(frame_cie, orient="vertical", command=self.tabla_cierres.yview)
        self.tabla_cierres.configure(yscrollcommand=sb_cie.set)
        self.tabla_cierres.pack(side="left", fill="both", expand=True)
        sb_cie.pack(side="right", fill="y")

    def actualizar_vista_caja(self):
        turno = obtener_turno_abierto()
        if turno:
            self.lbl_kpi_fondo.configure(text=f"Fondo Fijo: ${turno['fondo_inicial']:,.2f}")
            self.lbl_kpi_ingresos.configure(text=f"Ingresos: ${turno['ingresos']:,.2f}")
            self.lbl_kpi_egresos.configure(text=f"Egresos: ${turno['egresos']:,.2f}")
            self.lbl_kpi_saldo.configure(text=f"Saldo Total: ${turno['saldo_total']:,.2f}")
            self.lbl_estado_caja.configure(
                text=f"● Turno #{turno['id']} abierto ({turno['fecha_apertura']})",
                text_color="#1B9E3E",
            )
            self.btn_abrir_caja.configure(state="disabled")
        else:
            self.lbl_kpi_fondo.configure(text="Fondo Fijo: $0.00")
            self.lbl_kpi_ingresos.configure(text="Ingresos: $0.00")
            self.lbl_kpi_egresos.configure(text="Egresos: $0.00")
            self.lbl_kpi_saldo.configure(text="Saldo Total: $0.00")
            self.lbl_estado_caja.configure(text="● Caja cerrada", text_color="#DC3545")
            self.btn_abrir_caja.configure(state="normal")

        for item in self.tabla_mov_caja.get_children():
            self.tabla_mov_caja.delete(item)
        for m in obtener_movimientos_turno_abierto():
            tag = "ingreso" if m["tipo"] == "INGRESO" else "egreso"
            monto_str = f"${m['monto']:,.2f}" if m["tipo"] == "INGRESO" else f"- ${m['monto']:,.2f}"
            self.tabla_mov_caja.insert(
                "",
                "end",
                values=(m["id"], m["fecha"], m["tipo"], monto_str, m["metodo"], m["descripcion"]),
                tags=(tag,),
            )

        self.actualizar_tabla_cierres(silencioso=True)

    def limpiar_filtro_cierres(self):
        self.entry_cierre_desde.delete(0, "end")
        self.entry_cierre_hasta.delete(0, "end")
        self.actualizar_tabla_cierres()

    def actualizar_tabla_cierres(self, silencioso=False):
        desde = self.entry_cierre_desde.get().strip()
        hasta = self.entry_cierre_hasta.get().strip()
        try:
            cierres = obtener_historial_cierres(desde, hasta)
        except ValueError:
            if not silencioso:
                messagebox.showerror(
                    "Fecha inválida",
                    "Usá el formato DD/MM/AAAA para las fechas (por ejemplo: 01/11/2026).",
                )
            return

        for item in self.tabla_cierres.get_children():
            self.tabla_cierres.delete(item)
        for c in cierres:
            self.tabla_cierres.insert(
                "",
                "end",
                values=(
                    c["id"],
                    c["fecha_cierre"],
                    f"${c['total_ingresos']:,.2f}",
                    f"${c['total_egresos']:,.2f}",
                    f"${c['saldo_final']:,.2f}",
                ),
            )

    def accion_abrir_caja(self):
        if obtener_turno_abierto():
            messagebox.showinfo("Caja abierta", "Ya hay un turno de caja abierto.")
            return

        vent = ctk.CTkToplevel(self)
        vent.title("Abrir Caja (Fondo Inicial)")
        vent.geometry("360x210")
        vent.transient(self)
        vent.grab_set()
        self._aplicar_icono(vent)

        ctk.CTkLabel(
            vent,
            text="Ingresá el Fondo Fijo Inicial ($):",
            font=ctk.CTkFont(size=14, weight="bold"),
        ).pack(pady=(24, 8))

        ent_fondo = ctk.CTkEntry(vent, width=220, placeholder_text="Ej: 5000")
        ent_fondo.insert(0, "0.00")
        ent_fondo.pack(pady=4)
        ent_fondo.focus()

        def confirmar(event=None):
            txt = ent_fondo.get().replace(",", ".").strip()
            try:
                fondo = float(txt) if txt else 0.0
                if fondo < 0:
                    raise ValueError
                abrir_caja(fondo)
                self.actualizar_vista_caja()
                vent.destroy()
            except ValueError as e:
                if "Ya hay" in str(e):
                    messagebox.showwarning("Atención", str(e), parent=vent)
                else:
                    self.marcar_error(ent_fondo)

        ent_fondo.bind("<Return>", confirmar)
        ctk.CTkButton(
            vent,
            text="Confirmar Apertura",
            fg_color="#17a2b8",
            hover_color="#138496",
            command=confirmar,
        ).pack(pady=20)

    def accion_guardar_ingreso(self):
        txt = self.entry_ing_monto.get().replace(",", ".").strip()
        try:
            monto = float(txt)
            if monto <= 0:
                raise ValueError
        except ValueError:
            self.marcar_error(self.entry_ing_monto)
            return

        metodo = self.combo_ing_metodo.get()
        desc = self.entry_ing_desc.get().strip()
        try:
            registrar_movimiento_caja("INGRESO", monto, metodo, categoria="Venta", descripcion=desc)
            self.entry_ing_monto.delete(0, "end")
            self.entry_ing_desc.delete(0, "end")
            self.actualizar_vista_caja()
            self.actualizar_estadisticas()
        except ValueError as e:
            messagebox.showwarning("Caja cerrada", str(e))

    def accion_guardar_egreso(self):
        txt = self.entry_egr_monto.get().replace(",", ".").strip()
        try:
            monto = float(txt)
            if monto <= 0:
                raise ValueError
        except ValueError:
            self.marcar_error(self.entry_egr_monto)
            return

        categoria = self.combo_egr_cat.get()
        metodo = self.combo_egr_metodo.get()
        desc = self.entry_egr_desc.get().strip()
        try:
            registrar_movimiento_caja("EGRESO", monto, metodo, categoria=categoria, descripcion=desc)
            self.entry_egr_monto.delete(0, "end")
            self.entry_egr_desc.delete(0, "end")
            self.actualizar_vista_caja()
            self.actualizar_estadisticas()
        except ValueError as e:
            messagebox.showwarning("Caja cerrada", str(e))

    def accion_anular_movimiento_caja(self):
        sel = self.tabla_mov_caja.selection()
        if not sel:
            messagebox.showwarning("Atención", "Seleccioná un movimiento de la tabla superior para anular.")
            return
        vals = self.tabla_mov_caja.item(sel[0])["values"]
        mov_id, _, tipo, monto_str, metodo, desc = vals[:6]
        if messagebox.askyesno(
            "Anular Movimiento",
            f"¿Seguro que querés anular el movimiento #{mov_id}?\n\n"
            f"Tipo: {tipo} | Monto: {monto_str} | Método: {metodo}\n"
            f"Descripción: {desc}\n\n"
            "El movimiento dejará de sumar/restar en el saldo actual y quedará marcado como anulado en el cierre.",
        ):
            ok, msg = anular_movimiento_caja(mov_id)
            if ok:
                self.actualizar_vista_caja()
                self.actualizar_estadisticas()
            else:
                messagebox.showerror("No se pudo anular", msg)

    def accion_cerrar_caja(self):
        turno = obtener_turno_abierto()
        if not turno:
            messagebox.showinfo("Sin turno abierto", "No hay ninguna caja abierta para cerrar.")
            return

        resumen_txt = (
            f"Turno #{turno['id']} (Abierto: {turno['fecha_apertura']})\n\n"
            f"• Fondo Inicial:  ${turno['fondo_inicial']:,.2f}\n"
            f"• Total Ingresos: ${turno['ingresos']:,.2f}\n"
            f"• Total Egresos:  ${turno['egresos']:,.2f}\n"
            f"• Saldo Final:    ${turno['saldo_total']:,.2f}\n\n"
            "¿Confirmás el cierre de la caja actual?"
        )
        if not messagebox.askyesno("Confirmar Cierre de Caja", resumen_txt):
            return

        cierre = cerrar_caja_actual()
        self.actualizar_vista_caja()
        self.actualizar_estadisticas()
        messagebox.showinfo(
            "Caja Cerrada",
            f"Cierre #{cierre['id']} guardado con éxito.\nSaldo Final: ${cierre['saldo_final']:,.2f}",
        )

    def accion_ver_detalle_cierre(self, event=None):
        sel = self.tabla_cierres.selection()
        if not sel:
            return
        turno_id = self.tabla_cierres.item(sel[0])["values"][0]
        detalle = obtener_detalle_cierre(turno_id)
        if not detalle:
            return

        vent = ctk.CTkToplevel(self)
        vent.title(f"Detalle de Cierre de Caja #{detalle['id']}")
        vent.geometry("920x560")
        vent.minsize(780, 460)
        vent.transient(self)
        vent.grab_set()
        self._aplicar_icono(vent)

        header = ctk.CTkFrame(vent, fg_color="transparent")
        header.pack(fill="x", padx=20, pady=(16, 6))

        info_lbl = ctk.CTkLabel(
            header,
            text=f"Cierre #{detalle['id']}  |  Apertura: {detalle['fecha_apertura']}  |  Cierre: {detalle['fecha_cierre']}",
            font=ctk.CTkFont(size=14, weight="bold"),
        )
        info_lbl.pack(side="left")

        def exportar_cierre():
            f_str = datetime.now().strftime("%Y%m%d_%H%M")
            ruta = filedialog.asksaveasfilename(
                parent=vent,
                defaultextension=".pdf",
                initialfile=f"cierre_caja_{detalle['id']}_{f_str}.pdf",
                filetypes=[("Archivo PDF", "*.pdf")],
            )
            if ruta:
                generar_pdf_cierre_caja(detalle, ruta)
                messagebox.showinfo("Exportado", f"Detalle de cierre exportado en:\n{ruta}", parent=vent)

        ctk.CTkButton(
            header,
            text="Exportar PDF",
            fg_color="#28a745",
            hover_color="#218838",
            width=120,
            command=exportar_cierre,
        ).pack(side="right")

        cards = ctk.CTkFrame(vent, fg_color="transparent")
        cards.pack(fill="x", padx=20, pady=6)
        cards.grid_columnconfigure((0, 1, 2, 3), weight=1, uniform="dc")
        for idx, (titulo, val, bg, fg) in enumerate([
            ("Fondo Inicial", detalle["fondo_inicial"], "#E2E6EA", "#212529"),
            ("Total Ingresos", detalle["total_ingresos"], "#D4EDDA", "#155724"),
            ("Total Egresos", detalle["total_egresos"], "#F8D7DA", "#721C24"),
            ("Saldo Final", detalle["saldo_final"], "#CCE5FF", "#004085"),
        ]):
            card = ctk.CTkFrame(cards, fg_color=bg, corner_radius=8, height=62)
            card.grid(row=0, column=idx, padx=4, sticky="ew")
            card.grid_propagate(False)
            ctk.CTkLabel(card, text=titulo, font=ctk.CTkFont(size=11, weight="bold"), text_color=fg).pack(pady=(8, 0))
            ctk.CTkLabel(card, text=f"${val:,.2f}", font=ctk.CTkFont(size=15, weight="bold"), text_color=fg).pack()

        # Desglose por método
        desglose_txt = "  |  ".join(
            f"{m}: ${v:,.2f}" for m, v in detalle["ingresos_por_metodo"].items()
        )
        ctk.CTkLabel(
            vent,
            text=f"Ingresos por método: {desglose_txt}",
            font=ctk.CTkFont(size=12),
            wraplength=860,
        ).pack(fill="x", padx=20, pady=(4, 8))

        frame_t = ctk.CTkFrame(vent, fg_color="transparent")
        frame_t.pack(fill="both", expand=True, padx=20, pady=(0, 16))

        cols = ("id", "fecha", "tipo", "monto", "metodo", "descripcion")
        tree = ttk.Treeview(frame_t, columns=cols, show="headings")
        tree.tag_configure("ingreso", foreground="#1B7A2C")
        tree.tag_configure("egreso", foreground="#C82333")
        tree.tag_configure("anulado", foreground="gray")

        for c, t, w, a in [
            ("id", "ID", 50, "center"),
            ("fecha", "Fecha/Hora", 135, "center"),
            ("tipo", "Tipo", 85, "center"),
            ("monto", "Monto", 110, "e"),
            ("metodo", "Metodo", 140, "center"),
            ("descripcion", "Descripcion", 340, "w"),
        ]:
            tree.heading(c, text=t)
            tree.column(c, width=w, anchor=a)

        sb = ttk.Scrollbar(frame_t, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=sb.set)
        tree.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")

        for m in detalle["movimientos"]:
            desc = f"[ANULADO] {m['descripcion']}" if m["anulado"] else m["descripcion"]
            tag = "anulado" if m["anulado"] else ("ingreso" if m["tipo"] == "INGRESO" else "egreso")
            tree.insert(
                "",
                "end",
                values=(m["id"], m["fecha"], m["tipo"], f"${m['monto']:,.2f}", m["metodo"], desc),
                tags=(tag,),
            )

    # ==========================================================================
    # ALERTAS DE VENCIMIENTO DE PROVEEDORES
    # ==========================================================================
    def actualizar_boton_alertas(self, alertas=None):
        if not hasattr(self, "btn_alertas"):
            return
        if alertas is None:
            alertas = obtener_alertas_vencimiento()
        cant = len(alertas)
        if cant > 0:
            self.btn_alertas.configure(text=f"🔔 Alertas ({cant})", fg_color="#dc3545", hover_color="#c82333")
        else:
            self.btn_alertas.configure(text="🔔 Alertas (0)", fg_color="gray", hover_color="#5a6268")

    def mostrar_alertas_vencimiento(self, es_inicio=False):
        alertas = obtener_alertas_vencimiento()
        self.actualizar_boton_alertas(alertas)

        if not alertas:
            if not es_inicio:
                messagebox.showinfo("Alertas de Vencimientos", "No hay facturas vencidas ni próximas a vencer.")
            return

        if self.vent_alertas is not None and self.vent_alertas.winfo_exists():
            self.vent_alertas.lift()
            self.vent_alertas.focus()
            if hasattr(self, "_recargar_ventana_alertas"):
                self._recargar_ventana_alertas()
            return

        vent = ctk.CTkToplevel(self)
        self.vent_alertas = vent
        vent.title("Alertas de Vencimientos")
        vent.geometry("880x520")
        vent.minsize(780, 450)
        vent.transient(self)
        vent.grab_set()
        self._aplicar_icono(vent)

        header = ctk.CTkFrame(vent, fg_color="transparent")
        header.pack(fill="x", padx=20, pady=(16, 8))
        ctk.CTkLabel(
            header,
            text="⚠️ Alertas de Facturas Vencidas y Próximas a Vencer",
            font=ctk.CTkFont(size=17, weight="bold"),
        ).pack(anchor="w")
        ctk.CTkLabel(
            header,
            text="Ordenadas por prioridad. Se muestran únicamente facturas con saldo pendiente de pago.",
            font=ctk.CTkFont(size=12),
            text_color="gray45",
        ).pack(anchor="w", pady=(2, 0))

        cards_frame = ctk.CTkFrame(vent, fg_color="transparent")
        cards_frame.pack(fill="x", padx=20, pady=6)
        cards_frame.grid_columnconfigure((0, 1, 2), weight=1)

        def crear_tarjeta(col_idx, titulo, bg_color, fg_color):
            card = ctk.CTkFrame(cards_frame, fg_color=bg_color, corner_radius=8, height=74)
            card.grid(row=0, column=col_idx, padx=5, sticky="ew")
            card.grid_propagate(False)
            ctk.CTkLabel(card, text=titulo, font=ctk.CTkFont(size=11, weight="bold"), text_color=fg_color).pack(pady=(8, 0))
            lbl_val = ctk.CTkLabel(card, text="$0.00", font=ctk.CTkFont(size=16, weight="bold"), text_color=fg_color)
            lbl_val.pack()
            lbl_sub = ctk.CTkLabel(card, text="0 facturas", font=ctk.CTkFont(size=10), text_color=fg_color)
            lbl_sub.pack(pady=(0, 6))
            return lbl_val, lbl_sub

        lbl_venc_val, lbl_venc_sub = crear_tarjeta(0, "TOTAL VENCIDO", "#f8d7da", "#721c24")
        lbl_hoy_val, lbl_hoy_sub = crear_tarjeta(1, "VENCE HOY", "#fff3cd", "#856404")
        lbl_prox_val, lbl_prox_sub = crear_tarjeta(2, "PRÓXIMOS 1-2 DÍAS", "#d1ecf1", "#0c5460")

        table_frame = ctk.CTkFrame(vent)
        table_frame.pack(fill="both", expand=True, padx=20, pady=(8, 6))

        cols = ("idx", "estado", "proveedor", "factura", "vencimiento", "monto")
        tree_alertas = ttk.Treeview(
            table_frame,
            columns=cols,
            show="headings",
            displaycolumns=("estado", "proveedor", "factura", "vencimiento", "monto"),
        )
        tree_alertas.tag_configure("vencida", foreground="#c82333", font=("Helvetica", 10, "bold"))
        tree_alertas.tag_configure("hoy", foreground="#d35400", font=("Helvetica", 10, "bold"))
        tree_alertas.tag_configure("proxima", foreground="#1f2d3d", font=("Helvetica", 10))

        tree_alertas.heading("estado", text="Estado")
        tree_alertas.heading("proveedor", text="Proveedor")
        tree_alertas.heading("factura", text="Nro. Factura")
        tree_alertas.heading("vencimiento", text="Vencimiento")
        tree_alertas.heading("monto", text="Monto Pendiente")

        tree_alertas.column("estado", width=185, anchor="center")
        tree_alertas.column("proveedor", width=215, anchor="w")
        tree_alertas.column("factura", width=175, anchor="center")
        tree_alertas.column("vencimiento", width=105, anchor="center")
        tree_alertas.column("monto", width=130, anchor="e")

        scrollbar = ttk.Scrollbar(table_frame, orient="vertical", command=tree_alertas.yview)
        tree_alertas.configure(yscrollcommand=scrollbar.set)
        tree_alertas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        alertas_actuales = []

        def recargar_datos_modal():
            nonlocal alertas_actuales
            alertas_actuales = obtener_alertas_vencimiento()
            self.actualizar_boton_alertas(alertas_actuales)

            for item in tree_alertas.get_children():
                tree_alertas.delete(item)

            sum_v = sum_h = sum_p = 0.0
            cnt_v = cnt_h = cnt_p = 0
            for idx, al in enumerate(alertas_actuales):
                if al["prioridad"] == "vencida":
                    sum_v += al["monto"]
                    cnt_v += 1
                elif al["prioridad"] == "hoy":
                    sum_h += al["monto"]
                    cnt_h += 1
                else:
                    sum_p += al["monto"]
                    cnt_p += 1
                tree_alertas.insert(
                    "",
                    "end",
                    values=(
                        idx,
                        al["estado_texto"],
                        al["proveedor"],
                        self._formatear_factura_corta(al["factura"]),
                        al["vencimiento"],
                        f"${al['monto']:,.2f}",
                    ),
                    tags=(al["prioridad"],),
                )

            lbl_venc_val.configure(text=f"${sum_v:,.2f}")
            lbl_venc_sub.configure(text=f"{cnt_v} {'factura' if cnt_v == 1 else 'facturas'}")
            lbl_hoy_val.configure(text=f"${sum_h:,.2f}")
            lbl_hoy_sub.configure(text=f"{cnt_h} {'factura' if cnt_h == 1 else 'facturas'}")
            lbl_prox_val.configure(text=f"${sum_p:,.2f}")
            lbl_prox_sub.configure(text=f"{cnt_p} {'factura' if cnt_p == 1 else 'facturas'}")

        self._recargar_ventana_alertas = recargar_datos_modal

        def obtener_alerta_seleccionada():
            sel = tree_alertas.selection()
            if not sel:
                return None
            idx = int(tree_alertas.item(sel[0])["values"][0])
            return alertas_actuales[idx] if 0 <= idx < len(alertas_actuales) else None

        def tras_accion_secundaria():
            if vent.winfo_exists():
                recargar_datos_modal()
                if not alertas_actuales:
                    vent.destroy()
                    messagebox.showinfo("Al día", "¡No quedan facturas vencidas ni próximas a vencer!")

        def pagar_desde_alerta():
            al = obtener_alerta_seleccionada()
            if not al:
                messagebox.showwarning("Atención", "Seleccioná una factura de la lista para registrar un pago.", parent=vent)
                return
            self.accion_pagar(
                prov_id=al["prov_id"],
                prov_nombre=al["proveedor"],
                monto_sugerido=al["monto"],
                parent_win=vent,
                on_success=tras_accion_secundaria,
            )

        def ver_cuenta_desde_alerta(event=None):
            al = obtener_alerta_seleccionada()
            if not al:
                if event is None:
                    messagebox.showwarning("Atención", "Seleccioná una factura para ver la cuenta del proveedor.", parent=vent)
                return
            self._abrir_ventana_historial(
                prov_id=al["prov_id"],
                prov_nombre=al["proveedor"],
                saldo_actual=f"${al['saldo_proveedor']:,.2f}",
                parent_win=vent,
                on_change=tras_accion_secundaria,
            )

        tree_alertas.bind("<Double-1>", ver_cuenta_desde_alerta)

        footer = ctk.CTkFrame(vent, fg_color="transparent")
        footer.pack(fill="x", padx=20, pady=(4, 16))
        ctk.CTkButton(footer, text="Registrar Pago", fg_color="#28a745", hover_color="#218838", width=140, command=pagar_desde_alerta).pack(side="left", padx=(0, 8))
        ctk.CTkButton(footer, text="Ver Cuenta / Historial", fg_color="#6f42c1", hover_color="#59359a", width=160, command=ver_cuenta_desde_alerta).pack(side="left", padx=4)
        ctk.CTkButton(footer, text="Cerrar", fg_color="gray", hover_color="#5a6268", width=110, command=vent.destroy).pack(side="right")

        recargar_datos_modal()

    # ==========================================================================
    # PESTAÑA 2: PROVEEDORES
    # ==========================================================================
    def construir_tab_proveedores(self):
        frame_superior = ctk.CTkFrame(self.tab_proveedores)
        frame_superior.pack(fill='x', padx=10, pady=10)

        frame_botones = ctk.CTkFrame(frame_superior, fg_color="transparent")
        frame_botones.pack(side='left', anchor='n', pady=10, padx=(5, 0))

        fila_btn_prov = ctk.CTkFrame(frame_botones, fg_color="transparent")
        fila_btn_prov.pack(anchor='w', pady=(4, 8))
        ctk.CTkButton(fila_btn_prov, text="Nuevo", command=self.accion_nuevo_proveedor, width=95).pack(side='left', padx=4)
        ctk.CTkButton(fila_btn_prov, text="Modificar", command=self.accion_modificar_proveedor, fg_color="gray", hover_color="#5a6268", width=95).pack(side='left', padx=4)
        ctk.CTkButton(fila_btn_prov, text="Eliminar", command=self.accion_eliminar_proveedor, fg_color="#dc3545", hover_color="#c82333", width=95).pack(side='left', padx=4)

        fila_btn_cta = ctk.CTkFrame(frame_botones, fg_color="transparent")
        fila_btn_cta.pack(anchor='w')
        ctk.CTkButton(fila_btn_cta, text="Recibir Pedido", command=self.accion_cargar_pedido, fg_color="#17a2b8", hover_color="#138496", width=110).pack(side='left', padx=4)
        ctk.CTkButton(fila_btn_cta, text="Registrar Pago", command=self.accion_pagar, fg_color="#1E88E5", hover_color="#1565C0", width=110).pack(side='left', padx=4)
        ctk.CTkButton(fila_btn_cta, text="Historial / Pagos", command=lambda: self.accion_ver_historial_proveedor(None), fg_color="#6f42c1", hover_color="#59359a", width=115).pack(side='left', padx=4)

        frame_vencimientos = ctk.CTkFrame(frame_superior, fg_color="transparent")
        frame_vencimientos.pack(side='left', fill='both', expand=True, padx=(20, 10))
        ctk.CTkLabel(frame_vencimientos, text="Vencimientos (Clic en dia rojo)", font=ctk.CTkFont(size=12, weight="bold")).pack(anchor='w')

        frame_cal_content = ctk.CTkFrame(frame_vencimientos, fg_color="transparent")
        frame_cal_content.pack(fill='both', expand=True, pady=2)

        self.cal_venc = Calendar(frame_cal_content, selectmode="day", showweeknumbers=False, font="Arial 9", cursor="hand2")
        self.cal_venc.pack(side='left', padx=(0, 10))

        self.caja_detalle_venc = ctk.CTkTextbox(frame_cal_content, height=165, text_color="#721c24", fg_color="#f8d7da", font=ctk.CTkFont(size=12, weight="bold"))
        self.caja_detalle_venc.pack(side='left', fill='both', expand=True)
        self.caja_detalle_venc.insert("0.0", "Selecciona un dia rojo para ver los detalles...")
        self.caja_detalle_venc.configure(state="disabled")

        self.cal_venc.bind("<<CalendarSelected>>", self.mostrar_detalle_fecha)

        frame_tabla = ctk.CTkFrame(self.tab_proveedores)
        frame_tabla.pack(fill='both', expand=True, padx=10, pady=(4, 10))

        frame_busqueda = ctk.CTkFrame(frame_tabla, fg_color="transparent")
        frame_busqueda.pack(fill='x', padx=10, pady=6)

        ctk.CTkLabel(frame_busqueda, text="Buscar Proveedor:", font=ctk.CTkFont(weight="bold")).pack(side='left', padx=(0, 10))
        self.entry_buscar_prov = ctk.CTkEntry(frame_busqueda, placeholder_text="Escribe nombre...", width=280)
        self.entry_buscar_prov.pack(side='left', padx=5)
        self.entry_buscar_prov.bind("<KeyRelease>", lambda e: self.actualizar_tabla_proveedores())

        ctk.CTkButton(
            frame_busqueda,
            text="Limpiar",
            width=80,
            fg_color="gray",
            command=lambda: (self.entry_buscar_prov.delete(0, 'end'), self.actualizar_tabla_proveedores()),
        ).pack(side='left', padx=8)

        self.btn_alertas = ctk.CTkButton(
            frame_busqueda,
            text="🔔 Alertas (0)",
            width=125,
            fg_color="#dc3545",
            hover_color="#c82333",
            command=lambda: self.mostrar_alertas_vencimiento(es_inicio=False),
        )
        self.btn_alertas.pack(side='right', padx=(10, 0))

        ctk.CTkLabel(
            frame_busqueda,
            text="💡 Doble clic en un proveedor para ver o modificar sus pedidos y pagos",
            text_color="gray40",
            font=ctk.CTkFont(size=11),
        ).pack(side='right', padx=5)

        frame_tree = ctk.CTkFrame(frame_tabla, fg_color="transparent")
        frame_tree.pack(fill="both", expand=True, padx=10, pady=(0, 10))

        self.tabla_prov = ttk.Treeview(frame_tree, columns=("id", "nombre", "saldo"), show='headings')
        self.tabla_prov.tag_configure("cero", foreground="gray")
        self.tabla_prov.tag_configure("deuda", foreground="black")
        self.tabla_prov.tag_configure("alerta", foreground="#d90000", font=("Helvetica", 10, "bold"))

        self.tabla_prov.heading("id", text="ID")
        self.tabla_prov.heading("nombre", text="Proveedor")
        self.tabla_prov.heading("saldo", text="Deuda Pendiente ($)")

        self.tabla_prov.column("id", width=60, anchor='center')
        self.tabla_prov.column("nombre", width=500, anchor='w')
        self.tabla_prov.column("saldo", width=200, anchor='e')

        sb_prov = ttk.Scrollbar(frame_tree, orient="vertical", command=self.tabla_prov.yview)
        self.tabla_prov.configure(yscrollcommand=sb_prov.set)
        self.tabla_prov.bind("<Double-1>", self.accion_ver_historial_proveedor)
        self.tabla_prov.pack(side="left", fill='both', expand=True)
        sb_prov.pack(side="right", fill="y")

    def actualizar_calendario(self):
        self.cal_venc.calevent_remove('all')
        vencimientos = obtener_vencimientos_calendario()
        for fecha_obj, facturas_list in vencimientos.items():
            texto_tooltip = "\n".join(facturas_list)
            self.cal_venc.calevent_create(fecha_obj, texto_tooltip, "alerta_venc")
        self.cal_venc.tag_config("alerta_venc", background="#dc3545", foreground="white")

    def mostrar_detalle_fecha(self, event):
        fecha_sel = self.cal_venc.selection_get()
        ev_ids = self.cal_venc.get_calevents(date=fecha_sel)
        self.caja_detalle_venc.configure(state="normal")
        self.caja_detalle_venc.delete("0.0", "end")
        if ev_ids:
            textos = [self.cal_venc.calevent_cget(ev_id, 'text') for ev_id in ev_ids]
            self.caja_detalle_venc.insert("0.0", "\n".join(textos))
        else:
            self.caja_detalle_venc.insert("0.0", "Sin vencimientos este dia.")
        self.caja_detalle_venc.configure(state="disabled")

    def actualizar_tabla_proveedores(self):
        busq = self.entry_buscar_prov.get().strip() if hasattr(self, 'entry_buscar_prov') else ""
        for fila in self.tabla_prov.get_children():
            self.tabla_prov.delete(fila)
        for p in obtener_proveedores(busq):
            tag = "cero"
            if p['saldo'] > 0:
                tag = "alerta" if p['saldo'] > 50000 else "deuda"
            self.tabla_prov.insert("", "end", values=(p['id'], p['nombre'], f"${p['saldo']:.2f}"), tags=(tag,))
        self.actualizar_boton_alertas()

    def accion_nuevo_proveedor(self):
        self._abrir_dialogo_proveedor(es_nuevo=True)

    def accion_modificar_proveedor(self):
        seleccion = self.tabla_prov.selection()
        if not seleccion:
            messagebox.showwarning("Atencion", "Selecciona un proveedor de la lista para modificar.")
            return
        prov_id = self.tabla_prov.item(seleccion[0])['values'][0]
        self._abrir_dialogo_proveedor(es_nuevo=False, prov_id=prov_id)

    def accion_eliminar_proveedor(self):
        seleccion = self.tabla_prov.selection()
        if not seleccion:
            messagebox.showwarning("Atencion", "Selecciona un proveedor de la lista para eliminar.")
            return
        prov_id, prov_nombre, saldo_str = self.tabla_prov.item(seleccion[0])['values'][:3]
        mensaje = (
            f"¿Estas seguro que deseas eliminar al proveedor '{prov_nombre}'?\n\n"
            f"Deuda registrada: {saldo_str}\n"
            f"Esta accion tambien eliminara todo su historial de pedidos y pagos y no se puede deshacer."
        )
        if messagebox.askyesno("Confirmar Eliminacion", mensaje):
            eliminar_proveedor(prov_id)
            self.actualizar_tabla_proveedores()
            self.actualizar_calendario()
            self.actualizar_estadisticas()
            messagebox.showinfo("Eliminado", f"El proveedor '{prov_nombre}' ha sido eliminado.")

    def _abrir_dialogo_proveedor(self, es_nuevo=True, prov_id=None):
        vent = ctk.CTkToplevel(self)
        vent.title("Nuevo Proveedor" if es_nuevo else "Modificar Proveedor")
        vent.geometry("350x180")
        vent.transient(self)
        vent.grab_set()
        self._aplicar_icono(vent)

        ctk.CTkLabel(vent, text="Nombre del Proveedor:").pack(pady=(20, 5))
        ent_nombre = ctk.CTkEntry(vent, width=250)
        ent_nombre.pack()
        if not es_nuevo and prov_id:
            prov = obtener_proveedor(prov_id)
            if prov:
                ent_nombre.insert(0, prov['nombre'])

        def guardar():
            nombre = ent_nombre.get().strip()
            if not nombre:
                self.marcar_error(ent_nombre)
                return
            if es_nuevo:
                agregar_proveedor(nombre)
            else:
                modificar_proveedor(prov_id, nombre)
            self.actualizar_tabla_proveedores()
            self.actualizar_estadisticas()
            vent.destroy()

        ctk.CTkButton(vent, text="Guardar", command=guardar).pack(pady=20)

    def accion_cargar_pedido(self):
        seleccion = self.tabla_prov.selection()
        if not seleccion:
            messagebox.showwarning("Atencion", "Selecciona un proveedor de la lista.")
            return
        prov_id, prov_nombre = self.tabla_prov.item(seleccion[0])['values'][:2]
        vent = ctk.CTkToplevel(self)
        vent.title(f"Recibir Pedido - {prov_nombre}")
        vent.geometry("400x480")
        vent.transient(self)
        vent.grab_set()
        self._aplicar_icono(vent)

        def crear_campo(texto, placeholder=""):
            ctk.CTkLabel(vent, text=texto).pack(pady=(10, 2))
            ent = ctk.CTkEntry(vent, width=300, placeholder_text=placeholder)
            ent.pack()
            return ent

        ent_monto = crear_campo("Monto de la Deuda ($) *:")
        ent_fact = crear_campo("Nro. Factura (Opcional):")
        ent_remito = crear_campo("Nro. Remito (Opcional):")
        ent_venc = crear_campo("Fecha Vencimiento (Si dejas en blanco = 30 dias auto):", "Ej: 15/11/2026")
        ent_desc = crear_campo("Descripcion general:")

        def guardar():
            try:
                monto_str = ent_monto.get().replace(',', '.').strip()
                if not monto_str:
                    raise ValueError
                monto = float(monto_str)
                fecha_v = ent_venc.get().strip()
                if fecha_v:
                    try:
                        datetime.strptime(fecha_v, "%d/%m/%Y")
                    except ValueError:
                        messagebox.showerror("Error de Formato", "La fecha de vencimiento debe tener el formato DD/MM/AAAA.", parent=vent)
                        self.marcar_error(ent_venc)
                        return
                else:
                    fecha_v = (datetime.now() + timedelta(days=30)).strftime("%d/%m/%Y")
                registrar_pedido_proveedor(prov_id, monto, ent_desc.get(), ent_fact.get(), ent_remito.get(), fecha_v)
                self.actualizar_tabla_proveedores()
                self.actualizar_calendario()
                self.actualizar_estadisticas()
                vent.destroy()
            except ValueError:
                self.marcar_error(ent_monto)

        ctk.CTkButton(vent, text="Guardar Pedido", command=guardar).pack(pady=25)

    def accion_pagar(self, prov_id=None, prov_nombre=None, monto_sugerido=None, parent_win=None, on_success=None):
        if prov_id is None:
            seleccion = self.tabla_prov.selection()
            if not seleccion:
                messagebox.showwarning("Atencion", "Selecciona un proveedor de la lista.")
                return
            prov_id, prov_nombre = self.tabla_prov.item(seleccion[0])['values'][:2]

        master_win = parent_win if (parent_win is not None and parent_win.winfo_exists()) else self
        vent = ctk.CTkToplevel(master_win)
        vent.title(f"Pagar a {prov_nombre}")
        vent.geometry("380x360")
        vent.transient(master_win)
        vent.grab_set()
        self._aplicar_icono(vent)

        def cerrar_dialogo():
            vent.destroy()
            if parent_win is not None and parent_win.winfo_exists():
                parent_win.grab_set()

        vent.protocol("WM_DELETE_WINDOW", cerrar_dialogo)

        ctk.CTkLabel(vent, text="Monto a Pagar ($):").pack(pady=(16, 4))
        ent_monto = ctk.CTkEntry(vent, width=250)
        if monto_sugerido is not None:
            ent_monto.insert(0, f"{float(monto_sugerido):.2f}")
        ent_monto.pack()

        ctk.CTkLabel(vent, text="Medio de pago (Transferencia / QR):").pack(pady=(12, 4))
        metodos_disponibles = [m.value for m in MetodoPagoProveedor]
        combo_metodo = ctk.CTkComboBox(vent, values=metodos_disponibles, width=250, state="readonly")
        combo_metodo.set(metodos_disponibles[0])
        combo_metodo.pack()

        ctk.CTkLabel(vent, text="Observacion (Opcional):").pack(pady=(12, 4))
        ent_desc = ctk.CTkEntry(vent, width=250, placeholder_text="Pago en cuenta")
        ent_desc.pack()

        turno_abierto = obtener_turno_abierto()
        var_en_caja = tk.BooleanVar(value=False)
        chk_caja = ctk.CTkCheckBox(
            vent,
            text="Registrar también como egreso en la caja abierta",
            variable=var_en_caja,
            font=ctk.CTkFont(size=12),
            state="normal" if turno_abierto else "disabled",
        )
        chk_caja.pack(pady=(14, 2))
        if not turno_abierto:
            ctk.CTkLabel(
                vent,
                text="(No hay caja abierta en este momento)",
                font=ctk.CTkFont(size=10),
                text_color="gray50",
            ).pack()

        def procesar():
            try:
                monto = float(ent_monto.get().replace(',', '.').strip())
                if monto <= 0:
                    raise ValueError
                if monto > 10000:
                    conf = messagebox.askyesno(
                        "Confirmar Pago",
                        f"¿Es seguro registrar un pago por ${monto:,.2f} a {prov_nombre}?",
                        parent=vent,
                    )
                    if not conf:
                        return
                metodo_enum = next(m for m in MetodoPagoProveedor if m.value == combo_metodo.get())
                desc_pago = ent_desc.get().strip() or "Pago en cuenta"
                pagar_deuda_proveedor(
                    prov_id,
                    monto,
                    metodo_enum,
                    desc_pago,
                    registrar_en_caja=bool(var_en_caja.get() and turno_abierto),
                )
                self.refrescar_todo()
                cerrar_dialogo()
                if on_success:
                    on_success()
            except ValueError:
                self.marcar_error(ent_monto)

        ctk.CTkButton(vent, text="Procesar Pago", fg_color="#28a745", hover_color="#218838", command=procesar).pack(pady=18)

    def accion_ver_historial_proveedor(self, event):
        seleccion = self.tabla_prov.selection()
        if not seleccion:
            if event is None:
                messagebox.showwarning("Atencion", "Selecciona un proveedor de la lista para ver su cuenta.")
            return
        item = self.tabla_prov.item(seleccion[0])['values']
        self._abrir_ventana_historial(item[0], item[1], item[2])

    def _abrir_ventana_historial(self, prov_id, prov_nombre, saldo_actual, parent_win=None, on_change=None):
        master_win = parent_win if (parent_win is not None and parent_win.winfo_exists()) else self
        vent = ctk.CTkToplevel(master_win)
        vent.title(f"Historial - {prov_nombre}")
        vent.geometry("1100x480")
        vent.transient(master_win)
        if parent_win is not None:
            vent.grab_set()
        self._aplicar_icono(vent)

        def cerrar_historial():
            vent.destroy()
            if parent_win is not None and parent_win.winfo_exists():
                parent_win.grab_set()

        vent.protocol("WM_DELETE_WINDOW", cerrar_historial)

        frame_top_hist = ctk.CTkFrame(vent, fg_color="transparent")
        frame_top_hist.pack(fill='x', padx=20, pady=(20, 0))

        lbl_titulo = ctk.CTkLabel(frame_top_hist, text=f"Deuda Actual: {saldo_actual}", font=ctk.CTkFont(size=16, weight="bold"))
        lbl_titulo.pack(side='left')

        def exportar():
            hist = obtener_historial_proveedor(prov_id)
            if not hist:
                return
            f_str = datetime.now().strftime("%Y%m%d_%H%M")
            n_pdf = f"resumen_cuenta_{prov_nombre.replace(' ', '_')}_{f_str}.pdf"
            ruta = filedialog.asksaveasfilename(
                parent=vent,
                defaultextension=".pdf",
                initialfile=n_pdf,
                filetypes=[("Archivo PDF", "*.pdf")],
            )
            if ruta:
                generar_pdf_proveedor(prov_nombre, lbl_titulo.cget("text").replace("Deuda Actual: ", ""), hist, ruta)
                messagebox.showinfo("Exportado", f"Resumen generado exitosamente:\n{ruta}", parent=vent)

        ctk.CTkButton(frame_top_hist, text="Exportar a PDF", fg_color="#28a745", hover_color="#218838", command=exportar).pack(side='right')

        def abrir_edicion_pedido():
            sel = tree.selection()
            if not sel:
                messagebox.showwarning("Atencion", "Selecciona un pedido de la lista para modificar.", parent=vent)
                return
            item_vals = tree.item(sel[0])['values']
            m_id, _, m_tipo, m_monto_str, m_fact, m_remito, m_venc, m_desc = item_vals[:8]
            if m_tipo != 'PEDIDO':
                messagebox.showerror("Error", "Seleccionaste un PAGO. Usa el boton 'Modificar Pago' para editarlo.", parent=vent)
                return

            monto_limpio = str(m_monto_str).replace('$', '').replace(',', '').strip()
            v_ed = ctk.CTkToplevel(vent)
            v_ed.title(f"Modificar Pedido - {prov_nombre}")
            v_ed.geometry("400x520")
            v_ed.transient(vent)
            v_ed.grab_set()

            def cerrar_ed():
                v_ed.destroy()
                if parent_win is not None and vent.winfo_exists():
                    vent.grab_set()

            v_ed.protocol("WM_DELETE_WINDOW", cerrar_ed)

            def crear_campo(texto, valor):
                ctk.CTkLabel(v_ed, text=texto).pack(pady=(10, 2))
                e = ctk.CTkEntry(v_ed, width=300)
                e.insert(0, valor if valor != "-" else "")
                e.pack()
                return e

            e_monto = crear_campo("Monto de la Deuda ($) *:", monto_limpio)
            e_fact = crear_campo("Nro. Factura:", m_fact)
            e_remito = crear_campo("Nro. Remito:", m_remito)
            e_venc = crear_campo("Fecha Vencimiento (DD/MM/AAAA):", m_venc)
            e_desc = crear_campo("Descripcion:", m_desc)

            def guardar():
                try:
                    nmonto = float(e_monto.get().replace(',', '.').strip())
                    fvenc = e_venc.get().strip()
                    if fvenc:
                        datetime.strptime(fvenc, "%d/%m/%Y")
                    if messagebox.askyesno(
                        "Confirmar Cambios",
                        "¿Estas seguro de guardar los cambios?\n\nEsto recalculara todo el historial del proveedor.",
                        parent=v_ed,
                    ):
                        modificar_pedido_proveedor(m_id, nmonto, e_desc.get(), e_fact.get(), e_remito.get(), fvenc)
                        cargar_arbol()
                        self.refrescar_todo()
                        if on_change:
                            on_change()
                        p_act = obtener_proveedor(prov_id)
                        lbl_titulo.configure(text=f"Deuda Actual: ${p_act['saldo']:,.2f}")
                        cerrar_ed()
                        messagebox.showinfo("Exito", "Pedido modificado correctamente.", parent=vent)
                except ValueError:
                    messagebox.showerror("Error", "Monto o Fecha invalida. Revisa los formatos.", parent=v_ed)

            ctk.CTkButton(v_ed, text="Guardar Cambios", fg_color="#ffc107", text_color="black", hover_color="#e0a800", command=guardar).pack(pady=25)

        def abrir_edicion_pago():
            sel = tree.selection()
            if not sel:
                messagebox.showwarning("Atencion", "Selecciona un pago de la lista para modificar.", parent=vent)
                return
            item_vals = tree.item(sel[0])['values']
            m_id, m_fecha, m_tipo, m_monto_str, _, _, _, m_desc = item_vals[:8]
            if m_tipo != 'PAGO':
                messagebox.showerror("Error", "Seleccionaste un PEDIDO. Usa el boton 'Modificar Pedido' para editarlo.", parent=vent)
                return

            monto_limpio = str(m_monto_str).replace('-', '').replace('$', '').replace(',', '').strip()
            desc_str = str(m_desc).strip()
            metodo_actual = MetodoPagoProveedor.QR.value if "(QR)" in desc_str else MetodoPagoProveedor.TRANSFERENCIA.value
            desc_base = re.sub(r"\s*\((Transferencia|QR|Efectivo|Tarjeta de Débito|Tarjeta de Crédito)\)\s*$", "", desc_str).strip() or "Pago en cuenta"

            v_pago = ctk.CTkToplevel(vent)
            v_pago.title(f"Modificar Pago - {prov_nombre}")
            v_pago.geometry("380x330")
            v_pago.transient(vent)
            v_pago.grab_set()

            def cerrar_ed_pago():
                v_pago.destroy()
                if parent_win is not None and vent.winfo_exists():
                    vent.grab_set()

            v_pago.protocol("WM_DELETE_WINDOW", cerrar_ed_pago)

            ctk.CTkLabel(v_pago, text=f"Fecha del pago: {m_fecha}", text_color="gray40").pack(pady=(15, 5))
            ctk.CTkLabel(v_pago, text="Monto Pagado ($) *:").pack(pady=(8, 2))
            e_monto = ctk.CTkEntry(v_pago, width=250)
            e_monto.insert(0, monto_limpio)
            e_monto.pack()

            ctk.CTkLabel(v_pago, text="Medio de Pago (Transferencia / QR):").pack(pady=(12, 2))
            metodos_disponibles = [m.value for m in MetodoPagoProveedor]
            combo_metodo = ctk.CTkComboBox(v_pago, values=metodos_disponibles, width=250, state="readonly")
            combo_metodo.set(metodo_actual)
            combo_metodo.pack()

            ctk.CTkLabel(v_pago, text="Descripcion:").pack(pady=(12, 2))
            e_desc = ctk.CTkEntry(v_pago, width=250)
            e_desc.insert(0, desc_base)
            e_desc.pack()

            def guardar_pago():
                try:
                    nmonto = float(e_monto.get().replace(',', '.').strip())
                    if nmonto <= 0:
                        raise ValueError
                    metodo_enum = next(m for m in MetodoPagoProveedor if m.value == combo_metodo.get())
                    ndesc = e_desc.get().strip() or "Pago en cuenta"
                    if messagebox.askyesno(
                        "Confirmar Cambios",
                        "¿Estas seguro de guardar los cambios en este pago?\n\nEsto recalculara todo el historial del proveedor.",
                        parent=v_pago,
                    ):
                        modificar_pago_proveedor(m_id, nmonto, metodo_enum, ndesc)
                        cargar_arbol()
                        self.refrescar_todo()
                        if on_change:
                            on_change()
                        p_act = obtener_proveedor(prov_id)
                        lbl_titulo.configure(text=f"Deuda Actual: ${p_act['saldo']:,.2f}")
                        cerrar_ed_pago()
                        messagebox.showinfo("Exito", "Pago modificado correctamente.", parent=vent)
                except ValueError:
                    messagebox.showerror("Error", "Ingresa un monto valido mayor a 0.", parent=v_pago)

            ctk.CTkButton(v_pago, text="Guardar Cambios", fg_color="#ffc107", text_color="black", hover_color="#e0a800", command=guardar_pago).pack(pady=22)

        ctk.CTkButton(frame_top_hist, text="Modificar Pago", fg_color="#ffc107", text_color="black", hover_color="#e0a800", command=abrir_edicion_pago).pack(side='right', padx=(0, 10))
        ctk.CTkButton(frame_top_hist, text="Modificar Pedido", fg_color="#17a2b8", hover_color="#138496", command=abrir_edicion_pedido).pack(side='right', padx=10)

        cols = ("id", "fecha", "tipo", "monto", "factura", "remito", "venc", "desc", "saldo_mom")
        tree = ttk.Treeview(vent, columns=cols, show='headings', displaycolumns=("fecha", "tipo", "monto", "factura", "remito", "venc", "desc", "saldo_mom"))
        tree.tag_configure("pago", foreground="#007a1a")
        tree.tag_configure("pedido", foreground="#d90000")

        for col, txt in zip(cols[1:], ["Fecha", "Tipo", "Monto", "Factura", "Remito", "Venc.", "Descripcion", "Saldo Final Dia"]):
            tree.heading(col, text=txt)
        tree.column("fecha", width=120, anchor='center')
        tree.column("tipo", width=80, anchor='center')
        tree.column("monto", width=100, anchor='e')
        tree.column("factura", width=90, anchor='center')
        tree.column("remito", width=90, anchor='center')
        tree.column("venc", width=90, anchor='center')
        tree.column("desc", width=250)
        tree.column("saldo_mom", width=110, anchor='e')
        tree.pack(fill='both', expand=True, padx=20, pady=20)

        def cargar_arbol():
            for fila in tree.get_children():
                tree.delete(fila)
            for h in obtener_historial_proveedor(prov_id):
                tag = "pago" if h['tipo'] == 'PAGO' else "pedido"
                m_str = f"- ${h['monto']:.2f}" if h['tipo'] == 'PAGO' else f"${h['monto']:.2f}"
                tree.insert(
                    "",
                    "end",
                    values=(h['id'], h['fecha'], h['tipo'], m_str, h['factura'], h['remito'], h['vencimiento'], h['descripcion'], f"${h['saldo_momento']:.2f}"),
                    tags=(tag,),
                )

        cargar_arbol()

    # ==========================================================================
    # PESTAÑA 3: ESTADÍSTICAS & RESUMEN
    # ==========================================================================
    def construir_tab_estadisticas(self):
        frame = ctk.CTkFrame(self.tab_estadisticas, fg_color="transparent")
        frame.pack(fill="both", expand=True, padx=24, pady=18)

        ctk.CTkLabel(
            frame,
            text="Resumen Financiero y Estadisticas",
            font=ctk.CTkFont(size=20, weight="bold"),
        ).pack(pady=(4, 22))

        cards = ctk.CTkFrame(frame, fg_color="transparent")
        cards.pack(fill="x", pady=(0, 26))
        cards.grid_columnconfigure((0, 1, 2), weight=1, uniform="stat")

        def crear_card(col_idx, titulo, bg, fg):
            card = ctk.CTkFrame(cards, fg_color=bg, corner_radius=12, height=118)
            card.grid(row=0, column=col_idx, padx=8, sticky="ew")
            card.pack_propagate(False)
            lbl_val = ctk.CTkLabel(card, text="$0.00", font=ctk.CTkFont(size=22, weight="bold"), text_color=fg)
            lbl_val.pack(pady=(28, 4))
            ctk.CTkLabel(card, text=titulo, font=ctk.CTkFont(size=12, weight="bold"), text_color=fg).pack()
            return lbl_val

        self.lbl_stat_deuda = crear_card(0, "Deuda Total con Proveedores", "#F8D7DA", "#721C24")
        self.lbl_stat_ingresos = crear_card(1, "Ingresos Totales Registrados", "#D4EDDA", "#155724")
        self.lbl_stat_egresos = crear_card(2, "Egresos / Gastos Totales", "#FFF3CD", "#856404")

        ctk.CTkLabel(
            frame,
            text="Ingresos Acumulados por Metodo de Pago",
            font=ctk.CTkFont(size=14, weight="bold"),
        ).pack(pady=(8, 12))

        self.txt_ingresos_metodo = ctk.CTkTextbox(
            frame,
            corner_radius=10,
            fg_color=("#FFFFFF", "#232629"),
            text_color=("#1F1F1F", "#F2F2F2"),
            font=ctk.CTkFont(size=13),
        )
        self.txt_ingresos_metodo.pack(fill="both", expand=True, padx=6, pady=(0, 14))
        self.txt_ingresos_metodo.configure(state="disabled")

        util_bar = ctk.CTkFrame(frame, fg_color="transparent")
        util_bar.pack(fill="x", padx=6, pady=(2, 2))

        ctk.CTkButton(
            util_bar,
            text="Actualizar Resumen",
            command=self.actualizar_estadisticas,
            width=155,
        ).pack(side="left", padx=(0, 10))

        ctk.CTkButton(
            util_bar,
            text="Respaldar Base de Datos",
            fg_color="#17a2b8",
            hover_color="#138496",
            command=self.accion_hacer_backup,
            width=175,
        ).pack(side="left")

        ctk.CTkLabel(util_bar, text="Modo de Interfaz:").pack(side="right", padx=(8, 6))
        self.combo_tema = ctk.CTkComboBox(
            util_bar,
            values=["Light", "Dark", "System"],
            command=self.cambiar_modo_tema,
            width=110,
            state="readonly",
        )
        self.combo_tema.set("Light")
        self.combo_tema.pack(side="right")

    def actualizar_estadisticas(self):
        res = obtener_resumen_financiero()
        self.lbl_stat_deuda.configure(text=f"${res['deuda_total_proveedores']:,.2f}")
        self.lbl_stat_ingresos.configure(text=f"${res['ingresos_totales']:,.2f}")
        self.lbl_stat_egresos.configure(text=f"${res['egresos_totales']:,.2f}")

        lineas = [
            f"• {metodo}: ${float(total):,.2f}"
            for metodo, total in res["ingresos_por_metodo"].items()
        ]
        self.txt_ingresos_metodo.configure(state="normal")
        self.txt_ingresos_metodo.delete("0.0", "end")
        self.txt_ingresos_metodo.insert("0.0", "\n".join(lineas))
        self.txt_ingresos_metodo.configure(state="disabled")

    def accion_hacer_backup(self):
        f_name = f"backup_caja_proveedores_{datetime.now().strftime('%Y%m%d_%H%M%S')}.db"
        archivo = filedialog.asksaveasfilename(
            defaultextension=".db",
            initialfile=f_name,
            filetypes=[("Database files", "*.db"), ("All files", "*.*")],
        )
        if archivo:
            if hacer_backup_base_datos(archivo):
                messagebox.showinfo("Exito", "Respaldo generado con exito en:\n" + archivo)
            else:
                messagebox.showerror("Error", "No se pudo generar el respaldo.")

    def cambiar_modo_tema(self, nuevo_modo):
        ctk.set_appearance_mode(nuevo_modo)
        self._configurar_estilo_treeview(nuevo_modo)


if __name__ == "__main__":
    app = InterfazProveedoresApp()
    app.mainloop()
