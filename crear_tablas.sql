-- ============================================================
-- crear_tablas.sql : crea las tablas vacías de los data marts
--   Data mart 1: Ventas por Internet   (FactVentasInternet)
--   Data mart 2: Ventas por Revendedor (FactVentasRevendedor)
-- {esquema} lo reemplaza el ETL por el esquema de configuracion.yml.
-- Primero las dimensiones y al final los hechos (que dependen de ellas).
-- ============================================================

-- Dimensión fecha: un registro por día. Se usa 3 veces en cada hecho
-- (dimensión de rol): fecha de pedido, de vencimiento y de envío.
CREATE TABLE {esquema}.DimFecha (
    -- Llave "inteligente" aaaammdd (20240131), estándar en bodegas de datos
    FechaKey        INT PRIMARY KEY,
    Fecha           DATE NOT NULL UNIQUE,
    Anio            SMALLINT,
    Semestre        TINYINT,
    Trimestre       TINYINT,
    Mes             TINYINT,
    NombreMes       NVARCHAR(15),
    DiaMes          TINYINT,
    -- 1 = lunes ... 7 = domingo
    DiaSemana       TINYINT,
    NombreDia       NVARCHAR(15),
    EsFinSemana     BIT,
    -- Columna de control: fecha en que se cargó el registro
    FechaCarga      DATE
);

-- Dimensión producto: aplana Product + ProductSubcategory + ProductCategory + ProductModel
CREATE TABLE {esquema}.DimProducto (
    ProductoKey       INT IDENTITY(1,1) PRIMARY KEY,
    -- Llave natural: Production.Product.ProductID
    ProductoID        INT NOT NULL UNIQUE,
    NumeroProducto    NVARCHAR(25),
    Nombre            NVARCHAR(50),
    Color             NVARCHAR(15),
    Talla             NVARCHAR(10),
    Peso              DECIMAL(8,2),
    Linea             NVARCHAR(15),
    Clase             NVARCHAR(10),
    Estilo            NVARCHAR(10),
    Modelo            NVARCHAR(50),
    Subcategoria      NVARCHAR(50),
    Categoria         NVARCHAR(50),
    CostoEstandar     DECIMAL(19,4),
    PrecioLista       DECIMAL(19,4),
    DiasFabricacion   INT,
    FechaInicioVenta  DATE,
    FechaFinVenta     DATE,
    FechaCarga        DATE
);

-- Dimensión cliente: personas que compran por internet (Sales.Customer sin tienda)
CREATE TABLE {esquema}.DimCliente (
    ClienteKey            INT IDENTITY(1,1) PRIMARY KEY,
    -- Llave natural: Sales.Customer.CustomerID
    ClienteID             INT NOT NULL UNIQUE,
    NumeroCuenta          NVARCHAR(10),
    Nombre                NVARCHAR(50),
    Apellido              NVARCHAR(50),
    NombreCompleto        NVARCHAR(150),
    Genero                NVARCHAR(10),
    EstadoCivil           NVARCHAR(10),
    FechaNacimiento       DATE,
    IngresoAnual          NVARCHAR(30),
    Educacion             NVARCHAR(40),
    Ocupacion             NVARCHAR(40),
    PropietarioVivienda   BIT,
    HijosTotales          TINYINT,
    AutosPropios          TINYINT,
    FechaPrimeraCompra    DATE,
    Ciudad                NVARCHAR(30),
    EstadoProvincia       NVARCHAR(50),
    Pais                  NVARCHAR(50),
    CodigoPostal          NVARCHAR(15),
    FechaCarga            DATE
);

-- Dimensión revendedor: tiendas que compran para revender (Sales.Store)
CREATE TABLE {esquema}.DimRevendedor (
    RevendedorKey     INT IDENTITY(1,1) PRIMARY KEY,
    -- Llave natural: Sales.Store.BusinessEntityID
    RevendedorID      INT NOT NULL UNIQUE,
    Nombre            NVARCHAR(50),
    TipoNegocio       NVARCHAR(30),
    Especialidad      NVARCHAR(20),
    VentasAnuales     DECIMAL(19,4),
    IngresosAnuales   DECIMAL(19,4),
    NumeroEmpleados   INT,
    AnioApertura      SMALLINT,
    Ciudad            NVARCHAR(30),
    EstadoProvincia   NVARCHAR(50),
    Pais              NVARCHAR(50),
    CodigoPostal      NVARCHAR(15),
    FechaCarga        DATE
);

-- Dimensión empleado: vendedores que atienden a los revendedores
CREATE TABLE {esquema}.DimEmpleado (
    EmpleadoKey         INT IDENTITY(1,1) PRIMARY KEY,
    -- Llave natural: Sales.SalesPerson.BusinessEntityID
    EmpleadoID          INT NOT NULL UNIQUE,
    NombreCompleto      NVARCHAR(150),
    Cargo               NVARCHAR(50),
    Genero              NVARCHAR(10),
    FechaContratacion   DATE,
    CuotaVentas         DECIMAL(19,4),
    PorcentajeComision  DECIMAL(10,4),
    FechaCarga          DATE
);

-- Dimensión territorio de ventas
CREATE TABLE {esquema}.DimTerritorio (
    TerritorioKey   INT IDENTITY(1,1) PRIMARY KEY,
    -- Llave natural: Sales.SalesTerritory.TerritoryID
    TerritorioID    INT NOT NULL UNIQUE,
    Region          NVARCHAR(50),
    CodigoPais      NVARCHAR(3),
    Pais            NVARCHAR(50),
    Grupo           NVARCHAR(50),
    FechaCarga      DATE
);

