# app.py : módulo de visualización de los data marts de ventas (punto 5)
#   streamlit run reportes/app.py                                      -> bodega en Azure
#   streamlit run reportes/app.py -- --config configuracion.local.yml  -> bodega local
import argparse
import sys
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st
from sqlalchemy import text

# Para poder importar el paquete etl desde esta carpeta
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from etl import conexion  # noqa: E402

st.set_page_config(page_title="Ventas AdventureWorks", layout="wide")
COLORES = {"Internet": "#2563eb", "Revendedor": "#ea580c"}


def leer_argumentos():
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default="configuracion.yml")
    return parser.parse_known_args()[0]


@st.cache_resource
def conectar(archivo_config):
    config = conexion.leer_configuracion(archivo_config)
    return conexion.crear_conexion(config["bodega"]), config["esquema"]


# Une cada hecho con sus dimensiones (una fila por línea de venta)
@st.cache_data(ttl=3600, show_spinner="Consultando la bodega...")
def cargar_datos(archivo_config):
    motor, e = conectar(archivo_config)
    comunes = f"""
        f.NumeroOrden, f.Cantidad, f.MontoVenta, f.CostoTotalProducto, f.MontoDescuento,
        f.Impuesto, f.Flete, fp.Fecha, fp.Anio, fp.Trimestre, fp.Mes, fp.NombreMes,
        p.Nombre AS Producto, p.Categoria, p.Subcategoria, p.Modelo,
        t.Region, t.Pais AS PaisTerritorio, t.Grupo, pr.Descripcion AS Promocion, m.CodigoMoneda"""
    uniones = f"""
        JOIN {e}.DimFecha fp      ON fp.FechaKey = f.FechaPedidoKey
        JOIN {e}.DimProducto p    ON p.ProductoKey = f.ProductoKey
        JOIN {e}.DimTerritorio t  ON t.TerritorioKey = f.TerritorioKey
        JOIN {e}.DimPromocion pr  ON pr.PromocionKey = f.PromocionKey
        JOIN {e}.DimMoneda m      ON m.MonedaKey = f.MonedaKey"""
    internet = pd.read_sql_query(text(f"""
        SELECT {comunes}, c.NombreCompleto AS Cliente, c.Genero, c.EstadoCivil, c.IngresoAnual,
               c.Educacion, c.Ciudad, c.Pais AS PaisCliente
        FROM {e}.FactVentasInternet f {uniones}
        JOIN {e}.DimCliente c ON c.ClienteKey = f.ClienteKey"""), motor)
    revendedor = pd.read_sql_query(text(f"""
        SELECT {comunes}, r.Nombre AS Revendedor, r.TipoNegocio, r.Especialidad,
               r.Pais AS PaisRevendedor, emp.NombreCompleto AS Vendedor
        FROM {e}.FactVentasRevendedor f {uniones}
        JOIN {e}.DimRevendedor r ON r.RevendedorKey = f.RevendedorKey
        JOIN {e}.DimEmpleado emp ON emp.EmpleadoKey = f.EmpleadoKey"""), motor)
    for tabla in (internet, revendedor):
        tabla["Fecha"] = pd.to_datetime(tabla["Fecha"])
        tabla["Margen"] = tabla["MontoVenta"] - tabla["CostoTotalProducto"]
        for columna in ["MontoVenta", "CostoTotalProducto", "MontoDescuento", "Impuesto", "Flete", "Margen"]:
            tabla[columna] = tabla[columna].astype(float)
    internet["Canal"], revendedor["Canal"] = "Internet", "Revendedor"
    return internet, revendedor


def dinero(valor):
    # Abreviado para que quepa en las tarjetas: $110.0 M, $476.9 mil
    if abs(valor) >= 1e6:
        return f"${valor / 1e6:,.1f} M"
    if abs(valor) >= 1e3:
        return f"${valor / 1e3:,.1f} mil"
    return f"${valor:,.0f}"


