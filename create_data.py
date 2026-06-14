import zipfile
import numpy as np
import pandas as pd
import os
from geopy.geocoders import Nominatim
import time
from tqdm import tqdm

# Configuración inicial
archivos = {
    "awards": "com_awards.csv",
    "awa_suppliers": "com_awa_suppliers.csv",
    "contracts": "com_contracts.csv",
    "con_items": "com_con_items.csv",
    "parties": "com_parties.csv",
    "records": "records.csv"
}

# Crear directorio para parquets si no existe
os.makedirs("parquet", exist_ok=True)

def obtener_coordenadas(direccion):
    """
    Devuelve:
    lat, lon, precision
    """
    if pd.isna(direccion) or direccion.strip() == "":
        return None, None, None

    try:
        location = geolocator.geocode(direccion, timeout=10)

        if location:
            return (
                location.latitude,
                location.longitude,
                "address"
            )
    except:
        pass

    # Intentar localidad + departamento
    partes = [p.strip() for p in direccion.split(",")]

    if len(partes) >= 3:
        try:
            consulta = ", ".join(partes[-3:])

            location = geolocator.geocode(
                consulta,
                timeout=10
            )

            if location:
                return (
                    location.latitude,
                    location.longitude,
                    "locality"
                )

        except:
            pass

    return None, None, None

def limpiar_direccion(d):
    if pd.isna(d):
        return ""

    d = d.upper()

    reemplazos = {
        "JR.": "JIRON",
        "JR ": "JIRON ",
        "AV.": "AVENIDA",
        "AV ": "AVENIDA ",
        "NRO": "",
        "N°": "",
        "Nº":"",
        "MZ.": "MANZANA",
        "LT.": "LOTE",
    }

    for viejo, nuevo in reemplazos.items():
        d = d.replace(viejo, nuevo)

    return " ".join(d.split())

