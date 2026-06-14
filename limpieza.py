import pandas as pd
import numpy as np

df = pd.read_parquet("parquet/df_completo_2025.parquet")

# ======================================================
# REPORTE INICIAL
# ======================================================

print("=== NULOS ANTES DE IMPUTAR ===")
print(df.isna().sum().sort_values(ascending=False))


# ======================================================
# VARIABLES INDICADORAS
# ======================================================

df["has_contract"] = df["contract_id"].notna().astype(int)
df["has_project"] = df["project_id"].notna().astype(int)
#df["has_final_amount"] = df["final_amount"].notna().astype(int)
df["has_item_detail"] = df["item_description"].notna().astype(int)


# ======================================================
# CONTRACT DURATION
# IMPUTACIÓN JERÁRQUICA
# ======================================================

# ======================================================
# CONTRACT DURATION (Imputación jerárquica)
# ======================================================

# Nivel 1: Mediana por procurement_type + category
duration_pc = (
    df.groupby(["procurement_type", "category"])["contract_duration_days"]
      .median()
)

# Usar map con tupla (procurement_type, category)
df["contract_duration_days"] = df["contract_duration_days"].fillna(
    df.apply(lambda row: duration_pc.get((row["procurement_type"], row["category"])), axis=1)
)

# Nivel 2: Mediana por procurement_type
duration_p = df.groupby("procurement_type")["contract_duration_days"].median()
df["contract_duration_days"] = df["contract_duration_days"].fillna(
    df["procurement_type"].map(duration_p)
)

# Nivel 3: Mediana global
global_median = df["contract_duration_days"].median()
df["contract_duration_days"] = df["contract_duration_days"].fillna(global_median)


# ======================================================
# FECHAS
# ======================================================

df["award_date"] = (
    df["award_date"]
      .fillna(df["tender_date_published"])
)

df["year"] = (
    df["year"]
      .fillna(df["award_date"].dt.year)
)

df["month"] = (
    df["month"]
      .fillna(df["award_date"].dt.month)
)


# ======================================================
# NUMBER OF TENDERERS
# ======================================================

df["number_of_tenderers"] = (
    df["number_of_tenderers"]
      .fillna(
          df.groupby("procurement_type")
            ["number_of_tenderers"]
            .transform("median")
      )
)

# Eliminar varias columnas
df = df.drop(["project_id",
              "classification_id",
              "contract_id","buyer_id","tender_id","final_amount"], axis=1)

# IMPUTAR DATOS
df = df.fillna({
    "project_name": "DESCONOCIDO",
    "classification_description" : "Sin descripción de clasificación",
    "item_description": "Sin descripcion del item",
    "quantity": 0.0,
    "unit_name": "DESCONOCIDO",
    "contract_title": "Sin contrato",
    "contract_amount": 0.0,
})

df = df.dropna(subset=["supplier_id"])
#df = df.dropna(subset=["geo_precision"])
# ======================================================
# REPORTE FINAL
# ======================================================

print("\n=== NULOS DESPUÉS DE IMPUTAR ===")
print(df.isna().sum().sort_values(ascending=False))

df.to_parquet("parquet/df_limpio.parquet", index=False)
print(f"\n✓ Archivo completo guardado: parquet/df_limpio.parquet")
