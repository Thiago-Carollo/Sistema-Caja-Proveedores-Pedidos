import shutil
from datetime import datetime, time
from sqlalchemy import func
from database import SessionLocal, DB_PATH
from models import (
    Proveedor,
    MovimientoProveedor,
    MetodoPago,
    MetodoPagoProveedor,
    CajaTurno,
    MovimientoCaja,
)


# ==============================================================================
# PROVEEDORES Y CUENTAS CORRIENTES
# ==============================================================================
def agregar_proveedor(nombre: str):
    session = SessionLocal()
    try:
        nuevo = Proveedor(nombre=nombre.strip())
        session.add(nuevo)
        session.commit()
    finally:
        session.close()


def modificar_proveedor(prov_id: int, nombre: str):
    session = SessionLocal()
    try:
        prov = session.query(Proveedor).filter(Proveedor.id == prov_id).first()
        if prov:
            prov.nombre = nombre.strip()
            session.commit()
    finally:
        session.close()


def eliminar_proveedor(prov_id: int):
    session = SessionLocal()
    try:
        prov = session.query(Proveedor).filter(Proveedor.id == prov_id).first()
        if prov:
            session.delete(prov)
            session.commit()
    finally:
        session.close()


def obtener_proveedores(busqueda: str = ""):
    session = SessionLocal()
    try:
        query = session.query(Proveedor)
        if busqueda:
            query = query.filter(Proveedor.nombre.ilike(f"%{busqueda}%"))
        proveedores = query.order_by(Proveedor.id.asc()).all()
        return [{"id": p.id, "nombre": p.nombre, "saldo": p.saldo_deuda} for p in proveedores]
    finally:
        session.close()


def obtener_proveedor(prov_id: int):
    session = SessionLocal()
    try:
        p = session.query(Proveedor).filter(Proveedor.id == prov_id).first()
        return {"id": p.id, "nombre": p.nombre, "saldo": p.saldo_deuda} if p else None
    finally:
        session.close()


def registrar_pedido_proveedor(prov_id: int, monto: float, desc: str, factura: str, remito: str, vencimiento: str):
    session = SessionLocal()
    try:
        proveedor = session.query(Proveedor).filter(Proveedor.id == prov_id).first()
        if proveedor:
            proveedor.saldo_deuda += float(monto)
            movimiento = MovimientoProveedor(
                proveedor_id=prov_id,
                tipo='PEDIDO',
                monto=float(monto),
                descripcion=desc,
                numero_factura=factura,
                numero_remito=remito,
                fecha_vencimiento=vencimiento,
                saldo_historico=proveedor.saldo_deuda,
            )
            session.add(movimiento)
            session.commit()
    finally:
        session.close()


def pagar_deuda_proveedor(
    prov_id: int,
    monto: float,
    metodo_pago,
    desc: str = "Pago en cuenta",
    registrar_en_caja: bool = False,
):
    """
    Registra un pago a proveedor (solo Transferencia / QR).
    Si registrar_en_caja=True y hay una caja abierta, genera automáticamente
    un EGRESO en el turno abierto bajo categoría 'Proveedores'.
    Devuelve (ok_pago: bool, registrado_en_caja: bool).
    """
    session = SessionLocal()
    ok_pago = False
    ok_caja = False
    try:
        proveedor = session.query(Proveedor).filter(Proveedor.id == prov_id).first()
        if not proveedor:
            return False, False

        metodo_str = metodo_pago.value if hasattr(metodo_pago, "value") else str(metodo_pago)
        desc_limpia = desc.strip() if desc and desc.strip() else "Pago en cuenta"
        monto_f = float(monto)

        proveedor.saldo_deuda -= monto_f
        movimiento = MovimientoProveedor(
            proveedor_id=prov_id,
            tipo='PAGO',
            monto=monto_f,
            descripcion=f"{desc_limpia} ({metodo_str})",
            saldo_historico=proveedor.saldo_deuda,
        )
        session.add(movimiento)
        ok_pago = True

        if registrar_en_caja:
            turno = session.query(CajaTurno).filter(CajaTurno.abierta == True).order_by(CajaTurno.id.desc()).first()
            if turno is not None:
                mov_caja = MovimientoCaja(
                    turno_id=turno.id,
                    tipo='EGRESO',
                    monto=monto_f,
                    metodo_pago=metodo_str,
                    categoria='Proveedores',
                    descripcion=f"Pago a {proveedor.nombre}: {desc_limpia}",
                    anulado=False,
                )
                session.add(mov_caja)
                ok_caja = True

        session.commit()
        return ok_pago, ok_caja
    finally:
        session.close()


