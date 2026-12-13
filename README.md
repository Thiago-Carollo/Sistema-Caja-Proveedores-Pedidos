# Suite de Gestión de Proveedores y Pedidos

Aplicaciones de escritorio en Python (`CustomTkinter`) unificadas bajo un **iniciador gráfico común (`iniciador.py`)** para abrir ambos programas desde un solo lugar o ejecutarlos por separado.

> **Nota de privacidad:** Esta versión está limpia. No incluye bases de datos reales, listas de precios, historial de pedidos ni datos de empresa. Cada aplicación genera automáticamente sus archivos locales al iniciarse por primera vez.

---

## Español

### Inicio rápido (Iniciador combinado)

1. **Windows:** hacé doble clic en **`Iniciar Suite.bat`** (instala/verifica dependencias de ambos programas y abre el panel lanzador).
2. **Manual / Linux / macOS:**
   ```bash
   pip install -r requirements.txt
   python3 iniciador.py
   ```

Desde el iniciador podés:
- Abrir **Control de Proveedores** o **Sistema de Pedidos** de forma independiente (cada uno trabaja dentro de su propia carpeta y base de datos).
- Abrir **ambos programas a la vez** con un clic.
- Ver en tiempo real si cada módulo está *En ejecución* o *Detenido*.
- Elegir **Cerrar al abrir** o mantener el panel abierto, cambiar el tema (*Sistema / Claro / Oscuro*) y verificar dependencias con `pip`.

---

### Proyectos incluidos



#### 1. Control_Caja/ — Control de Caja y Movimientos
Aplicación de escritorio con SQLite + SQLAlchemy para administrar la caja, los movimientos diarios y los resúmenes estadísticos:
- Registro y seguimiento de movimientos de caja y cierres/turnos.
- Estadísticas y resúmenes generales de ingresos, egresos y saldo.
- Exportación de reportes en PDF (fpdf2).
- Selector de tema Claro / Oscuro.

También podés abrirlo directo con `Control_Caja/Control de Caja.bat o python Control_Caja/app.py`.

#### 2. `Control_Proveedores/` — Gestión Exclusiva de Proveedores
Aplicación de escritorio con SQLite + SQLAlchemy para administrar deudas, pagos y vencimientos:
- Alta, modificación y eliminación de proveedores.
- Registro y edición de pedidos (con número de factura, remito y fecha de vencimiento).
- Registro y edición de pagos (**Transferencia** y **QR**).
- Recálculo automático de saldos históricos en cada modificación.
- Alertas de vencimientos al iniciar y calendario interactivo (`tkcalendar`).
- Exportación de resumen de cuenta en PDF (`fpdf2`).
- Copias de seguridad manuales de la base de datos `.db`.
- Selector de tema Claro / Oscuro.

También podés abrirlo directo con `Control_Proveedores/Control de Proveedores.bat` o `python Control_Proveedores/app.py`.

#### 3. `Sistema_Pedidos/` — Sistema de Pedidos a Proveedores
Aplicación de escritorio con `pandas` para importar catálogos Excel y armar órdenes de compra:
- Importación de listas Excel (`.xlsx`, `.xls`, `.xlsm`, `.xlsb`) con detección automática de bloques de columnas y priorización de códigos reales frente a números de página o rubro repetidos.
- Detección automática o manual de condición de IVA (`IVA Incluido`, `Sin IVA (+ IVA)`) y cálculo configurable de alícuota (`21%`, `10.5%`, `27%`).
- Buscador comparativo en tiempo real por código, descripción y proveedor.
- Carritos independientes por proveedor con cantidades y comentarios por artículo.
- Lista de **Próximos Pedidos** (artículos pendientes) y pase directo al carrito.
- Historial de órdenes confirmadas y exportación de pedidos y pendientes a PDF con encabezado y logo opcional (`logo.png`).
- Persistencia automática local (`estado_sistema.json`, `data_catalogo.csv`, `proveedores_info.json`, `empresa_info.json`).

Opcionalmente, copiá `Sistema_Pedidos/empresa_info.example.json` como `empresa_info.json` y agregá tu `logo.png` en `Sistema_Pedidos/` para personalizar los PDF.
También podés abrirlo directo con `Sistema_Pedidos/iniciar.bat` o `python Sistema_Pedidos/main.py`.

---

### Requisitos
- **Python 3.10 o superior** (con `tkinter` incluido).
- Windows (incluye lanzadores `.bat`) o Linux/macOS (ejecución directa con `python3`).

### Estructura del repositorio
```text
Suite_Proveedores_y_Pedidos/
├── .gitignore
├── LICENSE
├── README.md
├── Iniciar Suite.bat            # Lanzador combinado en Windows
├── iniciador.py                 # Panel gráfico para abrir los programas
├── requirements.txt             # Dependencias unificadas
├── icono.ico
├── Control_Caja/
│   ├── app.py
│   ├── database.py
│   ├── models.py
│   ├── services.py
│   ├── pdf_report.py
│   ├── icono.ico
│   ├── requirements.txt
│   └── Control de Caja.bat
├── Control_Proveedores/
│   ├── app.py
│   ├── database.py
│   ├── models.py
│   ├── services.py
│   ├── pdf_report.py
│   ├── icono.ico
│   ├── requirements.txt
│   └── Control de Proveedores.bat
└── Sistema_Pedidos/
    ├── main.py
    ├── interfaz.py
    ├── gestor_catalogos.py
    ├── carrito.py
    ├── proximos_pedidos.py
    ├── estado_sistema.py
    ├── exportador.py
    ├── empresa_info.example.json
    ├── requirements.txt
    └── iniciar.bat
```
---
### License
MIT License — see [`LICENSE`](LICENSE).
