# extraer.py : la "E" del ETL. Solo LEE datos de la base operacional, no los cambia.
# A diferencia de la guía (read_sql_table), aquí usamos read_sql_query: AdventureWorks
# tiene esquemas (Sales, Person, Production...) y así traemos solo las columnas necesarias.
import pandas as pd
from sqlalchemy import text


# Ejecuta una consulta y devuelve el resultado como DataFrame
def extraer_consulta(nombre, consulta, conexion):
    tabla = pd.read_sql_query(text(consulta), conexion)
    print(f"  Extraída {nombre}: {len(tabla)} filas")
    return tabla


# Productos con su subcategoría, categoría y modelo
def extraer_productos(conexion_origen):
    consulta = """
        SELECT p.ProductID, p.ProductNumber, p.Name, p.Color, p.Size, p.Weight,
               p.ProductLine, p.Class, p.Style, p.StandardCost, p.ListPrice,
               p.DaysToManufacture, p.SellStartDate, p.SellEndDate,
               pm.Name AS Modelo, ps.Name AS Subcategoria, pc.Name AS Categoria
        FROM Production.Product p
        LEFT JOIN Production.ProductModel pm        ON pm.ProductModelID = p.ProductModelID
        LEFT JOIN Production.ProductSubcategory ps  ON ps.ProductSubcategoryID = p.ProductSubcategoryID
        LEFT JOIN Production.ProductCategory pc     ON pc.ProductCategoryID = ps.ProductCategoryID"""
    return extraer_consulta("productos", consulta, conexion_origen)


# Clientes individuales (internet): datos de la persona + encuesta demográfica en XML
def extraer_clientes(conexion_origen):
    consulta = """
        WITH XMLNAMESPACES ('http://schemas.microsoft.com/sqlserver/2004/07/adventure-works/IndividualSurvey' AS ns)
        SELECT c.CustomerID, c.AccountNumber, p.BusinessEntityID,
               p.FirstName, p.MiddleName, p.LastName,
               p.Demographics.value('(/ns:IndividualSurvey/ns:Gender)[1]', 'nvarchar(5)')            AS Genero,
               p.Demographics.value('(/ns:IndividualSurvey/ns:MaritalStatus)[1]', 'nvarchar(5)')     AS EstadoCivil,
               p.Demographics.value('(/ns:IndividualSurvey/ns:BirthDate)[1]', 'nvarchar(20)')        AS FechaNacimiento,
               p.Demographics.value('(/ns:IndividualSurvey/ns:YearlyIncome)[1]', 'nvarchar(30)')     AS IngresoAnual,
               p.Demographics.value('(/ns:IndividualSurvey/ns:Education)[1]', 'nvarchar(40)')        AS Educacion,
               p.Demographics.value('(/ns:IndividualSurvey/ns:Occupation)[1]', 'nvarchar(40)')       AS Ocupacion,
               p.Demographics.value('(/ns:IndividualSurvey/ns:HomeOwnerFlag)[1]', 'int')             AS PropietarioVivienda,
               p.Demographics.value('(/ns:IndividualSurvey/ns:TotalChildren)[1]', 'int')             AS HijosTotales,
               p.Demographics.value('(/ns:IndividualSurvey/ns:NumberCarsOwned)[1]', 'int')           AS AutosPropios,
               p.Demographics.value('(/ns:IndividualSurvey/ns:DateFirstPurchase)[1]', 'nvarchar(20)') AS FechaPrimeraCompra
        FROM Sales.Customer c
        JOIN Person.Person p ON p.BusinessEntityID = c.PersonID
        WHERE c.StoreID IS NULL"""
    return extraer_consulta("clientes", consulta, conexion_origen)


# Tiendas revendedoras + encuesta de la tienda en XML
def extraer_revendedores(conexion_origen):
    consulta = """
        WITH XMLNAMESPACES ('http://schemas.microsoft.com/sqlserver/2004/07/adventure-works/StoreSurvey' AS ns)
        SELECT s.BusinessEntityID, s.Name,
               s.Demographics.value('(/ns:StoreSurvey/ns:BusinessType)[1]', 'nvarchar(5)')   AS TipoNegocio,
               s.Demographics.value('(/ns:StoreSurvey/ns:Specialty)[1]', 'nvarchar(20)')     AS Especialidad,
               s.Demographics.value('(/ns:StoreSurvey/ns:AnnualSales)[1]', 'money')          AS VentasAnuales,
               s.Demographics.value('(/ns:StoreSurvey/ns:AnnualRevenue)[1]', 'money')        AS IngresosAnuales,
               s.Demographics.value('(/ns:StoreSurvey/ns:NumberEmployees)[1]', 'int')        AS NumeroEmpleados,
               s.Demographics.value('(/ns:StoreSurvey/ns:YearOpened)[1]', 'int')             AS AnioApertura
        FROM Sales.Store s"""
    return extraer_consulta("revendedores", consulta, conexion_origen)


