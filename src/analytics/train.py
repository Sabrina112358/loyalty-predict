# %%

import pandas as pd
import sqlalchemy
from sklearn import model_selection
import math
import matplotlib.pyplot as plt
import seaborn as sns
from pathlib import Path
import numpy as np 

from feature_engine import selection, imputation, encoding

pd.set_option("display.max_columns", None)
pd.set_option("display.max_rows", None)

con = sqlalchemy.create_engine("sqlite:///../../data/analytics/database.db")

# %%

## Funções Auxiliares

def plot_distribuicao(df, features, target=None, n_cols=4, bins=30, kde=True,
                      save_dir=None, filename="distribuicao.png", dpi=150):
    """
    Plota a distribuição de probabilidade (histograma normalizado + KDE)
    de cada variável numérica do dataframe.

    Parâmetros
    ----------
    df        : DataFrame com os dados (ex.: df_train)
    features  : lista com os nomes das colunas numéricas
    target    : (opcional) coluna binária; se informada, sobrepõe a
                distribuição de cada classe para comparar
    n_cols    : quantidade de gráficos por linha
    bins      : número de bins do histograma
    kde       : se True, desenha a curva de densidade (KDE)
    save_dir  : (opcional) diretório onde a imagem será salva;
                se None, a imagem não é salva
    filename  : nome do arquivo de saída (usado só se save_dir for informado)
    dpi       : resolução da imagem salva
    """
    n_rows = math.ceil(len(features) / n_cols)
    fig, axes = plt.subplots(n_rows, n_cols, figsize=(4.5 * n_cols, 3.2 * n_rows))
    axes = axes.flatten() if len(features) > 1 else [axes]

    for ax, feature in zip(axes, features):
        serie = df[feature].dropna()

        # KDE falha em variáveis constantes, então desativa nesses casos
        usar_kde = kde and serie.nunique() > 1

        sns.histplot(
            data=df,
            x=feature,
            hue=target,
            bins=bins,
            stat="density",       # área total = 1 -> distribuição de probabilidade
            common_norm=False,    # normaliza cada classe separadamente
            kde=usar_kde,
            element="step",
            ax=ax,
        )
        ax.set_title(feature, fontsize=10)
        ax.set_xlabel("")
        ax.set_ylabel("Densidade")
        ax.grid(alpha=0.3)

    # Remove eixos vazios no final da grade
    for ax in axes[len(features):]:
        ax.set_visible(False)

    plt.tight_layout()

    # Step opcional: salvar a imagem (antes do show, que pode limpar a figura)
    if save_dir is not None:
        save_dir = Path(save_dir)
        save_dir.mkdir(parents=True, exist_ok=True)
        caminho = save_dir / filename
        fig.savefig(caminho, dpi=dpi, bbox_inches="tight")

    plt.show()

def analise_outliers(df, features, k=1.5, metodo="iqr", z=3.0):
    """
    Resume os outliers de cada variável numérica.

    Parâmetros
    ----------
    df       : DataFrame (ex.: df_train)
    features : lista de colunas numéricas
    k        : multiplicador do IQR (1.5 = padrão; 3 = apenas outliers extremos)
    metodo   : "iqr" (robusto, padrão) ou "zscore"
    z        : limite do z-score, usado só se metodo="zscore"

    Retorna
    -------
    DataFrame com uma linha por feature, ordenado por pctOutliers.
    """
    linhas = []

    for feature in features:
        serie = df[feature].astype(float).dropna()
        if serie.empty:
            continue

        q1, q3 = serie.quantile([0.25, 0.75])
        iqr = q3 - q1

        if metodo == "iqr":
            lim_inf, lim_sup = q1 - k * iqr, q3 + k * iqr
        elif metodo == "zscore":
            lim_inf = serie.mean() - z * serie.std()
            lim_sup = serie.mean() + z * serie.std()
        else:
            raise ValueError("metodo deve ser 'iqr' ou 'zscore'")

        qtd_inf = (serie < lim_inf).sum()
        qtd_sup = (serie > lim_sup).sum()
        p99 = serie.quantile(0.99)

        linhas.append({
            "feature": feature,
            "qtdNulos": df[feature].isna().sum(),
            "pctZeros": (serie == 0).mean() * 100,
            "media": serie.mean(),
            "mediana": serie.median(),
            "min": serie.min(),
            "q1": q1,
            "q3": q3,
            "p99": p99,
            "max": serie.max(),
            "limInf": lim_inf,
            "limSup": lim_sup,
            "qtdOutInf": qtd_inf,
            "qtdOutSup": qtd_sup,
            "pctOutliers": 100 * (qtd_inf + qtd_sup) / len(serie),
            # quanto o máximo está distante do p99: valores altos sugerem bug/valor isolado
            "ratioMaxP99": serie.max() / p99 if p99 != 0 else np.nan,
            "iqrZero": iqr == 0,  # sinal de que o método IQR não é confiável aqui
        })

    resumo = pd.DataFrame(linhas).set_index("feature")
    return resumo.sort_values("pctOutliers", ascending=False)


