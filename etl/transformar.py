# transformar.py : la "T" del ETL. Limpia, une, traduce y calcula los datos.
import pandas as pd
from datetime import date

# Texto que se pone cuando un dato viene vacío o nulo
SIN_DATO = "No aplica"


# ------------------------------------------------------------------
# Funciones de ayuda (las usan todas las dimensiones)
# ------------------------------------------------------------------

# Quita espacios de los extremos y cambia vacíos y nulos por un texto fijo
def limpiar_textos(tabla, columnas, valor=SIN_DATO):
    for columna in columnas:
        tabla[columna] = (tabla[columna].astype("string").str.strip()
                          .replace("", pd.NA).fillna(valor))
    return tabla


# Agrega la columna de control con la fecha de hoy
def agregar_fecha_carga(tabla):
    tabla["FechaCarga"] = date.today()
    return tabla


# Convierte textos como "1961-02-23Z" (vienen así en el XML) en fechas
def texto_a_fecha(serie):
    return pd.to_datetime(serie.str.rstrip("Z"), errors="coerce").dt.date


# De todas las direcciones de cada entidad deja solo una, según el tipo preferido
def elegir_direccion(direcciones, tipos_preferidos):
    # Posición del tipo en la lista de preferencia (los que no están quedan al final)
    orden = {tipo: i for i, tipo in enumerate(tipos_preferidos)}
    tabla = direcciones.copy()
    tabla["prioridad"] = tabla["AddressTypeID"].map(orden).fillna(99)
    tabla = tabla.sort_values(["BusinessEntityID", "prioridad"])
    # drop_duplicates deja la primera (la de mayor prioridad) de cada entidad
    tabla = tabla.drop_duplicates("BusinessEntityID")
    return tabla.rename(columns={"City": "Ciudad", "PostalCode": "CodigoPostal"})[
        ["BusinessEntityID", "Ciudad", "EstadoProvincia", "Pais", "CodigoPostal"]]


# ------------------------------------------------------------------
# Dimensiones
# ------------------------------------------------------------------

def transformar_productos(productos):
    tabla = productos.copy()
    # Los códigos vienen como nchar(2): "R " -> "R"
    for columna in ["ProductLine", "Class", "Style"]:
        tabla[columna] = tabla[columna].str.strip()
    # Traducimos los códigos de una letra a texto entendible
    tabla["Linea"] = tabla["ProductLine"].map({"R": "Ruta", "M": "Montaña", "T": "Turismo", "S": "Estándar"})
    tabla["Clase"] = tabla["Class"].map({"H": "Alta", "M": "Media", "L": "Baja"})
    tabla["Estilo"] = tabla["Style"].map({"W": "Mujer", "M": "Hombre", "U": "Unisex"})
    tabla = tabla.rename(columns={
        "ProductID": "ProductoID", "ProductNumber": "NumeroProducto", "Name": "Nombre",
        "Size": "Talla", "Weight": "Peso", "StandardCost": "CostoEstandar",
        "ListPrice": "PrecioLista", "DaysToManufacture": "DiasFabricacion",
        "SellStartDate": "FechaInicioVenta", "SellEndDate": "FechaFinVenta"})
    tabla = limpiar_textos(tabla, ["Talla", "Linea", "Clase", "Estilo", "Modelo"])
    tabla = limpiar_textos(tabla, ["Color"], "Sin color")
    # Las piezas que no se venden no tienen subcategoría
    tabla = limpiar_textos(tabla, ["Subcategoria", "Categoria"], "Sin categoría")
    for columna in ["FechaInicioVenta", "FechaFinVenta"]:
        tabla[columna] = pd.to_datetime(tabla[columna]).dt.date
    columnas = ["ProductoID", "NumeroProducto", "Nombre", "Color", "Talla", "Peso", "Linea",
                "Clase", "Estilo", "Modelo", "Subcategoria", "Categoria", "CostoEstandar",
                "PrecioLista", "DiasFabricacion", "FechaInicioVenta", "FechaFinVenta"]
    return agregar_fecha_carga(tabla[columnas].drop_duplicates("ProductoID"))


