import numpy as np
import pandas as pd

# =============================================================================
# CONFIGURACIÓN
# =============================================================================

print("=" * 80)
print("INICIANDO PIPELINE DE EFICIENCIA DE COMPRAS PÚBLICAS")
print("=" * 80)

# Trabajaremos sobre una copia
df_eff = pd.read_parquet("parquet/df_limpio.parquet")

print(f"\nFilas iniciales: {len(df_eff):,}")
print(f"Columnas iniciales: {df_eff.shape[1]}")

# =============================================================================
# 1. CREAR VARIABLES BINARIAS ADMINISTRATIVAS
# =============================================================================

print("\n[1/13] Creando variables administrativas...")

#df_eff["has_contract"] = df_eff["contract_id"].notna().astype(int)
#df_eff["has_project"] = df_eff["project_id"].notna().astype(int)
#df_eff["has_item_detail"] = df_eff["item_description"].notna().astype(int)
df_eff["has_signed"] = df_eff["date_signed"].notna().astype(int)

# =============================================================================
# 2. LIMPIEZA DEL OBJETIVO
# =============================================================================

print("\n[2/13] Limpiando variable objetivo...")

initial_rows = len(df_eff)

# Eliminar saving_pct nulos
df_eff = df_eff[df_eff["saving_pct"].notna()].copy()

# Eliminar infinitos
df_eff = df_eff[np.isfinite(df_eff["saving_pct"])].copy()

removed = initial_rows - len(df_eff)

print(f"Registros eliminados: {removed:,}")
print(f"Registros restantes: {len(df_eff):,}")

# =============================================================================
# 3. CREAR saving_class
# =============================================================================

print("\n[3/13] Creando saving_class...")

df_eff["saving_class"] = np.nan

# Clase 0: sobrecostos
negative_mask = df_eff["saving_pct"] < 0
df_eff.loc[negative_mask, "saving_class"] = 0

# Terciles para los valores >= 0
positive_mask = df_eff["saving_pct"] >= 0

positive_values = df_eff.loc[positive_mask, "saving_pct"]

q1 = positive_values.quantile(1 / 3)
q2 = positive_values.quantile(2 / 3)

print(f"Tercil 1: {q1:.4f}")
print(f"Tercil 2: {q2:.4f}")

df_eff.loc[
    positive_mask & (df_eff["saving_pct"] <= q1),
    "saving_class"
] = 1

df_eff.loc[
    positive_mask
    & (df_eff["saving_pct"] > q1)
    & (df_eff["saving_pct"] <= q2),
    "saving_class"
] = 2

df_eff.loc[
    positive_mask & (df_eff["saving_pct"] > q2),
    "saving_class"
] = 3

df_eff["saving_class"] = df_eff["saving_class"].astype(int)

print("\nDistribución saving_class:")
print(df_eff["saving_class"].value_counts().sort_index())

# =============================================================================
# 4. VARIABLES TEMPORALES
# =============================================================================

print("\n[4/13] Creando variables temporales...")

# Award
df_eff["award_weekday"] = df_eff["award_date"].dt.weekday
df_eff["award_quarter"] = df_eff["award_date"].dt.quarter
df_eff["award_is_month_end"] = (
    df_eff["award_date"].dt.is_month_end.astype(int)
)

# Tender
df_eff["tender_weekday"] = (
    df_eff["tender_date_published"].dt.weekday
)

df_eff["tender_quarter"] = (
    df_eff["tender_date_published"].dt.quarter
)

# Fin de año
df_eff["is_end_of_year"] = (
    df_eff["month"].isin([11, 12])
).astype(int)

# Transformación cíclica del mes (Basado en la recomendación teórica)
df_eff['month_sin'] = np.sin(2 * np.pi * df_eff['month'] / 12)
df_eff['month_cos'] = np.cos(2 * np.pi * df_eff['month'] / 12)

# =============================================================================
# 5. VARIABLES DE COMPETENCIA
# =============================================================================

print("\n[5/13] Creando variables de competencia...")

df_eff["has_competition"] = (
    df_eff["number_of_tenderers"] > 1
).astype(int)

conditions = [
    df_eff["number_of_tenderers"] == 1,
    df_eff["number_of_tenderers"].between(2, 3),
    df_eff["number_of_tenderers"].between(4, 6),
    df_eff["number_of_tenderers"] >= 7
]

choices = [0, 1, 2, 3]

df_eff["competition_level"] = np.select(
    conditions,
    choices,
    default=0
).astype(int)

# =============================================================================
# 6. VARIABLES DE TAMAÑO
# =============================================================================

print("\n[6/13] Creando variables de tamaño...")

df_eff["log_tender_amount"] = np.log1p(
    df_eff["tender_amount"]
)

large_threshold = df_eff["tender_amount"].quantile(0.75)

df_eff["is_large_procurement"] = (
    df_eff["tender_amount"] >= large_threshold
).astype(int)

print(f"Percentil 75 tender_amount: {large_threshold:,.2f}")