# Todas las direcciones de personas y tiendas (luego se elige una por entidad)
def extraer_direcciones(conexion_origen):
    consulta = """
        SELECT bea.BusinessEntityID, bea.AddressTypeID, a.City, a.PostalCode,
               sp.Name AS EstadoProvincia, cr.Name AS Pais
        FROM Person.BusinessEntityAddress bea
        JOIN Person.Address a         ON a.AddressID = bea.AddressID
        JOIN Person.StateProvince sp  ON sp.StateProvinceID = a.StateProvinceID
        JOIN Person.CountryRegion cr  ON cr.CountryRegionCode = sp.CountryRegionCode"""
    return extraer_consulta("direcciones", consulta, conexion_origen)


# Vendedores (un vendedor es un empleado y una persona)
def extraer_empleados(conexion_origen):
    consulta = """
        SELECT sp.BusinessEntityID, p.FirstName, p.LastName, e.JobTitle, e.Gender,
               e.HireDate, sp.SalesQuota, sp.CommissionPct
        FROM Sales.SalesPerson sp
        JOIN HumanResources.Employee e ON e.BusinessEntityID = sp.BusinessEntityID
        JOIN Person.Person p           ON p.BusinessEntityID = sp.BusinessEntityID"""
    return extraer_consulta("empleados", consulta, conexion_origen)


# Territorios de venta con el nombre del país
def extraer_territorios(conexion_origen):
    consulta = """
        SELECT t.TerritoryID, t.Name, t.CountryRegionCode, cr.Name AS Pais, t.[Group]
        FROM Sales.SalesTerritory t
        JOIN Person.CountryRegion cr ON cr.CountryRegionCode = t.CountryRegionCode"""
    return extraer_consulta("territorios", consulta, conexion_origen)


# Promociones
def extraer_promociones(conexion_origen):
    consulta = """
        SELECT SpecialOfferID, Description, Type, Category, DiscountPct,
               MinQty, MaxQty, StartDate, EndDate
        FROM Sales.SpecialOffer"""
    return extraer_consulta("promociones", consulta, conexion_origen)


# Monedas ISO
def extraer_monedas(conexion_origen):
    consulta = "SELECT CurrencyCode, Name FROM Sales.Currency"
    return extraer_consulta("monedas", consulta, conexion_origen)


# Historial de costos: sirve para saber el costo del producto el día de la venta
def extraer_historial_costos(conexion_origen):
    consulta = "SELECT ProductID, StartDate, EndDate, StandardCost FROM Production.ProductCostHistory"
    return extraer_consulta("historial de costos", consulta, conexion_origen)


# Líneas de venta con los datos de su encabezado. OnlineOrderFlag separa los dos data marts:
# 1 = venta por internet, 0 = venta a un revendedor.
def extraer_ventas(conexion_origen):
    consulta = """
        SELECT h.SalesOrderID, h.SalesOrderNumber, h.OnlineOrderFlag,
               h.OrderDate, h.DueDate, h.ShipDate,
               h.CustomerID, c.StoreID, h.SalesPersonID, h.TerritoryID,
               cr.ToCurrencyCode AS CodigoMoneda,
               h.TaxAmt, h.Freight,
               d.SalesOrderDetailID, d.ProductID, d.SpecialOfferID,
               d.OrderQty, d.UnitPrice, d.UnitPriceDiscount, d.LineTotal
        FROM Sales.SalesOrderDetail d
        JOIN Sales.SalesOrderHeader h  ON h.SalesOrderID = d.SalesOrderID
        JOIN Sales.Customer c          ON c.CustomerID = h.CustomerID
        LEFT JOIN Sales.CurrencyRate cr ON cr.CurrencyRateID = h.CurrencyRateID"""
    return extraer_consulta("líneas de venta", consulta, conexion_origen)


# Lee de la BODEGA las dimensiones ya cargadas: el hecho necesita sus llaves subrogadas
def extraer_dimensiones_bodega(conexion_bodega, esquema):
    consultas = {
        "producto":   f"SELECT ProductoKey, ProductoID FROM {esquema}.DimProducto",
        "cliente":    f"SELECT ClienteKey, ClienteID FROM {esquema}.DimCliente",
        "revendedor": f"SELECT RevendedorKey, RevendedorID FROM {esquema}.DimRevendedor",
        "empleado":   f"SELECT EmpleadoKey, EmpleadoID FROM {esquema}.DimEmpleado",
        "territorio": f"SELECT TerritorioKey, TerritorioID FROM {esquema}.DimTerritorio",
        "promocion":  f"SELECT PromocionKey, PromocionID FROM {esquema}.DimPromocion",
        "moneda":     f"SELECT MonedaKey, CodigoMoneda FROM {esquema}.DimMoneda",
        "fecha":      f"SELECT FechaKey FROM {esquema}.DimFecha",
    }
    return {nombre: extraer_consulta(f"Dim {nombre} (bodega)", sql, conexion_bodega)
            for nombre, sql in consultas.items()}
