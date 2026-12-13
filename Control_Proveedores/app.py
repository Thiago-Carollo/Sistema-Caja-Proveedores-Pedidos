import os
import re
import ctypes
import customtkinter as ctk
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from tkcalendar import Calendar
from database import init_db
from services import (
    agregar_proveedor, obtener_proveedores, obtener_proveedor, modificar_proveedor, eliminar_proveedor,
    registrar_pedido_proveedor, pagar_deuda_proveedor, obtener_historial_proveedor,
    modificar_pedido_proveedor, modificar_pago_proveedor,
    obtener_vencimientos_calendario, obtener_alertas_vencimiento, obtener_total_deuda, hacer_backup_base_datos
)
from models import MetodoPago
from pdf_report import generar_pdf_proveedor
from datetime import datetime, timedelta

try:
    myappid = 'mycompany.proveedores.gestion.1.0'
    ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(myappid)
except Exception:
    pass

ctk.set_appearance_mode("Light")
ctk.set_default_color_theme("blue")


class InterfazProveedoresApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("Gestion Exclusiva de Proveedores")
        self.geometry("1100x700")
        try:
            ruta_icono = os.path.join(os.path.dirname(os.path.abspath(__file__)), "icono.ico")
            self.iconbitmap(ruta_icono)
        except Exception:
            pass
        init_db()
        style = ttk.Style(self)
        style.theme_use('clam')
        style.configure("Treeview", background="#F5F5F5", foreground="black", rowheight=26, fieldbackground="#F5F5F5", font=("Helvetica", 10))
        style.map('Treeview', background=[('selected', '#2C74B3')])
        style.configure("Treeview.Heading", font=("Helvetica", 10, "bold"), background="#D9D9D9")

        self.vent_alertas = None

        self.tabview = ctk.CTkTabview(self)
        self.tabview.pack(fill="both", expand=True, padx=20, pady=10)

        self.tab_proveedores = self.tabview.add("Proveedores y Cuentas")
        self.tab_config = self.tabview.add("Resumen y Configuracion")

        self.construir_tab_proveedores()
        self.construir_tab_config()

        self.after(800, lambda: self.mostrar_alertas_vencimiento(es_inicio=True))

    @staticmethod
    def _formatear_factura_corta(factura_str):
        fact = str(factura_str or "S/N").strip()
        if len(fact) <= 22:
            return fact
        partes = [p.strip() for p in re.split(r"[-/,;]+", fact) if p.strip()]
        if len(partes) > 1:
            return f"{partes[0]} (+{len(partes) - 1} más)"
        return f"{fact[:19]}..."

    def actualizar_boton_alertas(self, alertas=None):
        if not hasattr(self, "btn_alertas"):
            return
        if alertas is None:
            alertas = obtener_alertas_vencimiento()
        cant = len(alertas)
        if cant > 0:
            self.btn_alertas.configure(
                text=f"🔔 Alertas ({cant})",
                fg_color="#dc3545",
                hover_color="#c82333"
            )
        else:
            self.btn_alertas.configure(
                text="🔔 Alertas (0)",
                fg_color="gray",
                hover_color="#5a6268"
            )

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
        try:
            ruta_icono = os.path.join(os.path.dirname(os.path.abspath(__file__)), "icono.ico")
            vent.iconbitmap(ruta_icono)
        except Exception:
            pass

        header = ctk.CTkFrame(vent, fg_color="transparent")
        header.pack(fill="x", padx=20, pady=(16, 8))

        ctk.CTkLabel(
            header,
            text="⚠️ Alertas de Facturas Vencidas y Próximas a Vencer",
            font=ctk.CTkFont(size=17, weight="bold")
        ).pack(anchor="w")

        ctk.CTkLabel(
            header,
            text="Ordenadas por prioridad. Se muestran únicamente facturas con saldo pendiente de pago.",
            font=ctk.CTkFont(size=12),
            text_color="gray45"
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
            displaycolumns=("estado", "proveedor", "factura", "vencimiento", "monto")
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

        lbl_detalle = ctk.CTkLabel(
            vent,
            text="💡 Selecciona una fila para ver el detalle completo de factura y observación.",
            font=ctk.CTkFont(size=12),
            text_color="gray35",
            anchor="w"
        )
        lbl_detalle.pack(fill="x", padx=22, pady=(2, 8))

        alertas_actuales = []

        def al_seleccionar_fila(event=None):
            sel = tree_alertas.selection()
            if not sel:
                lbl_detalle.configure(text="💡 Selecciona una fila para ver el detalle completo de factura y observación.")
                return
            idx = int(tree_alertas.item(sel[0])["values"][0])
            if 0 <= idx < len(alertas_actuales):
                al = alertas_actuales[idx]
                desc_txt = f"  |  Obs: {al['descripcion']}" if al["descripcion"] else ""
                lbl_detalle.configure(
                    text=f"Detalle: {al['proveedor']}  |  Factura completa: {al['factura']}{desc_txt}"
                )

        tree_alertas.bind("<<TreeviewSelect>>", al_seleccionar_fila)

        def recargar_datos_modal():
            nonlocal alertas_actuales
            alertas_actuales = obtener_alertas_vencimiento()
            self.actualizar_boton_alertas(alertas_actuales)

            if not alertas_actuales:
                if vent.winfo_exists():
                    vent.destroy()
                return

            for fila in tree_alertas.get_children():
                tree_alertas.delete(fila)

            tot_venc, cnt_venc = 0.0, 0
            tot_hoy, cnt_hoy = 0.0, 0
            tot_prox, cnt_prox = 0.0, 0

            for i, al in enumerate(alertas_actuales):
                if al["prioridad"] == "vencida":
                    tot_venc += al["monto"]
                    cnt_venc += 1
                elif al["prioridad"] == "hoy":
                    tot_hoy += al["monto"]
                    cnt_hoy += 1
                else:
                    tot_prox += al["monto"]
                    cnt_prox += 1

                tree_alertas.insert(
                    "",
                    "end",
                    values=(
                        i,
                        al["estado_texto"],
                        al["proveedor"],
                        self._formatear_factura_corta(al["factura"]),
                        al["vencimiento"],
                        f"${al['monto']:,.2f}"
                    ),
                    tags=(al["prioridad"],)
                )

            lbl_venc_val.configure(text=f"${tot_venc:,.2f}")
            lbl_venc_sub.configure(text=f"{cnt_venc} factura" if cnt_venc == 1 else f"{cnt_venc} facturas")

            lbl_hoy_val.configure(text=f"${tot_hoy:,.2f}")
            lbl_hoy_sub.configure(text=f"{cnt_hoy} factura" if cnt_hoy == 1 else f"{cnt_hoy} facturas")

            lbl_prox_val.configure(text=f"${tot_prox:,.2f}")
            lbl_prox_sub.configure(text=f"{cnt_prox} factura" if cnt_prox == 1 else f"{cnt_prox} facturas")

            hijos = tree_alertas.get_children()
            if hijos:
                tree_alertas.selection_set(hijos[0])
                al_seleccionar_fila()

        self._recargar_ventana_alertas = recargar_datos_modal

        def obtener_alerta_seleccionada():
            sel = tree_alertas.selection()
            if not sel:
                messagebox.showwarning("Atención", "Selecciona una factura de la tabla.", parent=vent)
                return None
            idx = int(tree_alertas.item(sel[0])["values"][0])
            if 0 <= idx < len(alertas_actuales):
                return alertas_actuales[idx]
            return None

        def tras_accion_secundaria():
            if vent.winfo_exists():
                recargar_datos_modal()
                if vent.winfo_exists():
                    vent.grab_set()

        def pagar_desde_alerta():
            al = obtener_alerta_seleccionada()
            if not al:
                return
            self.accion_pagar(
                prov_id=al["prov_id"],
                prov_nombre=al["proveedor"],
                monto_sugerido=al["monto"],
                parent_win=vent,
                on_success=tras_accion_secundaria
            )

        def ver_cuenta_desde_alerta(event=None):
            al = obtener_alerta_seleccionada()
            if not al:
                return
            p_info = obtener_proveedor(al["prov_id"])
            saldo_txt = f"${p_info['saldo']:,.2f}" if p_info else f"${al['saldo_proveedor']:,.2f}"
            self._abrir_ventana_historial(
                prov_id=al["prov_id"],
                prov_nombre=al["proveedor"],
                saldo_actual=saldo_txt,
                parent_win=vent,
                on_change=tras_accion_secundaria
            )

        tree_alertas.bind("<Double-1>", ver_cuenta_desde_alerta)

        footer = ctk.CTkFrame(vent, fg_color="transparent")
        footer.pack(fill="x", padx=20, pady=(4, 16))

        ctk.CTkButton(
            footer,
            text="Registrar Pago",
            fg_color="#28a745",
            hover_color="#218838",
            width=140,
            command=pagar_desde_alerta
        ).pack(side="left", padx=(0, 8))

        ctk.CTkButton(
            footer,
            text="Ver Cuenta / Historial",
            fg_color="#6f42c1",
            hover_color="#59359a",
            width=160,
            command=ver_cuenta_desde_alerta
        ).pack(side="left", padx=4)

        ctk.CTkButton(
            footer,
            text="Cerrar",
            fg_color="gray",
            hover_color="#5a6268",
            width=110,
            command=vent.destroy
        ).pack(side="right")

        recargar_datos_modal()

    def marcar_error(self, entry_widget):
        entry_widget.configure(border_color="red")
        self.after(2000, lambda: entry_widget.configure(border_color=["#979DA2", "#565B5E"]))

    def construir_tab_proveedores(self):
        frame_superior = ctk.CTkFrame(self.tab_proveedores)
        frame_superior.pack(fill='x', padx=10, pady=10)

        frame_botones = ctk.CTkFrame(frame_superior, fg_color="transparent")
        frame_botones.pack(side='left', anchor='n', pady=10, padx=(5, 0))

        ctk.CTkLabel(frame_botones, text="Proveedores:", font=ctk.CTkFont(size=12, weight="bold")).pack(anchor='w', padx=5, pady=(0, 3))
        fila_btn_prov = ctk.CTkFrame(frame_botones, fg_color="transparent")
        fila_btn_prov.pack(anchor='w', pady=(0, 10))

        ctk.CTkButton(fila_btn_prov, text="Nuevo", command=self.accion_nuevo_proveedor, width=95).pack(side='left', padx=4)
        ctk.CTkButton(fila_btn_prov, text="Modificar", command=self.accion_modificar_proveedor, fg_color="gray", hover_color="#5a6268", width=95).pack(side='left', padx=4)
        ctk.CTkButton(fila_btn_prov, text="Eliminar", command=self.accion_eliminar_proveedor, fg_color="#dc3545", hover_color="#c82333", width=95).pack(side='left', padx=4)

        ctk.CTkLabel(frame_botones, text="Cuenta Corriente:", font=ctk.CTkFont(size=12, weight="bold")).pack(anchor='w', padx=5, pady=(2, 3))
        fila_btn_cta = ctk.CTkFrame(frame_botones, fg_color="transparent")
        fila_btn_cta.pack(anchor='w')

        ctk.CTkButton(fila_btn_cta, text="Recibir Pedido", command=self.accion_cargar_pedido, fg_color="#17a2b8", hover_color="#138496", width=110).pack(side='left', padx=4)
        ctk.CTkButton(fila_btn_cta, text="Registrar Pago", command=self.accion_pagar, fg_color="#28a745", hover_color="#218838", width=110).pack(side='left', padx=4)
        ctk.CTkButton(fila_btn_cta, text="Historial / Pagos", command=lambda: self.accion_ver_historial_proveedor(None), fg_color="#6f42c1", hover_color="#59359a", width=115).pack(side='left', padx=4)

        frame_vencimientos = ctk.CTkFrame(frame_superior, fg_color="transparent")
        frame_vencimientos.pack(side='left', fill='both', expand=True, padx=(20, 10))

        ctk.CTkLabel(frame_vencimientos, text="Vencimientos (Clic en dia rojo)", font=ctk.CTkFont(size=12, weight="bold")).pack(anchor='w')

        frame_cal_content = ctk.CTkFrame(frame_vencimientos, fg_color="transparent")
        frame_cal_content.pack(fill='both', expand=True, pady=2)

        self.cal_venc = Calendar(frame_cal_content, selectmode="day", showweeknumbers=False, font="Arial 9", cursor="hand2")
        self.cal_venc.pack(side='left', padx=(0, 10))

        self.caja_detalle_venc = ctk.CTkTextbox(frame_cal_content, height=170, text_color="#721c24", fg_color="#f8d7da", font=ctk.CTkFont(size=12, weight="bold"))
        self.caja_detalle_venc.pack(side='left', fill='both', expand=True)
        self.caja_detalle_venc.insert("0.0", "Selecciona un dia rojo para ver los detalles...")
        self.caja_detalle_venc.configure(state="disabled")

        self.cal_venc.bind("<<CalendarSelected>>", self.mostrar_detalle_fecha)

        frame_tabla = ctk.CTkFrame(self.tab_proveedores)
        frame_tabla.pack(fill='both', expand=True, padx=10, pady=10)

        frame_busqueda = ctk.CTkFrame(frame_tabla, fg_color="transparent")
        frame_busqueda.pack(fill='x', padx=10, pady=5)

        ctk.CTkLabel(frame_busqueda, text="Buscar Proveedor:", font=ctk.CTkFont(weight="bold")).pack(side='left', padx=(0, 10))
        self.entry_buscar_prov = ctk.CTkEntry(frame_busqueda, placeholder_text="Escribe nombre...", width=280)
        self.entry_buscar_prov.pack(side='left', padx=5)
        self.entry_buscar_prov.bind("<KeyRelease>", lambda e: self.actualizar_tabla_proveedores())

        ctk.CTkButton(frame_busqueda, text="Limpiar", width=75, fg_color="gray", command=lambda: (self.entry_buscar_prov.delete(0, 'end'), self.actualizar_tabla_proveedores())).pack(side='left', padx=8)

        self.btn_alertas = ctk.CTkButton(
            frame_busqueda,
            text="🔔 Alertas (0)",
            width=125,
            fg_color="#dc3545",
            hover_color="#c82333",
            command=lambda: self.mostrar_alertas_vencimiento(es_inicio=False)
        )
        self.btn_alertas.pack(side='right', padx=(10, 0))

        ctk.CTkLabel(frame_busqueda, text="💡 Doble clic en un proveedor para ver o modificar sus pedidos y pagos", text_color="gray40", font=ctk.CTkFont(size=11)).pack(side='right', padx=5)

        self.tabla_prov = ttk.Treeview(frame_tabla, columns=("id", "nombre", "saldo"), show='headings')
        self.tabla_prov.tag_configure("cero", foreground="gray")
        self.tabla_prov.tag_configure("deuda", foreground="black")
        self.tabla_prov.tag_configure("alerta", foreground="#d90000", font=("Helvetica", 10, "bold"))

        self.tabla_prov.heading("id", text="ID")
        self.tabla_prov.heading("nombre", text="Proveedor")
        self.tabla_prov.heading("saldo", text="Deuda Pendiente ($)")

        self.tabla_prov.column("id", width=40, anchor='center')
        self.tabla_prov.column("nombre", width=400, anchor='w')
        self.tabla_prov.column("saldo", width=150, anchor='e')

        self.tabla_prov.bind("<Double-1>", self.accion_ver_historial_proveedor)
        self.tabla_prov.pack(fill='both', expand=True, padx=10, pady=(0, 10))

        self.actualizar_tabla_proveedores()
        self.actualizar_calendario()

    def construir_tab_config(self):
        frame_stats = ctk.CTkFrame(self.tab_config, fg_color="transparent")
        frame_stats.pack(fill="both", expand=True, padx=20, pady=20)

        ctk.CTkLabel(frame_stats, text="Resumen General del Negocio", font=ctk.CTkFont(size=20, weight="bold")).pack(pady=(0, 20))

        self.card_deuda_prov = ctk.CTkFrame(frame_stats, fg_color="#F8D7DA", corner_radius=10, width=400, height=150)
        self.card_deuda_prov.pack(pady=10)
        self.card_deuda_prov.pack_propagate(False)
        self.lbl_card_deuda_val = ctk.CTkLabel(self.card_deuda_prov, text="$0.00", font=ctk.CTkFont(size=30, weight="bold"), text_color="#721C24")
        self.lbl_card_deuda_val.pack(expand=True, pady=(20, 5))
        ctk.CTkLabel(self.card_deuda_prov, text="Deuda Total Pendiente con Proveedores", font=ctk.CTkFont(size=14), text_color="#721C24").pack(expand=True, pady=(0, 20))

        frame_opciones = ctk.CTkFrame(frame_stats, fg_color="transparent")
        frame_opciones.pack(pady=30)

        ctk.CTkButton(frame_opciones, text="Actualizar Resumen", command=self.actualizar_estadisticas).pack(side="left", padx=10)
        ctk.CTkButton(frame_opciones, text="Respaldar Base de Datos", fg_color="#17a2b8", hover_color="#138496", command=self.accion_hacer_backup).pack(side="left", padx=10)

        frame_tema = ctk.CTkFrame(frame_stats, fg_color="transparent")
        frame_tema.pack(pady=15)
        ctk.CTkLabel(frame_tema, text="Modo de Interfaz: ").pack(side="left", padx=5)
        self.combo_tema = ctk.CTkComboBox(frame_tema, values=["Light", "Dark", "System"], command=self.cambiar_modo_tema, width=120)
        self.combo_tema.set("Light")
        self.combo_tema.pack(side="left", padx=5)

        self.actualizar_estadisticas()

    def actualizar_estadisticas(self):
        total_deuda = obtener_total_deuda()
        self.lbl_card_deuda_val.configure(text=f"${total_deuda:,.2f}")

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
        try:
            ruta_icono = os.path.join(os.path.dirname(os.path.abspath(__file__)), "icono.ico")
            vent.iconbitmap(ruta_icono)
        except Exception:
            pass
        ctk.CTkLabel(vent, text="Nombre del Proveedor:").pack(pady=(20, 5))
        ent_nombre = ctk.CTkEntry(vent, width=250)
        ent_nombre.pack()
        if not es_nuevo and prov_id:
            prov = obtener_proveedor(prov_id)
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
        try:
            ruta_icono = os.path.join(os.path.dirname(os.path.abspath(__file__)), "icono.ico")
            vent.iconbitmap(ruta_icono)
        except Exception:
            pass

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
                monto_str = ent_monto.get().replace(',', '.')
                if not monto_str:
                    raise ValueError
                monto = float(monto_str)
                fecha_v = ent_venc.get().strip()
                if fecha_v:
                    try:
                        datetime.strptime(fecha_v, "%d/%m/%Y")
                    except ValueError:
                        messagebox.showerror("Error de Formato", "La fecha de vencimiento debe tener el formato DD/MM/AAAA.")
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
        vent.geometry("360x310")
        vent.transient(master_win)
        vent.grab_set()
        try:
            ruta_icono = os.path.join(os.path.dirname(os.path.abspath(__file__)), "icono.ico")
            vent.iconbitmap(ruta_icono)
        except Exception:
            pass

        def cerrar_dialogo():
            vent.destroy()
            if parent_win is not None and parent_win.winfo_exists():
                parent_win.grab_set()

        vent.protocol("WM_DELETE_WINDOW", cerrar_dialogo)

        ctk.CTkLabel(vent, text="Monto a Pagar ($):").pack(pady=(18, 5))
        ent_monto = ctk.CTkEntry(vent, width=230)
        if monto_sugerido is not None:
            ent_monto.insert(0, f"{float(monto_sugerido):.2f}")
        ent_monto.pack()

        ctk.CTkLabel(vent, text="Medio de pago:").pack(pady=(14, 5))
        metodos_disponibles = [m.value for m in MetodoPago]
        combo_metodo = ctk.CTkComboBox(vent, values=metodos_disponibles, width=230, state="readonly")
        combo_metodo.set(metodos_disponibles[0])
        combo_metodo.pack()

        ctk.CTkLabel(vent, text="Observacion (Opcional):").pack(pady=(14, 5))
        ent_desc = ctk.CTkEntry(vent, width=230, placeholder_text="Pago en cuenta")
        ent_desc.pack()

        def procesar():
            try:
                monto = float(ent_monto.get().replace(',', '.'))
                if monto <= 0:
                    raise ValueError
                if monto > 10000:
                    conf = messagebox.askyesno("Confirmar Pago", f"¿Es seguro registrar un pago por ${monto:,.2f} a {prov_nombre}?", parent=vent)
                    if not conf:
                        return
                metodo_enum = next(m for m in MetodoPago if m.value == combo_metodo.get())
                desc_pago = ent_desc.get().strip() or "Pago en cuenta"
                pagar_deuda_proveedor(prov_id, monto, metodo_enum, desc_pago)
                self.actualizar_tabla_proveedores()
                self.actualizar_calendario()
                self.actualizar_estadisticas()
                cerrar_dialogo()
                if on_success:
                    on_success()
            except ValueError:
                self.marcar_error(ent_monto)

        ctk.CTkButton(vent, text="Procesar Pago", fg_color="#28a745", hover_color="#218838", command=procesar).pack(pady=20)

    def accion_ver_historial_proveedor(self, event):
        seleccion = self.tabla_prov.selection()
        if not seleccion:
            if event is None:
                messagebox.showwarning("Atencion", "Selecciona un proveedor de la lista para ver su cuenta.")
            return
        item = self.tabla_prov.item(seleccion[0])['values']
        prov_id, prov_nombre, saldo_actual = item[0], item[1], item[2]
        self._abrir_ventana_historial(prov_id, prov_nombre, saldo_actual)

    def _abrir_ventana_historial(self, prov_id, prov_nombre, saldo_actual, parent_win=None, on_change=None):
        master_win = parent_win if (parent_win is not None and parent_win.winfo_exists()) else self
        vent = ctk.CTkToplevel(master_win)
        vent.title(f"Historial - {prov_nombre}")
        vent.geometry("1100x480")
        vent.transient(master_win)
        if parent_win is not None:
            vent.grab_set()

        try:
            ruta_icono = os.path.join(os.path.dirname(os.path.abspath(__file__)), "icono.ico")
            vent.iconbitmap(ruta_icono)
        except Exception:
            pass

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
            generar_pdf_proveedor(prov_nombre, lbl_titulo.cget("text").replace("Deuda Actual: ", ""), hist, n_pdf)
            messagebox.showinfo("Exportado", f"Resumen generado exitosamente:\n{n_pdf}", parent=vent)

        ctk.CTkButton(frame_top_hist, text="Exportar a PDF", fg_color="#28a745", hover_color="#218838", command=exportar).pack(side='right')

        def abrir_edicion_pedido():
            sel = tree.selection()
            if not sel:
                messagebox.showwarning("Atencion", "Selecciona un pedido de la lista para modificar.", parent=vent)
                return
            item_vals = tree.item(sel[0])['values']
            m_id, m_fecha, m_tipo, m_monto_str, m_fact, m_remito, m_venc, m_desc = item_vals[0], item_vals[1], item_vals[2], item_vals[3], item_vals[4], item_vals[5], item_vals[6], item_vals[7]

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
                    nmonto = float(e_monto.get().replace(',', '.'))
                    fvenc = e_venc.get().strip()
                    if fvenc:
                        datetime.strptime(fvenc, "%d/%m/%Y")

                    if messagebox.askyesno("Confirmar Cambios", "¿Estas seguro de guardar los cambios?\n\nEsto recalculara todo el historial del proveedor.", parent=v_ed):
                        modificar_pedido_proveedor(m_id, nmonto, e_desc.get(), e_fact.get(), e_remito.get(), fvenc)

                        cargar_arbol()
                        self.actualizar_tabla_proveedores()
                        self.actualizar_estadisticas()
                        self.actualizar_calendario()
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
            m_id, m_fecha, m_tipo, m_monto_str, _, _, _, m_desc = item_vals[0], item_vals[1], item_vals[2], item_vals[3], item_vals[4], item_vals[5], item_vals[6], item_vals[7]

            if m_tipo != 'PAGO':
                messagebox.showerror("Error", "Seleccionaste un PEDIDO. Usa el boton 'Modificar Pedido' para editarlo.", parent=vent)
                return

            monto_limpio = str(m_monto_str).replace('-', '').replace('$', '').replace(',', '').strip()

            desc_str = str(m_desc).strip()
            metodo_actual = MetodoPago.QR.value if "(QR)" in desc_str else MetodoPago.TRANSFERENCIA.value
            desc_base = re.sub(r"\s*\((Transferencia|QR|Efectivo|Tarjeta de Débito|Tarjeta de Crédito)\)\s*$", "", desc_str).strip()
            if not desc_base:
                desc_base = "Pago en cuenta"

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
            metodos_disponibles = [m.value for m in MetodoPago]
            combo_metodo = ctk.CTkComboBox(v_pago, values=metodos_disponibles, width=250, state="readonly")
            combo_metodo.set(metodo_actual)
            combo_metodo.pack()

            ctk.CTkLabel(v_pago, text="Descripcion:").pack(pady=(12, 2))
            e_desc = ctk.CTkEntry(v_pago, width=250)
            e_desc.insert(0, desc_base)
            e_desc.pack()

            def guardar_pago():
                try:
                    nmonto = float(e_monto.get().replace(',', '.'))
                    if nmonto <= 0:
                        raise ValueError
                    metodo_enum = next(m for m in MetodoPago if m.value == combo_metodo.get())
                    ndesc = e_desc.get().strip() or "Pago en cuenta"

                    if messagebox.askyesno("Confirmar Cambios", "¿Estas seguro de guardar los cambios en este pago?\n\nEsto recalculara todo el historial del proveedor.", parent=v_pago):
                        modificar_pago_proveedor(m_id, nmonto, metodo_enum, ndesc)

                        cargar_arbol()
                        self.actualizar_tabla_proveedores()
                        self.actualizar_estadisticas()
                        self.actualizar_calendario()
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
                m_str = f"${h['monto']:.2f}"
                if h['tipo'] == 'PAGO':
                    m_str = f"- {m_str}"
                tree.insert("", "end", values=(h['id'], h['fecha'], h['tipo'], m_str, h['factura'], h['remito'], h['vencimiento'], h['descripcion'], f"${h['saldo_momento']:.2f}"), tags=(tag,))

        cargar_arbol()

    def accion_hacer_backup(self):
        f_name = f"backup_proveedores_{datetime.now().strftime('%Y%m%d_%H%M%S')}.db"
        archivo = filedialog.asksaveasfilename(defaultextension=".db", initialfile=f_name, filetypes=[("Database files", "*.db"), ("All files", "*.*")])
        if archivo:
            exito = hacer_backup_base_datos(archivo)
            if exito:
                messagebox.showinfo("Exito", "Respaldo generado con exito en:\n" + archivo)
            else:
                messagebox.showerror("Error", "No se pudo generar el respaldo.")

    def cambiar_modo_tema(self, nuevo_modo):
        ctk.set_appearance_mode(nuevo_modo)


if __name__ == "__main__":
    app = InterfazProveedoresApp()
    app.mainloop()
