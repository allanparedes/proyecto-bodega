# cargar.py : la "L" del ETL. Guarda las tablas transformadas en la bodega.
from sqlalchemy import create_engine, inspect, text
from etl.conexion import CARPETA_PROYECTO, armar_url

# Orden para borrar: primero los hechos (dependen de las dimensiones)
TABLAS_BODEGA = ["FactVentasInternet", "FactVentasRevendedor", "DimFecha", "DimProducto",
                 "DimCliente", "DimRevendedor", "DimEmpleado", "DimTerritorio",
                 "DimPromocion", "DimMoneda"]


# Crea la base de la bodega si no existe (útil en local; en Azure ya la creamos antes)
def crear_base_si_no_existe(datos_bodega):
    maestra = create_engine(armar_url(datos_bodega, base_datos="master"),
                            isolation_level="AUTOCOMMIT")
    nombre = datos_bodega["base_datos"]
    with maestra.connect() as con:
        # sys.databases sirve en local y en Azure (en Azure, DB_ID() desde master no ve las bases)
        existe = con.execute(text("SELECT COUNT(*) FROM sys.databases WHERE name = :n"),
                             {"n": nombre}).scalar()
        if not existe:
            con.execute(text(f"CREATE DATABASE [{nombre}]"))
            print(f"  Base {nombre} creada.")
    maestra.dispose()


# Crea el esquema y las tablas si todavía no existen
def crear_tablas_si_no_existen(conexion_bodega, esquema):
    with conexion_bodega.begin() as con:
        # CREATE SCHEMA debe ir solo en su lote: por eso va dentro de EXEC
        con.execute(text(f"IF SCHEMA_ID('{esquema}') IS NULL EXEC('CREATE SCHEMA [{esquema}]')"))
    if inspect(conexion_bodega).has_table("FactVentasInternet", schema=esquema):
        print("  Las tablas de la bodega ya existen.")
        return
    instrucciones = (CARPETA_PROYECTO / "crear_tablas.sql").read_text(encoding="utf-8")
    with conexion_bodega.begin() as con:
        con.exec_driver_sql(instrucciones.replace("{esquema}", esquema))
    print(f"  Tablas creadas en el esquema {esquema}.")


# Vacía la bodega antes de una carga completa. En SQL Server no se puede hacer TRUNCATE
# a una tabla con llaves foráneas apuntándole, así que se borran y se vuelven a crear
# (así también las llaves IDENTITY vuelven a empezar en 1).
def vaciar_bodega(conexion_bodega, esquema):
    with conexion_bodega.begin() as con:
        for tabla in TABLAS_BODEGA:
            con.execute(text(f"DROP TABLE IF EXISTS {esquema}.{tabla}"))
    print("  Bodega vaciada (lista para una carga completa).")
    crear_tablas_si_no_existen(conexion_bodega, esquema)


# Inserta un DataFrame en una tabla de la bodega
def cargar_tabla(tabla, nombre_tabla, conexion_bodega, esquema):
    # append = agregar a la tabla ya creada; index=False porque las llaves las pone SQL Server
    tabla.to_sql(nombre_tabla, conexion_bodega, schema=esquema, if_exists="append",
                 index=False, chunksize=5000)
    print(f"  Cargada {nombre_tabla}: {len(tabla)} filas")
