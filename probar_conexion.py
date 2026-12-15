# probar_conexion.py : prueba la contraseña de Azure sin guardarla en ningún archivo
# Uso:  python probar_conexion.py
import getpass
from sqlalchemy import create_engine, text
from etl.conexion import leer_configuracion, armar_url

configuracion = leer_configuracion("configuracion.yml")
usuario = configuracion["origen"]["usuario"]

# getpass no muestra lo que escribes (es normal que no aparezca nada al teclear)
contrasena = getpass.getpass(f"Contraseña de '{usuario}' (no se verá al escribir): ")

for seccion in ("origen", "bodega"):
    # Copia de la sección con la contraseña escrita, solo en memoria
    datos = dict(configuracion[seccion], contrasena=contrasena)
    try:
        motor = create_engine(armar_url(datos), connect_args={"timeout": 30})
        with motor.connect() as conexion:
            base = conexion.execute(text("SELECT DB_NAME()")).scalar()
        print(f"OK    {seccion}: conectado a '{base}'")
    except Exception as error:
        mensaje = str(error)
        if "18456" in mensaje:
            motivo = "usuario o contraseña incorrectos"
        elif "40615" in mensaje:
            motivo = "tu IP no está permitida en el firewall de Azure"
        elif "40613" in mensaje:
            motivo = "la base está despertando (si es serverless); espera 1 minuto y repite"
        elif "47073" in mensaje:
            motivo = "el acceso público del servidor está desactivado"
        else:
            motivo = mensaje.splitlines()[0][:300]
        print(f"ERROR {seccion}: {motivo}")