def transformar_clientes(clientes, direcciones):
    tabla = clientes.copy()
    # Para una persona preferimos la dirección de la casa (Home = 2)
    direccion = elegir_direccion(direcciones, [2, 4, 1, 5, 3, 6])
    # how="left": ningún cliente se pierde aunque no tenga dirección
    tabla = tabla.merge(direccion, on="BusinessEntityID", how="left", validate="many_to_one")
    tabla["NombreCompleto"] = (tabla["FirstName"] + " " + tabla["MiddleName"].fillna("") + " "
                               + tabla["LastName"]).str.split().str.join(" ")
    tabla["Genero"] = tabla["Genero"].map({"M": "Masculino", "F": "Femenino"})
    tabla["EstadoCivil"] = tabla["EstadoCivil"].map({"M": "Casado", "S": "Soltero"})
    # La encuesta viene en inglés: la traducimos para los reportes
    tabla["IngresoAnual"] = tabla["IngresoAnual"].replace({"greater than 100000": "Más de 100000"})
    tabla["Educacion"] = tabla["Educacion"].str.strip().map({
        "Bachelors": "Pregrado", "Graduate Degree": "Posgrado", "High School": "Bachillerato",
        "Partial College": "Universidad incompleta", "Partial High School": "Bachillerato incompleto"})
    tabla["Ocupacion"] = tabla["Ocupacion"].str.strip().map({
        "Clerical": "Administrativo", "Management": "Directivo", "Manual": "Operario",
        "Professional": "Profesional", "Skilled Manual": "Técnico"})
    tabla["FechaNacimiento"] = texto_a_fecha(tabla["FechaNacimiento"])
    tabla["FechaPrimeraCompra"] = texto_a_fecha(tabla["FechaPrimeraCompra"])
    tabla = tabla.rename(columns={"CustomerID": "ClienteID", "AccountNumber": "NumeroCuenta",
                                  "FirstName": "Nombre", "LastName": "Apellido"})
    tabla = limpiar_textos(tabla, ["Genero", "EstadoCivil", "IngresoAnual", "Educacion", "Ocupacion",
                                   "Ciudad", "EstadoProvincia", "Pais", "CodigoPostal"])
    columnas = ["ClienteID", "NumeroCuenta", "Nombre", "Apellido", "NombreCompleto", "Genero",
                "EstadoCivil", "FechaNacimiento", "IngresoAnual", "Educacion", "Ocupacion",
                "PropietarioVivienda", "HijosTotales", "AutosPropios", "FechaPrimeraCompra",
                "Ciudad", "EstadoProvincia", "Pais", "CodigoPostal"]
    return agregar_fecha_carga(tabla[columnas].drop_duplicates("ClienteID"))


def transformar_revendedores(revendedores, direcciones):
    tabla = revendedores.copy()
    # Para una tienda preferimos la oficina principal (Main Office = 3)
    direccion = elegir_direccion(direcciones, [3, 4, 1, 5, 2, 6])
    tabla = tabla.merge(direccion, on="BusinessEntityID", how="left", validate="one_to_one")
    tabla["TipoNegocio"] = tabla["TipoNegocio"].str.strip().map(
        {"BM": "Revendedor de valor agregado", "BS": "Tienda especializada", "OS": "Bodega"})
    tabla["Especialidad"] = tabla["Especialidad"].str.strip().map(
        {"Mountain": "Montaña", "Road": "Ruta", "Touring": "Turismo"})
    tabla = tabla.rename(columns={"BusinessEntityID": "RevendedorID", "Name": "Nombre"})
    tabla = limpiar_textos(tabla, ["TipoNegocio", "Especialidad", "Ciudad", "EstadoProvincia",
                                   "Pais", "CodigoPostal"])
    columnas = ["RevendedorID", "Nombre", "TipoNegocio", "Especialidad", "VentasAnuales",
                "IngresosAnuales", "NumeroEmpleados", "AnioApertura", "Ciudad",
                "EstadoProvincia", "Pais", "CodigoPostal"]
    return agregar_fecha_carga(tabla[columnas])


def transformar_empleados(empleados):
    tabla = empleados.copy()
    tabla["NombreCompleto"] = tabla["FirstName"].str.strip() + " " + tabla["LastName"].str.strip()
    tabla["Genero"] = tabla["Gender"].map({"M": "Masculino", "F": "Femenino"})
    tabla["HireDate"] = pd.to_datetime(tabla["HireDate"]).dt.date
    tabla = tabla.rename(columns={"BusinessEntityID": "EmpleadoID", "JobTitle": "Cargo",
                                  "HireDate": "FechaContratacion", "SalesQuota": "CuotaVentas",
                                  "CommissionPct": "PorcentajeComision"})
    columnas = ["EmpleadoID", "NombreCompleto", "Cargo", "Genero", "FechaContratacion",
                "CuotaVentas", "PorcentajeComision"]
    return agregar_fecha_carga(tabla[columnas])


def transformar_territorios(territorios):
    tabla = territorios.rename(columns={"TerritoryID": "TerritorioID", "Name": "Region",
                                        "CountryRegionCode": "CodigoPais", "Group": "Grupo"})
    tabla["Grupo"] = tabla["Grupo"].map({"North America": "Norteamérica", "Europe": "Europa",
                                         "Pacific": "Pacífico"}).fillna(tabla["Grupo"])
    return agregar_fecha_carga(tabla[["TerritorioID", "Region", "CodigoPais", "Pais", "Grupo"]])