-- Dimensión promoción (Sales.SpecialOffer)
CREATE TABLE {esquema}.DimPromocion (
    PromocionKey         INT IDENTITY(1,1) PRIMARY KEY,
    -- Llave natural: Sales.SpecialOffer.SpecialOfferID
    PromocionID          INT NOT NULL UNIQUE,
    Descripcion          NVARCHAR(255),
    Tipo                 NVARCHAR(50),
    Categoria            NVARCHAR(50),
    PorcentajeDescuento  DECIMAL(10,4),
    CantidadMinima       INT,
    CantidadMaxima       INT,
    FechaInicio          DATE,
    FechaFin             DATE,
    FechaCarga           DATE
);

-- Dimensión moneda en la que se pactó la venta
CREATE TABLE {esquema}.DimMoneda (
    MonedaKey      INT IDENTITY(1,1) PRIMARY KEY,
    -- Llave natural: código ISO (USD, EUR, ...)
    CodigoMoneda   NCHAR(3) NOT NULL UNIQUE,
    Nombre         NVARCHAR(50),
    FechaCarga     DATE
);

-- ------------------------------------------------------------
-- Hecho 1: ventas por internet. Grano: una línea de una orden de venta en línea.
-- ------------------------------------------------------------
CREATE TABLE {esquema}.FactVentasInternet (
    VentaInternetKey       INT IDENTITY(1,1) PRIMARY KEY,
    ProductoKey            INT REFERENCES {esquema}.DimProducto(ProductoKey),
    ClienteKey             INT REFERENCES {esquema}.DimCliente(ClienteKey),
    PromocionKey           INT REFERENCES {esquema}.DimPromocion(PromocionKey),
    MonedaKey              INT REFERENCES {esquema}.DimMoneda(MonedaKey),
    TerritorioKey          INT REFERENCES {esquema}.DimTerritorio(TerritorioKey),
    FechaPedidoKey         INT REFERENCES {esquema}.DimFecha(FechaKey),
    FechaVencimientoKey    INT REFERENCES {esquema}.DimFecha(FechaKey),
    FechaEnvioKey          INT REFERENCES {esquema}.DimFecha(FechaKey),
    -- Dimensiones degeneradas: identifican la línea en el origen
    NumeroOrden            NVARCHAR(25) NOT NULL,
    NumeroLinea            SMALLINT NOT NULL,
    -- Medidas
    Cantidad               SMALLINT,
    PrecioUnitario         DECIMAL(19,4),
    MontoExtendido         DECIMAL(19,4),
    PorcentajeDescuento    DECIMAL(10,4),
    MontoDescuento         DECIMAL(19,4),
    CostoEstandarProducto  DECIMAL(19,4),
    CostoTotalProducto     DECIMAL(19,4),
    MontoVenta             DECIMAL(19,4),
    Impuesto               DECIMAL(19,4),
    Flete                  DECIMAL(19,4),
    FechaCarga             DATE,
    -- Una misma línea de orden no puede cargarse dos veces
    CONSTRAINT UQ_FactVentasInternet UNIQUE (NumeroOrden, NumeroLinea)
);

-- ------------------------------------------------------------
-- Hecho 2: ventas por revendedor. Grano: una línea de una orden de venta a una tienda.
-- ------------------------------------------------------------
CREATE TABLE {esquema}.FactVentasRevendedor (
    VentaRevendedorKey     INT IDENTITY(1,1) PRIMARY KEY,
    ProductoKey            INT REFERENCES {esquema}.DimProducto(ProductoKey),
    RevendedorKey          INT REFERENCES {esquema}.DimRevendedor(RevendedorKey),
    EmpleadoKey            INT REFERENCES {esquema}.DimEmpleado(EmpleadoKey),
    PromocionKey           INT REFERENCES {esquema}.DimPromocion(PromocionKey),
    MonedaKey              INT REFERENCES {esquema}.DimMoneda(MonedaKey),
    TerritorioKey          INT REFERENCES {esquema}.DimTerritorio(TerritorioKey),
    FechaPedidoKey         INT REFERENCES {esquema}.DimFecha(FechaKey),
    FechaVencimientoKey    INT REFERENCES {esquema}.DimFecha(FechaKey),
    FechaEnvioKey          INT REFERENCES {esquema}.DimFecha(FechaKey),
    NumeroOrden            NVARCHAR(25) NOT NULL,
    NumeroLinea            SMALLINT NOT NULL,
    Cantidad               SMALLINT,
    PrecioUnitario         DECIMAL(19,4),
    MontoExtendido         DECIMAL(19,4),
    PorcentajeDescuento    DECIMAL(10,4),
    MontoDescuento         DECIMAL(19,4),
    CostoEstandarProducto  DECIMAL(19,4),
    CostoTotalProducto     DECIMAL(19,4),
    MontoVenta             DECIMAL(19,4),
    Impuesto               DECIMAL(19,4),
    Flete                  DECIMAL(19,4),
    FechaCarga             DATE,
    CONSTRAINT UQ_FactVentasRevendedor UNIQUE (NumeroOrden, NumeroLinea)
);

-- Índices sobre las llaves más usadas en los reportes
CREATE INDEX IX_FVI_FechaPedido ON {esquema}.FactVentasInternet (FechaPedidoKey);
CREATE INDEX IX_FVI_Producto    ON {esquema}.FactVentasInternet (ProductoKey);
CREATE INDEX IX_FVR_FechaPedido ON {esquema}.FactVentasRevendedor (FechaPedidoKey);
CREATE INDEX IX_FVR_Producto    ON {esquema}.FactVentasRevendedor (ProductoKey);