def obtener_historial_proveedor(prov_id: int):
    session = SessionLocal()
    try:
        movimientos = (
            session.query(MovimientoProveedor)
            .filter(MovimientoProveedor.proveedor_id == prov_id)
            .order_by(MovimientoProveedor.fecha.desc(), MovimientoProveedor.id.desc())
            .all()
        )
        return [
            {
                "id": m.id,
                "fecha": m.fecha.strftime("%d/%m/%Y %H:%M"),
                "tipo": m.tipo,
                "monto": m.monto,
                "descripcion": m.descripcion or "",
                "factura": m.numero_factura or "-",
                "remito": m.numero_remito or "-",
                "vencimiento": m.fecha_vencimiento or "-",
                "saldo_momento": m.saldo_historico,
            }
            for m in movimientos
        ]
    finally:
        session.close()


def obtener_vencimientos_calendario():
    session = SessionLocal()
    try:
        pedidos = (
            session.query(MovimientoProveedor, Proveedor)
            .join(Proveedor)
            .filter(
                MovimientoProveedor.tipo == 'PEDIDO',
                MovimientoProveedor.fecha_vencimiento != None,
                MovimientoProveedor.fecha_vencimiento != "",
            )
            .all()
        )
        vencimientos = {}
        for mov, prov in pedidos:
            if prov.saldo_deuda <= 0:
                continue
            fecha_str = mov.fecha_vencimiento.strip()
            try:
                if '/' in fecha_str:
                    d = datetime.strptime(fecha_str, "%d/%m/%Y").date()
                elif '-' in fecha_str:
                    d = datetime.strptime(fecha_str, "%Y-%m-%d").date()
                else:
                    continue
                vencimientos.setdefault(d, [])
                nro_fact = mov.numero_factura or "S/N"
                vencimientos[d].append(f"• {prov.nombre} | Fact: {nro_fact} (${mov.monto:,.2f})")
            except ValueError:
                continue
        return vencimientos
    finally:
        session.close()