def transformar_promociones(promociones):
    tabla = promociones.rename(columns={
        "SpecialOfferID": "PromocionID", "Description": "Descripcion", "Type": "Tipo",
        "Category": "Categoria", "DiscountPct": "PorcentajeDescuento",
        "MinQty": "CantidadMinima", "MaxQty": "CantidadMaxima",
        "StartDate": "FechaInicio", "EndDate": "FechaFin"})
    for columna in ["FechaInicio", "FechaFin"]:
        tabla[columna] = pd.to_datetime(tabla[columna]).dt.date
    return agregar_fecha_carga(tabla)


def transformar_monedas(monedas):
    tabla = monedas.rename(columns={"CurrencyCode": "CodigoMoneda", "Name": "Nombre"})
    tabla["CodigoMoneda"] = tabla["CodigoMoneda"].str.strip()
    return agregar_fecha_carga(tabla)


# Desde qué día hasta qué día necesitamos fechas (pedido, vencimiento y envío)
def rango_de_fechas(ventas):
    inicio = ventas["OrderDate"].min()
    fin = max(ventas["DueDate"].max(), ventas["ShipDate"].max())
    return inicio, fin


# Dimensión fecha: no se extrae, se genera un registro por cada día del rango
def crear_dim_fecha(inicio, fin):
    meses = ["Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio", "Julio", "Agosto",
             "Septiembre", "Octubre", "Noviembre", "Diciembre"]
    dias = ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo"]
    fechas = pd.date_range(pd.Timestamp(inicio).normalize(), pd.Timestamp(fin).normalize(), freq="D")
    tabla = pd.DataFrame({"Fecha": fechas})
    tabla["FechaKey"] = fechas.year * 10000 + fechas.month * 100 + fechas.day
    tabla["Anio"] = fechas.year
    tabla["Semestre"] = (fechas.month > 6).astype(int) + 1
    tabla["Trimestre"] = fechas.quarter
    tabla["Mes"] = fechas.month
    tabla["NombreMes"] = [meses[m - 1] for m in fechas.month]
    tabla["DiaMes"] = fechas.day
    tabla["DiaSemana"] = fechas.dayofweek + 1
    tabla["NombreDia"] = [dias[d] for d in fechas.dayofweek]
    tabla["EsFinSemana"] = fechas.dayofweek >= 5
    tabla["Fecha"] = tabla["Fecha"].dt.date
    return agregar_fecha_carga(tabla)


# ------------------------------------------------------------------
# Hechos
# ------------------------------------------------------------------

# Llave aaaammdd a partir de una fecha
def llave_fecha(serie):
    serie = pd.to_datetime(serie)
    return (serie.dt.year * 10000 + serie.dt.month * 100 + serie.dt.day).astype("Int64")


# Calcula las medidas de cada línea de venta (comunes a los dos data marts)
def calcular_medidas(ventas, historial_costos, productos):
    tabla = ventas.copy()
    tabla["OnlineOrderFlag"] = tabla["OnlineOrderFlag"].astype(bool)
    tabla = tabla.sort_values(["SalesOrderID", "SalesOrderDetailID"])
    # Número de línea dentro de la orden: 1, 2, 3...
    tabla["NumeroLinea"] = tabla.groupby("SalesOrderID").cumcount() + 1
    # Si la venta no tiene tipo de cambio, se pactó en dólares
    tabla["CodigoMoneda"] = tabla["CodigoMoneda"].str.strip().fillna("USD")

    # Medidas de la línea
    tabla["MontoExtendido"] = tabla["OrderQty"] * tabla["UnitPrice"]
    tabla["MontoDescuento"] = tabla["MontoExtendido"] * tabla["UnitPriceDiscount"]
    tabla["MontoVenta"] = tabla["LineTotal"]

    # Costo estándar vigente el día del pedido (Production.ProductCostHistory)
    candidatos = tabla[["SalesOrderDetailID", "ProductID", "OrderDate"]].merge(
        historial_costos, on="ProductID", how="inner")
    vigente = (candidatos["StartDate"] <= candidatos["OrderDate"]) & (
        candidatos["EndDate"].isna() | (candidatos["OrderDate"] <= candidatos["EndDate"]))
    costo = (candidatos[vigente].sort_values("StartDate")
             .drop_duplicates("SalesOrderDetailID", keep="last")[["SalesOrderDetailID", "StandardCost"]])
    tabla = tabla.merge(costo, on="SalesOrderDetailID", how="left", validate="one_to_one")
    # Si no hay historial para esa fecha, usamos el costo actual del producto
    costo_actual = productos.set_index("ProductID")["StandardCost"]
    tabla["StandardCost"] = tabla["StandardCost"].fillna(tabla["ProductID"].map(costo_actual))
    tabla["CostoEstandarProducto"] = tabla["StandardCost"]
    tabla["CostoTotalProducto"] = tabla["StandardCost"] * tabla["OrderQty"]

    # Impuesto y flete vienen por orden: se reparten entre sus líneas según su peso en la venta
    total_orden = tabla.groupby("SalesOrderID")["LineTotal"].transform("sum")
    participacion = (tabla["LineTotal"] / total_orden).where(total_orden > 0, 0)
    tabla["Impuesto"] = tabla["TaxAmt"] * participacion
    tabla["Flete"] = tabla["Freight"] * participacion

    # Llaves de fecha (la misma dimensión en tres papeles)
    tabla["FechaPedidoKey"] = llave_fecha(tabla["OrderDate"])
    tabla["FechaVencimientoKey"] = llave_fecha(tabla["DueDate"])
    tabla["FechaEnvioKey"] = llave_fecha(tabla["ShipDate"])

    tabla = tabla.rename(columns={"SalesOrderNumber": "NumeroOrden", "OrderQty": "Cantidad",
                                  "UnitPrice": "PrecioUnitario",
                                  "UnitPriceDiscount": "PorcentajeDescuento"})
    # Llaves naturales que pueden venir vacías: entero "con nulos" para poder unir
    for columna in ["StoreID", "SalesPersonID", "TerritoryID"]:
        tabla[columna] = tabla[columna].astype("Int64")
    return tabla


