class Carrito:
    def __init__(self, callback_guardar=None):
        # clave: (codigo, descripcion, proveedor) -> {'precio': float, 'cantidad': int, 'comentario': str}
        self.items = {}
        self.callback_guardar = callback_guardar

    def set_items(self, items):
        self.items = {}
        for k, v in items.items():
            self.items[k] = {
                'precio': float(v.get('precio', 0.0)),
                'cantidad': int(v.get('cantidad', 1)),
                'comentario': str(v.get('comentario', '') or '')
            }

    def agregar_o_actualizar(self, codigo, descripcion, proveedor, precio, cantidad, comentario=""):
        clave = (str(codigo), str(descripcion), str(proveedor))
        if clave in self.items:
            self.items[clave]['cantidad'] += int(cantidad)
            self.items[clave]['precio'] = float(precio)
            if comentario:
                self.items[clave]['comentario'] = str(comentario).strip()
        else:
            self.items[clave] = {
                'precio': float(precio),
                'cantidad': int(cantidad),
                'comentario': str(comentario).strip() if comentario else ""
            }
        if self.items[clave]['cantidad'] <= 0:
            self.eliminar(codigo, descripcion, proveedor, auto_save=False)
            
        if self.callback_guardar:
            self.callback_guardar()

    def set_cantidad_exacta(self, codigo, descripcion, proveedor, precio, cantidad):
        clave = (str(codigo), str(descripcion), str(proveedor))
        if int(cantidad) <= 0:
            self.eliminar(codigo, descripcion, proveedor)
        else:
            comentario_prev = self.items[clave]['comentario'] if clave in self.items else ""
            self.items[clave] = {
                'precio': float(precio),
                'cantidad': int(cantidad),
                'comentario': comentario_prev
            }
            if self.callback_guardar:
                self.callback_guardar()

    def set_comentario(self, codigo, descripcion, proveedor, comentario):
        clave = (str(codigo), str(descripcion), str(proveedor))
        if clave in self.items:
            self.items[clave]['comentario'] = str(comentario).strip() if comentario else ""
            if self.callback_guardar:
                self.callback_guardar()

    def get_comentario(self, codigo, descripcion, proveedor):
        clave = (str(codigo), str(descripcion), str(proveedor))
        if clave in self.items:
            return self.items[clave].get('comentario', '')
        return ""

    def eliminar(self, codigo, descripcion, proveedor, auto_save=True):
        clave = (str(codigo), str(descripcion), str(proveedor))
        if clave in self.items:
            del self.items[clave]
            if auto_save and self.callback_guardar:
                self.callback_guardar()

    def vaciar_proveedor(self, proveedor):
        claves_a_borrar = [k for k in self.items.keys() if k[2] == proveedor]
        for k in claves_a_borrar:
            del self.items[k]
        if self.callback_guardar:
            self.callback_guardar()

    def vaciar(self):
        self.items = {}
        if self.callback_guardar:
            self.callback_guardar()

    def obtener_proveedores(self):
        provs = set(k[2] for k in self.items.keys())
        return sorted(list(provs))

    def obtener_resumen_por_proveedor(self, proveedor):
        resumen = []
        total = 0.0
        for (codigo, desc, prov), datos in self.items.items():
            if prov == proveedor:
                subtotal = datos['precio'] * datos['cantidad']
                total += subtotal
                resumen.append({
                    'Codigo': codigo,
                    'Descripcion': desc,
                    'Proveedor': prov,
                    'Precio_Unitario': datos['precio'],
                    'Cantidad': datos['cantidad'],
                    'Subtotal': subtotal,
                    'Comentario': datos.get('comentario', '').strip()
                })
        return resumen, total

    def obtener_resumen(self):
        resumen = []
        total = 0.0
        for (codigo, desc, prov), datos in self.items.items():
            subtotal = datos['precio'] * datos['cantidad']
            total += subtotal
            resumen.append({
                'Codigo': codigo,
                'Descripcion': desc,
                'Proveedor': prov,
                'Precio_Unitario': datos['precio'],
                'Cantidad': datos['cantidad'],
                'Subtotal': subtotal,
                'Comentario': datos.get('comentario', '').strip()
            })
        return resumen, total
