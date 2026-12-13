class ProximosPedidos:
    def __init__(self, callback_guardar=None):
        # clave: (codigo, descripcion, proveedor) -> int (cantidad)
        self.items = {}
        self.callback_guardar = callback_guardar

    def set_items(self, items):
        self.items = {}
        for k, v in items.items():
            cant = int(v)
            if cant > 0:
                self.items[(str(k[0]), str(k[1]), str(k[2]))] = cant

    def agregar_o_actualizar(self, codigo, descripcion, proveedor, cantidad):
        clave = (str(codigo), str(descripcion), str(proveedor))
        nueva_cant = self.items.get(clave, 0) + int(cantidad)
        if nueva_cant <= 0:
            self.items.pop(clave, None)
        else:
            self.items[clave] = nueva_cant
        if self.callback_guardar:
            self.callback_guardar()

    def eliminar(self, codigo, descripcion, proveedor):
        clave = (str(codigo), str(descripcion), str(proveedor))
        if clave in self.items:
            del self.items[clave]
            if self.callback_guardar:
                self.callback_guardar()

    def eliminar_si_esta(self, codigo, descripcion, proveedor):
        clave = (str(codigo), str(descripcion), str(proveedor))
        if clave in self.items:
            del self.items[clave]
            if self.callback_guardar:
                self.callback_guardar()

    def obtener_proveedores(self):
        return sorted(list(set(k[2] for k in self.items.keys())))

    def obtener_lista_por_proveedor(self, proveedor):
        resultado = []
        for (codigo, desc, prov), cant in self.items.items():
            if prov == proveedor:
                resultado.append({
                    "Codigo": codigo,
                    "Descripcion": desc,
                    "Proveedor": prov,
                    "Cantidad": cant
                })
        return resultado

    def obtener_lista(self):
        resultado = []
        for (codigo, desc, prov), cant in self.items.items():
            resultado.append({
                "Codigo": codigo,
                "Descripcion": desc,
                "Proveedor": prov,
                "Cantidad": cant
            })
        return resultado