def obtener_alertas_vencimiento():
    """
    Devuelve facturas vencidas o próximas a vencer (hasta 2 días), ordenadas
    por urgencia y considerando únicamente los pedidos que cubren el saldo actual.
    """
    session = SessionLocal()
    try:
        proveedores_con_deuda = session.query(Proveedor).filter(Proveedor.saldo_deuda > 0.01).all()
        alertas = []
        hoy = datetime.now().date()

        for prov in proveedores_con_deuda:
            pedidos_prov = (
                session.query(MovimientoProveedor)
                .filter(
                    MovimientoProveedor.proveedor_id == prov.id,
                    MovimientoProveedor.tipo == 'PEDIDO',
                )
                .order_by(MovimientoProveedor.fecha.desc(), MovimientoProveedor.id.desc())
                .all()
            )
            deuda_restante = float(prov.saldo_deuda)

            for mov in pedidos_prov:
                if deuda_restante <= 0.01:
                    break

                monto_pendiente = min(float(mov.monto), deuda_restante)
                deuda_restante -= monto_pendiente

                if not mov.fecha_vencimiento or not mov.fecha_vencimiento.strip():
                    continue

                fecha_str = mov.fecha_vencimiento.strip()
                try:
                    if '/' in fecha_str:
                        d = datetime.strptime(fecha_str, "%d/%m/%Y").date()
                    elif '-' in fecha_str:
                        d = datetime.strptime(fecha_str, "%Y-%m-%d").date()
                    else:
                        continue
                except ValueError:
                    continue

                diferencia = (d - hoy).days
                if diferencia > 2:
                    continue

                dias_abs = abs(diferencia)
                palabra_dia = "día" if dias_abs == 1 else "días"
                if diferencia < 0:
                    prioridad = "vencida"
                    estado_texto = f"VENCIDA hace {dias_abs} {palabra_dia}"
                elif diferencia == 0:
                    prioridad = "hoy"
                    estado_texto = "VENCE HOY"
                else:
                    prioridad = "proxima"
                    estado_texto = f"Vence en {dias_abs} {palabra_dia}"

                nro_fact = mov.numero_factura.strip() if mov.numero_factura and mov.numero_factura.strip() else "S/N"
                alertas.append({
                    "mov_id": mov.id,
                    "prov_id": prov.id,
                    "proveedor": prov.nombre,
                    "saldo_proveedor": round(float(prov.saldo_deuda), 2),
                    "factura": nro_fact,
                    "vencimiento": d.strftime("%d/%m/%Y"),
                    "diferencia": diferencia,
                    "prioridad": prioridad,
                    "estado_texto": estado_texto,
                    "monto": round(monto_pendiente, 2),
                    "descripcion": (mov.descripcion or "").strip(),
                })

        alertas.sort(key=lambda x: (x["diferencia"], -x["monto"]))
        return alertas
    finally:
        session.close()


def obtener_total_deuda():
    session = SessionLocal()
    try:
        return float(session.query(func.sum(Proveedor.saldo_deuda)).scalar() or 0.0)
    finally:
        session.close()


def hacer_backup_base_datos(ruta_destino: str):
    try:
        shutil.copy2(DB_PATH, ruta_destino)
        return True
    except Exception:
        return False


def recalcular_saldos_proveedor(prov_id: int, session):
    movimientos = (
        session.query(MovimientoProveedor)
        .filter(MovimientoProveedor.proveedor_id == prov_id)
        .order_by(MovimientoProveedor.fecha.asc(), MovimientoProveedor.id.asc())
        .all()
    )
    saldo = 0.0
    for m in movimientos:
        if m.tipo == 'PEDIDO':
            saldo += m.monto
        elif m.tipo == 'PAGO':
            saldo -= m.monto
        m.saldo_historico = saldo
    prov = session.query(Proveedor).filter(Proveedor.id == prov_id).first()
    if prov:
        prov.saldo_deuda = saldo


def modificar_pedido_proveedor(mov_id: int, nuevo_monto: float, nueva_desc: str, nueva_fact: str, nuevo_remito: str, nuevo_venc: str):
    session = SessionLocal()
    try:
        mov = session.query(MovimientoProveedor).filter(MovimientoProveedor.id == mov_id).first()
        if mov and mov.tipo == 'PEDIDO':
            mov.monto = float(nuevo_monto)
            mov.descripcion = nueva_desc
            mov.numero_factura = nueva_fact
            mov.numero_remito = nuevo_remito
            mov.fecha_vencimiento = nuevo_venc
            session.commit()
            recalcular_saldos_proveedor(mov.proveedor_id, session)
            session.commit()
    finally:
        session.close()


def modificar_pago_proveedor(mov_id: int, nuevo_monto: float, metodo_pago, nueva_desc: str = "Pago en cuenta"):
    session = SessionLocal()
    try:
        mov = session.query(MovimientoProveedor).filter(MovimientoProveedor.id == mov_id).first()
        if mov and mov.tipo == 'PAGO':
            metodo_str = metodo_pago.value if hasattr(metodo_pago, "value") else str(metodo_pago)
            desc_limpia = nueva_desc.strip() if nueva_desc and nueva_desc.strip() else "Pago en cuenta"
            mov.monto = float(nuevo_monto)
            mov.descripcion = f"{desc_limpia} ({metodo_str})"
            session.commit()
            recalcular_saldos_proveedor(mov.proveedor_id, session)
            session.commit()
    finally:
        session.close()


