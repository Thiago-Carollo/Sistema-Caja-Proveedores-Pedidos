import enum
from datetime import datetime
from sqlalchemy import Column, Integer, Float, String, DateTime, ForeignKey, Boolean
from sqlalchemy.orm import declarative_base, relationship

Base = declarative_base()


class MetodoPago(enum.Enum):
    """Medios de pago completos para ingresos y egresos de Caja."""
    EFECTIVO = "Efectivo"
    QR = "QR"
    TRANSFERENCIA = "Transferencia"
    DEBITO = "Tarjeta de Débito"
    CREDITO = "Tarjeta de Crédito"


class MetodoPagoProveedor(enum.Enum):
    """Medios de pago habilitados exclusivamente para pagos a proveedores."""
    TRANSFERENCIA = "Transferencia"
    QR = "QR"


CATEGORIAS_EGRESO = [
    "Insumos",
    "Proveedores",
    "Servicios",
    "Sueldos",
    "Alquiler",
    "Impuestos",
    "Mantenimiento",
    "Otros",
]


class Proveedor(Base):
    __tablename__ = 'proveedores'
    id = Column(Integer, primary_key=True)
    nombre = Column(String(100), nullable=False)
    saldo_deuda = Column(Float, default=0.0)
    movimientos = relationship("MovimientoProveedor", back_populates="proveedor", cascade="all, delete-orphan")


class MovimientoProveedor(Base):
    __tablename__ = 'movimientos_proveedor'
    id = Column(Integer, primary_key=True)
    proveedor_id = Column(Integer, ForeignKey('proveedores.id'))
    tipo = Column(String(20), nullable=False)
    monto = Column(Float, nullable=False)
    fecha = Column(DateTime, default=datetime.now)
    descripcion = Column(String(200), nullable=True)
    numero_factura = Column(String(50), nullable=True)
    numero_remito = Column(String(50), nullable=True)
    fecha_vencimiento = Column(String(20), nullable=True)
    saldo_historico = Column(Float, default=0.0)
    proveedor = relationship("Proveedor", back_populates="movimientos")


class CajaTurno(Base):
    __tablename__ = 'caja_turnos'
    id = Column(Integer, primary_key=True)
    fecha_apertura = Column(DateTime, default=datetime.now, nullable=False)
    fecha_cierre = Column(DateTime, nullable=True)
    fondo_inicial = Column(Float, default=0.0, nullable=False)
    total_ingresos = Column(Float, default=0.0, nullable=False)
    total_egresos = Column(Float, default=0.0, nullable=False)
    saldo_final = Column(Float, default=0.0, nullable=False)
    abierta = Column(Boolean, default=True, nullable=False)
    movimientos = relationship("MovimientoCaja", back_populates="turno", cascade="all, delete-orphan")


class MovimientoCaja(Base):
    __tablename__ = 'movimientos_caja'
    id = Column(Integer, primary_key=True)
    turno_id = Column(Integer, ForeignKey('caja_turnos.id'), nullable=False)
    tipo = Column(String(20), nullable=False)  # 'INGRESO' o 'EGRESO'
    monto = Column(Float, nullable=False)
    metodo_pago = Column(String(40), nullable=False)
    categoria = Column(String(50), nullable=True)
    descripcion = Column(String(250), nullable=True)
    fecha = Column(DateTime, default=datetime.now, nullable=False)
    anulado = Column(Boolean, default=False, nullable=False)
    turno = relationship("CajaTurno", back_populates="movimientos")