# Cambia cada código natural por la llave subrogada de su dimensión
def poner_llave(tabla, dimension, columna_hecho, columna_dimension):
    dimension = dimension.copy()
    if dimension[columna_dimension].dtype.kind in "iu":
        dimension[columna_dimension] = dimension[columna_dimension].astype("Int64")
    # left = no perder ninguna venta; validate avisa si la dimensión tiene repetidos
    return tabla.merge(dimension, left_on=columna_hecho, right_on=columna_dimension,
                       how="left", validate="many_to_one").drop(columns=[columna_dimension])


MEDIDAS = ["Cantidad", "PrecioUnitario", "MontoExtendido", "PorcentajeDescuento", "MontoDescuento",
           "CostoEstandarProducto", "CostoTotalProducto", "MontoVenta", "Impuesto", "Flete"]
FECHAS = ["FechaPedidoKey", "FechaVencimientoKey", "FechaEnvioKey"]


# Llaves comunes a los dos hechos
def llaves_comunes(tabla, dims):
    tabla = poner_llave(tabla, dims["producto"], "ProductID", "ProductoID")
    tabla = poner_llave(tabla, dims["promocion"], "SpecialOfferID", "PromocionID")
    # La moneda se une por su código ISO (en el hecho y en la dimensión se llama igual)
    moneda = dims["moneda"].assign(CodigoMoneda=dims["moneda"]["CodigoMoneda"].str.strip())
    tabla = tabla.merge(moneda, on="CodigoMoneda", how="left", validate="many_to_one")
    tabla = poner_llave(tabla, dims["territorio"], "TerritoryID", "TerritorioID")
    return tabla


def redondear(tabla):
    for columna in MEDIDAS:
        tabla[columna] = tabla[columna].astype(float).round(4)
    return tabla


# Hecho 1: ventas por internet (OnlineOrderFlag = 1)
def transformar_hecho_internet(lineas, dims):
    tabla = lineas[lineas["OnlineOrderFlag"]].copy()
    tabla = llaves_comunes(tabla, dims)
    tabla = poner_llave(tabla, dims["cliente"], "CustomerID", "ClienteID")
    columnas = (["ProductoKey", "ClienteKey", "PromocionKey", "MonedaKey", "TerritorioKey"]
                + FECHAS + ["NumeroOrden", "NumeroLinea"] + MEDIDAS)
    return agregar_fecha_carga(redondear(tabla[columnas]))


# Hecho 2: ventas por revendedor (OnlineOrderFlag = 0)
def transformar_hecho_revendedor(lineas, dims):
    tabla = lineas[~lineas["OnlineOrderFlag"]].copy()
    tabla = llaves_comunes(tabla, dims)
    tabla = poner_llave(tabla, dims["revendedor"], "StoreID", "RevendedorID")
    tabla = poner_llave(tabla, dims["empleado"], "SalesPersonID", "EmpleadoID")
    columnas = (["ProductoKey", "RevendedorKey", "EmpleadoKey", "PromocionKey", "MonedaKey",
                 "TerritorioKey"] + FECHAS + ["NumeroOrden", "NumeroLinea"] + MEDIDAS)
    return agregar_fecha_carga(redondear(tabla[columnas]))