# ==============================================================================
# CAJA, MOVIMIENTOS Y CIERRES DE CAJA
# ==============================================================================
def _calcular_totales_turno(session, turno_id: int, fondo_inicial: float):
    ingresos = (
        session.query(func.sum(MovimientoCaja.monto))
        .filter(
            MovimientoCaja.turno_id == turno_id,
            MovimientoCaja.tipo == 'INGRESO',
            MovimientoCaja.anulado == False,
        )
        .scalar()
        or 0.0
    )
    egresos = (
        session.query(func.sum(MovimientoCaja.monto))
        .filter(
            MovimientoCaja.turno_id == turno_id,
            MovimientoCaja.tipo == 'EGRESO',
            MovimientoCaja.anulado == False,
        )
        .scalar()
        or 0.0
    )
    ingresos = float(ingresos)
    egresos = float(egresos)
    saldo_total = float(fondo_inicial) + ingresos - egresos
    return round(ingresos, 2), round(egresos, 2), round(saldo_total, 2)


def obtener_turno_abierto():
    session = SessionLocal()
    try:
        turno = (
            session.query(CajaTurno)
            .filter(CajaTurno.abierta == True)
            .order_by(CajaTurno.id.desc())
            .first()
        )
        if not turno:
            return None
        ingresos, egresos, saldo_total = _calcular_totales_turno(session, turno.id, turno.fondo_inicial)
        return {
            "id": turno.id,
            "fecha_apertura": turno.fecha_apertura.strftime("%d/%m/%Y %H:%M"),
            "fondo_inicial": round(float(turno.fondo_inicial), 2),
            "ingresos": ingresos,
            "egresos": egresos,
            "saldo_total": saldo_total,
            "abierta": True,
        }
    finally:
        session.close()


def abrir_caja(fondo_inicial: float):
    fondo_f = float(fondo_inicial)
    if fondo_f < 0:
        raise ValueError("El fondo inicial no puede ser negativo.")
    session = SessionLocal()
    try:
        existente = session.query(CajaTurno).filter(CajaTurno.abierta == True).first()
        if existente:
            raise ValueError("Ya hay una caja abierta actualmente. Cerrala antes de abrir un nuevo turno.")
        turno = CajaTurno(
            fecha_apertura=datetime.now(),
            fondo_inicial=fondo_f,
            total_ingresos=0.0,
            total_egresos=0.0,
            saldo_final=fondo_f,
            abierta=True,
        )
        session.add(turno)
        session.commit()
        return turno.id
    finally:
        session.close()


def registrar_movimiento_caja(tipo: str, monto: float, metodo_pago, categoria: str = "", descripcion: str = ""):
    tipo_norm = str(tipo).strip().upper()
    if tipo_norm not in ("INGRESO", "EGRESO"):
        raise ValueError("Tipo de movimiento inválido.")
    monto_f = float(monto)
    if monto_f <= 0:
        raise ValueError("El monto debe ser mayor a $0.00.")

    metodo_str = metodo_pago.value if hasattr(metodo_pago, "value") else str(metodo_pago).strip()
    cat_str = str(categoria or "").strip() or ("Venta" if tipo_norm == "INGRESO" else "Otros")
    desc_str = str(descripcion or "").strip()
    if not desc_str:
        desc_str = f"Venta ({metodo_str})" if tipo_norm == "INGRESO" else f"{cat_str} ({metodo_str})"

    session = SessionLocal()
    try:
        turno = (
            session.query(CajaTurno)
            .filter(CajaTurno.abierta == True)
            .order_by(CajaTurno.id.desc())
            .first()
        )
        if not turno:
            raise ValueError("No hay ninguna caja abierta. Hacé clic en 'Abrir Caja (Fondo Inicial)' primero.")

        mov = MovimientoCaja(
            turno_id=turno.id,
            tipo=tipo_norm,
            monto=round(monto_f, 2),
            metodo_pago=metodo_str,
            categoria=cat_str,
            descripcion=desc_str,
            fecha=datetime.now(),
            anulado=False,
        )
        session.add(mov)
        session.commit()
        return mov.id
    finally:
        session.close()


