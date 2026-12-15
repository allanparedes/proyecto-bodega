# principal.py : el "director de orquesta". Ejecuta el ETL completo en orden.
#   python principal.py                                   -> usa configuracion.yml (Azure)
#   python principal.py --config configuracion.local.yml  -> usa SQL Server local
import argparse
import time
from etl import conexion, extraer, transformar, cargar, utilidades


def ejecutar_etl(archivo_config):
    inicio_reloj = time.time()
    print("=== INICIO DEL ETL: data marts Ventas por Internet y Ventas por Revendedor ===")

    # ---------- 0. Preparación ----------
    config = conexion.leer_configuracion(archivo_config)
    esquema = config["esquema"]
    origen = conexion.crear_conexion(config["origen"])
    cargar.crear_base_si_no_existe(config["bodega"])
    bodega = conexion.crear_conexion(config["bodega"])
    cargar.crear_tablas_si_no_existen(bodega, esquema)

    # ---------- 1. ¿Hay algo nuevo que cargar? ----------
    if not config["forzar_carga"] and not utilidades.hay_datos_nuevos(origen, bodega, esquema):
        print("No hay datos nuevos desde la última carga. Fin.")
        return
    cargar.vaciar_bodega(bodega, esquema)

    # ---------- 2. Extracción (E) ----------
    print("-- Extracción --")
    productos = extraer.extraer_productos(origen)
    direcciones = extraer.extraer_direcciones(origen)
    ventas = extraer.extraer_ventas(origen)

    # ---------- 3. Dimensiones (T + L) ----------
    print("-- Dimensiones --")
    dimensiones = {
        "DimProducto": transformar.transformar_productos(productos),
        "DimCliente": transformar.transformar_clientes(extraer.extraer_clientes(origen), direcciones),
        "DimRevendedor": transformar.transformar_revendedores(extraer.extraer_revendedores(origen), direcciones),
        "DimEmpleado": transformar.transformar_empleados(extraer.extraer_empleados(origen)),
        "DimTerritorio": transformar.transformar_territorios(extraer.extraer_territorios(origen)),
        "DimPromocion": transformar.transformar_promociones(extraer.extraer_promociones(origen)),
        "DimMoneda": transformar.transformar_monedas(extraer.extraer_monedas(origen)),
        "DimFecha": transformar.crear_dim_fecha(*transformar.rango_de_fechas(ventas)),
    }
    for nombre, tabla in dimensiones.items():
        cargar.cargar_tabla(tabla, nombre, bodega, esquema)

    # ---------- 4. Hechos (T + L) ----------
    print("-- Hechos --")
    lineas = transformar.calcular_medidas(ventas, extraer.extraer_historial_costos(origen), productos)
    # Las llaves subrogadas se leen de la bodega: las puso SQL Server (IDENTITY)
    dims = extraer.extraer_dimensiones_bodega(bodega, esquema)
    cargar.cargar_tabla(transformar.transformar_hecho_internet(lineas, dims),
                        "FactVentasInternet", bodega, esquema)
    cargar.cargar_tabla(transformar.transformar_hecho_revendedor(lineas, dims),
                        "FactVentasRevendedor", bodega, esquema)

    # ---------- 5. Verificación ----------
    print("-- Verificación: no se debe perder ni duplicar ninguna venta --")
    correcto = utilidades.verificar_carga(origen, bodega, esquema)
    minutos = (time.time() - inicio_reloj) / 60
    if correcto:
        print(f"=== ETL TERMINADO sin diferencias ({minutos:.1f} min) ===")
    else:
        print(f"=== ETL TERMINADO CON ALERTAS: revisa las líneas marcadas ({minutos:.1f} min) ===")


if __name__ == "__main__":
    argumentos = argparse.ArgumentParser(description="ETL de los data marts de ventas de AdventureWorks")
    argumentos.add_argument("--config", default="configuracion.yml", help="archivo de configuración")
    ejecutar_etl(argumentos.parse_args().config)
