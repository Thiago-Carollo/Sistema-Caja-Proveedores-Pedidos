import customtkinter as ctk
from tkinter import filedialog, messagebox, ttk
from gestor_catalogos import GestorCatalogos
from carrito import Carrito
from proximos_pedidos import ProximosPedidos
from exportador import Exportador
from estado_sistema import EstadoSistema
import datetime
import os

ctk.set_appearance_mode("System")
ctk.set_default_color_theme("blue")


class AppSistemaPedidos(ctk.CTk):
    def __init__(self):
        super().__init__()

        self.title("Sistema de Pedidos a Proveedores")
        self.geometry("1280x800")
        self.minsize(1100, 700)

        self.gestor = GestorCatalogos()
        self.empresa_info = EstadoSistema.cargar_empresa()

        c_items, p_items, self.historial_ordenes = EstadoSistema.cargar()

        self.carrito = Carrito(callback_guardar=self.guardar_estado_actual)
        self.carrito.set_items(c_items)

        self.proximos = ProximosPedidos(callback_guardar=self.guardar_estado_actual)
        self.proximos.set_items(p_items)

        self._after_busq_comp = None

        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        # Barra Lateral
        self.sidebar_frame = ctk.CTkFrame(self, width=240, corner_radius=0)
        self.sidebar_frame.grid(row=0, column=0, sticky="nsew")
        self.sidebar_frame.grid_rowconfigure(10, weight=1)

        self.logo_label = ctk.CTkLabel(
            self.sidebar_frame,
            text="📦 Pedidos a Proveedores",
            font=ctk.CTkFont(size=17, weight="bold")
        )
        self.logo_label.grid(row=0, column=0, padx=20, pady=(20, 12))

        ctk.CTkLabel(
            self.sidebar_frame,
            text="GESTIÓN DE COMPRAS",
            font=ctk.CTkFont(size=11, weight="bold"),
            text_color="gray60"
        ).grid(row=1, column=0, padx=20, pady=(4, 2), sticky="w")

        self.nav_buttons = []
        nav_items = [
            (2, "1. Proveedores y Listas", 0),
            (3, "2. Buscar y Comparar", 1),
            (4, "3. Carrito de Pedidos", 2),
            (5, "4. Próximos Pedidos", 3),
            (6, "5. Historial de Pedidos", 4),
        ]
        for row_idx, text, tab_idx in nav_items:
            btn = ctk.CTkButton(
                self.sidebar_frame,
                text=text,
                anchor="w",
                command=lambda idx=tab_idx: self.seleccionar_pestana(idx)
            )
            btn.grid(row=row_idx, column=0, padx=16, pady=4, sticky="ew")
            self.nav_buttons.append(btn)

        ctk.CTkLabel(
            self.sidebar_frame,
            text="CONFIGURACIÓN",
            font=ctk.CTkFont(size=11, weight="bold"),
            text_color="gray60"
        ).grid(row=7, column=0, padx=20, pady=(14, 2), sticky="w")

        btn_empresa = ctk.CTkButton(
            self.sidebar_frame,
            text="6. Datos de Empresa",
            anchor="w",
            command=lambda: self.seleccionar_pestana(5)
        )
        btn_empresa.grid(row=8, column=0, padx=16, pady=4, sticky="ew")
        self.nav_buttons.append(btn_empresa)

        # Contenedor principal de pestañas
        self.tabview = ctk.CTkTabview(self, corner_radius=0, fg_color="transparent")
        self.tabview.grid(row=0, column=1, sticky="nsew", padx=10, pady=10)

        self.tab_names = ["tab1", "tab2", "tab3", "tab4", "tab5", "tab6"]
        self.tabs = {name: self.tabview.add(name) for name in self.tab_names}
        self.tabview._segmented_button.grid_remove()

        style = ttk.Style()
        style.theme_use("clam")
        style.configure("Treeview", rowheight=26, font=("Segoe UI", 10))
        style.configure("Treeview.Heading", font=("Segoe UI", 10, "bold"))

        self.cart_widgets = {}
        self.prox_widgets = {}

        self.crear_pestana_listas()
        self.crear_pestana_buscar()
        self.crear_pestana_carrito()
        self.crear_pestana_proximos()
        self.crear_pestana_historial()
        self.crear_pestana_empresa()

        self.seleccionar_pestana(0)

    def guardar_estado_actual(self):
        EstadoSistema.guardar(self.carrito.items, self.proximos.items, self.historial_ordenes)

    def seleccionar_pestana(self, index):
        self.tabview.set(self.tab_names[index])
        for i, btn in enumerate(self.nav_buttons):
            if i == index:
                btn.configure(fg_color="#1f538d")
            else:
                btn.configure(fg_color=["#3B8ED0", "#1F6AA5"])

        if index == 0:
            self.actualizar_tabla_proveedores()
        elif index == 1:
            self.actualizar_combo_proveedores_busqueda()
            self.ejecutar_busqueda()
        elif index == 2:
            self.actualizar_tabla_carrito()
        elif index == 3:
            self.actualizar_tabla_proximos()
        elif index == 4:
            self.actualizar_tabla_historial()
        elif index == 5:
            self.actualizar_vista_empresa()

    # =========================================================================
    # PESTAÑA 1: PROVEEDORES Y LISTAS (EXCEL UNIVERSAL)
    # =========================================================================
    def crear_pestana_listas(self):
        frame = ctk.CTkFrame(self.tabs["tab1"])
        frame.pack(fill="both", expand=True, padx=15, pady=15)

        ctk.CTkLabel(
            frame,
            text="Gestión y Actualización de Listas de Precios (Excel)",
            font=ctk.CTkFont(size=17, weight="bold")
        ).pack(pady=(10, 5))

        ctk.CTkLabel(
            frame,
            text="Soporta cualquier estructura de planilla (.xls, .xlsx, .xlsm, .xlsb), detectando automáticamente códigos, descripciones y precios.",
            font=ctk.CTkFont(size=12),
            text_color="gray70"
        ).pack(pady=(0, 12))

        input_frame = ctk.CTkFrame(frame, fg_color="transparent")
        input_frame.pack(fill="x", padx=15, pady=5)

        ctk.CTkLabel(input_frame, text="Proveedor:", font=ctk.CTkFont(weight="bold")).pack(side="left", padx=5)
        self.entry_proveedor = ctk.CTkEntry(input_frame, placeholder_text="Ej: Proveedor A, Distribuidora Norte, Comercial Sur...", width=260)
        self.entry_proveedor.pack(side="left", padx=6)

        ctk.CTkLabel(input_frame, text="Condición IVA:", font=ctk.CTkFont(weight="bold")).pack(side="left", padx=(10, 4))
        self.combo_iva_carga = ctk.CTkOptionMenu(
            input_frame,
            values=["Detectar del Excel", "IVA Incluido", "Sin IVA (+ IVA)"],
            width=175
        )
        self.combo_iva_carga.set("Detectar del Excel")
        self.combo_iva_carga.pack(side="left", padx=4)

        btn_excel = ctk.CTkButton(
            input_frame,
            text="📂 Cargar Lista Excel",
            command=self.cargar_excel
        )
        btn_excel.pack(side="left", padx=8)

        self.lbl_estado_iva_carga = ctk.CTkLabel(
            frame,
            text="",
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color="#1f618d"
        )
        self.lbl_estado_iva_carga.pack(anchor="w", padx=20, pady=(2, 0))

        ctk.CTkLabel(
            frame,
            text="Proveedores y Listas Cargadas Actualmente:",
            font=ctk.CTkFont(size=14, weight="bold")
        ).pack(anchor="w", padx=15, pady=(14, 5))

        table_frame = ctk.CTkFrame(frame)
        table_frame.pack(fill="both", expand=True, padx=15, pady=5)

        columns = ("Proveedor", "Articulos", "IVA", "Fecha_Carga")
        self.tree_prov = ttk.Treeview(table_frame, columns=columns, show="headings", height=10)
        self.tree_prov.tag_configure("iva_incluido", foreground="#1e8449")
        self.tree_prov.tag_configure("sin_iva", foreground="#b9770e")
        self.tree_prov.tag_configure("sin_especificar", foreground="#2c3e50")

        self.tree_prov.heading("Proveedor", text="Nombre del Proveedor")
        self.tree_prov.heading("Articulos", text="Cantidad de Artículos")
        self.tree_prov.heading("IVA", text="Condición IVA")
        self.tree_prov.heading("Fecha_Carga", text="Última Actualización")

        self.tree_prov.column("Proveedor", width=290)
        self.tree_prov.column("Articulos", width=155, anchor="center")
        self.tree_prov.column("IVA", width=165, anchor="center")
        self.tree_prov.column("Fecha_Carga", width=190, anchor="center")

        self.tree_prov.bind("<Double-1>", lambda e: self.cambiar_iva_proveedor_seleccionado())

        scrollbar = ttk.Scrollbar(table_frame, orient="vertical", command=self.tree_prov.yview)
        self.tree_prov.configure(yscrollcommand=scrollbar.set)
        self.tree_prov.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        acciones_prov_box = ctk.CTkFrame(frame, fg_color="transparent")
        acciones_prov_box.pack(pady=12)

        ctk.CTkButton(
            acciones_prov_box,
            text="💲 Cambiar Condición IVA (Incluido / Sin IVA)",
            fg_color="#2980b9",
            hover_color="#1f618d",
            command=self.cambiar_iva_proveedor_seleccionado
        ).pack(side="left", padx=8)

        btn_eliminar = ctk.CTkButton(
            acciones_prov_box,
            text="🗑️ Eliminar Lista Seleccionada",
            fg_color="#c0392b",
            hover_color="#922b21",
            command=self.eliminar_lista_seleccionada
        )
        btn_eliminar.pack(side="left", padx=8)

    def actualizar_tabla_proveedores(self):
        for row in self.tree_prov.get_children():
            self.tree_prov.delete(row)
        for prov in self.gestor.obtener_proveedores():
            cant = 0
            if not self.gestor.catalogo.empty:
                cant = len(self.gestor.catalogo[self.gestor.catalogo['Proveedor'] == prov])
            iva_txt = self.gestor.get_iva_proveedor(prov)
            fecha = self.gestor.get_fecha_proveedor(prov)

            if iva_txt == "IVA Incluido":
                tag = "iva_incluido"
            elif "Sin IVA" in iva_txt:
                tag = "sin_iva"
            else:
                tag = "sin_especificar"

            self.tree_prov.insert("", "end", values=(prov, f"{cant} productos", iva_txt, fecha), tags=(tag,))

    def cambiar_iva_proveedor_seleccionado(self):
        selected = self.tree_prov.selection()
        if not selected:
            messagebox.showwarning("Advertencia", "Selecciona un proveedor de la tabla para cambiar su condición de IVA.")
            return
        item = self.tree_prov.item(selected[0])['values']
        prov = str(item[0])
        iva_actual = self.gestor.get_iva_proveedor(prov)

        nuevo_iva = "Sin IVA (+ IVA)" if iva_actual == "IVA Incluido" else "IVA Incluido"
        self.gestor.set_iva_proveedor(prov, nuevo_iva)
        self.actualizar_tabla_proveedores()
        self.ejecutar_busqueda()
        messagebox.showinfo("Condición IVA Actualizada", f"El proveedor '{prov}' quedó configurado como:\n{nuevo_iva}")

    def eliminar_lista_seleccionada(self):
        selected = self.tree_prov.selection()
        if not selected:
            messagebox.showwarning("Advertencia", "Selecciona una lista de la tabla para eliminar.")
            return
        item = self.tree_prov.item(selected[0])['values']
        prov = str(item[0])

        if messagebox.askyesno("Confirmar", f"¿Estás seguro que deseas eliminar TODO el catálogo de '{prov}'?"):
            self.gestor.eliminar_proveedor(prov)
            self.actualizar_tabla_proveedores()
            self.actualizar_combo_proveedores_busqueda()
            messagebox.showinfo("Éxito", f"La lista del proveedor '{prov}' ha sido eliminada.")

    def cargar_excel(self):
        prov = self.entry_proveedor.get().strip()
        if not prov:
            messagebox.showerror("Error", "Ingresa el nombre del proveedor primero.")
            return
        ruta = filedialog.askopenfilename(
            title="Seleccionar lista de precios en Excel",
            filetypes=[("Archivos Excel", "*.xlsx *.xls *.xlsm *.xlsb"), ("Todos los archivos", "*.*")]
        )
        if ruta:
            try:
                cond_iva_sel = self.combo_iva_carga.get()
                res = self.gestor.cargar_excel(ruta, prov, condicion_iva_manual=cond_iva_sel)
                cant = res["cantidad"]
                iva_estado = res["iva"]
                origen_iva = res["origen_iva"]

                self.actualizar_tabla_proveedores()
                self.actualizar_combo_proveedores_busqueda()
                self.actualizar_tabla_carrito()

                if iva_estado == "IVA Incluido":
                    detalle_iva_msg = f"✅ ESTE PROVEEDOR TIENE IVA INCLUIDO\n({origen_iva})"
                    self.lbl_estado_iva_carga.configure(
                        text=f"Última carga ({prov}): ✅ Precios CON IVA INCLUIDO ({origen_iva})",
                        text_color="#1e8449"
                    )
                elif "Sin IVA" in iva_estado:
                    detalle_iva_msg = f"⚠️ ESTE PROVEEDOR NO INCLUYE IVA (Precios + IVA)\n({origen_iva})"
                    self.lbl_estado_iva_carga.configure(
                        text=f"Última carga ({prov}): ⚠️ Precios SIN IVA / + IVA ({origen_iva})",
                        text_color="#b9770e"
                    )
                else:
                    detalle_iva_msg = (
                        "ℹ️ LA PLANILLA EXCEL NO ACLARA SI INCLUYE IVA O NO.\n"
                        "Puedes indicarlo ahora con el botón 'Cambiar Condición IVA'."
                    )
                    self.lbl_estado_iva_carga.configure(
                        text=f"Última carga ({prov}): ℹ️ Condición de IVA no aclarada en el Excel.",
                        text_color="#2c3e50"
                    )

                total_prov = res.get("total_proveedor", cant)
                messagebox.showinfo(
                    "Lista Cargada",
                    f"Lista de '{prov}' cargada correctamente.\n"
                    f"Artículos procesados del Excel: {cant}\n"
                    f"Total de artículos activos del proveedor: {total_prov} (100% cargados, sin omisiones).\n\n"
                    f"{detalle_iva_msg}"
                )
            except Exception as e:
                messagebox.showerror("Error al leer Excel", f"No se pudo cargar la lista:\n{e}")

    # =========================================================================
    # PESTAÑA 2: BUSCAR Y COMPARAR (BÚSQUEDA EN TIEMPO REAL)
    # =========================================================================
    def crear_pestana_buscar(self):
        frame = ctk.CTkFrame(self.tabs["tab2"])
        frame.pack(fill="both", expand=True, padx=15, pady=15)

        top_frame = ctk.CTkFrame(frame, fg_color="transparent")
        top_frame.pack(fill="x", padx=10, pady=(10, 4))

        ctk.CTkLabel(top_frame, text="Buscar:", font=ctk.CTkFont(weight="bold")).pack(side="left", padx=(0, 4))
        self.entry_busq = ctk.CTkEntry(top_frame, placeholder_text="Código o descripción...", width=230)
        self.entry_busq.pack(side="left", padx=4)
        self.entry_busq.bind("<Return>", lambda e: self.ejecutar_busqueda())
        self.entry_busq.bind("<KeyRelease>", self._on_busq_comparar_keyrelease)

        ctk.CTkLabel(top_frame, text="Proveedor:").pack(side="left", padx=(10, 4))
        self.combo_prov_busq = ctk.CTkOptionMenu(
            top_frame,
            values=["Todos"],
            command=lambda choice: self.ejecutar_busqueda(),
            width=165
        )
        self.combo_prov_busq.pack(side="left", padx=4)

        ctk.CTkLabel(top_frame, text="IVA %:").pack(side="left", padx=(8, 3))
        self.combo_alicuota_iva = ctk.CTkOptionMenu(
            top_frame,
            values=["21%", "10.5%", "27%"],
            command=lambda choice: self.ejecutar_busqueda(),
            width=78
        )
        self.combo_alicuota_iva.set("21%")
        self.combo_alicuota_iva.pack(side="left", padx=3)

        btn_busq = ctk.CTkButton(top_frame, text="🔍 Buscar", width=95, command=self.ejecutar_busqueda)
        btn_busq.pack(side="left", padx=(8, 4))

        self.lbl_total_resultados = ctk.CTkLabel(
            top_frame,
            text="0 artículos",
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color="#1f618d"
        )
        self.lbl_total_resultados.pack(side="right", padx=(6, 4))

        table_frame = ctk.CTkFrame(frame)
        table_frame.pack(fill="both", expand=True, padx=10, pady=6)

        columns = ("Codigo", "Descripcion", "Precio_Sin_IVA", "Precio_Con_IVA", "IVA", "Proveedor")
        self.tree_res = ttk.Treeview(table_frame, columns=columns, show="headings", height=13)
        self.tree_res.tag_configure("iva_incluido", foreground="#1e8449")
        self.tree_res.tag_configure("sin_iva", foreground="#b9770e")
        self.tree_res.tag_configure("sin_especificar", foreground="#2c3e50")

        self.tree_res.heading("Codigo", text="Código")
        self.tree_res.heading("Descripcion", text="Descripción")
        self.tree_res.heading("Precio_Sin_IVA", text="Precio Sin IVA")
        self.tree_res.heading("Precio_Con_IVA", text="Precio Con IVA")
        self.tree_res.heading("IVA", text="Lista (IVA)")
        self.tree_res.heading("Proveedor", text="Proveedor")

        self.tree_res.column("Codigo", width=110, anchor="center")
        self.tree_res.column("Descripcion", width=335)
        self.tree_res.column("Precio_Sin_IVA", width=115, anchor="e")
        self.tree_res.column("Precio_Con_IVA", width=115, anchor="e")
        self.tree_res.column("IVA", width=130, anchor="center")
        self.tree_res.column("Proveedor", width=165)

        scrollbar = ttk.Scrollbar(table_frame, orient="vertical", command=self.tree_res.yview)
        self.tree_res.configure(yscrollcommand=scrollbar.set)
        self.tree_res.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        bottom_frame = ctk.CTkFrame(frame, fg_color="transparent")
        bottom_frame.pack(fill="x", padx=10, pady=8)

        ctk.CTkLabel(bottom_frame, text="Cant:").pack(side="left", padx=(2, 4))
        self.spin_cant = ctk.CTkEntry(bottom_frame, width=55)
        self.spin_cant.insert(0, "1")
        self.spin_cant.pack(side="left", padx=2)

        ctk.CTkLabel(bottom_frame, text="Precio carrito:").pack(side="left", padx=(8, 4))
        self.combo_precio_carrito = ctk.CTkOptionMenu(
            bottom_frame,
            values=["Precio de Lista", "Con IVA", "Sin IVA"],
            width=130
        )
        self.combo_precio_carrito.set("Precio de Lista")
        self.combo_precio_carrito.pack(side="left", padx=2)

        ctk.CTkLabel(bottom_frame, text="Comentario:").pack(side="left", padx=(8, 4))
        self.entry_coment_busq = ctk.CTkEntry(bottom_frame, placeholder_text="Color, medida...", width=170)
        self.entry_coment_busq.pack(side="left", padx=2)

        btn_carrito = ctk.CTkButton(bottom_frame, text="🛒 Al Carrito", width=115, command=self.agregar_carrito)
        btn_carrito.pack(side="left", padx=(8, 4))

        btn_proximos = ctk.CTkButton(
            bottom_frame,
            text="⏳ A Próximos",
            width=115,
            fg_color="#d35400",
            hover_color="#a04000",
            command=self.agregar_proximos
        )
        btn_proximos.pack(side="left", padx=4)

    def _on_busq_comparar_keyrelease(self, event):
        if event.keysym in ("Return", "Up", "Down", "Left", "Right", "Escape"):
            return
        if self._after_busq_comp is not None:
            self.after_cancel(self._after_busq_comp)
        self._after_busq_comp = self.after(120, self.ejecutar_busqueda)

    def actualizar_combo_proveedores_busqueda(self):
        provs = ["Todos"] + self.gestor.obtener_proveedores()
        sel_actual = self.combo_prov_busq.get()
        self.combo_prov_busq.configure(values=provs)
        if sel_actual in provs:
            self.combo_prov_busq.set(sel_actual)
        else:
            self.combo_prov_busq.set("Todos")

    def _obtener_alicuota_iva(self):
        if hasattr(self, "combo_alicuota_iva"):
            try:
                return float(self.combo_alicuota_iva.get().replace("%", "").strip())
            except ValueError:
                return 21.0
        return 21.0

    def ejecutar_busqueda(self):
        termino = self.entry_busq.get().strip()
        prov_filtro = self.combo_prov_busq.get()
        alicuota = self._obtener_alicuota_iva()

        for row in self.tree_res.get_children():
            self.tree_res.delete(row)

        resultados = self.gestor.buscar_y_comparar(termino, prov_filtro, alicuota_iva=alicuota)
        for r in resultados:
            iva_txt = str(r.get('IVA', 'Sin especificar'))
            if iva_txt == "IVA Incluido":
                tag = "iva_incluido"
            elif "Sin IVA" in iva_txt:
                tag = "sin_iva"
            else:
                tag = "sin_especificar"

            sin_iva_val = float(r.get('Precio_Sin_IVA', r['Precio']))
            con_iva_val = r.get('Precio_Con_IVA', None)

            sin_iva_str = f"${sin_iva_val:,.2f}"
            con_iva_str = f"${float(con_iva_val):,.2f}" if con_iva_val is not None else "Definir IVA"

            self.tree_res.insert("", "end", values=(
                str(r['Codigo']),
                str(r['Descripcion']),
                sin_iva_str,
                con_iva_str,
                iva_txt,
                r['Proveedor']
            ), tags=(tag,))

        if hasattr(self, "lbl_total_resultados"):
            total_mostrados = len(resultados)
            self.lbl_total_resultados.configure(
                text=f"{total_mostrados:,} artículo" if total_mostrados == 1 else f"{total_mostrados:,} artículos"
            )

    def _parsear_moneda_ui(self, texto):
        s = str(texto).replace('$', '').replace(',', '').strip()
        try:
            return float(s)
        except ValueError:
            return 0.0

    def agregar_carrito(self):
        selected = self.tree_res.selection()
        if not selected:
            messagebox.showwarning("Advertencia", "Selecciona un producto de la tabla.")
            return
        item = self.tree_res.item(selected[0])['values']
        codigo = str(item[0])
        desc = str(item[1])
        sin_iva_str = str(item[2])
        con_iva_str = str(item[3])
        iva_cond = str(item[4])
        prov = str(item[5])

        precio_sin_iva = self._parsear_moneda_ui(sin_iva_str)
        precio_con_iva = self._parsear_moneda_ui(con_iva_str) if "Definir" not in con_iva_str else precio_sin_iva

        modo_precio = self.combo_precio_carrito.get() if hasattr(self, "combo_precio_carrito") else "Precio de Lista"
        if modo_precio == "Con IVA":
            precio = precio_con_iva
        elif modo_precio == "Sin IVA":
            precio = precio_sin_iva
        else:
            # Precio de Lista original del proveedor
            precio = precio_con_iva if iva_cond == "IVA Incluido" else precio_sin_iva

        try:
            cant = int(self.spin_cant.get())
            if cant <= 0:
                cant = 1
        except ValueError:
            cant = 1
        comentario = self.entry_coment_busq.get().strip()

        self.carrito.agregar_o_actualizar(codigo, desc, prov, precio, cant, comentario=comentario)
        self.proximos.eliminar_si_esta(codigo, desc, prov)

        messagebox.showinfo("Carrito", f"Se añadieron {cant}x '{desc}' (${precio:,.2f} c/u) al carrito de {prov}.")

        self.spin_cant.delete(0, 'end')
        self.spin_cant.insert(0, "1")
        self.entry_coment_busq.delete(0, 'end')
        self.actualizar_tabla_carrito()

    def agregar_proximos(self):
        selected = self.tree_res.selection()
        if not selected:
            messagebox.showwarning("Advertencia", "Selecciona un producto de la tabla.")
            return
        item = self.tree_res.item(selected[0])['values']
        codigo, desc, prov = str(item[0]), str(item[1]), str(item[5])
        try:
            cant = int(self.spin_cant.get())
            if cant <= 0:
                cant = 1
        except ValueError:
            cant = 1

        self.proximos.agregar_o_actualizar(codigo, desc, prov, cant)
        messagebox.showinfo("Próximos Pedidos", f"'{desc}' guardado en Próximos Pedidos de {prov}.")

        self.spin_cant.delete(0, 'end')
        self.spin_cant.insert(0, "1")
        self.actualizar_tabla_proximos()

    # =========================================================================
    # PESTAÑA 3: CARRITO DE PEDIDOS (POR PROVEEDOR Y EXPORTACIÓN PDF)
    # =========================================================================
    def crear_pestana_carrito(self):
        self.frame_main_carrito = ctk.CTkFrame(self.tabs["tab3"])
        self.frame_main_carrito.pack(fill="both", expand=True, padx=15, pady=15)

        header = ctk.CTkFrame(self.frame_main_carrito, fg_color="transparent")
        header.pack(fill="x", padx=10, pady=(5, 5))

        ctk.CTkLabel(
            header,
            text="Carritos de Pedidos por Proveedor",
            font=ctk.CTkFont(size=17, weight="bold")
        ).pack(side="left")

        self.sub_tabview_carrito = ctk.CTkTabview(self.frame_main_carrito)
        self.sub_tabview_carrito.pack(fill="both", expand=True, padx=10, pady=5)

        self.lbl_no_carritos = ctk.CTkLabel(
            self.frame_main_carrito,
            text="No hay proveedores ni productos en el carrito.\nCarga una lista en la Pestaña 1 o agrega productos desde la Pestaña 2.",
            font=ctk.CTkFont(size=14)
        )

    def actualizar_tabla_carrito(self):
        provs_cargados = self.gestor.obtener_proveedores()
        provs_carrito = self.carrito.obtener_proveedores()
        todos_provs = sorted(list(set(provs_cargados + provs_carrito)))

        if not todos_provs:
            self.sub_tabview_carrito.pack_forget()
            self.lbl_no_carritos.pack(expand=True)
            return
        else:
            self.lbl_no_carritos.pack_forget()
            self.sub_tabview_carrito.pack(fill="both", expand=True, padx=10, pady=5)

        for prov in todos_provs:
            tab_name = f"🛒 {prov}"
            try:
                tab_frame = self.sub_tabview_carrito.tab(tab_name)
            except ValueError:
                tab_frame = self.sub_tabview_carrito.add(tab_name)
                self.construir_interfaz_carrito_proveedor(tab_frame, prov)

            self.actualizar_datos_carrito_proveedor(prov)

    def construir_interfaz_carrito_proveedor(self, tab_frame, proveedor):
        table_frame = ctk.CTkFrame(tab_frame)
        table_frame.pack(fill="both", expand=True, pady=(6, 4))

        columns = ("Codigo", "Descripcion", "Precio_Unitario", "Cantidad", "Subtotal", "Comentario")
        tree = ttk.Treeview(table_frame, columns=columns, show="headings", height=11)
        tree.heading("Codigo", text="Código")
        tree.heading("Descripcion", text="Descripción")
        tree.heading("Precio_Unitario", text="Precio U.")
        tree.heading("Cantidad", text="Cant.")
        tree.heading("Subtotal", text="Subtotal")
        tree.heading("Comentario", text="Comentario")

        tree.column("Codigo", width=100, anchor="center")
        tree.column("Descripcion", width=310)
        tree.column("Precio_Unitario", width=95, anchor="e")
        tree.column("Cantidad", width=65, anchor="center")
        tree.column("Subtotal", width=105, anchor="e")
        tree.column("Comentario", width=210)

        scrollbar = ttk.Scrollbar(table_frame, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=scrollbar.set)
        tree.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        row_acciones = ctk.CTkFrame(tab_frame, fg_color="transparent")
        row_acciones.pack(fill="x", pady=(4, 2))

        ctk.CTkLabel(row_acciones, text="Cant:").pack(side="left", padx=(4, 2))
        entry_mod = ctk.CTkEntry(row_acciones, width=52)
        entry_mod.pack(side="left", padx=2)

        ctk.CTkButton(row_acciones, text="Fijar", width=52, command=lambda p=proveedor: self.fijar_cant_prov(p)).pack(side="left", padx=2)
        ctk.CTkButton(row_acciones, text="+1", width=40, command=lambda p=proveedor: self.mod_cant_prov(p, 1)).pack(side="left", padx=2)
        ctk.CTkButton(row_acciones, text="-1", width=40, command=lambda p=proveedor: self.mod_cant_prov(p, -1)).pack(side="left", padx=2)

        ctk.CTkButton(
            row_acciones,
            text="💬 Comentario",
            width=105,
            fg_color="#2980b9",
            hover_color="#1f618d",
            command=lambda p=proveedor: self.editar_comentario_item_prov(p)
        ).pack(side="left", padx=(8, 3))

        ctk.CTkButton(
            row_acciones,
            text="⏳ A Próximos",
            width=110,
            fg_color="#d35400",
            hover_color="#a04000",
            command=lambda p=proveedor: self.mover_carrito_a_proximos_prov(p)
        ).pack(side="left", padx=3)

        ctk.CTkButton(
            row_acciones,
            text="Borrar",
            width=64,
            fg_color="#c0392b",
            hover_color="#922b21",
            command=lambda p=proveedor: self.borrar_item_prov(p)
        ).pack(side="left", padx=3)

        ctk.CTkButton(
            row_acciones,
            text="➕ Artículo Manual",
            width=145,
            fg_color="#16a085",
            hover_color="#117864",
            command=lambda p=proveedor: self.abrir_modal_articulo_manual_prov(p)
        ).pack(side="right", padx=6)

        row_total = ctk.CTkFrame(tab_frame, fg_color="transparent")
        row_total.pack(fill="x", pady=(4, 6))

        lbl_total = ctk.CTkLabel(row_total, text="TOTAL: $0.00", font=ctk.CTkFont(size=15, weight="bold"))
        lbl_total.pack(side="left", padx=6)

        ctk.CTkButton(
            row_total,
            text=f"📄 Finalizar Pedido PDF ({proveedor})",
            fg_color="#27ae60",
            hover_color="#1e8449",
            command=lambda p=proveedor: self.finalizar_compra_prov(p)
        ).pack(side="right", padx=6)

        ctk.CTkButton(
            row_total,
            text="Vaciar Carrito",
            width=105,
            fg_color="gray45",
            hover_color="gray30",
            command=lambda p=proveedor: self.vaciar_carrito_prov(p)
        ).pack(side="right", padx=4)

        self.cart_widgets[proveedor] = {
            "tree": tree,
            "lbl_total": lbl_total,
            "entry_mod": entry_mod
        }

    def actualizar_datos_carrito_proveedor(self, proveedor):
        if proveedor not in self.cart_widgets:
            return
        tree = self.cart_widgets[proveedor]["tree"]
        lbl_total = self.cart_widgets[proveedor]["lbl_total"]

        for row in tree.get_children():
            tree.delete(row)

        resumen, total = self.carrito.obtener_resumen_por_proveedor(proveedor)
        for item in resumen:
            coment = item.get('Comentario', '').strip()
            tree.insert("", "end", values=(
                item['Codigo'],
                item['Descripcion'],
                f"${item['Precio_Unitario']:,.2f}",
                item['Cantidad'],
                f"${item['Subtotal']:,.2f}",
                coment if coment else ""
            ))
        lbl_total.configure(text=f"TOTAL ({proveedor}): ${total:,.2f}")

    def mover_carrito_a_proximos_prov(self, proveedor):
        tree = self.cart_widgets[proveedor]["tree"]
        selected = tree.selection()
        if not selected:
            messagebox.showwarning("Advertencia", f"Selecciona un producto del carrito de {proveedor} para mover a Próximos Pedidos.")
            return

        item = tree.item(selected[0])['values']
        codigo = str(item[0])
        desc = str(item[1])
        cant = int(item[3])

        self.proximos.agregar_o_actualizar(codigo, desc, proveedor, cant)
        self.carrito.eliminar(codigo, desc, proveedor)

        self.actualizar_datos_carrito_proveedor(proveedor)
        self.actualizar_tabla_proximos()
        messagebox.showinfo("Próximos Pedidos", f"Se movió '{desc}' ({cant} u.) a Próximos Pedidos de {proveedor}.")

    def abrir_modal_articulo_manual_prov(self, proveedor):
        dialog = ctk.CTkToplevel(self)
        dialog.title(f"Agregar Artículo Manual - {proveedor}")
        dialog.geometry("500x360")
        dialog.resizable(False, False)
        dialog.transient(self)
        dialog.grab_set()

        ctk.CTkLabel(
            dialog,
            text=f"Cargar artículo fuera de lista para: {proveedor}",
            font=ctk.CTkFont(size=14, weight="bold")
        ).pack(padx=20, pady=(15, 10), anchor="w")

        form = ctk.CTkFrame(dialog, fg_color="transparent")
        form.pack(fill="x", padx=20, pady=4)
        form.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(form, text="Código:").grid(row=0, column=0, padx=(0, 10), pady=6, sticky="w")
        entry_cod = ctk.CTkEntry(form, placeholder_text="Opcional (si se deja vacío será S/C)")
        entry_cod.grid(row=0, column=1, pady=6, sticky="ew")

        ctk.CTkLabel(form, text="Descripción (*):").grid(row=1, column=0, padx=(0, 10), pady=6, sticky="w")
        entry_desc = ctk.CTkEntry(form, placeholder_text="Nombre o detalle del producto...")
        entry_desc.grid(row=1, column=1, pady=6, sticky="ew")

        ctk.CTkLabel(form, text="Cantidad (*):").grid(row=2, column=0, padx=(0, 10), pady=6, sticky="w")
        entry_cant = ctk.CTkEntry(form, width=100)
        entry_cant.insert(0, "1")
        entry_cant.grid(row=2, column=1, pady=6, sticky="w")

        ctk.CTkLabel(form, text="Precio U.:").grid(row=3, column=0, padx=(0, 10), pady=6, sticky="w")
        entry_precio = ctk.CTkEntry(form, placeholder_text="Opcional (ej: 1500 o dejar vacío)")
        entry_precio.grid(row=3, column=1, pady=6, sticky="ew")

        ctk.CTkLabel(form, text="Comentario:").grid(row=4, column=0, padx=(0, 10), pady=6, sticky="w")
        entry_com = ctk.CTkEntry(form, placeholder_text="Opcional (medida, color, marca...)")
        entry_com.grid(row=4, column=1, pady=6, sticky="ew")

        entry_desc.focus()

        def guardar():
            desc = entry_desc.get().strip()
            if not desc:
                messagebox.showwarning("Campo requerido", "Ingresa la descripción del artículo.", parent=dialog)
                entry_desc.focus()
                return

            cod = entry_cod.get().strip() or "S/C"

            try:
                cant = int(entry_cant.get().strip())
                if cant <= 0:
                    raise ValueError()
            except ValueError:
                messagebox.showwarning("Cantidad inválida", "Ingresa una cantidad entera mayor a 0.", parent=dialog)
                entry_cant.focus()
                return

            precio_txt = entry_precio.get().strip().replace("$", "").replace(",", ".")
            if not precio_txt:
                precio = 0.0
            else:
                try:
                    precio = float(precio_txt)
                    if precio < 0:
                        raise ValueError()
                except ValueError:
                    messagebox.showwarning("Precio inválido", "Ingresa un precio válido o déjalo vacío.", parent=dialog)
                    entry_precio.focus()
                    return

            comentario = entry_com.get().strip()

            self.carrito.agregar_o_actualizar(cod, desc, proveedor, precio, cant, comentario=comentario)
            self.actualizar_datos_carrito_proveedor(proveedor)
            dialog.destroy()

        dialog.bind("<Return>", lambda e: guardar())

        btn_box = ctk.CTkFrame(dialog, fg_color="transparent")
        btn_box.pack(pady=16)

        ctk.CTkButton(
            btn_box,
            text="🛒 Agregar al Carrito",
            fg_color="#27ae60",
            hover_color="#1e8449",
            command=guardar
        ).pack(side="left", padx=8)

        ctk.CTkButton(
            btn_box,
            text="Cancelar",
            fg_color="gray45",
            command=dialog.destroy
        ).pack(side="left", padx=8)

    def editar_comentario_item_prov(self, proveedor):
        tree = self.cart_widgets[proveedor]["tree"]
        selected = tree.selection()
        if not selected:
            messagebox.showwarning("Advertencia", f"Selecciona un producto del carrito de {proveedor} para comentar.")
            return
        item = tree.item(selected[0])['values']
        codigo, desc = str(item[0]), str(item[1])
        coment_actual = self.carrito.get_comentario(codigo, desc, proveedor)

        dialog = ctk.CTkToplevel(self)
        dialog.title("Comentario del Producto")
        dialog.geometry("460x200")
        dialog.transient(self)
        dialog.grab_set()

        ctk.CTkLabel(dialog, text=f"Producto: {desc[:55]}", font=ctk.CTkFont(weight="bold")).pack(padx=20, pady=(15, 5), anchor="w")
        ctk.CTkLabel(dialog, text="Escribe un comentario (déjalo vacío para quitarlo):").pack(padx=20, pady=(0, 8), anchor="w")

        entry = ctk.CTkEntry(dialog, width=410)
        entry.insert(0, coment_actual)
        entry.pack(padx=20, pady=5)
        entry.focus()

        def guardar():
            nuevo = entry.get().strip()
            self.carrito.set_comentario(codigo, desc, proveedor, nuevo)
            self.actualizar_datos_carrito_proveedor(proveedor)
            dialog.destroy()

        entry.bind("<Return>", lambda e: guardar())

        btn_box = ctk.CTkFrame(dialog, fg_color="transparent")
        btn_box.pack(pady=15)
        ctk.CTkButton(btn_box, text="Guardar Comentario", command=guardar).pack(side="left", padx=8)
        ctk.CTkButton(btn_box, text="Cancelar", fg_color="gray45", command=dialog.destroy).pack(side="left", padx=8)

    def fijar_cant_prov(self, proveedor):
        tree = self.cart_widgets[proveedor]["tree"]
        entry = self.cart_widgets[proveedor]["entry_mod"]
        selected = tree.selection()
        if not selected:
            messagebox.showwarning("Advertencia", f"Selecciona un producto del carrito de {proveedor}.")
            return
        try:
            nueva_cant = int(entry.get())
        except ValueError:
            messagebox.showwarning("Error", "Ingresa un número entero válido.")
            return

        item = tree.item(selected[0])['values']
        codigo, desc, precio_str = str(item[0]), str(item[1]), str(item[2])
        precio = self._parsear_moneda_ui(precio_str)

        self.carrito.set_cantidad_exacta(codigo, desc, proveedor, precio, nueva_cant)
        entry.delete(0, 'end')
        self.actualizar_datos_carrito_proveedor(proveedor)

    def mod_cant_prov(self, proveedor, delta):
        tree = self.cart_widgets[proveedor]["tree"]
        selected = tree.selection()
        if not selected:
            messagebox.showwarning("Advertencia", f"Selecciona un producto del carrito de {proveedor}.")
            return
        item = tree.item(selected[0])['values']
        codigo, desc, precio_str = str(item[0]), str(item[1]), str(item[2])
        precio = self._parsear_moneda_ui(precio_str)

        self.carrito.agregar_o_actualizar(codigo, desc, proveedor, precio, delta)
        self.actualizar_datos_carrito_proveedor(proveedor)

    def borrar_item_prov(self, proveedor):
        tree = self.cart_widgets[proveedor]["tree"]
        selected = tree.selection()
        if not selected:
            messagebox.showwarning("Advertencia", f"Selecciona un producto del carrito de {proveedor}.")
            return
        item = tree.item(selected[0])['values']
        codigo, desc = str(item[0]), str(item[1])

        self.carrito.eliminar(codigo, desc, proveedor)
        self.actualizar_datos_carrito_proveedor(proveedor)

    def vaciar_carrito_prov(self, proveedor):
        if messagebox.askyesno("Confirmación", f"¿Vaciar el carrito de {proveedor}?"):
            self.carrito.vaciar_proveedor(proveedor)
            self.actualizar_datos_carrito_proveedor(proveedor)

    def finalizar_compra_prov(self, proveedor):
        resumen, total = self.carrito.obtener_resumen_por_proveedor(proveedor)
        if not resumen:
            messagebox.showwarning("Advertencia", f"El carrito de {proveedor} está vacío.")
            return

        fecha_hoy_archivo = datetime.datetime.now().strftime("%Y-%m-%d")
        ruta = filedialog.asksaveasfilename(
            defaultextension=".pdf",
            initialfile=f"Pedido_{proveedor}_{fecha_hoy_archivo}.pdf",
            filetypes=[("Archivo PDF", "*.pdf")]
        )
        if ruta:
            try:
                fecha_emision = datetime.datetime.now().strftime("%d/%m/%Y %H:%M")
                self.empresa_info = EstadoSistema.cargar_empresa()
                Exportador.generar_pdf(
                    self.carrito,
                    self.proximos,
                    empresa_info=self.empresa_info,
                    ruta_salida=ruta,
                    proveedor_filtro=proveedor,
                    fecha_emision=fecha_emision
                )

                cant_articulos = sum(item['Cantidad'] for item in resumen)
                detalle_orden = [
                    {
                        "codigo": item["Codigo"],
                        "descripcion": item["Descripcion"],
                        "cantidad": item["Cantidad"],
                        "precio_unitario": item["Precio_Unitario"],
                        "subtotal": item["Subtotal"],
                        "comentario": item.get("Comentario", "")
                    }
                    for item in resumen
                ]

                self.historial_ordenes.append({
                    "fecha": fecha_emision,
                    "proveedor": proveedor,
                    "articulos": cant_articulos,
                    "total": total,
                    "archivo": os.path.basename(ruta),
                    "detalle": detalle_orden
                })

                self.carrito.vaciar_proveedor(proveedor)
                self.actualizar_datos_carrito_proveedor(proveedor)
                self.guardar_estado_actual()

                messagebox.showinfo("Éxito", f"¡Pedido PDF para {proveedor} generado con éxito!\nGuardado en:\n{ruta}")
            except Exception as e:
                messagebox.showerror("Error de Exportación PDF", str(e))

    # =========================================================================
    # PESTAÑA 4: PRÓXIMOS PEDIDOS (SEPARADO POR PROVEEDOR)
    # =========================================================================
    def crear_pestana_proximos(self):
        self.frame_main_proximos = ctk.CTkFrame(self.tabs["tab4"])
        self.frame_main_proximos.pack(fill="both", expand=True, padx=15, pady=15)

        header = ctk.CTkFrame(self.frame_main_proximos, fg_color="transparent")
        header.pack(fill="x", padx=10, pady=(5, 5))

        ctk.CTkLabel(
            header,
            text="Próximos Pedidos (Faltantes Separados por Proveedor)",
            font=ctk.CTkFont(size=17, weight="bold")
        ).pack(side="left")

        self.sub_tabview_proximos = ctk.CTkTabview(self.frame_main_proximos)
        self.sub_tabview_proximos.pack(fill="both", expand=True, padx=10, pady=5)

        self.lbl_no_proximos = ctk.CTkLabel(
            self.frame_main_proximos,
            text="No hay artículos pendientes en Próximos Pedidos.\nPuedes agregar faltantes desde la Pestaña 2 (Buscar y Comparar).",
            font=ctk.CTkFont(size=14)
        )

    def actualizar_tabla_proximos(self):
        provs_cargados = self.gestor.obtener_proveedores()
        provs_prox = self.proximos.obtener_proveedores()
        todos_provs = sorted(list(set(provs_cargados + provs_prox)))

        if not todos_provs:
            self.sub_tabview_proximos.pack_forget()
            self.lbl_no_proximos.pack(expand=True)
            return
        else:
            self.lbl_no_proximos.pack_forget()
            self.sub_tabview_proximos.pack(fill="both", expand=True, padx=10, pady=5)

        for prov in todos_provs:
            tab_name = f"⏳ {prov}"
            try:
                tab_frame = self.sub_tabview_proximos.tab(tab_name)
            except ValueError:
                tab_frame = self.sub_tabview_proximos.add(tab_name)
                self.construir_interfaz_proximos_proveedor(tab_frame, prov)

            self.actualizar_datos_proximos_proveedor(prov)

    def construir_interfaz_proximos_proveedor(self, tab_frame, proveedor):
        table_frame = ctk.CTkFrame(tab_frame)
        table_frame.pack(fill="both", expand=True, pady=8)

        columns = ("Codigo", "Descripcion", "Cantidad")
        tree = ttk.Treeview(table_frame, columns=columns, show="headings", height=11)
        tree.heading("Codigo", text="Código")
        tree.heading("Descripcion", text="Descripción del Artículo Pendiente")
        tree.heading("Cantidad", text="Cantidad Pendiente")

        tree.column("Codigo", width=140, anchor="center")
        tree.column("Descripcion", width=520)
        tree.column("Cantidad", width=150, anchor="center")

        scrollbar = ttk.Scrollbar(table_frame, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=scrollbar.set)
        tree.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        bottom_frame = ctk.CTkFrame(tab_frame, fg_color="transparent")
        bottom_frame.pack(fill="x", pady=8)

        ctk.CTkButton(bottom_frame, text="+1 Sumar", width=85, command=lambda p=proveedor: self.mod_cant_prox_prov(p, 1)).pack(side="left", padx=4)
        ctk.CTkButton(bottom_frame, text="-1 Restar", width=85, command=lambda p=proveedor: self.mod_cant_prox_prov(p, -1)).pack(side="left", padx=4)
        ctk.CTkButton(
            bottom_frame,
            text="Borrar",
            width=80,
            fg_color="#c0392b",
            hover_color="#922b21",
            command=lambda p=proveedor: self.borrar_item_prox_prov(p)
        ).pack(side="left", padx=4)

        ctk.CTkButton(
            bottom_frame,
            text=f"🛒 Mover al Carrito de {proveedor}",
            fg_color="#27ae60",
            hover_color="#1e8449",
            command=lambda p=proveedor: self.pasar_proximo_a_carrito_prov(p)
        ).pack(side="right", padx=8)

        ctk.CTkButton(
            bottom_frame,
            text="📄 Exportar PDF Pendientes",
            fg_color="#d35400",
            hover_color="#a04000",
            command=lambda p=proveedor: self.exportar_proximos_pdf_prov(p)
        ).pack(side="right", padx=4)

        self.prox_widgets[proveedor] = {"tree": tree}

    def actualizar_datos_proximos_proveedor(self, proveedor):
        if proveedor not in self.prox_widgets:
            return
        tree = self.prox_widgets[proveedor]["tree"]
        for row in tree.get_children():
            tree.delete(row)

        lista = self.proximos.obtener_lista_por_proveedor(proveedor)
        for art in lista:
            tree.insert("", "end", values=(art['Codigo'], art['Descripcion'], art['Cantidad']))

    def mod_cant_prox_prov(self, proveedor, delta):
        tree = self.prox_widgets[proveedor]["tree"]
        selected = tree.selection()
        if not selected:
            messagebox.showwarning("Advertencia", f"Selecciona un artículo pendiente de {proveedor}.")
            return
        item = tree.item(selected[0])['values']
        codigo, desc = str(item[0]), str(item[1])
        self.proximos.agregar_o_actualizar(codigo, desc, proveedor, delta)
        self.actualizar_datos_proximos_proveedor(proveedor)

    def borrar_item_prox_prov(self, proveedor):
        tree = self.prox_widgets[proveedor]["tree"]
        selected = tree.selection()
        if not selected:
            messagebox.showwarning("Advertencia", f"Selecciona un artículo pendiente de {proveedor}.")
            return
        item = tree.item(selected[0])['values']
        codigo, desc = str(item[0]), str(item[1])
        self.proximos.eliminar(codigo, desc, proveedor)
        self.actualizar_datos_proximos_proveedor(proveedor)

    def pasar_proximo_a_carrito_prov(self, proveedor):
        tree = self.prox_widgets[proveedor]["tree"]
        selected = tree.selection()
        if not selected:
            messagebox.showwarning("Advertencia", f"Selecciona un artículo pendiente de {proveedor}.")
            return
        item = tree.item(selected[0])['values']
        codigo, desc, cant = str(item[0]), str(item[1]), int(item[2])

        precio = 0.0
        if not self.gestor.catalogo.empty:
            match = self.gestor.catalogo[
                (self.gestor.catalogo['Codigo'] == codigo) & (self.gestor.catalogo['Proveedor'] == proveedor)
            ]
            if not match.empty:
                precio = float(match.iloc[0]['Precio'])
            else:
                match_desc = self.gestor.catalogo[
                    (self.gestor.catalogo['Descripcion'] == desc) & (self.gestor.catalogo['Proveedor'] == proveedor)
                ]
                if not match_desc.empty:
                    precio = float(match_desc.iloc[0]['Precio'])

        self.carrito.agregar_o_actualizar(codigo, desc, proveedor, precio, cant)
        self.proximos.eliminar(codigo, desc, proveedor)
        self.actualizar_datos_proximos_proveedor(proveedor)
        self.actualizar_tabla_carrito()
        messagebox.showinfo("Carrito", f"Se movió '{desc}' al carrito de {proveedor}.")

    def exportar_proximos_pdf_prov(self, proveedor):
        pendientes = self.proximos.obtener_lista_por_proveedor(proveedor)
        if not pendientes:
            messagebox.showwarning("Advertencia", f"No hay artículos pendientes para {proveedor}.")
            return
        fecha_hoy_archivo = datetime.datetime.now().strftime("%Y-%m-%d")
        ruta = filedialog.asksaveasfilename(
            defaultextension=".pdf",
            initialfile=f"Proximos_Pedidos_{proveedor}_{fecha_hoy_archivo}.pdf",
            filetypes=[("Archivo PDF", "*.pdf")]
        )
        if ruta:
            try:
                self.empresa_info = EstadoSistema.cargar_empresa()
                Exportador.generar_pdf_proximos_pedidos(
                    self.proximos,
                    empresa_info=self.empresa_info,
                    ruta_salida=ruta,
                    proveedor_filtro=proveedor
                )
                messagebox.showinfo("Éxito", f"PDF de artículos pendientes de {proveedor} exportado en:\n{ruta}")
            except Exception as e:
                messagebox.showerror("Error de Exportación PDF", str(e))

    # =========================================================================
    # PESTAÑA 5: HISTORIAL DE PEDIDOS
    # =========================================================================
    def crear_pestana_historial(self):
        frame = ctk.CTkFrame(self.tabs["tab5"])
        frame.pack(fill="both", expand=True, padx=15, pady=15)

        ctk.CTkLabel(
            frame,
            text="Registro Histórico de Pedidos Enviados",
            font=ctk.CTkFont(size=17, weight="bold")
        ).pack(pady=(10, 2))

        ctk.CTkLabel(
            frame,
            text="💡 Haz doble clic sobre cualquier pedido de la lista para ver los artículos enviados en esa orden.",
            font=ctk.CTkFont(size=12),
            text_color="#5dade2"
        ).pack(pady=(0, 10))

        table_frame = ctk.CTkFrame(frame)
        table_frame.pack(fill="both", expand=True, padx=15, pady=8)

        columns = ("Fecha", "Proveedor", "Articulos", "Total", "Archivo")
        self.tree_hist = ttk.Treeview(table_frame, columns=columns, show="headings", height=13)
        self.tree_hist.heading("Fecha", text="Fecha de Emisión")
        self.tree_hist.heading("Proveedor", text="Proveedor")
        self.tree_hist.heading("Articulos", text="Cant. Unidades")
        self.tree_hist.heading("Total", text="Monto Estimado ($)")
        self.tree_hist.heading("Archivo", text="Archivo PDF Generado")

        self.tree_hist.column("Fecha", width=160, anchor="center")
        self.tree_hist.column("Proveedor", width=200)
        self.tree_hist.column("Articulos", width=130, anchor="center")
        self.tree_hist.column("Total", width=140, anchor="e")
        self.tree_hist.column("Archivo", width=260)

        scrollbar = ttk.Scrollbar(table_frame, orient="vertical", command=self.tree_hist.yview)
        self.tree_hist.configure(yscrollcommand=scrollbar.set)
        self.tree_hist.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        self.tree_hist.bind("<Double-1>", self.abrir_detalle_pedido_historial)

        btn_box = ctk.CTkFrame(frame, fg_color="transparent")
        btn_box.pack(pady=10)

        ctk.CTkButton(
            btn_box,
            text="👁️ Ver Artículos del Pedido Seleccionado",
            command=lambda: self.abrir_detalle_pedido_historial(None)
        ).pack(side="left", padx=8)

        ctk.CTkButton(
            btn_box,
            text="🗑️ Limpiar Historial",
            fg_color="#c0392b",
            hover_color="#922b21",
            command=self.limpiar_historial
        ).pack(side="left", padx=8)

    def actualizar_tabla_historial(self):
        for row in self.tree_hist.get_children():
            self.tree_hist.delete(row)

        total_regs = len(self.historial_ordenes)
        for idx_rev, registro in enumerate(reversed(self.historial_ordenes)):
            real_idx = total_regs - 1 - idx_rev
            prov = registro.get('proveedor', 'Varios')
            self.tree_hist.insert("", "end", iid=str(real_idx), values=(
                registro['fecha'],
                prov,
                registro['articulos'],
                f"${registro['total']:,.2f}",
                registro['archivo']
            ))

    def abrir_detalle_pedido_historial(self, event):
        selected = self.tree_hist.selection()
        if not selected:
            if event is None:
                messagebox.showwarning("Advertencia", "Selecciona un pedido del historial para ver su detalle.")
            return

        real_idx = int(selected[0])
        if real_idx < 0 or real_idx >= len(self.historial_ordenes):
            return

        registro = self.historial_ordenes[real_idx]
        detalle = registro.get("detalle", [])

        modal = ctk.CTkToplevel(self)
        modal.title(f"Detalle del Pedido - {registro.get('proveedor', '')} ({registro.get('fecha', '')})")
        modal.geometry("880x520")
        modal.transient(self)
        modal.grab_set()

        info_top = ctk.CTkFrame(modal)
        info_top.pack(fill="x", padx=15, pady=12)

        ctk.CTkLabel(
            info_top,
            text=f"Proveedor: {registro.get('proveedor', 'N/A')}   |   Fecha: {registro.get('fecha', 'N/A')}",
            font=ctk.CTkFont(size=14, weight="bold")
        ).pack(anchor="w", padx=12, pady=(8, 2))

        ctk.CTkLabel(
            info_top,
            text=f"Archivo: {registro.get('archivo', '')}   |   Total del Pedido: ${registro.get('total', 0):,.2f}",
            font=ctk.CTkFont(size=12),
            text_color="gray75"
        ).pack(anchor="w", padx=12, pady=(0, 8))

        if not detalle:
            ctk.CTkLabel(
                modal,
                text="Este registro histórico es anterior a la actualización y no contiene el listado detallado de artículos.",
                font=ctk.CTkFont(size=13)
            ).pack(expand=True)
        else:
            t_frame = ctk.CTkFrame(modal)
            t_frame.pack(fill="both", expand=True, padx=15, pady=5)

            cols = ("Codigo", "Descripcion", "Cantidad", "Precio_Unitario", "Subtotal", "Comentario")
            tree_det = ttk.Treeview(t_frame, columns=cols, show="headings")
            tree_det.heading("Codigo", text="Código")
            tree_det.heading("Descripcion", text="Descripción")
            tree_det.heading("Cantidad", text="Cant.")
            tree_det.heading("Precio_Unitario", text="Precio U.")
            tree_det.heading("Subtotal", text="Subtotal")
            tree_det.heading("Comentario", text="Comentario")

            tree_det.column("Codigo", width=100, anchor="center")
            tree_det.column("Descripcion", width=310)
            tree_det.column("Cantidad", width=65, anchor="center")
            tree_det.column("Precio_Unitario", width=95, anchor="e")
            tree_det.column("Subtotal", width=105, anchor="e")
            tree_det.column("Comentario", width=180)

            sb = ttk.Scrollbar(t_frame, orient="vertical", command=tree_det.yview)
            tree_det.configure(yscrollcommand=sb.set)
            tree_det.pack(side="left", fill="both", expand=True)
            sb.pack(side="right", fill="y")

            for d in detalle:
                coment = str(d.get("comentario", "") or "").strip()
                tree_det.insert("", "end", values=(
                    d.get("codigo", "S/C"),
                    d.get("descripcion", ""),
                    d.get("cantidad", 0),
                    f"${float(d.get('precio_unitario', 0)):,.2f}",
                    f"${float(d.get('subtotal', 0)):,.2f}",
                    coment if coment else ""
                ))

        ctk.CTkButton(modal, text="Cerrar Vista", command=modal.destroy).pack(pady=12)

    def limpiar_historial(self):
        if messagebox.askyesno("Confirmación", "¿Estás seguro que deseas borrar todo el historial? Esto no borrará los PDFs guardados."):
            self.historial_ordenes = []
            self.guardar_estado_actual()
            self.actualizar_tabla_historial()

    # =========================================================================
    # PESTAÑA 6: DATOS DE EMPRESA Y LOGO PARA EL PDF
    # =========================================================================
    def crear_pestana_empresa(self):
        frame = ctk.CTkFrame(self.tabs["tab6"])
        frame.pack(fill="both", expand=True, padx=15, pady=15)

        ctk.CTkLabel(
            frame,
            text="Datos del Solicitante y Logo del PDF",
            font=ctk.CTkFont(size=17, weight="bold")
        ).pack(pady=(12, 4))

        ctk.CTkLabel(
            frame,
            text="Estos datos aparecerán en el encabezado superior de todos los pedidos PDF exportados junto a tu logo.",
            font=ctk.CTkFont(size=12),
            text_color="gray70"
        ).pack(pady=(0, 15))

        form = ctk.CTkFrame(frame)
        form.pack(padx=40, pady=10, fill="x")
        form.grid_columnconfigure(1, weight=1)

        campos = [
            ("Nombre de la Empresa:", "nombre", "Ej: Mi Comercio S.A."),
            ("Teléfono:", "telefono", "Ej: +54 9 11 0000-0000"),
            ("Correo Electrónico:", "correo", "Ej: compras@micomercio.com"),
            ("Dirección del Comercio:", "direccion", "Ej: Av. Principal 123, Ciudad")
        ]

        self.entries_empresa = {}
        for row_idx, (label_txt, key, placeholder) in enumerate(campos):
            ctk.CTkLabel(form, text=label_txt, font=ctk.CTkFont(weight="bold")).grid(
                row=row_idx, column=0, padx=15, pady=10, sticky="w"
            )
            ent = ctk.CTkEntry(form, placeholder_text=placeholder, width=420)
            ent.grid(row=row_idx, column=1, padx=15, pady=10, sticky="ew")
            self.entries_empresa[key] = ent

        ctk.CTkButton(
            frame,
            text="💾 Guardar Datos de la Empresa",
            fg_color="#27ae60",
            hover_color="#1e8449",
            command=self.guardar_datos_empresa
        ).pack(pady=15)

        logo_box = ctk.CTkFrame(frame)
        logo_box.pack(padx=40, pady=10, fill="x")

        ctk.CTkLabel(
            logo_box,
            text="🖼️ Configuración del Logo (Esquina Superior Derecha del PDF):",
            font=ctk.CTkFont(size=14, weight="bold")
        ).pack(anchor="w", padx=15, pady=(10, 4))

        self.lbl_estado_logo = ctk.CTkLabel(logo_box, text="", font=ctk.CTkFont(size=12))
        self.lbl_estado_logo.pack(anchor="w", padx=15, pady=(0, 10))

    def actualizar_vista_empresa(self):
        self.empresa_info = EstadoSistema.cargar_empresa()
        for key, ent in self.entries_empresa.items():
            ent.delete(0, 'end')
            ent.insert(0, self.empresa_info.get(key, ""))

        logo_ruta = Exportador._buscar_logo()
        logo_encontrado = os.path.basename(logo_ruta) if logo_ruta else None

        if logo_encontrado:
            self.lbl_estado_logo.configure(
                text=f"✅ Logo activo detectado: '{logo_encontrado}'. Para cambiarlo, simplemente reemplaza ese archivo de imagen en la carpeta del programa."
            )
        else:
            self.lbl_estado_logo.configure(
                text="⚠️ No se encontró 'logo.png' en la carpeta. Coloca una imagen llamada 'logo.png' junto a main.py para que salga en el PDF."
            )

    def guardar_datos_empresa(self):
        info = {key: ent.get().strip() for key, ent in self.entries_empresa.items()}
        EstadoSistema.guardar_empresa(info)
        self.empresa_info = info
        messagebox.showinfo("Éxito", "Datos de la empresa guardados correctamente.")
