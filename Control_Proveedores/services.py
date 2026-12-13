from sqlalchemy import func
from database import SessionLocal, DB_PATH
from models import Proveedor, MovimientoProveedor, MetodoPago
from datetime import datetime
import shutil


def agregar_proveedor(nombre: str):
    session = SessionLocal()
    nuevo = Proveedor(nombre=nombre)
    session.add(nuevo)
    session.commit()
    session.close()


def modificar_proveedor(prov_id: int, nombre: str):
    session = SessionLocal()
    prov = session.query(Proveedor).filter(Proveedor.id == prov_id).first()
    if prov:
        prov.nombre = nombre
        session.commit()
    session.close()


def eliminar_proveedor(prov_id: int):
    session = SessionLocal()
    prov = session.query(Proveedor).filter(Proveedor.id == prov_id).first()
    if prov:
        session.delete(prov)
        session.commit()
    session.close()


def obtener_proveedores(busqueda: str = ""):
    session = SessionLocal()
    query = session.query(Proveedor)
    if busqueda:
        query = query.filter(Proveedor.nombre.ilike(f"%{busqueda}%"))
    proveedores = query.all()
    resultado = [{"id": p.id, "nombre": p.nombre, "saldo": p.saldo_deuda} for p in proveedores]
    session.close()
    return resultado


def obtener_proveedor(prov_id: int):
    session = SessionLocal()
    p = session.query(Proveedor).filter(Proveedor.id == prov_id).first()
    resultado = {"id": p.id, "nombre": p.nombre, "saldo": p.saldo_deuda} if p else None
    session.close()
    return resultado


def registrar_pedido_proveedor(prov_id: int, monto: float, desc: str, factura: str, remito: str, vencimiento: str):
    session = SessionLocal()
    proveedor = session.query(Proveedor).filter(Proveedor.id == prov_id).first()
    if proveedor:
        proveedor.saldo_deuda += monto
        movimiento = MovimientoProveedor(
            proveedor_id=prov_id, tipo='PEDIDO', monto=monto, descripcion=desc,
            numero_factura=factura, numero_remito=remito, fecha_vencimiento=vencimiento,
            saldo_historico=proveedor.saldo_deuda
        )
        session.add(movimiento)
        session.commit()
    session.close()


def pagar_deuda_proveedor(prov_id: int, monto: float, metodo_pago: MetodoPago, desc: str = "Pago en cuenta"):
    session = SessionLocal()
    proveedor = session.query(Proveedor).filter(Proveedor.id == prov_id).first()
    if proveedor:
        desc_limpia = desc.strip() if desc and desc.strip() else "Pago en cuenta"
        proveedor.saldo_deuda -= monto
        movimiento = MovimientoProveedor(
            proveedor_id=prov_id,
            tipo='PAGO',
            monto=monto,
            descripcion=f"{desc_limpia} ({metodo_pago.value})",
            saldo_historico=proveedor.saldo_deuda
        )
        session.add(movimiento)
        session.commit()
    session.close()


def obtener_historial_proveedor(prov_id: int):
    session = SessionLocal()
    movimientos = session.query(MovimientoProveedor).filter(
        MovimientoProveedor.proveedor_id == prov_id
    ).order_by(MovimientoProveedor.fecha.desc()).all()
    resultado = []
    for m in movimientos:
        resultado.append({
            "id": m.id,
            "fecha": m.fecha.strftime("%d/%m/%Y %H:%M"),
            "tipo": m.tipo,
            "monto": m.monto,
            "descripcion": m.descripcion or "",
            "factura": m.numero_factura or "-",
            "remito": m.numero_remito or "-",
            "vencimiento": m.fecha_vencimiento or "-",
            "saldo_momento": m.saldo_historico
        })
    session.close()
    return resultado


def obtener_vencimientos_calendario():
    session = SessionLocal()
    pedidos = session.query(MovimientoProveedor, Proveedor).join(Proveedor).filter(
        MovimientoProveedor.tipo == 'PEDIDO',
        MovimientoProveedor.fecha_vencimiento != None,
        MovimientoProveedor.fecha_vencimiento != ""
    ).all()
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
            if d not in vencimientos:
                vencimientos[d] = []
            nro_fact = mov.numero_factura or "S/N"
            vencimientos[d].append(f"• {prov.nombre} | Fact: {nro_fact} (${mov.monto:,.2f})")
        except ValueError:
            continue
    session.close()
    return vencimientos


def obtener_alertas_vencimiento():
    """
    Devuelve una lista estructurada y ordenada por urgencia de facturas vencidas
    o próximas a vencer (hasta 2 días), considerando únicamente los pedidos más
    recientes que cubren la deuda pendiente actual de cada proveedor.
    """
    session = SessionLocal()
    proveedores_con_deuda = session.query(Proveedor).filter(Proveedor.saldo_deuda > 0.01).all()
    alertas = []
    hoy = datetime.now().date()

    for prov in proveedores_con_deuda:
        pedidos_prov = session.query(MovimientoProveedor).filter(
            MovimientoProveedor.proveedor_id == prov.id,
            MovimientoProveedor.tipo == 'PEDIDO'
        ).order_by(MovimientoProveedor.fecha.desc(), MovimientoProveedor.id.desc()).all()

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
                "descripcion": (mov.descripcion or "").strip()
            })

    session.close()
    alertas.sort(key=lambda x: (x["diferencia"], -x["monto"]))
    return alertas


def obtener_total_deuda():
    session = SessionLocal()
    total_deuda = session.query(func.sum(Proveedor.saldo_deuda)).scalar() or 0.0
    session.close()
    return total_deuda


def hacer_backup_base_datos(ruta_destino: str):
    try:
        shutil.copy2(DB_PATH, ruta_destino)
        return True
    except Exception:
        return False


def recalcular_saldos_proveedor(prov_id: int, session):
    movimientos = session.query(MovimientoProveedor).filter(
        MovimientoProveedor.proveedor_id == prov_id
    ).order_by(MovimientoProveedor.fecha.asc(), MovimientoProveedor.id.asc()).all()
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
    mov = session.query(MovimientoProveedor).filter(MovimientoProveedor.id == mov_id).first()
    if mov and mov.tipo == 'PEDIDO':
        mov.monto = nuevo_monto
        mov.descripcion = nueva_desc
        mov.numero_factura = nueva_fact
        mov.numero_remito = nuevo_remito
        mov.fecha_vencimiento = nuevo_venc
        session.commit()
        recalcular_saldos_proveedor(mov.proveedor_id, session)
        session.commit()
    session.close()


def modificar_pago_proveedor(mov_id: int, nuevo_monto: float, metodo_pago: MetodoPago, nueva_desc: str = "Pago en cuenta"):
    session = SessionLocal()
    mov = session.query(MovimientoProveedor).filter(MovimientoProveedor.id == mov_id).first()
    if mov and mov.tipo == 'PAGO':
        desc_limpia = nueva_desc.strip() if nueva_desc and nueva_desc.strip() else "Pago en cuenta"
        mov.monto = nuevo_monto
        mov.descripcion = f"{desc_limpia} ({metodo_pago.value})"
        session.commit()
        recalcular_saldos_proveedor(mov.proveedor_id, session)
        session.commit()
    session.close()
