# ETL y reportes: data marts de ventas de AdventureWorks

Origen: base operacional `base-oltp` (AdventureWorks2025) en Azure SQL.
Destino: esquema `datamart` de la base `bodega-data` en el mismo servidor de Azure.

## Estructura

```
proyecto-bodega/
├── configuracion.ejemplo.yml ← plantilla: cópiala como configuracion.yml y pon tu contraseña
├── configuracion.local.yml  ← la misma, contra SQL Server de tu PC (pruebas)
├── requisitos.txt           ← librerías
├── crear_tablas.sql         ← dimensiones y hechos del modelo estrella
├── principal.py             ← ejecuta el ETL completo y verifica los conteos
├── etl/
│   ├── conexion.py          ← arma las conexiones (pyodbc + ODBC Driver 18)
│   ├── extraer.py           ← E: consultas a la base operacional
│   ├── transformar.py       ← T: limpieza, traducción, medidas y llaves
│   ├── cargar.py            ← L: crea el esquema/tablas y carga con to_sql
│   └── utilidades.py        ← verificación y detección de datos nuevos
└── reportes/
    └── app.py               ← módulo de visualización (Streamlit)
```

## Cómo ejecutarlo

En PowerShell, dentro de esta carpeta:

```powershell
# 1. Crear y activar el entorno (solo la primera vez se crea)
py -3.11 -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requisitos.txt

# 2. ETL contra Azure (antes: copy configuracion.ejemplo.yml configuracion.yml y pon la contraseña)
python principal.py

# 3. Reportes (se abre en el navegador, http://localhost:8501)
streamlit run reportes/app.py
```

Para probar todo en tu PC: `python principal.py --config configuracion.local.yml`
y `streamlit run reportes/app.py -- --config configuracion.local.yml`.

## Si falla la conexión a Azure

- *Client with IP address ... is not allowed*: agrega tu IP actual en el portal de Azure
  (servidor `bodega-data` → Redes → Agregar la dirección IPv4 del cliente).
- *Login failed*: revisa usuario y contraseña en `configuracion.yml`.
- La primera conexión puede tardar si la base serverless estaba pausada: vuelve a intentar.