def obtener_movimientos_turno_abierto():
    session = SessionLocal()
    try:
        turno = (
            session.query(CajaTurno)
            .filter(CajaTurno.abierta == True)
            .order_by(CajaTurno.id.desc())
            .first()
        )
        if not turno:
            return []
        movs = (
            session.query(MovimientoCaja)
            .filter(
                MovimientoCaja.turno_id == turno.id,
                MovimientoCaja.anulado == False,
            )
            .order_by(MovimientoCaja.fecha.desc(), MovimientoCaja.id.desc())
            .all()
        )
        return [
            {
                "id": m.id,
                "fecha": m.fecha.strftime("%d/%m/%Y %H:%M"),
                "tipo": m.tipo,
                "monto": round(float(m.monto), 2),
                "metodo": m.metodo_pago,
                "categoria": m.categoria or "",
                "descripcion": m.descripcion or "",
            }
            for m in movs
        ]
    finally:
        session.close()


def anular_movimiento_caja(mov_id: int):
    session = SessionLocal()
    try:
        mov = session.query(MovimientoCaja).filter(MovimientoCaja.id == int(mov_id)).first()
        if not mov:
            return False, "No se encontró el movimiento seleccionado."
        turno = session.query(CajaTurno).filter(CajaTurno.id == mov.turno_id).first()
        if not turno or not turno.abierta:
            return False, "No se pueden anular movimientos de una caja ya cerrada."
        if mov.anulado:
            return False, "Ese movimiento ya estaba anulado."
        mov.anulado = True
        session.commit()
        return True, "Movimiento anulado correctamente."
    finally:
        session.close()


def cerrar_caja_actual():
    session = SessionLocal()
    try:
        turno = (
            session.query(CajaTurno)
            .filter(CajaTurno.abierta == True)
            .order_by(CajaTurno.id.desc())
            .first()
        )
        if not turno:
            raise ValueError("No hay ninguna caja abierta para cerrar.")

        ingresos, egresos, saldo_final = _calcular_totales_turno(session, turno.id, turno.fondo_inicial)
        turno.total_ingresos = ingresos
        turno.total_egresos = egresos
        turno.saldo_final = saldo_final
        turno.fecha_cierre = datetime.now()
        turno.abierta = False
        session.commit()

        return {
            "id": turno.id,
            "fecha_apertura": turno.fecha_apertura.strftime("%d/%m/%Y %H:%M"),
            "fecha_cierre": turno.fecha_cierre.strftime("%d/%m/%Y %H:%M"),
            "fondo_inicial": round(float(turno.fondo_inicial), 2),
            "total_ingresos": ingresos,
            "total_egresos": egresos,
            "saldo_final": saldo_final,
        }
    finally:
        session.close()


def obtener_historial_cierres(desde_str: str = "", hasta_str: str = ""):
    desde_dt = None
    hasta_dt = None

    if desde_str and desde_str.strip():
        d_desde = datetime.strptime(desde_str.strip(), "%d/%m/%Y").date()
        desde_dt = datetime.combine(d_desde, time.min)
    if hasta_str and hasta_str.strip():
        d_hasta = datetime.strptime(hasta_str.strip(), "%d/%m/%Y").date()
        hasta_dt = datetime.combine(d_hasta, time.max)

    session = SessionLocal()
    try:
        query = session.query(CajaTurno).filter(CajaTurno.abierta == False)
        if desde_dt is not None:
            query = query.filter(CajaTurno.fecha_cierre >= desde_dt)
        if hasta_dt is not None:
            query = query.filter(CajaTurno.fecha_cierre <= hasta_dt)
        cierres = query.order_by(CajaTurno.fecha_cierre.desc(), CajaTurno.id.desc()).all()
        return [
            {
                "id": c.id,
                "fecha_apertura": c.fecha_apertura.strftime("%d/%m/%Y %H:%M") if c.fecha_apertura else "-",
                "fecha_cierre": c.fecha_cierre.strftime("%d/%m/%Y %H:%M") if c.fecha_cierre else "-",
                "fondo_inicial": round(float(c.fondo_inicial), 2),
                "total_ingresos": round(float(c.total_ingresos), 2),
                "total_egresos": round(float(c.total_egresos), 2),
                "saldo_final": round(float(c.saldo_final), 2),
            }
            for c in cierres
        ]
    finally:
        session.close()


