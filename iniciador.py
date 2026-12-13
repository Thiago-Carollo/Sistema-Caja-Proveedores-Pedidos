import ctypes
import os
import subprocess
import sys
import threading
import tkinter as tk
from tkinter import messagebox
import customtkinter as ctk


def directorio_base():
    """Devuelve la carpeta raíz donde reside el iniciador."""
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


BASE_DIR = directorio_base()

# Cada módulo corre en su propia carpeta y con su propia base de datos, sin duplicar funciones.
MODULOS = {
    "caja": {
        "nombre": "Control de Caja",
        "boton": "Abrir Caja",
        "descripcion": "Apertura y cierre de turnos, ingresos, egresos por categoría (incluye pagos), anulación, historial y PDF de cierre.",
        "carpetas": ["Control_Caja", "Control de Caja"],
        "scripts": ["app.py"],
        "color": "#B45309",
        "hover": "#92400E",
    },
    "proveedores": {
        "nombre": "Control de Proveedores",
        "boton": "Abrir Proveedores",
        "descripcion": "Gestión exclusiva de proveedores: cuentas corrientes, pedidos, pagos (Transferencia/QR), alertas, calendario y PDF.",
        "carpetas": ["Control_Proveedores", "Control de Proveedores"],
        "scripts": ["app.py", "app_2.py"],
        "color": "#1F6AA5",
        "hover": "#16507D",
    },
    "pedidos": {
        "nombre": "Sistema de Pedidos",
        "boton": "Abrir Pedidos",
        "descripcion": "Importación de listas Excel, detección de códigos e IVA, comparador en tiempo real, carritos y PDF.",
        "carpetas": ["Sistema_Pedidos", "Sistema de Pedidos"],
        "scripts": ["main.py"],
        "color": "#2E7D32",
        "hover": "#1F5A22",
    },
}


def resolver_ejecutable_python(preferir_sin_consola=True):
    """En Windows prefiere pythonw.exe para abrir apps GUI y python.exe para pip."""
    exe = sys.executable or "python"
    if os.name == "nt":
        carpeta = os.path.dirname(exe)
        objetivo = "pythonw.exe" if preferir_sin_consola else "python.exe"
        candidato = os.path.join(carpeta, objetivo)
        if os.path.isfile(candidato):
            return candidato
    return exe


def construir_flags_proceso(exe):
    """Evita abrir ventana de consola negra adicional en Windows."""
    if os.name == "nt" and not exe.lower().endswith("pythonw.exe"):
        return getattr(subprocess, "CREATE_NO_WINDOW", 0)
    return 0


def verificar_ruta_modulo(clave):
    """Devuelve (existe: bool, ruta_script: str, carpeta: str)."""
    cfg = MODULOS[clave]
    for nombre_carpeta in cfg["carpetas"]:
        carpeta = os.path.join(BASE_DIR, nombre_carpeta)
        for nombre_script in cfg["scripts"]:
            ruta_script = os.path.join(carpeta, nombre_script)
            if os.path.isfile(ruta_script):
                return True, ruta_script, carpeta

    carpeta_def = os.path.join(BASE_DIR, cfg["carpetas"][0])
    ruta_def = os.path.join(carpeta_def, cfg["scripts"][0])
    return False, ruta_def, carpeta_def