def plot_outliers(df, features, target=None, n_cols=4, clip_p99=False,
                  save_dir=None, filename="outliers.png", dpi=150):
    """
    Boxplot por feature. Com `target`, separa por classe.
    clip_p99=True limita o eixo ao percentil 99 para enxergar o corpo da distribuição.
    """
    n_rows = math.ceil(len(features) / n_cols)
    fig, axes = plt.subplots(n_rows, n_cols, figsize=(4.5 * n_cols, 3.2 * n_rows))
    axes = np.array(axes).flatten()

    for ax, feature in zip(axes, features):
        sns.boxplot(
            data=df,
            x=target,
            y=feature,
            hue=target,
            legend=False,
            flierprops={"marker": ".", "markersize": 3, "alpha": 0.4},
            ax=ax,
        ) if target else sns.boxplot(
            data=df, y=feature,
            flierprops={"marker": ".", "markersize": 3, "alpha": 0.4}, ax=ax,
        )

        if clip_p99:
            ax.set_ylim(df[feature].min(), df[feature].quantile(0.99))

        ax.set_title(feature, fontsize=10)
        ax.set_xlabel("")
        ax.set_ylabel("")
        ax.grid(alpha=0.3)

    for ax in axes[len(features):]:
        ax.set_visible(False)

    plt.tight_layout()

    if save_dir is not None:
        save_dir = Path(save_dir)
        save_dir.mkdir(parents=True, exist_ok=True)
        fig.savefig(save_dir / filename, dpi=dpi, bbox_inches="tight")
        print(f"Imagem salva em: {save_dir / filename}")

    plt.show()

# %%

# Sample - Import dos Dados via SQlAlchemy

df = pd.read_sql("select * from abt_fiel", con=con)
df.head()

# %%

# Check - Dtypes
df.dtypes

# %%

# Sample - OOT

df_oot = df[df["dtRef"]>= "2025-09-01"]
df_oot.head()

# %%

target = 'flFiel'
features = df.columns.tolist()[3:]

df_train_test = df[df["dtRef"] < "2025-09-01"].reset_index(drop=True)

y = df_train_test[target]  # vetor
X = df_train_test[features] # matriz

X_train, X_test, y_train, y_test = model_selection.train_test_split(
        X, y,
        random_state=42, 
        test_size=0.2,
        stratify=y)

print(f"Base Treino: {y_train.shape[0]} Unid | Tx. Target {100 * y_train.mean():.2f}%")
print(f"Base Teste: {y_test.shape[0]} Unid | Tx. Target {100 * y_test.mean():.2f}%")

# %%

# Explore - Bivariada Numérica

categorical_features = ['descLifeCycleAtual', 'descLifeCycleD28']
print("Features Categóricas: ", categorical_features)
print("Quantidade de Features Categóricas: ", len(categorical_features))

numerical_features = list(set(features) - set(categorical_features))
print("Features Numéricas: ", numerical_features)
print("Quantidade de Features Numéricas: ", len(numerical_features))

df_train = X_train.copy()
df_train[target] = y_train

df_train[numerical_features] = df_train[numerical_features].astype(float)

bivariada = df_train.groupby(target)[numerical_features].median().T
bivariada['ratio'] = ((bivariada [1] + 0.001) / (bivariada [0] + 0.001))
bivariada = bivariada.sort_values(by='ratio', ascending=False)
bivariada

# %%
# Explore - Bivariada Categórica

bivariada_catAtual = df_train.groupby('descLifeCycleAtual')[target].mean()
bivariada_catD28 = df_train.groupby('descLifeCycleD28')[target].mean()

print(bivariada_catAtual, " ", bivariada_catD28)

# %%

# Modify - DROP

X_train[numerical_features] = X_train[numerical_features].astype(float)