def indicadores(tabla):
    columnas = st.columns(5)
    venta = tabla["MontoVenta"].sum()
    columnas[0].metric("Ventas", dinero(venta))
    columnas[1].metric("Órdenes", f"{tabla['NumeroOrden'].nunique():,}")
    columnas[2].metric("Unidades", f"{tabla['Cantidad'].sum() / 1e3:,.1f} mil")
    columnas[3].metric("Margen bruto", dinero(tabla["Margen"].sum()))
    columnas[4].metric("% margen", f"{(tabla['Margen'].sum() / venta * 100) if venta else 0:.1f}%")


def barras(tabla, por, titulo, top=None, color=None):
    datos = tabla.groupby(por, as_index=False)["MontoVenta"].sum().sort_values("MontoVenta", ascending=False)
    if top:
        datos = datos.head(top)
    figura = px.bar(datos, x="MontoVenta", y=por, orientation="h", title=titulo,
                    labels={"MontoVenta": "Ventas (USD)", por: ""},
                    color_discrete_sequence=[color or "#2563eb"])
    figura.update_layout(yaxis={"categoryorder": "total ascending"}, height=420, margin={"l": 10, "r": 10})
    st.plotly_chart(figura, use_container_width=True)


def descargar(tabla, nombre):
    st.download_button("Descargar CSV", tabla.to_csv(index=False).encode("utf-8-sig"),
                       file_name=f"{nombre}.csv", mime="text/csv")


# ------------------------------------------------------------------
archivo_config = leer_argumentos().config
st.title("Ventas AdventureWorks")
st.caption("Data marts Ventas por Internet y Ventas por Revendedor · fuente: esquema datamart de la bodega")

try:
    internet, revendedor = cargar_datos(archivo_config)
except Exception as error:  # conexión fallida, firewall de Azure, contraseña...
    st.error(f"No se pudo leer la bodega con {archivo_config}: {error}")
    st.stop()

# Filtros (aplican a todas las pestañas)
with st.sidebar:
    st.header("Filtros")
    anios = sorted(set(internet["Anio"]) | set(revendedor["Anio"]))
    anio_desde, anio_hasta = st.select_slider("Años", options=anios, value=(anios[0], anios[-1]))
    grupos = st.multiselect("Grupo de territorio", sorted(internet["Grupo"].unique()))
    categorias = st.multiselect("Categoría de producto", sorted(set(internet["Categoria"]) | set(revendedor["Categoria"])))
    if st.button("Volver a consultar la bodega"):
        st.cache_data.clear()
        st.rerun()


def filtrar(tabla):
    tabla = tabla[tabla["Anio"].between(anio_desde, anio_hasta)]
    if grupos:
        tabla = tabla[tabla["Grupo"].isin(grupos)]
    if categorias:
        tabla = tabla[tabla["Categoria"].isin(categorias)]
    return tabla


internet_f, revendedor_f = filtrar(internet), filtrar(revendedor)
ambos = pd.concat([internet_f, revendedor_f], ignore_index=True)

resumen, pest_internet, pest_revendedor, reporte = st.tabs(
    ["Resumen", "Ventas por Internet", "Ventas por Revendedor", "Reporte a la medida"])

with resumen:
    indicadores(ambos)
    mensual = (ambos.groupby([pd.Grouper(key="Fecha", freq="MS"), "Canal"])["MontoVenta"].sum().reset_index())
    figura = px.line(mensual, x="Fecha", y="MontoVenta", color="Canal", color_discrete_map=COLORES,
                     title="Ventas mensuales por canal", labels={"MontoVenta": "Ventas (USD)", "Fecha": ""})
    st.plotly_chart(figura, use_container_width=True)
    izquierda, derecha = st.columns(2)
    with izquierda:
        por_categoria = ambos.groupby(["Categoria", "Canal"], as_index=False)["MontoVenta"].sum()
        st.plotly_chart(px.bar(por_categoria, x="Categoria", y="MontoVenta", color="Canal", barmode="group",
                               color_discrete_map=COLORES, title="Ventas por categoría y canal",
                               labels={"MontoVenta": "Ventas (USD)", "Categoria": ""}), use_container_width=True)
    with derecha:
        por_pais = ambos.groupby(["PaisTerritorio", "Canal"], as_index=False)["MontoVenta"].sum()
        st.plotly_chart(px.bar(por_pais, x="PaisTerritorio", y="MontoVenta", color="Canal", barmode="group",
                               color_discrete_map=COLORES, title="Ventas por país del territorio",
                               labels={"MontoVenta": "Ventas (USD)", "PaisTerritorio": ""}), use_container_width=True)

