import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

from sklearn.preprocessing import StandardScaler
from sklearn.decomposition import PCA

df_eff = pd.read_parquet("parquet/adjudicaciones_2025_efficiency.parquet")

# =============================================================================
# 1. PREPARACIÓN
# =============================================================================

print("="*80)
print("PCA DE PERFILES DE COMPRAS PÚBLICAS")
print("="*80)

print("\nShape inicial:")
print(df_eff.shape)

# =============================================================================
# 2. IMPUTAR DURACIÓN
# =============================================================================

median_duration = df_eff["contract_duration_days"].median()

print("\nMediana contract_duration_days:")
print(median_duration)

df_eff["contract_duration_days"] = (
    df_eff["contract_duration_days"]
    .fillna(median_duration)
)

# Log duración
df_eff["log_contract_duration"] = np.log1p(
    df_eff["contract_duration_days"]
)

# NUEVO: Aplicamos logaritmo al número de postores (Opción A)
df_eff["log_number_of_tenderers"] = np.log1p(
    df_eff["number_of_tenderers"]
)

# =============================================================================
# 3. MATRIZ PARA PCA
# =============================================================================

pca_features = [
    #"competition_level",
    "log_number_of_tenderers",

    "log_tender_amount",

    #"log_quantity",

    "log_contract_duration",
    
    #"has_contract",
    ##"has_signed",

    #"has_project",
    #"has_item_detail",
]

print("\nVariables utilizadas:")
for v in pca_features:
    print("-", v)

X = df_eff[pca_features].copy()

print("\nShape X:")
print(X.shape)

print(X.columns.tolist())
# =============================================================================
# 4. ESCALADO
# =============================================================================

scaler = StandardScaler()

X_scaled = scaler.fit_transform(X)

print("\nEscalado completado.")

# =============================================================================
# 5. PCA
# =============================================================================

pca = PCA()

X_pca = pca.fit_transform(X_scaled)

print("\nPCA ejecutado.")

# =============================================================================
# 6. VARIANZA EXPLICADA
# =============================================================================

explained = pca.explained_variance_ratio_

cum_explained = np.cumsum(explained)

var_df = pd.DataFrame({
    "PC": np.arange(1, len(explained)+1),
    "Explained_Variance": explained,
    "Cumulative_Variance": cum_explained
})

print("\nVarianza explicada:")
print(var_df)

# =============================================================================
# 7. SCREE PLOT
# =============================================================================

plt.figure(figsize=(10,6))

plt.plot(
    range(1, len(explained)+1),
    explained,
    marker="o"
)

plt.xlabel("Componente Principal")
plt.ylabel("Varianza Explicada")

plt.title("Scree Plot")

plt.grid(True)

plt.show()

# =============================================================================
# 8. VARIANZA ACUMULADA
# =============================================================================

plt.figure(figsize=(10,6))

plt.plot(
    range(1, len(cum_explained)+1),
    cum_explained,
    marker="o"
)

plt.axhline(
    y=0.80,
    linestyle="--",
    label="80%"
)

plt.axhline(
    y=0.90,
    linestyle="--",
    label="90%"
)

plt.xlabel("Número de Componentes")

plt.ylabel("Varianza Acumulada")

plt.title("Varianza Acumulada")

plt.legend()

plt.grid(True)

plt.show()

# =============================================================================
# 9. LOADINGS
# =============================================================================

loadings = pd.DataFrame(
    pca.components_.T,
    columns=[
        f"PC{i}"
        for i in range(1, len(pca_features)+1)
    ],
    index=pca_features
)

print("\nLOADINGS:")
print(loadings.round(3))

# =============================================================================
# 10. COMPONENTES PRINCIPALES
# =============================================================================

pcs = pd.DataFrame(
    X_pca,
    columns=[
        f"PC{i}"
        for i in range(1, len(pca_features)+1)
    ]
)

pcs["saving_class"] = (
    df_eff["saving_class"]
    .reset_index(drop=True)
)

# =============================================================================
# 11. PC1 vs PC2
# =============================================================================

plt.figure(figsize=(10,8))

scatter = plt.scatter(
    pcs["PC1"],
    pcs["PC2"],
    c=pcs["saving_class"],
    alpha=0.4
)

plt.xlabel("PC1")
plt.ylabel("PC2")

plt.title("PC1 vs PC2")

plt.colorbar(scatter, label="saving_class")

plt.grid(True)

plt.show()

# =============================================================================
# 12. PC1 vs PC3
# =============================================================================

plt.figure(figsize=(10,8))

scatter = plt.scatter(
    pcs["PC1"],
    pcs["PC3"],
    c=pcs["saving_class"],
    alpha=0.4
)

plt.xlabel("PC1")
plt.ylabel("PC3")

plt.title("PC1 vs PC3")

plt.colorbar(scatter, label="saving_class")

plt.grid(True)

plt.show()

# =============================================================================
# 13. GUARDAR RESULTADOS
# =============================================================================

pcs.to_parquet(
    "pca_scores.parquet",
    engine="pyarrow",
    index=False
)

loadings.to_csv(
    "pca_loadings.csv"
)

var_df.to_csv(
    "pca_variance.csv",
    index=False
)

# =============================================================================
# 14. RESUMEN FINAL
# =============================================================================

print("\n" + "="*80)
print("PCA FINALIZADO")
print("="*80)

print("\nVarianza acumulada:")

for i, value in enumerate(cum_explained, start=1):
    print(
        f"PC1-PC{i}: {value:.2%}"
    )

n80 = np.argmax(cum_explained >= 0.80) + 1
n90 = np.argmax(cum_explained >= 0.90) + 1

print("\nComponentes para 80%:", n80)
print("Componentes para 90%:", n90)

print("\nArchivos guardados:")
print("- pca_scores.parquet")
print("- pca_loadings.csv")
print("- pca_variance.csv")