def limpiar_y_unir_dataframes(dfs_por_mes):
    """Limpia y une todos los dataframes para un mes específico"""
    
    # 1. Records
    records_clean = dfs_por_mes["records"].rename(columns={
        'compiledRelease/buyer/name': 'buyer_name',
        'compiledRelease/buyer/id': 'buyer_id',
        'compiledRelease/planning/budget/project': 'project_name',
        'compiledRelease/planning/budget/projectID': 'project_id',
        'compiledRelease/planning/budget/amount/amount': 'budget_amount',
        'compiledRelease/tender/id': 'tender_id',
        'compiledRelease/tender/datePublished': 'tender_date_published',
        'compiledRelease/tender/procurementMethodDetails': 'procurement_type',
        'compiledRelease/tender/mainProcurementCategory': 'category',
        'compiledRelease/tender/value/amount_PEN': 'tender_amount',
        'compiledRelease/tender/numberOfTenderers': 'number_of_tenderers'
    })
    
    records_clean = records_clean[[
        'ocid', 'buyer_id', 'buyer_name', 'project_id', 'project_name',
        'tender_id', 'tender_date_published', 'procurement_type', 'category',
        'budget_amount', 'tender_amount', 'number_of_tenderers'
    ]]
    #records_clean["tender_amount"] = pd.to_numeric(records_clean.get("tender_amount", pd.Series([np.nan] * len(records_clean))), errors="coerce")
    #records_clean["tender_date_published"] = pd.to_datetime(records_clean.get("tender_date_published", pd.Series([pd.NaT] * len(records_clean))), errors="coerce")
    
    # 2. Awards
    awards_clean = dfs_por_mes["awards"].rename(columns={
        'compiledRelease/awards/0/id': 'award_id',
        'compiledRelease/awards/0/value/amount': 'award_amount',
        'compiledRelease/awards/0/value/currency': 'award_currency',
        'compiledRelease/awards/0/value/currencyName': 'award_currency_name',
        'compiledRelease/awards/0/date': 'award_date'
    })
    
    awards_clean = awards_clean[[
        'ocid', 'award_id', 'award_amount', 'award_currency', 'award_currency_name', 'award_date'
    ]]
    
    #awards_clean["award_amount"] = pd.to_numeric(awards_clean.get("award_amount", pd.Series([np.nan] * len(awards_clean))), errors="coerce")
    #awards_clean["award_date"] = pd.to_datetime(awards_clean.get("award_date", pd.Series([pd.NaT] * len(awards_clean))), errors="coerce")


    # 3. Suppliers
    # 3. Suppliers (AGRUPADO para evitar duplicar filas por consorcios)
    suppliers_raw = dfs_por_mes["awa_suppliers"].rename(columns={
        'compiledRelease/awards/0/id': 'award_id',
        'compiledRelease/awards/0/suppliers/0/id': 'supplier_id',
        'compiledRelease/awards/0/suppliers/0/name': 'supplier_name'
    })

    # Nos quedamos con el registro del proveedor principal para evitar duplicar la fila
    suppliers_clean = suppliers_raw.drop_duplicates(subset=['award_id']).copy()
    
    suppliers_clean = suppliers_clean[[
        'award_id', 'supplier_id', 'supplier_name'
    ]]
    

    # 4. Contracts
    contracts_clean = dfs_por_mes["contracts"].rename(columns={
        'compiledRelease/contracts/0/id': 'contract_id',
        'compiledRelease/contracts/0/awardID': 'award_id',
        'compiledRelease/contracts/0/title': 'contract_title',
        'compiledRelease/contracts/0/dateSigned': 'date_signed',
        'compiledRelease/contracts/0/value/amount': 'contract_amount',
        'compiledRelease/contracts/0/period/durationInDays': 'contract_duration_days',
        'compiledRelease/contracts/0/implementation/finalValue/amount': 'final_amount'
    })
    
    contracts_clean = contracts_clean[[
        'contract_id', 'award_id', 'contract_title', 'date_signed',
        'contract_amount', 'contract_duration_days', 'final_amount'
    ]]
    

    # 5. Con_items
    # items_clean = dfs_por_mes["con_items"].rename(columns={
    #     'compiledRelease/contracts/0/id': 'contract_id',
    #     'compiledRelease/contracts/0/items/0/description': 'item_description',
    #     'compiledRelease/contracts/0/items/0/classification/description': 'classification_description',
    #     'compiledRelease/contracts/0/items/0/unit/name': 'unit_name',
    #     'compiledRelease/contracts/0/items/0/quantity' : 'quantity'

    # })
    
    items_raw = dfs_por_mes["con_items"].rename(columns={
        'compiledRelease/contracts/0/id': 'contract_id',
        'compiledRelease/contracts/0/items/0/description': 'item_description',
        'compiledRelease/contracts/0/items/0/classification/id': 'classification_id',
        'compiledRelease/contracts/0/items/0/classification/description': 'classification_description',
        'compiledRelease/contracts/0/items/0/unit/name': 'unit_name',
        'compiledRelease/contracts/0/items/0/quantity' : 'quantity'
    })

    # Agrupamos por contrato garantizando que sigan existiendo las columnas que limpieza.py necesita
    items_clean = items_raw.groupby('contract_id').agg(
        quantity=('quantity', 'sum'),                                     # ¡Mantenemos el nombre original!
        item_description=('item_description', 'first'),                   # Rescatamos el primero para evitar errores en limpieza.py
        classification_id=('classification_id', 'first'),
        classification_description=('classification_description', 'first'),
        unit_name=('unit_name', 'first'),
        total_items=('contract_id', 'count')                              # Variable extra por si la quieres usar en el futuro
    ).reset_index()

    # items_clean = items_clean[[
    #     'contract_id', 
    #     #'item_description',
    #     #'classification_description',
    #     #'unit_name',
    #     'quantity'
    # ]]
    #items_clean["quantity"] = pd.to_numeric(items_clean.get("quantity", pd.Series([np.nan] * len(items_clean))), errors="coerce")

    # 6. Parties (Buyers con geografía)
    buyers_geo = dfs_por_mes["parties"][
        dfs_por_mes["parties"]['compiledRelease/parties/0/roles'] == 'buyer;procuringEntity'
    ].copy()
    
    buyers_geo = buyers_geo.rename(columns={
        'compiledRelease/parties/0/id': 'buyer_id',
        'compiledRelease/parties/0/address/streetAddress': 'street_address',
        'compiledRelease/parties/0/address/locality': 'locality',
        'compiledRelease/parties/0/address/region': 'region',
        'compiledRelease/parties/0/address/department': 'department'
    })
    
    buyers_geo = buyers_geo[[
        'buyer_id', 'street_address', 'department', 'region', 'locality'
    ]].drop_duplicates(subset=['buyer_id'])
    
    buyers_geo["street_address"] = (buyers_geo["street_address"].apply(limpiar_direccion))

    buyers_geo["full_address"] = (
        buyers_geo["street_address"].fillna("") + ", " +
        buyers_geo["locality"].fillna("") + ", " +
        buyers_geo["department"].fillna("") + ", Perú"
    )

    direcciones = buyers_geo["full_address"].dropna().unique()
    nuevas = [  d for d in direcciones
                if d not in cache_geo]
    print(f"  Direcciones únicas: {len(direcciones):,}")
    print(f"  Nuevas a geocodificar: {len(nuevas):,}")

    for direccion in tqdm(nuevas,desc="Geocodificando",unit="dir",colour="green"):
        lat, lon, precision = obtener_coordenadas(direccion)
        cache_geo[direccion] = { "lat": lat, "lon": lon, "precision": precision}

        time.sleep(1)

    buyers_geo["lat"] = buyers_geo["full_address"].map(lambda x: cache_geo.get(x, {}).get("lat"))
    buyers_geo["lon"] = buyers_geo["full_address"].map(lambda x: cache_geo.get(x, {}).get("lon"))
    buyers_geo["geo_precision"] = buyers_geo["full_address"].map(lambda x: cache_geo.get(x, {}).get("precision"))

    # 7. Construir DataFrame maestro
    df_master = (awards_clean
                 .merge(suppliers_clean, on='award_id', how='left')
                 .merge(contracts_clean, on='award_id', how='left')
                 .merge(records_clean, on='ocid', how='left')
                 .merge(buyers_geo, on='buyer_id', how='left')
                 .merge(items_clean, on='contract_id', how='left'))

    # 8. Convertir fechas
    date_cols = ['tender_date_published', 'award_date', 'date_signed']
    for col in date_cols:
        df_master[col] = pd.to_datetime(df_master[col], errors='coerce')
    
    # 9. Crear variables derivadas
    df_master['year'] = df_master['award_date'].dt.year
    df_master['month'] = df_master['award_date'].dt.month
    df_master['saving_amount'] = df_master['budget_amount'] - df_master['award_amount']
    df_master['saving_pct'] = ((df_master['budget_amount'] - df_master['award_amount']) 
                                / df_master['budget_amount']) * 100
    

    cache_df = (
    pd.DataFrame.from_dict(cache_geo,orient="index").reset_index()
    .rename(columns={"index": "full_address"}))

    cache_df.to_parquet(CACHE_FILE, index=False)

    return df_master

