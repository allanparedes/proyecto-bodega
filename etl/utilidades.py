# utilidades.py : funciones para revisar que el ETL quedó bien
from sqlalchemy import inspect, text


def consultar_valor(conexion, sql):
    with conexion.connect() as con:
        # .scalar() devuelve directamente el valor (no la fila)
        return con.execute(text(sql)).scalar()


# Compara un número del origen contra el de la bodega (no se debe perder ni duplicar nada)
def verificar(descripcion, valor_origen, valor_bodega, tolerancia=0):
    correcto = abs(float(valor_origen) - float(valor_bodega)) <= tolerancia
    estado = "OK    " if correcto else "ALERTA"
    print(f"  {estado} {descripcion}: origen={valor_origen:,.2f} bodega={valor_bodega:,.2f}")
    return correcto


# Revisa filas, montos y llaves vacías de los dos hechos
def verificar_carga(conexion_origen, conexion_bodega, esquema):
    resultados = []
    for canal, bandera, hecho in [("internet", 1, "FactVentasInternet"),
                                  ("revendedor", 0, "FactVentasRevendedor")]:
        filtro = f"FROM Sales.SalesOrderDetail d JOIN Sales.SalesOrderHeader h " \
                 f"ON h.SalesOrderID = d.SalesOrderID WHERE h.OnlineOrderFlag = {bandera}"
        filas_origen = consultar_valor(conexion_origen, f"SELECT COUNT(*) {filtro}")
        monto_origen = consultar_valor(conexion_origen, f"SELECT SUM(d.LineTotal) {filtro}")
        filas_bodega = consultar_valor(conexion_bodega, f"SELECT COUNT(*) FROM {esquema}.{hecho}")
        monto_bodega = consultar_valor(conexion_bodega, f"SELECT SUM(MontoVenta) FROM {esquema}.{hecho}")
        resultados.append(verificar(f"líneas de venta {canal}", filas_origen, filas_bodega))
        resultados.append(verificar(f"monto de venta {canal}", monto_origen, monto_bodega, tolerancia=1))
        # Ninguna línea debe quedar sin alguna de sus llaves
        columnas = [c["name"] for c in inspect(conexion_bodega).get_columns(hecho, schema=esquema)
                    if c["name"].endswith("Key") and not c["name"].startswith("Venta")]
        condicion = " OR ".join(f"{c} IS NULL" for c in columnas)
        sin_llave = consultar_valor(conexion_bodega,
                                    f"SELECT COUNT(*) FROM {esquema}.{hecho} WHERE {condicion}")
        resultados.append(verificar(f"líneas {canal} con alguna llave vacía", 0, sin_llave))
    return all(resultados)


# ¿Hay en el origen pedidos más nuevos que el último que está en la bodega?
def hay_datos_nuevos(conexion_origen, conexion_bodega, esquema):
    ultima_origen = consultar_valor(conexion_origen, "SELECT MAX(ModifiedDate) FROM Sales.SalesOrderHeader")
    if not inspect(conexion_bodega).has_table("FactVentasInternet", schema=esquema):
        return True
    ultima_carga = consultar_valor(conexion_bodega,
                                   f"SELECT MAX(FechaCarga) FROM {esquema}.FactVentasInternet")
    # Bodega vacía: hay que cargar
    if ultima_carga is None:
        return True
    print(f"  Último cambio en el origen: {ultima_origen}")
    print(f"  Última carga en la bodega:  {ultima_carga}")
    return ultima_origen.date() >= ultima_carga
