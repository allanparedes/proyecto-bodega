# conexion.py : lee la configuración y crea las conexiones a SQL Server / Azure SQL
import yaml
from pathlib import Path
from sqlalchemy import create_engine, URL

# Carpeta principal del proyecto (la que contiene la carpeta "etl")
CARPETA_PROYECTO = Path(__file__).resolve().parent.parent

# Driver ODBC que usa pyodbc para hablar con SQL Server
DRIVER_ODBC = "ODBC Driver 18 for SQL Server"


# Lee el archivo de configuración y lo devuelve como diccionario
def leer_configuracion(nombre_archivo="configuracion.yml"):
    # La ruta se arma desde la carpeta del proyecto, sin importar desde dónde se ejecute
    ruta_archivo = CARPETA_PROYECTO / nombre_archivo
    with open(ruta_archivo, "r", encoding="utf-8") as archivo:
        return yaml.safe_load(archivo)


# Arma la dirección de conexión (URL) de una base a partir de su sección del .yml
def armar_url(datos, base_datos=None):
    # Opciones que se le pasan al driver ODBC
    opciones = {
        "driver": DRIVER_ODBC,
        # Azure exige conexiones cifradas
        "Encrypt": "yes",
        # En local el certificado es autofirmado: hay que confiar en él
        "TrustServerCertificate": "yes" if datos.get("confiar_certificado") else "no",
    }
    # Autenticación de Windows: no se envía usuario ni contraseña
    if datos.get("autenticacion") == "windows":
        opciones["Trusted_Connection"] = "yes"
        usuario, contrasena = None, None
    # Autenticación de SQL Server (la que usa Azure)
    else:
        usuario, contrasena = datos["usuario"], str(datos["contrasena"])
    # URL.create arma la dirección por partes: símbolos raros en la contraseña no la rompen
    return URL.create(
        drivername="mssql+pyodbc",
        username=usuario,
        password=contrasena,
        host=datos["servidor"],
        # Sin puerto en el .yml, el driver usa el predeterminado (o memoria compartida en local)
        port=datos.get("puerto"),
        database=base_datos or datos["base_datos"],
        query=opciones,
    )


# Devuelve un engine listo para leer y escribir con pandas
def crear_conexion(datos):
    # fast_executemany acelera mucho los INSERT masivos de pandas en SQL Server
    return create_engine(armar_url(datos), fast_executemany=True)