CACHE_FILE = "parquet/geocoding_cache.parquet"

if os.path.exists(CACHE_FILE):
    cache_df = pd.read_parquet(CACHE_FILE)

    cache_geo = (
        cache_df
        .set_index("full_address")
        .to_dict("index")
    )

    print(f"Caché cargada: {len(cache_geo):,} direcciones")

else:
    cache_geo = {}
    print("No existe caché previa.")

geolocator = Nominatim(user_agent="tesis_seace_2025")

# Procesar los 12 meses
for mes in range(1, 13):
    periodo = f"2025-{mes:02d}"
    zip_name = f"data/{periodo}_seace_v3_csv.zip"
    
    print(f"\n{'='*60}")
    print(f"Procesando {periodo}...")
    print(f"{'='*60}")
    
    try:
        # Cargar datos del ZIP
        dfs_mes = {}
        
        with zipfile.ZipFile(zip_name) as z:
            for nombre, archivo in archivos.items():
                print(f"  Leyendo {archivo}...")
                dfs_mes[nombre] = pd.read_csv(z.open(archivo), low_memory=False)
        
        # Limpiar y unir
        print("  Limpiando y uniendo datos...")
        df_master = limpiar_y_unir_dataframes(dfs_mes)
        
        # Guardar resultado
        output_file = f"parquet/df_{periodo}.parquet"
        df_master.to_parquet(output_file, index=False)
        
        print(f"  ✓ Guardado: {output_file}")
        print(f"  ✓ Registros: {len(df_master):,}")
        print(f"  ✓ Columnas: {len(df_master.columns)}")
        
    except FileNotFoundError:
        print(f"  ✗ Error: No se encontró el archivo {zip_name}")
    except Exception as e:
        print(f"  ✗ Error procesando {periodo}: {str(e)}")

print("\n" + "="*60)
print("PROCESO COMPLETADO")
print("="*60)
print("Archivos generados:")
for mes in range(1, 13):
    periodo = f"2025-{mes:02d}"
    output_file = f"parquet/df_{periodo}.parquet"
    if os.path.exists(output_file):
        tamaño = os.path.getsize(output_file) / (1024**2)  # En MB
        print(f"  ✓ df_{periodo}.parquet ({tamaño:.2f} MB)")
    else:
        print(f"  ✗ df_{periodo}.parquet (NO GENERADO)")


# Opcional: Unir todos los meses en un solo archivo
print("\n" + "="*60)
print("¿Deseas unir todos los meses en un solo archivo?")
print("="*60)

unir_todos = input("¿Unir todos los meses? (s/n): ").lower() == 's'

if unir_todos:
    print("Uniendo todos los DataFrames...")
    dfs_todos = []
    
    for mes in range(1, 13):
        periodo = f"2025-{mes:02d}"
        archivo = f"parquet/df_{periodo}.parquet"
        
        if os.path.exists(archivo):
            df_temp = pd.read_parquet(archivo)
            dfs_todos.append(df_temp)
            print(f"  ✓ Añadido {periodo} ({len(df_temp):,} registros)")
    
    if dfs_todos:
        df_completo = pd.concat(dfs_todos, ignore_index=True)
        df_completo.to_parquet("parquet/df_completo_2025.parquet", index=False)
        print(f"\n✓ Archivo completo guardado: parquet/df_completo_2025.parquet")
        print(f"✓ Total registros: {len(df_completo):,}")
    else:
        print("✗ No se encontraron archivos para unir")