with pest_internet:
    indicadores(internet_f)
    izquierda, derecha = st.columns(2)
    with izquierda:
        barras(internet_f, "Subcategoria", "Subcategorías más vendidas", top=10)
        barras(internet_f, "IngresoAnual", "Ventas por ingreso anual del cliente")
    with derecha:
        barras(internet_f, "Producto", "Top 10 productos", top=10)
        genero = internet_f.groupby(["Anio", "Genero"], as_index=False)["MontoVenta"].sum()
        st.plotly_chart(px.bar(genero, x="Anio", y="MontoVenta", color="Genero", barmode="group",
                               title="Ventas por año y género del cliente",
                               labels={"MontoVenta": "Ventas (USD)", "Anio": "Año"}), use_container_width=True)
    st.subheader("Top 20 clientes")
    clientes = (internet_f.groupby(["Cliente", "PaisCliente"], as_index=False)
                .agg(Ventas=("MontoVenta", "sum"), Ordenes=("NumeroOrden", "nunique"))
                .sort_values("Ventas", ascending=False).head(20))
    st.dataframe(clientes, hide_index=True, use_container_width=True,
                 column_config={"Ventas": st.column_config.NumberColumn(format="$%.2f")})

with pest_revendedor:
    indicadores(revendedor_f)
    izquierda, derecha = st.columns(2)
    naranja = COLORES["Revendedor"]
    with izquierda:
        barras(revendedor_f, "Vendedor", "Ventas por vendedor", color=naranja)
        barras(revendedor_f, "TipoNegocio", "Ventas por tipo de revendedor", color=naranja)
    with derecha:
        barras(revendedor_f, "Revendedor", "Top 10 revendedores", top=10, color=naranja)
        barras(revendedor_f, "Subcategoria", "Subcategorías más vendidas", top=10, color=naranja)

with reporte:
    st.write("Elige el canal, cómo agrupar y qué medir. El resultado se puede descargar en CSV.")
    canal = st.radio("Canal", ["Ambos", "Internet", "Revendedor"], horizontal=True)
    base = {"Ambos": ambos, "Internet": internet_f, "Revendedor": revendedor_f}[canal]
    opciones = ["Canal", "Anio", "Trimestre", "NombreMes", "Grupo", "PaisTerritorio", "Region",
                "Categoria", "Subcategoria", "Modelo", "Producto", "Promocion", "CodigoMoneda"]
    if canal == "Internet":
        opciones += ["Genero", "EstadoCivil", "IngresoAnual", "Educacion", "PaisCliente"]
    if canal == "Revendedor":
        opciones += ["Revendedor", "TipoNegocio", "Especialidad", "Vendedor", "PaisRevendedor"]
    agrupar = st.multiselect("Agrupar por", opciones, default=["Anio", "Categoria"])
    medidas = st.multiselect("Medidas", ["MontoVenta", "Cantidad", "CostoTotalProducto", "Margen",
                                         "MontoDescuento", "Impuesto", "Flete"],
                             default=["MontoVenta", "Cantidad", "Margen"])
    if agrupar and medidas:
        resultado = base.groupby(agrupar, as_index=False)[medidas].sum().sort_values(medidas[0], ascending=False)
        st.dataframe(resultado, hide_index=True, use_container_width=True)
        descargar(resultado, "reporte_ventas")