remove_numerical_features = bivariada[bivariada["ratio"] == 1].index.tolist()

print("Features Numéricas com Razão 1 (sem relação com o target): ", remove_numerical_features)
print("Quantidade de Features Numéricas com Razão 1: ", len(remove_numerical_features))

drop_num_features_median = selection.DropFeatures(features_to_drop=remove_numerical_features)

X_train_transformed = drop_num_features_median.fit_transform(X_train)

# %%

# Explore - Missing Values

df_missings = X_train_transformed.isna().mean()
df_missings = df_missings[df_missings > 0].sort_values(ascending=True)
df_missings


# %%

# Modify - Fill

fill_0_vars = ['python2025', 'qtdCursosCompletos']
fill_0 = imputation.ArbitraryNumberImputer(arbitrary_number=0, variables = fill_0_vars)

# Modify - Fill Categorical
imput_categ_desc = imputation.CategoricalImputer(fill_value='Novo-usuario', 
                                                 variables=['descLifeCycleAtual', 'descLifeCycleD28'])


imput_1000 = imputation.ArbitraryNumberImputer(
    arbitrary_number=1000,
    variables=['avgIntervaloDiasVida',
            'avgIntervaloDiasD28',
            'qtdDiasUltiAtividade'],
    )

## Modify - One Hot Encoding
onehot = encoding.OneHotEncoder(variables=categorical_features)

X_train_transformed = fill_0.fit_transform(X_train_transformed)
X_train_transformed = imput_categ_desc.fit_transform(X_train_transformed)
X_train_transformed = imput_1000.fit_transform(X_train_transformed)
X_train_transformed = onehot.fit_transform(X_train_transformed)
 # %%

## Analysis - Outliers and Distribution

features_train = X_train_transformed.columns.tolist()

# Distribuição separada por classe do target (Fiel x Não Fiel)
plot_distribuicao(
    X_train_transformed,
    sorted(features_train),
    target=y_train,
    save_dir="/home/sabrina/Documents/projetos/loyalty-predict/img",
    filename="distribuicao_por_target.png",
)

# %%

resumo = analise_outliers(X_train_transformed, features_train)
resumo
# %%

from sklearn import tree
from sklearn import ensemble
from sklearn import metrics

# Dummy Classifier

y_predict_dummy = pd.Series([0] * len(y_test))
y_proba_dummy = pd.Series([y_train.mean()] * len(y_test))

acc_dummy = metrics.accuracy_score(y_test, y_predict_dummy)
auc_dummy = metrics.roc_auc_score(y_test, y_proba_dummy)

print(f"Acurácia Dummy: {acc_dummy:.4f}")
print(f"AUC Dummy: {auc_dummy:.4f}")

# %%

# Model - Tree

model_tree = tree.DecisionTreeClassifier(
    random_state=42,
    min_samples_leaf=50
)
model_tree.fit(X_train_transformed, y_train)

# Assess - Tree
y_pred_train = model_tree.predict(X_train_transformed)
y_proba_train = model_tree.predict_proba(X_train_transformed)[:, 1]

acc_train = metrics.accuracy_score(y_train, y_pred_train)
auc_train = metrics.roc_auc_score(y_train, y_proba_train)

print(f"Acurácia Treino Tree: {acc_train:.4f}")
print(f"AUC Treino Tree: {auc_train:.4f}")


# %%

# Model - Random Forest
model_rf = ensemble.RandomForestClassifier(
    random_state=42,
    min_samples_leaf=60
)
model_rf.fit(X_train_transformed, y_train)

# Assess - Random Forest
y_pred_train = model_rf.predict(X_train_transformed)
y_proba_train = model_rf.predict_proba(X_train_transformed)[:, 1]

acc_train = metrics.accuracy_score(y_train, y_pred_train)
auc_train = metrics.roc_auc_score(y_train, y_proba_train)

print(f"Acurácia Treino Random Forest: {acc_train:.4f}")
print(f"AUC Treino Random Forest: {auc_train:.4f}")

# %%

# Model - Adaboost
model_adaboost = ensemble.AdaBoostClassifier(
    random_state=42,
    n_estimators=150,
    learning_rate=0.1
)
model_adaboost.fit(X_train_transformed, y_train)

# Assess - Adaboost
y_pred_train = model_adaboost.predict(X_train_transformed)
y_proba_train = model_adaboost.predict_proba(X_train_transformed)[:, 1]