class IniciadorSuiteApp(ctk.CTk):
    def __init__(self):
        super().__init__()

        try:
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("suite.comercial.iniciador.2.0")
        except Exception:
            pass

        ctk.set_appearance_mode("System")
        ctk.set_default_color_theme("blue")

        self.title("Suite Comercial - Iniciador")
        self.geometry("960x470")
        self.minsize(880, 440)
        self.resizable(False, False)

        ruta_icono = os.path.join(BASE_DIR, "icono.ico")
        if os.path.isfile(ruta_icono):
            try:
                self.iconbitmap(ruta_icono)
            except Exception:
                pass

        self.procesos = {}
        self.lbl_estados = {}
        self.btn_lanzar = {}
        self.var_cerrar_al_abrir = tk.BooleanVar(value=False)
        self._instalando = False
        self._monitor_id = None

        self._construir_interfaz()
        self.actualizar_estados()
        self.protocol("WM_DELETE_WINDOW", self.al_cerrar)

    def _construir_interfaz(self):
        # Encabezado
        header = ctk.CTkFrame(self, corner_radius=0, fg_color="transparent")
        header.pack(fill="x", padx=26, pady=(22, 10))

        titulo_frame = ctk.CTkFrame(header, fg_color="transparent")
        titulo_frame.pack(side="left", fill="x", expand=True)

        ctk.CTkLabel(
            titulo_frame,
            text="Suite de Gestión Comercial",
            font=ctk.CTkFont(size=24, weight="bold"),
            anchor="w",
        ).pack(anchor="w")

        ctk.CTkLabel(
            titulo_frame,
            text="Elegí qué módulo iniciar o abrí los programas independientes en paralelo",
            font=ctk.CTkFont(size=13),
            text_color=("gray35", "gray70"),
            anchor="w",
        ).pack(anchor="w", pady=(2, 0))

        self.menu_tema = ctk.CTkOptionMenu(
            header,
            values=["Sistema", "Claro", "Oscuro"],
            width=105,
            command=self.cambiar_tema,
        )
        self.menu_tema.set("Sistema")
        self.menu_tema.pack(side="right", anchor="n", pady=4)

        # Tarjetas de módulos (3 columnas)
        cards = ctk.CTkFrame(self, fg_color="transparent")
        cards.pack(fill="both", expand=True, padx=26, pady=8)
        total_mods = len(MODULOS)
        for idx in range(total_mods):
            cards.grid_columnconfigure(idx, weight=1, uniform="mod")
        cards.grid_rowconfigure(0, weight=1)

        for idx, (clave, cfg) in enumerate(MODULOS.items()):
            pad_izq = 0 if idx == 0 else 8
            pad_der = 0 if idx == total_mods - 1 else 8
            card = ctk.CTkFrame(
                cards,
                corner_radius=12,
                border_width=1,
                border_color=("gray78", "gray28"),
            )
            card.grid(row=0, column=idx, sticky="nsew", padx=(pad_izq, pad_der), pady=4)

            ctk.CTkLabel(
                card,
                text=cfg["nombre"],
                font=ctk.CTkFont(size=17, weight="bold"),
                anchor="w",
            ).pack(fill="x", padx=18, pady=(20, 6))

            ctk.CTkLabel(
                card,
                text=cfg["descripcion"],
                font=ctk.CTkFont(size=12),
                text_color=("gray30", "gray72"),
                justify="left",
                wraplength=245,
                anchor="w",
            ).pack(fill="x", padx=18, pady=(0, 14))

            lbl_estado = ctk.CTkLabel(
                card,
                text="● Detenido",
                font=ctk.CTkFont(size=12, weight="bold"),
                text_color=("gray45", "gray60"),
                anchor="w",
            )
            lbl_estado.pack(fill="x", padx=18, pady=(0, 14))
            self.lbl_estados[clave] = lbl_estado

            btn = ctk.CTkButton(
                card,
                text=cfg["boton"],
                height=40,
                font=ctk.CTkFont(size=13, weight="bold"),
                fg_color=cfg["color"],
                hover_color=cfg["hover"],
                command=lambda c=clave: self.lanzar_modulo(c),
            )
            btn.pack(fill="x", side="bottom", padx=18, pady=(6, 18))
            self.btn_lanzar[clave] = btn

        # Barra de acciones rápidas
        acciones = ctk.CTkFrame(self, fg_color="transparent")
        acciones.pack(fill="x", padx=26, pady=(6, 4))

        ctk.CTkButton(
            acciones,
            text="Abrir todos los programas",
            height=36,
            fg_color=("gray25", "gray30"),
            hover_color=("gray15", "gray38"),
            command=self.abrir_todos,
        ).pack(side="left", padx=(0, 10))

        self.btn_deps = ctk.CTkButton(
            acciones,
            text="Verificar dependencias",
            height=36,
            fg_color="transparent",
            border_width=1,
            border_color=("gray55", "gray45"),
            text_color=("gray15", "gray85"),
            hover_color=("gray88", "gray25"),
            command=self.instalar_dependencias,
        )
        self.btn_deps.pack(side="left")

        ctk.CTkCheckBox(
            acciones,
            text="Cerrar al abrir",
            variable=self.var_cerrar_al_abrir,
            font=ctk.CTkFont(size=12),
        ).pack(side="right")

        # Pie de estado
        footer = ctk.CTkFrame(self, fg_color="transparent")
        footer.pack(fill="x", padx=26, pady=(4, 16))

        self.lbl_info = ctk.CTkLabel(
            footer,
            text=f"Carpeta base: {BASE_DIR}",
            font=ctk.CTkFont(size=11),
            text_color=("gray45", "gray60"),
            anchor="w",
        )
        self.lbl_info.pack(fill="x")

    def cambiar_tema(self, valor):
        mapa = {"Sistema": "System", "Claro": "Light", "Oscuro": "Dark"}
        ctk.set_appearance_mode(mapa.get(valor, "System"))

    def esta_en_ejecucion(self, clave):
        proc = self.procesos.get(clave)
        if proc is None:
            return False
        if proc.poll() is None:
            return True
        self.procesos.pop(clave, None)
        return False

    def _hay_ruta_duplicada(self, clave, ruta_script):
        real_actual = os.path.realpath(ruta_script)
        for otra_clave in MODULOS:
            if otra_clave == clave:
                continue
            existe_otra, ruta_otra, _ = verificar_ruta_modulo(otra_clave)
            if existe_otra and os.path.realpath(ruta_otra) == real_actual:
                return MODULOS[otra_clave]["nombre"]
        return None

    def lanzar_modulo(self, clave, avisar_si_activo=True, avisar_si_falta=True):
        existe, ruta_script, carpeta = verificar_ruta_modulo(clave)
        cfg = MODULOS[clave]

        if not existe:
            if avisar_si_falta:
                carpetas_txt = " o ".join(cfg["carpetas"])
                messagebox.showerror(
                    "Módulo no encontrado",
                    f"No se encontró el archivo de inicio de {cfg['nombre']}:\n{ruta_script}\n\n"
                    f"Verificá que la carpeta ({carpetas_txt}) esté junto a iniciador.py.",
                )
            return False

        duplicado = self._hay_ruta_duplicada(clave, ruta_script)
        if duplicado:
            messagebox.showwarning(
                "Ruta duplicada",
                f"{cfg['nombre']} apunta al mismo archivo que {duplicado}:\n{ruta_script}\n\n"
                "Revisá que cada módulo tenga su propia carpeta.",
            )
            return False

        if self.esta_en_ejecucion(clave):
            if avisar_si_activo:
                messagebox.showinfo(
                    "Ya abierto",
                    f"{cfg['nombre']} ya está en ejecución.",
                )
            return True

        try:
            exe = resolver_ejecutable_python(preferir_sin_consola=True)
            script = os.path.basename(ruta_script)
            proc = subprocess.Popen(
                [exe, script],
                cwd=carpeta,
                creationflags=construir_flags_proceso(exe),
            )
            self.procesos[clave] = proc
            self.lbl_info.configure(text=f"{cfg['nombre']} iniciado correctamente.")
            self._refrescar_labels_estado()

            if self.var_cerrar_al_abrir.get():
                self.after(250, self.al_cerrar)
            return True
        except Exception as e:
            messagebox.showerror(
                "Error al iniciar",
                f"No se pudo abrir {cfg['nombre']}:\n{e}",
            )
            return False

    def abrir_todos(self):
        cerrar_despues = self.var_cerrar_al_abrir.get()
        self.var_cerrar_al_abrir.set(False)
        abiertos = 0
        faltantes = []
        try:
            for clave, cfg in MODULOS.items():
                if self.lanzar_modulo(clave, avisar_si_activo=False, avisar_si_falta=False):
                    abiertos += 1
                else:
                    existe, _, _ = verificar_ruta_modulo(clave)
                    if not existe:
                        faltantes.append(cfg["nombre"])

            if abiertos == len(MODULOS):
                self.lbl_info.configure(text="Todos los módulos están abiertos.")
            elif abiertos > 0:
                self.lbl_info.configure(text=f"{abiertos} de {len(MODULOS)} módulos iniciados.")

            if faltantes:
                messagebox.showwarning(
                    "Módulos no encontrados",
                    "No se encontraron las carpetas de los siguientes módulos:\n- "
                    + "\n- ".join(faltantes),
                )
        finally:
            self.var_cerrar_al_abrir.set(cerrar_despues)

        if cerrar_despues and abiertos > 0:
            self.after(300, self.al_cerrar)

    def _refrescar_labels_estado(self):
        for clave in MODULOS:
            existe, _, _ = verificar_ruta_modulo(clave)
            lbl = self.lbl_estados[clave]
            btn = self.btn_lanzar[clave]
            if not existe:
                lbl.configure(text="● No encontrado", text_color="#C62828")
                btn.configure(state="disabled")
            elif self.esta_en_ejecucion(clave):
                lbl.configure(text="● En ejecución", text_color="#2E7D32")
                btn.configure(state="normal")
            else:
                lbl.configure(text="● Detenido", text_color=("gray45", "gray60"))
                btn.configure(state="normal")

    def actualizar_estados(self):
        self._refrescar_labels_estado()
        self._monitor_id = self.after(1200, self.actualizar_estados)

    def instalar_dependencias(self):
        if self._instalando:
            return
        ruta_req = os.path.join(BASE_DIR, "requirements.txt")
        if not os.path.isfile(ruta_req):
            messagebox.showwarning(
                "Archivo faltante",
                f"No se encontró requirements.txt en:\n{ruta_req}",
            )
            return

        self._instalando = True
        self.btn_deps.configure(state="disabled", text="Verificando...")
        self.lbl_info.configure(text="Instalando / verificando dependencias con pip...")

        def _tarea():
            try:
                exe_pip = resolver_ejecutable_python(preferir_sin_consola=False)
                res = subprocess.run(
                    [exe_pip, "-m", "pip", "install", "-r", ruta_req],
                    cwd=BASE_DIR,
                    capture_output=True,
                    text=True,
                    creationflags=construir_flags_proceso(exe_pip),
                )
                ok = res.returncode == 0
                detalle = (res.stderr or res.stdout or "").strip()
            except Exception as exc:
                ok = False
                detalle = str(exc)

            self.after(0, lambda: self._finalizar_dependencias(ok, detalle))

        threading.Thread(target=_tarea, daemon=True).start()

    def _finalizar_dependencias(self, ok, detalle):
        self._instalando = False
        self.btn_deps.configure(state="normal", text="Verificar dependencias")
        if ok:
            self.lbl_info.configure(text="Dependencias verificadas correctamente.")
            messagebox.showinfo("Listo", "Todas las dependencias están instaladas y verificadas.")
        else:
            self.lbl_info.configure(text="Error al verificar dependencias.")
            resumen = detalle[-600:] if detalle else "Error desconocido."
            messagebox.showerror("Error en pip", f"No se pudieron verificar las dependencias:\n{resumen}")

    def al_cerrar(self):
        if self._monitor_id is not None:
            try:
                self.after_cancel(self._monitor_id)
            except Exception:
                pass
        self.destroy()


if __name__ == "__main__":
    app = IniciadorSuiteApp()
    app.mainloop()