def obtener_detalle_cierre(turno_id: int):
    session = SessionLocal()
    try:
        turno = session.query(CajaTurno).filter(CajaTurno.id == int(turno_id)).first()
        if not turno:
            return None
        movs = (
            session.query(MovimientoCaja)
            .filter(MovimientoCaja.turno_id == turno.id)
            .order_by(MovimientoCaja.fecha.asc(), MovimientoCaja.id.asc())
            .all()
        )
        por_metodo = {m.value: 0.0 for m in MetodoPago}
        mov_list = []
        for m in movs:
            if m.tipo == 'INGRESO' and not m.anulado:
                por_metodo[m.metodo_pago] = round(por_metodo.get(m.metodo_pago, 0.0) + float(m.monto), 2)
            mov_list.append({
                "id": m.id,
                "fecha": m.fecha.strftime("%d/%m/%Y %H:%M"),
                "tipo": m.tipo,
                "monto": round(float(m.monto), 2),
                "metodo": m.metodo_pago,
                "categoria": m.categoria or "",
                "descripcion": m.descripcion or "",
                "anulado": bool(m.anulado),
            })

        return {
            "id": turno.id,
            "fecha_apertura": turno.fecha_apertura.strftime("%d/%m/%Y %H:%M") if turno.fecha_apertura else "-",
            "fecha_cierre": turno.fecha_cierre.strftime("%d/%m/%Y %H:%M") if turno.fecha_cierre else "Abierta",
            "fondo_inicial": round(float(turno.fondo_inicial), 2),
            "total_ingresos": round(float(turno.total_ingresos), 2),
            "total_egresos": round(float(turno.total_egresos), 2),
            "saldo_final": round(float(turno.saldo_final), 2),
            "ingresos_por_metodo": por_metodo,
            "movimientos": mov_list,
        }
    finally:
        session.close()


# ==============================================================================
# ESTADÍSTICAS Y RESUMEN FINANCIERO
# ==============================================================================
def obtener_resumen_financiero():
    session = SessionLocal()
    try:
        deuda_total = float(session.query(func.sum(Proveedor.saldo_deuda)).scalar() or 0.0)
        ingresos_totales = float(
            session.query(func.sum(MovimientoCaja.monto))
            .filter(MovimientoCaja.tipo == 'INGRESO', MovimientoCaja.anulado == False)
            .scalar()
            or 0.0
        )
        egresos_totales = float(
            session.query(func.sum(MovimientoCaja.monto))
            .filter(MovimientoCaja.tipo == 'EGRESO', MovimientoCaja.anulado == False)
            .scalar()
            or 0.0
        )

        # Orden exacto solicitado en la pestaña Estadísticas & Resumen
        por_metodo = {m.value: 0.0 for m in MetodoPago}
        filas = (
            session.query(MovimientoCaja.metodo_pago, func.sum(MovimientoCaja.monto))
            .filter(MovimientoCaja.tipo == 'INGRESO', MovimientoCaja.anulado == False)
            .group_by(MovimientoCaja.metodo_pago)
            .all()
        )
        for metodo_nombre, total in filas:
            por_metodo[metodo_nombre] = round(float(total or 0.0), 2)

        return {
            "deuda_total_proveedores": round(deuda_total, 2),
            "ingresos_totales": round(ingresos_totales, 2),
            "egresos_totales": round(egresos_totales, 2),
            "ingresos_por_metodo": por_metodo,
        }
    finally:
        session.close()