# =============================================================================
# 7. VARIABLES DE CANTIDAD
# =============================================================================

print("\n[7/13] Creando variables de cantidad...")

df_eff["log_quantity"] = np.log1p(
    df_eff["quantity"]
)

df_eff["has_quantity"] = (
    df_eff["quantity"] > 0
).astype(int)

# =============================================================================
# 8. AWARD CURRENCY
# =============================================================================

print("\n[8/13] One-Hot: award_currency...")

rare_currency = ["GBP", "CAD", "BRL"]

df_eff["award_currency_enc"] = (
    df_eff["award_currency"]
    .replace(rare_currency, "OTHER")
)

currency_dummies = pd.get_dummies(
    df_eff["award_currency_enc"],
    prefix="currency",
    dtype=int
)

df_eff = pd.concat(
    [df_eff, currency_dummies],
    axis=1
)

# =============================================================================
# 9. CATEGORY
# =============================================================================

print("\n[9/13] One-Hot: category...")

category_dummies = pd.get_dummies(
    df_eff["category"],
    prefix="cat",
    dtype=int
)

df_eff = pd.concat(
    [df_eff, category_dummies],
    axis=1
)

# =============================================================================
# 10. PROCUREMENT TYPE
# =============================================================================

print("\n[10/13] One-Hot: procurement_type...")

freq_proc = df_eff["procurement_type"].value_counts()

valid_proc = freq_proc[
    freq_proc >= 100
].index

df_eff["procurement_type_enc"] = np.where(
    df_eff["procurement_type"].isin(valid_proc),
    df_eff["procurement_type"],
    "OTHER"
)

proc_dummies = pd.get_dummies(
    df_eff["procurement_type_enc"],
    prefix="proc",
    dtype=int
)

df_eff = pd.concat(
    [df_eff, proc_dummies],
    axis=1
)

# =============================================================================
# 11. GEOGRAFÍA
# =============================================================================

print("\n[11/13] One-Hot: geografía...")

# Department
dept_dummies = pd.get_dummies(
    df_eff["department"],
    prefix="dept",
    dtype=int
)

df_eff = pd.concat(
    [df_eff, dept_dummies],
    axis=1
)

# Region
freq_region = df_eff["region"].value_counts()

valid_regions = freq_region[
    freq_region >= 100
].index

df_eff["region_enc"] = np.where(
    df_eff["region"].isin(valid_regions),
    df_eff["region"],
    "OTHER"
)

region_dummies = pd.get_dummies(
    df_eff["region_enc"],
    prefix="region",
    dtype=int
)

df_eff = pd.concat(
    [df_eff, region_dummies],
    axis=1
)

# =============================================================================
# 12. ELIMINAR VARIABLES NO UTILIZADAS
# =============================================================================

print("\n[12/13] Eliminando variables innecesarias...")

columns_to_drop = [
    # Fuga de información
    "award_amount",
    "budget_amount",
    "saving_amount",
    "contract_amount",
    "final_amount",

    # Fechas originales
    "award_date",
    "date_signed",
    "tender_date_published",

    # Identificadores
    "ocid",
    "award_id",
    "supplier_id",
    "buyer_id",
    "tender_id",

    # Texto libre
    "supplier_name",
    "buyer_name",
    "contract_title",
    "project_name",
    "street_address",
    "full_address",
    "item_description",
    "classification_description",

    # IDs administrativos
    "contract_id",
    "project_id",
    "classification_id",

    # Geografía original
    "locality",
    "lat",
    "lon",
    "geo_precision",

    # Categóricas originales
    "award_currency",
    "award_currency_name",
    "category",
    "procurement_type",
    "department",
    "region",

    # Auxiliares
    "award_currency_enc",
    "procurement_type_enc",

    # TEXTO
    "unit_name",
    "region_enc"
]

existing_cols = [
    col for col in columns_to_drop
    if col in df_eff.columns
]

df_eff.drop(
    columns=existing_cols,
    inplace=True
)

# =============================================================================
# 13. GUARDAR PARQUET
# =============================================================================

print("\n[13/13] Guardando parquet...")

output_file = "parquet/adjudicaciones_2025_efficiency.parquet"

df_eff.to_parquet(
    output_file,
    engine="pyarrow",
    index=False
)

# =============================================================================
# RESUMEN FINAL
# =============================================================================

print("\n" + "=" * 80)
print("PIPELINE FINALIZADO")
print("=" * 80)

print(f"\nShape final: {df_eff.shape}")

print("\nSaving class:")
print(
    df_eff["saving_class"]
    .value_counts()
    .sort_index()
)

print("\nPrimeras columnas:")
print(df_eff.columns[:20].tolist())

print("\nÚltimas columnas:")
print(df_eff.columns[-20:].tolist())

print(
    f"\nParquet guardado exitosamente:\n"
    f"{output_file}"
)

print("\nMemoria utilizada:")
print(
    f"{df_eff.memory_usage(deep=True).sum() / 1024**2:.2f} MB"
)