acc_train = metrics.accuracy_score(y_train, y_pred_train)
auc_train = metrics.roc_auc_score(y_train, y_proba_train)

print(f"Acurácia Treino Adaboost: {acc_train:.4f}")
print(f"AUC Treino Adaboost: {auc_train:.4f}")

# %%

# Teste - Avaliação dos Modelos

X_test_transformed = drop_num_features_median.transform(X_test)
X_test_transformed = fill_0.transform(X_test_transformed)
X_test_transformed = imput_categ_desc.transform(X_test_transformed)
X_test_transformed = imput_1000.transform(X_test_transformed)
X_test_transformed = onehot.transform(X_test_transformed)


# Tree
y_pred_test = model_tree.predict(X_test_transformed)
y_proba_test = model_tree.predict_proba(X_test_transformed)[:, 1]

acc_test = metrics.accuracy_score(y_test, y_pred_test)
auc_test = metrics.roc_auc_score(y_test, y_proba_test)

print(f"Acurácia Teste Árvore: {acc_test:.4f}")
print(f"AUC Teste Árvore: {auc_test:.4f}")

# Random Forest
y_pred_test = model_rf.predict(X_test_transformed)
y_proba_test = model_rf.predict_proba(X_test_transformed)[:, 1]

acc_test = metrics.accuracy_score(y_test, y_pred_test)
auc_test = metrics.roc_auc_score(y_test, y_proba_test)

print(f"\nAcurácia Teste Random Forest: {acc_test:.4f}")
print(f"AUC Teste Random Forest: {auc_test:.4f}")

# Adaboost
y_pred_test = model_adaboost.predict(X_test_transformed)
y_proba_test = model_adaboost.predict_proba(X_test_transformed)[:, 1]

acc_test = metrics.accuracy_score(y_test, y_pred_test)
auc_test = metrics.roc_auc_score(y_test, y_proba_test)

print(f"\nAcurácia Teste Adaboost: {acc_test:.4f}")
print(f"AUC Teste Adaboost: {auc_test:.4f}")

# %%

# Feature Importance - Random Forest
feature_names = X_train_transformed.columns.tolist()

feature_importances = pd.Series(model_rf.feature_importances_, index=feature_names)
feature_importances.sort_values(ascending=False)

# %%

# Feature Importance - Adaboost
feature_names = X_train_transformed.columns.tolist()

feature_importances = pd.Series(model_adaboost.feature_importances_, index=feature_names)
feature_importances.sort_values(ascending=False)
# %%

# OOT - Avaliação dos Modelos

X_oot = df_oot[features]
y_oot = df_oot[target]

X_oot_transformed = drop_num_features_median.transform(X_oot)
X_oot_transformed = fill_0.transform(X_oot_transformed)
X_oot_transformed = imput_categ_desc.transform(X_oot_transformed)
X_oot_transformed = imput_1000.transform(X_oot_transformed)
X_oot_transformed = onehot.transform(X_oot_transformed)


# Tree
y_pred_oot = model_tree.predict(X_oot_transformed)
y_proba_oot = model_tree.predict_proba(X_oot_transformed)[:, 1]

acc_oot = metrics.accuracy_score(y_oot, y_pred_oot)
auc_oot = metrics.roc_auc_score(y_oot, y_proba_oot)

print(f"Acurácia OOT Árvore: {acc_oot:.4f}")
print(f"AUC OOT Árvore: {auc_oot:.4f}")

# Random Forest
y_pred_oot = model_rf.predict(X_oot_transformed)
y_proba_oot = model_rf.predict_proba(X_oot_transformed)[:, 1]

acc_oot = metrics.accuracy_score(y_oot, y_pred_oot)
auc_oot = metrics.roc_auc_score(y_oot, y_proba_oot)

print(f"\nAcurácia OOT Random Forest: {acc_oot:.4f}")
print(f"AUC OOT Random Forest: {auc_oot:.4f}")

# Adaboost
y_pred_oot = model_adaboost.predict(X_oot_transformed)
y_proba_oot = model_adaboost.predict_proba(X_oot_transformed)[:, 1]

acc_oot = metrics.accuracy_score(y_oot, y_pred_oot)
auc_oot = metrics.roc_auc_score(y_oot, y_proba_oot)

print(f"\nAcurácia OOT Adaboost: {acc_oot:.4f}")
print(f"AUC OOT Adaboost: {auc_oot:.4f}")
 # %%
