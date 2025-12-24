# --- INICIO DEL SCRIPT COMPLETO Y FINAL (CON GESTIÓN DE MODELOS Y MATLAB v2.0) ---
# --- Importaciones ---
import cv2, numpy as np, matplotlib.pyplot as plt, pandas as pd, os, imutils, mahotas, seaborn as sns, gradio as gr, tempfile, warnings, ast # type: ignore
from functools import partial
from itertools import combinations
import xgboost as xgb
import time
import matlab.engine

#--- 2. LOGGING DE DATOSS RECIBIDOS (Registro en archivo .mat) ---
from sklearn.base import BaseEstimator, ClassifierMixin, TransformerMixin, clone
from sklearn.preprocessing import LabelEncoder, StandardScaler, MinMaxScaler
from sklearn.model_selection import train_test_split, GridSearchCV, StratifiedKFold, cross_val_score
from sklearn.tree import DecisionTreeClassifier
from sklearn.ensemble import RandomForestClassifier, VotingClassifier
from sklearn.neighbors import KNeighborsClassifier
from sklearn.naive_bayes import GaussianNB
from sklearn.discriminant_analysis import LinearDiscriminantAnalysis, QuadraticDiscriminantAnalysis
from sklearn.svm import SVC
from sklearn.multiclass import OneVsRestClassifier, OutputCodeClassifier
from sklearn.ensemble import BaggingClassifier
from sklearn.neural_network import MLPClassifier
from sklearn.metrics import classification_report, accuracy_score, f1_score, confusion_matrix, balanced_accuracy_score, matthews_corrcoef, precision_score, recall_score, roc_auc_score
from scipy.spatial.distance import cdist
from imblearn.over_sampling import RandomOverSampler
from sklearn.cluster import KMeans
from sklearn.utils.validation import check_X_y, check_array, check_is_fitted
from sklearn.utils.metaestimators import _BaseComposition
from sklearn.pipeline import Pipeline

# --- Importaciones para Estadística ---
from scipy.stats import f_oneway
from statsmodels.stats.multicomp import pairwise_tukeyhsd


# --- Importaciones para PyTorch-RBF ---
import torch
import torch.nn as nn
from torch.optim import Adam, SGD
from torch.nn.functional import cross_entropy, softmax
from torch.utils.data import DataLoader, TensorDataset

warnings.filterwarnings('ignore')

# --- Variables Globales ---
df_original, df_sin_outliers, umbral_iqr_g = None, None, 3.0
scaler_entrenado, label_encoder_entrenado, sbs_entrenado, modelo_final_entrenado = None, None, None, None
nombres_columnas_originales, indices_columnas_seleccionadas = None, None
modelos_entrenados = {}
UMBRAL_AREA_GRANDE = 264000  # Umbral por defecto, puede ser calibrado

# --- Conexión con MATLAB ---
print("Iniciando motor de MATLAB... puede tardar unos segundos.")
try:
    print("Iniciando una sesión de escritorio de MATLAB...")
    eng = matlab.engine.start_matlab("-desktop")
    print("✅ Sesión de escritorio de MATLAB iniciada.")
    
    print("Esperando 5 segundos para que MATLAB se inicialice...")
    time.sleep(5) 

    # 1. Añade SOLO la ruta del proyecto actual (donde está app.py y reproducirFigura.m)
    project_path = os.path.dirname(os.path.abspath(__file__))
    eng.addpath(project_path, nargout=0)
    print(f"✅ Ruta del proyecto ('{project_path}') añadida al path de MATLAB.")

    # 2. La ruta de la librería de audio ya NO se añade desde aquí.
    # Se asume que fue añadida permanentemente con la herramienta "Set Path" de MATLAB.
    print("ℹ️  Se utilizará el path permanente de MATLAB para las funciones de audio.")
    
except Exception as e:
    print(f"❌ ERROR: No se pudo conectar con el motor de MATLAB. La funcionalidad de audio no estará disponible.")
    print(f"   Detalles: {e}")
    eng = None

# --- Clases Personalizadas ---

class ColumnSelector(BaseEstimator, TransformerMixin):
    """Selecciona columnas por sus índices de un DataFrame o array de numpy."""
    def __init__(self, indices):
        self.indices = indices
    def fit(self, X, y=None):
        return self
    def transform(self, X):
        if isinstance(X, pd.DataFrame):
            return X.iloc[:, self.indices]
        return X[:, self.indices]

class GeometricMeanVotingClassifier(ClassifierMixin, _BaseComposition):
    """
    Un clasificador de ensamble que combina modelos usando el promedio geométrico de sus probabilidades.
    Es compatible con el ecosistema de scikit-learn.
    """
    def __init__(self, estimators, weights=None):
        self.estimators = estimators
        self.weights = weights

    def fit(self, X, y, sample_weight=None):
        self.le_ = LabelEncoder().fit(y)
        self.classes_ = self.le_.classes_

        super().fit(X, y)

        return self

    def predict(self, X):
        check_is_fitted(self)
        probas = self.predict_proba(X)
        return self.le_.inverse_transform(np.argmax(probas, axis=1))

    def predict_proba(self, X):
        check_is_fitted(self)

        for est in self.estimators_:
            if not hasattr(est, 'predict_proba'):
                 raise AttributeError(f"Uno de los estimadores no soporta predict_proba, requerido para promedio geométrico.")

        log_probas = [np.log(est.predict_proba(X) + 1e-9) for est in self.estimators_]
        avg_log_proba = np.average(log_probas, axis=0, weights=self.weights)
        avg_proba = np.exp(avg_log_proba)
        sum_probas = np.sum(avg_proba, axis=1, keepdims=True)
        sum_probas[sum_probas == 0] = 1
        normalized_probas = avg_proba / sum_probas

        return normalized_probas

class RBFNet(nn.Module):
    def __init__(self, in_features, hidden_features, out_features, gamma=1.0, rbf_type='gaussian', train_centers=True):
        super().__init__()
        self.gamma, self.rbf_type = gamma, rbf_type
        self.centers = nn.Parameter(torch.randn(hidden_features, in_features), requires_grad=train_centers)
        self.linear = nn.Linear(hidden_features, out_features)

    def _rbf(self, x):
        x_tensor = torch.as_tensor(x, dtype=torch.float32, device=self.centers.device)
        c = self.centers
        dist = torch.sum((x_tensor.unsqueeze(1) - c.unsqueeze(0)) ** 2, dim=2)

        if self.rbf_type == 'gaussian': return torch.exp(-self.gamma * dist)
        if self.rbf_type == 'inverse': return 1.0 / (1.0 + self.gamma * dist)
        if self.rbf_type == 'multiquadric': return torch.sqrt(1 + self.gamma * dist)
        raise ValueError(f"RBF no soportada: {self.rbf_type}")

    def forward(self, x):
        return self.linear(self._rbf(x))

class PyTorchRBFClassifier(BaseEstimator, ClassifierMixin):
    def __init__(self, hidden_features=10, gamma=1.0, rbf_type='gaussian', init_method='kmeans',
                 train_centers=True, epochs=100, learning_rate=0.01, optimizer='Adam',
                 weight_decay=0, batch_size=32, momentum=0.9, verbose=False, random_state=None):
        self.hidden_features, self.gamma, self.rbf_type, self.init_method = hidden_features, gamma, rbf_type, init_method
        self.train_centers, self.epochs, self.learning_rate, self.optimizer = train_centers, epochs, learning_rate, optimizer
        self.weight_decay, self.batch_size, self.momentum = weight_decay, batch_size, momentum
        self.verbose, self.random_state = verbose, random_state
    def _init_centers(self, X):
        if self.init_method == 'random':
            np.random.seed(self.random_state); indices = np.random.choice(len(X), self.hidden_features, replace=False)
            return torch.tensor(X[indices], dtype=torch.float32)
        if self.init_method == 'kmeans':
            km = KMeans(n_clusters=self.hidden_features, n_init=10, random_state=self.random_state)
            km.fit(X)
            return torch.tensor(km.cluster_centers_, dtype=torch.float32)
        raise ValueError(f"init_method no soportado: {self.init_method}")
    def fit(self, X, y):
        X, y = check_X_y(X, y); self.encoder_ = LabelEncoder().fit(y); y_enc = self.encoder_.transform(y)
        self.classes_ = self.encoder_.classes_
        X_t = torch.tensor(X, dtype=torch.float32); y_t = torch.tensor(y_enc, dtype=torch.long)
        dataset = TensorDataset(X_t, y_t)
        actual_batch_size = self.batch_size if self.batch_size > 0 and self.batch_size < len(dataset) else len(dataset)
        loader = DataLoader(dataset, batch_size=actual_batch_size, shuffle=True)
        self.model_ = RBFNet(X.shape[1], self.hidden_features, len(self.classes_), self.gamma, self.rbf_type, self.train_centers)
        with torch.no_grad(): self.model_.centers.copy_(self._init_centers(X))
        if self.optimizer.lower() == 'adam': opt = Adam(self.model_.parameters(), lr=self.learning_rate, weight_decay=self.weight_decay)
        elif self.optimizer.lower() == 'sgd': opt = SGD(self.model_.parameters(), lr=self.learning_rate, weight_decay=self.weight_decay, momentum=self.momentum)
        else: raise ValueError(f"Optimizador no soportado: {self.optimizer}")
        loss_fn = nn.CrossEntropyLoss()
        self.model_.train()
        for epoch in range(self.epochs):
            epoch_loss = 0.0
            for X_batch, y_batch in loader:
                opt.zero_grad(); out = self.model_(X_batch); loss = loss_fn(out, y_batch)
                loss.backward(); opt.step()
                epoch_loss += loss.item() * X_batch.size(0)
            avg_loss = epoch_loss / len(loader.dataset)
            if self.verbose and (epoch % 10 == 0 or epoch == self.epochs - 1): print(f"Epoch {epoch+1}/{self.epochs}: loss = {avg_loss:.4f}")
        self.model_.eval()
        return self
    def predict(self, X):
        check_is_fitted(self); X = check_array(X); X_t = torch.tensor(X, dtype=torch.float32)
        with torch.no_grad(): logits = self.model_(X_t)
        return self.encoder_.inverse_transform(torch.argmax(logits, dim=1).numpy())
    def predict_proba(self, X):
        check_is_fitted(self); X = check_array(X); X_t = torch.tensor(X, dtype=torch.float32)
        with torch.no_grad():
            logits = self.model_(X_t)
            probabilities = softmax(logits, dim=1)
        return probabilities.numpy()

class SBS():
    def __init__(self, estimator, k_features, scoring=accuracy_score, test_size=0.3, random_state=1):
        self.scoring, self.estimator, self.k_features, self.test_size, self.random_state = scoring, clone(estimator), k_features, test_size, random_state
    def fit(self, X, y):
        X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=self.test_size, random_state=self.random_state, stratify=y)
        dim = X_train.shape[1]; self.indices_ = tuple(range(dim)); self.subsets_ = [self.indices_]
        score = self._calc_score(X_train, y_train, X_test, y_test, self.indices_); self.scores_ = [score]
        while dim > self.k_features:
            scores, subsets = [], []
            for p in combinations(self.indices_, r=dim - 1):
                score = self._calc_score(X_train, y_train, X_test, y_test, p); scores.append(score); subsets.append(p)
            best = np.argmax(scores); self.indices_ = subsets[best]; self.subsets_.append(self.indices_); dim -= 1; self.scores_.append(scores[best])
        self.k_score_ = self.scores_[-1]; return self
    def transform(self, X): return X[:, self.indices_]
    def _calc_score(self, X_train, y_train, X_test, y_test, indices):
        self.estimator.fit(X_train[:, indices], y_train); y_pred = self.estimator.predict(X_test[:, indices]); return self.scoring(y_test, y_pred)

class DistanciaMinimaCentroide(BaseEstimator, ClassifierMixin):
    def __init__(self, tipo='Euclidiana'): self.tipo = tipo
    def fit(self, X, y):
        self.etiquetas_ = np.unique(y); self.centroides_ = np.array([X[y == c].mean(axis=0) for c in self.etiquetas_])
        if self.tipo.lower() == 'mahalanobis': self.VI_ = np.linalg.pinv(np.cov(X.T))
        return self
    def predict(self, X):
        m = {"euclidiana": "euclidean", "manhattan": "cityblock", "mahalanobis": "mahalanobis"}.get(self.tipo.lower(), "euclidean")
        dist = cdist(X, self.centroides_, metric=m, VI=self.VI_) if m == 'mahalanobis' and hasattr(self, 'VI_') else cdist(X, self.centroides_, metric=m)
        return self.etiquetas_[np.argmin(dist, axis=1)]

# --- Funciones Auxiliares ---
def generar_grafica_metricas(y_true, y_pred, y_prob, labels, set_name):
    try:
        report = classification_report(y_true, y_pred, target_names=labels, output_dict=True, zero_division=0)
        df_report = pd.DataFrame(report).transpose()
        if df_report.empty or 'macro avg' not in df_report.index:
            acc, mcc = 0, 0
        else:
            acc = accuracy_score(y_true, y_pred)
            mcc = matthews_corrcoef(y_true, y_pred)
            df_report.loc['accuracy', :] = [acc, acc, acc, df_report.loc['macro avg','support']]

        df_report.loc['mcc', 'f1-score'] = mcc
        roc_auc_score_val = None
        if y_prob is not None and len(np.unique(y_true)) > 1:
            try:
                roc_auc_score_val = roc_auc_score(y_true, y_prob, multi_class='ovr', average='weighted')
                df_report.loc['roc_auc', 'f1-score'] = roc_auc_score_val
            except Exception: pass
        df_plot = df_report[['precision', 'recall', 'f1-score']].copy()
        df_plot.rename(columns={'f1-score': 'f1'}, inplace=True)
        if mcc is not None: df_plot.loc['mcc', 'mcc'] = mcc
        if roc_auc_score_val is not None: df_plot.loc['roc_auc', 'roc_auc'] = roc_auc_score_val
        fig, ax = plt.subplots(figsize=(10, len(df_plot) * 0.5))
        sns.heatmap(df_plot, annot=True, cmap="viridis_r", fmt=".2f", linewidths=.5, ax=ax, cbar=False)
        ax.set_title(f'Resumen de Métricas - {set_name}', fontsize=14)
        ax.tick_params(axis='x', labelsize=12); ax.tick_params(axis='y', labelsize=12, rotation=0)
        plt.tight_layout()
        return fig
    except Exception as e:
        print(f"Error al generar gráfica de métricas: {e}")
        fig, ax = plt.subplots()
        ax.text(0.5, 0.5, f"Error al generar gráfica:\n{e}", ha='center', va='center')
        return fig

def generar_matriz_confusion_aumentada(y_true, y_pred_original, y_prob, labels_reales, umbral_rechazo, set_name):
    if y_prob is None:
        cm = confusion_matrix(y_true, y_pred_original, labels=np.arange(len(labels_reales)))
        cm_df = pd.DataFrame(cm, index=labels_reales, columns=labels_reales)
        fig, ax = plt.subplots(figsize=(10, 8))
        sns.heatmap(cm_df, annot=True, fmt='d', cmap='Blues', ax=ax)
        ax.set_title(f'Matriz de Confusión ({set_name})\n(Rechazo no aplicable: modelo no da probabilidades)')
        ax.set_ylabel('Clase Real'); ax.set_xlabel('Clase Predicha')
        plt.tight_layout()
        return fig

    max_probs = np.max(y_prob, axis=1)
    indices_aceptados = np.where(max_probs >= umbral_rechazo)[0]

    y_true_aceptados = y_true[indices_aceptados]
    y_pred_aceptados = y_pred_original[indices_aceptados]

    all_labels_idx = np.arange(len(labels_reales))
    cm_aceptados = confusion_matrix(y_true_aceptados, y_pred_aceptados, labels=all_labels_idx)

    num_clases = len(labels_reales)
    cm_aumentada = np.zeros((num_clases + 1, num_clases + 1), dtype=int)
    cm_aumentada[:num_clases, :num_clases] = cm_aceptados

    for i in range(num_clases):
        cm_aumentada[i, num_clases] = np.sum((y_true == i) & (max_probs < umbral_rechazo))

    indices_rechazados = np.where(max_probs < umbral_rechazo)[0]
    if len(indices_rechazados) > 0:
        y_pred_de_rechazados = y_pred_original[indices_rechazados]
        for j in range(num_clases):
            cm_aumentada[num_clases, j] = np.sum(y_pred_de_rechazados == j)

    labels_aumentados = list(labels_reales) + ['Rechazado']
    cm_df_aumentada = pd.DataFrame(cm_aumentada, index=labels_aumentados, columns=labels_aumentados)

    fig, ax = plt.subplots(figsize=(10, 8))
    sns.heatmap(cm_df_aumentada, annot=True, fmt='d', cmap='viridis')
    ax.set_title(f'Matriz de Confusión Aumentada ({set_name})\n(Umbral={umbral_rechazo:.2f})')
    ax.set_ylabel('Clase Real'); ax.set_xlabel('Clase Predicha')
    plt.tight_layout()
    return fig

def _evaluar_modelo(modelo, X, y_true, label_encoder, set_name, usar_rechazo, umbral_rechazo):
    y_pred = modelo.predict(X)
    y_prob = None
    if hasattr(modelo, 'predict_proba'):
        try:
            y_prob = modelo.predict_proba(X)
        except Exception as e:
            print(f"Advertencia: no se pudo obtener predict_proba para {set_name}: {e}")

    if usar_rechazo:
        cm_plot = generar_matriz_confusion_aumentada(y_true, y_pred, y_prob, label_encoder.classes_, umbral_rechazo, set_name)
    else:
        cm = confusion_matrix(y_true, y_pred, labels=range(len(label_encoder.classes_)))
        cm_df = pd.DataFrame(cm, index=label_encoder.classes_, columns=label_encoder.classes_)
        cm_plot, ax = plt.subplots(figsize=(8, 6))
        cmap = 'Blues' if "Test" in set_name else 'Greens'
        sns.heatmap(cm_df, annot=True, fmt='d', cmap=cmap, ax=ax)
        ax.set_title(f'Matriz de Confusión ({set_name})'); ax.set_ylabel('Real'); ax.set_xlabel('Predicha')
        plt.tight_layout()

    eval_title_suffix = ""
    if usar_rechazo and y_prob is not None:
        indices_aceptados = np.where(np.max(y_prob, axis=1) >= umbral_rechazo)[0]
        y_true_eval, y_pred_eval, y_prob_eval = y_true[indices_aceptados], y_pred[indices_aceptados], y_prob[indices_aceptados]
        eval_title_suffix = f" (Muestras Aceptadas, Umbral={umbral_rechazo:.2f})"
    else:
        y_true_eval, y_pred_eval, y_prob_eval = y_true, y_pred, y_prob

    if len(y_true_eval) == 0:
        report_cls = "Todas las muestras fueron rechazadas. No se pueden calcular métricas."
        metrics = ""
    else:
        report_cls = classification_report(y_true_eval, y_pred_eval, target_names=label_encoder.classes_, zero_division=0)
        metrics = f"\n--- Métricas Globales ({set_name}{eval_title_suffix}) ---\n"
        metrics += f"Accuracy: {accuracy_score(y_true_eval, y_pred_eval):.4f}\n"
        metrics += f"Balanced Acc: {balanced_accuracy_score(y_true_eval, y_pred_eval):.4f}\n"
        metrics += f"Precision (Weighted): {precision_score(y_true_eval, y_pred_eval, average='weighted', zero_division=0):.4f}\n"
        metrics += f"Recall (Weighted): {recall_score(y_true_eval, y_pred_eval, average='weighted', zero_division=0):.4f}\n"
        metrics += f"F1-Score (Weighted): {f1_score(y_true_eval, y_pred_eval, average='weighted', zero_division=0):.4f}\n"
        metrics += f"MCC: {matthews_corrcoef(y_true_eval, y_pred_eval):.4f}\n"
        if y_prob_eval is not None and len(np.unique(y_true_eval)) > 1:
            try:
                metrics += f"ROC AUC (OvR, Weighted): {roc_auc_score(y_true_eval, y_prob_eval, multi_class='ovr', average='weighted'):.4f}\n"
            except: metrics += "ROC AUC: No se pudo calcular\n"
        else: metrics += "ROC AUC: No disponible.\n"

    map_cls = "\n--- Mapeo de Clases ---\n" + "\n".join([f"Clase '{c}': {i}" for i, c in enumerate(label_encoder.classes_)])
    report_full = report_cls + metrics + map_cls
    metrics_plot = generar_grafica_metricas(y_true_eval, y_pred_eval, y_prob_eval, label_encoder.classes_, f"{set_name}{eval_title_suffix}")

    return report_full, cm_plot, metrics_plot

def figColor(hsv):
    color_ranges = {'Rojo': [([0, 100, 50], [10, 255, 255]), ([170, 100, 50], [180, 255, 255])], 'Verde': [([36, 100, 50], [80, 255, 255])], 'Azul': [([90, 100, 50], [130, 255, 255])]}
    detected_pixels = {}
    for color_name, ranges in color_ranges.items():
        combined_mask = None
        for r in ranges:
            lower_bound = np.array(r[0], dtype=np.uint8); upper_bound = np.array(r[1], dtype=np.uint8)
            mask = cv2.inRange(hsv, lower_bound, upper_bound)
            if combined_mask is None: combined_mask = mask
            else: combined_mask = cv2.add(combined_mask, mask)
        detected_pixels[color_name] = cv2.countNonZero(combined_mask)
    if not any(detected_pixels.values()): return 'Desconocido'
    return max(detected_pixels, key=detected_pixels.get)

def extraer_caracteristicas(path, pred=False):
    img = cv2.imread(path);
    if img is None: raise ValueError(f"No se pudo leer la imagen: {path}")
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY); gray = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8,8)).apply(gray)
    canny = cv2.dilate(cv2.Canny(gray, 30, 150), None, iterations=1); canny = cv2.erode(canny, None, iterations=1)
    cnts = imutils.grab_contours(cv2.findContours(canny, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE))
    if not cnts: return []
    c = max(cnts, key=cv2.contourArea); hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    mask = np.zeros(img.shape[:2], dtype="uint8"); cv2.drawContours(mask, [c], -1, 255, -1)
    color = figColor(cv2.bitwise_and(hsv, hsv, mask=mask))
    approx = cv2.approxPolyDP(c, 0.03*cv2.arcLength(c, True), True); area = cv2.contourArea(c); perim = cv2.arcLength(c, True)
    circ = (4*np.pi*area)/(perim**2) if perim>0 else 0; x,y,w,h = cv2.boundingRect(c); rect = area/(w*h) if w*h>0 else 0
    roi = cv2.resize(gray[y:y+h, x:x+w],(50,50)); hu = cv2.HuMoments(cv2.moments(roi)).flatten()
    outline = np.zeros(gray.shape, dtype="uint8"); cv2.drawContours(outline, [c],-1,255,-1)
    zernike = mahotas.features.zernike_moments(outline, radius=50, degree=8)
    c_cplx = c[:,0,0]+1j*c[:,0,1]; Z=np.fft.fft(c_cplx); Z[0]=0; Z_mag = np.abs(Z/np.abs(Z[1])) if len(Z)>1 and np.abs(Z[1])!=0 else np.zeros(4)
    features = {'lados':len(approx),'circularidad':circ,'rectangularidad':rect,'Hu3':float(hu[2]),'Zernike2':float(zernike[1]),'Zernike6':float(zernike[5]),'Fourier3':float(Z_mag[2]) if len(Z_mag)>2 else 0,'Fourier4':float(Z_mag[3]) if len(Z_mag)>3 else 0}
    
    # AÑADIMOS 'Area' y 'Color' solo si es para predicción
    if pred: 
        features['Color'] = color
        features['Area'] = area  # <-- ¡Añadido!
        
    return [features]

def remover_outliers(df, iqr_thresh):
    df_clean = df.copy()
    for col in df.select_dtypes(include=np.number).columns:
        df_temp = pd.DataFrame()
        for cls in df_clean['clase'].unique():
            grp = df_clean[df_clean['clase'] == cls]
            Q1, Q3 = grp[col].quantile(0.25), grp[col].quantile(0.75); IQR = Q3-Q1
            lo, hi = Q1-iqr_thresh*IQR, Q3+iqr_thresh*IQR
            df_temp = pd.concat([df_temp, grp[(grp[col]>=lo) & (grp[col]<=hi)]])
        df_clean = df_temp
    return df_clean.reset_index(drop=True)

def cargar_csv(f):
    global df_original, df_sin_outliers
    if f is None: return "Selecciona un archivo."
    try:
        df = pd.read_csv(f.name)
        if 'clase' not in df.columns: return "❌ Error: CSV debe tener columna 'clase'."
        df_original=df.copy(); df_sin_outliers=None; return f"✅ Archivo cargado.\n\nResumen:\n{df['clase'].value_counts().to_string()}"
    except Exception as e: return f"❌ Error: {e}"

def aplicar_iqr(t):
    global df_sin_outliers, umbral_iqr_g, df_original
    if df_original is None: return "❌ Error: Carga un dataset primero."
    umbral_iqr_g = t; df_sin_outliers = remover_outliers(df_original, iqr_thresh=t)
    return f"✅ Filtro IQR aplicado (umbral={t:.1f}).\n\nResumen:\n{df_sin_outliers['clase'].value_counts().to_string()}"

def guardar_dataset(t):
    df = df_original if t == "Original" else df_sin_outliers
    if df is None: return None
    with tempfile.NamedTemporaryFile(delete=False, suffix=".csv", mode='w', encoding='utf-8') as f:
        df.to_csv(f.name, index=False); return f.name

def _get_estimator(name, priors=None, **kwargs):
    is_for_bagging = kwargs.get('for_bagging', False)
    def none_if_zero(val): return None if val is None or val <= 0 else int(val)
    def parse_max_features(mf_radio, mf_val):
        if mf_radio == 'Valor Numérico':
            try: val = float(mf_val); return int(val) if val >= 1.0 else val
            except (ValueError, TypeError): return None
        elif mf_radio in ['sqrt', 'log2']: return mf_radio
        else: return None
    if name == "K-Nearest Neighbors (KNN)": return KNeighborsClassifier(n_neighbors=kwargs.get('knn_neighbors', 5), metric=kwargs.get('knn_metric', 'minkowski'))
    elif name == "Gaussian Naive Bayes": return GaussianNB(priors=priors, var_smoothing=kwargs.get('gnb_var_smoothing', 1e-9))
    elif name == "Distancia Mínima al Centroide": return DistanciaMinimaCentroide(tipo=kwargs.get('dmc_tipo', 'Euclidiana'))
    elif name == "Análisis Discriminante Lineal (LDA)": return LinearDiscriminantAnalysis(priors=priors, solver=kwargs.get('lda_solver', 'svd'))
    elif name == "Análisis Discriminante Cuadrático (QDA)": return QuadraticDiscriminantAnalysis(priors=priors, reg_param=kwargs.get('qda_reg_param', 0.0))
    elif name == "Árbol de Decisión": return DecisionTreeClassifier(criterion=kwargs.get('dt_criterion', 'gini'), splitter=kwargs.get('dt_splitter', 'best'), max_depth=none_if_zero(kwargs.get('dt_max_depth')), min_samples_split=kwargs.get('dt_min_samples_split', 2), min_samples_leaf=kwargs.get('dt_min_samples_leaf', 1), max_features=parse_max_features(kwargs.get('dt_max_features_radio'), kwargs.get('dt_max_features_val')), max_leaf_nodes=none_if_zero(kwargs.get('dt_max_leaf_nodes')), min_weight_fraction_leaf=kwargs.get('dt_min_weight_fraction_leaf', 0.0), class_weight=kwargs.get('dt_class_weight'), ccp_alpha=kwargs.get('dt_ccp_alpha', 0.0), random_state=42)
    elif name == "Random Forest":
        ms = kwargs.get('rf_max_samples', None); max_samples_val = None
        if ms:
            try: max_samples_val = float(ms)
            except (ValueError, TypeError): max_samples_val = None
        return RandomForestClassifier(n_estimators=kwargs.get('rf_n_estimators', 100), criterion=kwargs.get('rf_criterion', 'gini'), max_depth=none_if_zero(kwargs.get('rf_max_depth')), min_samples_split=kwargs.get('rf_min_samples_split', 2), min_samples_leaf=kwargs.get('rf_min_samples_leaf', 1), max_features=parse_max_features(kwargs.get('rf_max_features_radio'), kwargs.get('rf_max_features_val')), bootstrap=kwargs.get('rf_bootstrap', True), oob_score=kwargs.get('rf_oob_score', False), class_weight=kwargs.get('rf_class_weight'), max_samples=max_samples_val, ccp_alpha=kwargs.get('rf_ccp_alpha', 0.0), random_state=42, n_jobs=-1)
    elif name == "XGBoost":
        num_class = kwargs.get('num_class', None)
        params = {'objective': 'multi:softprob' if num_class and num_class > 2 else 'binary:logistic', 'eval_metric': kwargs.get('xgb_eval_metric', 'mlogloss' if num_class and num_class > 2 else 'logloss'), 'use_label_encoder': False, 'booster': kwargs.get('xgb_booster', 'gbtree'), 'n_estimators': kwargs.get('xgb_n_estimators', 100), 'learning_rate': kwargs.get('xgb_learning_rate', 0.1), 'max_depth': kwargs.get('xgb_max_depth', 3), 'subsample': kwargs.get('xgb_subsample', 1.0), 'colsample_bytree': kwargs.get('xgb_colsample_bytree', 1.0), 'reg_lambda': kwargs.get('xgb_reg_lambda', 1.0), 'random_state': 42}
        if num_class and num_class > 2: params['num_class'] = num_class
        return xgb.XGBClassifier(**params)
    elif name == "Support Vector Machine (SVM)":
        c_val=kwargs.get('C',kwargs.get('svm_c',1.0)); kernel_val=kwargs.get('kernel',kwargs.get('svm_kernel','rbf')); degree_val=kwargs.get('degree',kwargs.get('svm_degree',3)); gamma_val=kwargs.get('gamma',kwargs.get('svm_gamma','scale'))
        base = SVC(random_state=42, probability=True, C=c_val, kernel=kernel_val, degree=degree_val, gamma=gamma_val, class_weight=kwargs.get('svm_class_weight'))
        if is_for_bagging: return base
        strategy = kwargs.get('svm_strategy', 'One-vs-One (OVO)')
        if strategy == 'One-vs-One (OVO)': base.decision_function_shape='ovo'; return base
        elif strategy == 'One-vs-All (OVA)': return OneVsRestClassifier(base, n_jobs=-1)
        return OutputCodeClassifier(base, code_size=1.5, random_state=42, n_jobs=-1)
    elif name == "Red Neuronal (MLP)":
        try:
            mlp_params = {'random_state': 42}; hidden_layers_val = kwargs.get('hidden_layer_sizes', kwargs.get('mlp_hidden_layers','100,'))
            if isinstance(hidden_layers_val, str): mlp_params['hidden_layer_sizes'] = tuple(int(x.strip()) for x in hidden_layers_val.split(',') if x.strip())
            else: mlp_params['hidden_layer_sizes'] = hidden_layers_val
            mlp_params['activation'] = kwargs.get('activation', kwargs.get('mlp_activation', 'relu')); mlp_params['alpha'] = kwargs.get('alpha', kwargs.get('mlp_alpha', 0.0001)); mlp_params['max_iter'] = kwargs.get('max_iter', kwargs.get('mlp_max_iter', 200)); mlp_params['tol'] = kwargs.get('tol', kwargs.get('mlp_tol', 1e-4))
            batch_size_val = kwargs.get('batch_size', kwargs.get('mlp_batch_size', 'auto'))
            if isinstance(batch_size_val, str) and batch_size_val.isdigit(): batch_size_val = int(batch_size_val)
            mlp_params['batch_size'] = batch_size_val; solver = kwargs.get('solver', kwargs.get('mlp_solver', 'adam')); mlp_params['solver'] = solver
            if solver == 'adam': mlp_params['learning_rate_init'] = kwargs.get('learning_rate_init', kwargs.get('mlp_learning_rate_init', 0.001)); mlp_params['beta_1'] = kwargs.get('beta_1', kwargs.get('mlp_beta_1', 0.9)); mlp_params['beta_2'] = kwargs.get('beta_2', kwargs.get('mlp_beta_2', 0.999)); mlp_params['epsilon'] = kwargs.get('epsilon', kwargs.get('mlp_epsilon', 1e-8))
            elif solver == 'sgd': mlp_params['learning_rate'] = kwargs.get('learning_rate', kwargs.get('mlp_learning_rate', 'constant')); mlp_params['learning_rate_init'] = kwargs.get('learning_rate_init', kwargs.get('mlp_learning_rate_init', 0.001)); mlp_params['momentum'] = kwargs.get('momentum', kwargs.get('mlp_momentum', 0.9)); mlp_params['nesterovs_momentum'] = kwargs.get('nesterovs_momentum', kwargs.get('mlp_nesterovs', True)); mlp_params['power_t'] = kwargs.get('power_t', kwargs.get('mlp_power_t', 0.5)); mlp_params['shuffle'] = kwargs.get('shuffle', kwargs.get('mlp_shuffle', True))
            return MLPClassifier(**mlp_params)
        except Exception as e: raise ValueError(f"Error en params MLP: {e}")
    elif name == "Red RBF (PyTorch)":
        return PyTorchRBFClassifier(hidden_features=kwargs.get('hidden_features', kwargs.get('ptrbf_hidden_features', 10)), gamma=kwargs.get('gamma', kwargs.get('ptrbf_gamma', 1.0)), rbf_type=kwargs.get('rbf_type', kwargs.get('ptrbf_rbf_type', 'gaussian')), init_method=kwargs.get('init_method', kwargs.get('ptrbf_init_method', 'kmeans')), train_centers=kwargs.get('train_centers', kwargs.get('ptrbf_train_centers', True)), epochs=kwargs.get('epochs', kwargs.get('ptrbf_epochs', 100)), learning_rate=kwargs.get('learning_rate', kwargs.get('ptrbf_learning_rate', 0.01)), optimizer=kwargs.get('optimizer', kwargs.get('ptrbf_optimizer', 'Adam')), weight_decay=kwargs.get('weight_decay', kwargs.get('ptrbf_weight_decay', 0)), batch_size=kwargs.get('batch_size', kwargs.get('ptrbf_batch_size', 32)), momentum=kwargs.get('momentum', kwargs.get('ptrbf_momentum', 0.9)), verbose=kwargs.get('verbose', kwargs.get('ptrbf_verbose', False)), random_state=42)
    return None

def _procesar_priors(use, txt, le):
    if not use: return None, None
    try:
        p = [float(i.strip()) for i in txt.split(',')]; n_cls = len(le.classes_)
        if not np.isclose(sum(p), 1.0): return None, f"❌ Priors deben sumar 1.0, suman {sum(p):.2f}."
        if len(p) != n_cls: return None, f"❌ Se esperan {n_cls} priors, se dieron {len(p)}."
        return p, None
    except Exception as e: return None, f"❌ Error procesando priors: {e}."

def _procesar_class_weights(mode, txt, le):
    if mode == 'Ninguna': return None, None
    if mode == 'Automática (balanced)': return 'balanced', None
    if mode == 'Personalizada':
        try:
            parsed_dict = ast.literal_eval(txt)
            if isinstance(parsed_dict, dict): w = {int(k): float(v) for k, v in parsed_dict.items()}
            else: w = {int(k.strip()):float(v.strip()) for k,v in (p.split(':') for p in txt.split(','))}
            n_cls = len(le.classes_)
            if not all(k in range(n_cls) for k in w.keys()): return None, f"❌ Pesos: Se esperan claves de clase válidas (0 a {n_cls-1})."
            return w, None
        except Exception as e: return None, f"❌ Error en pesos: {e}. Formato '{{0:1, 1:5}}' o '0:1,1:5,...'"
    return None, None

# --- Pipelines de Entrenamiento (SIN CAMBIOS, se omiten por brevedad pero deben estar aquí) ---
# ... (pipeline_entrenamiento_sbs, calcular_importancia_rf, pipeline_entrenamiento_rf, etc.)
# ... (Asegúrate de copiar y pegar todo el código de los pipelines que tenías)

# --- VARIABLES GLOBALES PARA EL MODO EXPERIMENTO (NUEVO ENFOQUE) ---
#lista_experimento_global = []
#indice_experimento_global = 0

# --- LÓGICA DE PREDICCIÓN Y PRUEBA (VERSIÓN 4.0 - ROBUSTA) ---

# --- VARIABLES GLOBALES PARA EL MODO EXPERIMENTO (ENFOQUE GLOBAL) ---
lista_experimento_global = []
indice_experimento_global = 0

# --- LÓGICA DE PREDICCIÓN Y PRUEBA (VERSIÓN 5.1 - CON CALIBRACIÓN) ---

def predecir_y_reproducir_directo(img, efecto_audio, modo_tamaño, tamaño_manual):
    """MODO 1: Predice y reproduce inmediatamente."""
    resultado = predecir_y_procesar_imagen(img, modo_tamaño, tamaño_manual)
    # Si el procesamiento devuelve un string, es un error irrecuperable.
    if isinstance(resultado, str): return resultado, gr.update(value="")
    
    datos_figura = resultado
    resultado_matlab = enviar_a_matlab(datos_figura['vector_matlab'], efecto_audio)
    return datos_figura['texto_salida'] + resultado_matlab, gr.update(value="")

def añadir_a_experimento(img, modo_tamaño, tamaño_manual, participante_nombre, ruta_imagen_trial=""):
    """MODO 2: Predice y añade la figura a la lista global, sin reproducir. Guarda en la BD."""
    global lista_experimento_global
    
    print(f"\n{'='*60}")
    print(f"🔄 Procesando imagen para '{participante_nombre}'...")
    print(f"{'='*60}")
    
    # 1. PREDICCIÓN
    resultado = predecir_y_procesar_imagen(img, modo_tamaño, tamaño_manual)
    if isinstance(resultado, str): 
        print(f"❌ Error en predicción: {resultado}")
        return resultado, gr.update()
    
    datos_figura = resultado
    datos_figura['ruta_imagen'] = ruta_imagen_trial
    
    # 2. AÑADIR A LA LISTA
    lista_experimento_global.append(datos_figura)
    print(f"✅ Figura añadida a la lista (Total: {len(lista_experimento_global)})")
    
    # 3. GUARDAR EN CSV
    filename = guardar_en_csv(datos_figura, participante_nombre)
    print(f"✅ Guardado en CSV: {filename}")
    
    mensaje_salida = (f"📝 Figura {len(lista_experimento_global)} añadida:\n"
                      f"{datos_figura['texto_salida']}")
    
    # 4. GUARDAR EN BASE DE DATOS
    print(f"\n🔄 Guardando predicción en BD...")
    
    try:
        import sys
        import os
        import datetime
        desarrollo_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'DESARROLLO')
        if desarrollo_path not in sys.path:
            sys.path.insert(0, desarrollo_path)
        
        from database_manager import DatabaseManager
        
        db = DatabaseManager()
        
        if db.conn:
            # Preparar datos para la BD
            datos_bd = {
                'ParticipanteID': participante_nombre,
                'FiguraRespondida': datos_figura['shape'],
                'ColorRespondido': datos_figura['color'],
                'TamañoRespondido': datos_figura['tamaño'],
                'AreaPixeles': datos_figura.get('area', 0),
                'Timestamp': datetime.datetime.now()
            }
            
            exito = db.add_prediction_only(datos_bd)
            
            if exito:
                mensaje_salida += f"\n✅ Predicción guardada en BD"
            else:
                mensaje_salida += f"\n⚠️ Error al guardar en BD"
            
            db.close()
        else:
            mensaje_salida += f"\n⚠️ No hay conexión a BD"
            print("⚠️ No hay conexión a la base de datos")
            
    except Exception as e:
        mensaje_salida += f"\n⚠️ Error BD: {str(e)[:50]}"
        print(f"⚠️ Error al guardar en BD: {e}")
    
    print(f"{'='*60}\n")
    return mensaje_salida, gr.update(value=filename)

def reproducir_siguiente_experimento(efecto_audio):
    """MODO 3: Toma la siguiente figura de la lista global y la reproduce."""
    global lista_experimento_global, indice_experimento_global

    if not lista_experimento_global:
        return "No hay figuras en la lista. Dibuja algunas y luego 'Iniciar Prueba'."
    if indice_experimento_global >= len(lista_experimento_global):
        return "¡Prueba finalizada! Todas las figuras han sido reproducidas."

    datos_figura = lista_experimento_global[indice_experimento_global]
    resultado_matlab = enviar_a_matlab(datos_figura['vector_matlab'], efecto_audio)
    
    mensaje_salida = (
        f"▶️ Reproduciendo Figura {indice_experimento_global + 1}/{len(lista_experimento_global)}:\n"
        f"{datos_figura['texto_salida']}"
    )
    indice_experimento_global += 1
    # Desactiva el botón si es la última figura
    boton_actualizado = gr.update(interactive=indice_experimento_global < len(lista_experimento_global))
    return mensaje_salida + resultado_matlab, boton_actualizado

def calibrar_intensidad(color_seleccionado, efecto_audio):
    """NUEVA FUNCIÓN: Envía una señal de calibración a MATLAB."""
    color_map = {'Rojo': 1, 'Verde': 2, 'Azul': 3}
    color_code = color_map.get(color_seleccionado, 1)
    
    # Vector especial: Forma=99 indica modo calibración, Color indica intensidad, Tamaño no se usa.
    vector_calibracion = matlab.double([99, color_code, 0])
    
    enviar_a_matlab(vector_calibracion, efecto_audio)
    return f"Enviando sonido de calibración para '{color_seleccionado}' con efecto '{efecto_audio}'..."

# --- VARIABLES GLOBALES PARA CALIBRACIÓN DE TAMAÑO (SIMPLIFICADO) ---
areas_calibracion_referencia = []

def calibrar_con_referencia(img):
    """
    Calibración SIMPLIFICADA: Solo usa la imagen de referencia del recuadro PEQUEÑO.
    Todo lo que tenga área MAYOR que esta referencia será GRANDE.
    Todo lo que tenga área MENOR será PEQUEÑO.
    """
    global areas_calibracion_referencia
    
    try:
        if img is None:
            return "❌ Error: No se ha cargado ninguna imagen."
        
        # Guardar imagen temporal
        with tempfile.NamedTemporaryFile(delete=False, suffix=".png") as tmp:
            cv2.imwrite(tmp.name, cv2.cvtColor(img, cv2.COLOR_RGB2BGR))
        
        # Extraer características
        feats = extraer_caracteristicas(tmp.name, pred=True)
        os.remove(tmp.name)
        
        if not feats:
            return "⚠️ No se detectaron figuras en la imagen. Intenta con otra imagen."
        
        f_dict = feats[0]
        area = f_dict.get('Area', 0)
        
        if area == 0:
            return "⚠️ No se pudo calcular el área. Intenta con otra imagen."
        
        # Guardar el área
        areas_calibracion_referencia.append(area)
        n_muestras = len(areas_calibracion_referencia)
        promedio = np.mean(areas_calibracion_referencia)
        
        mensaje = f"✅ Muestra {n_muestras}/3 de REFERENCIA guardada.\n"
        mensaje += f"Área detectada: {area:.0f} px\n"
        
        if n_muestras >= 3:
            mensaje += f"\n📊 Promedio de {n_muestras} muestras: {promedio:.0f} px\n"
            mensaje += f"\n💡 Listo para calcular umbral"
        else:
            mensaje += f"\n⏳ Faltan {3 - n_muestras} muestras más"
        
        return mensaje
        
    except Exception as e:
        return f"❌ Error al procesar imagen: {e}"

def aplicar_umbral_referencia():
    """
    Establece el umbral basado SOLO en la referencia PEQUEÑA.
    El umbral será el área promedio de la referencia.
    """
    global areas_calibracion_referencia, UMBRAL_AREA_GRANDE
    
    if len(areas_calibracion_referencia) < 3:
        return "⚠️ Necesitas al menos 3 muestras de la imagen de referencia."
    
    promedio_referencia = np.mean(areas_calibracion_referencia)
    
    # El umbral es el área de la referencia
    # Todo lo MAYOR que esto será GRANDE
    # Todo lo MENOR será PEQUEÑO
    UMBRAL_AREA_GRANDE = promedio_referencia
    
    mensaje = f"✅ Calibración completada!\n\n"
    mensaje += f"📊 Área promedio de referencia (PEQUEÑO): {promedio_referencia:.0f} px\n"
    mensaje += f"   ({len(areas_calibracion_referencia)} muestras)\n\n"
    mensaje += f"🎯 Nuevo umbral establecido: {UMBRAL_AREA_GRANDE:.0f} px\n"
    mensaje += f"   (Anterior: 264000 px)\n\n"
    mensaje += f"📏 Clasificación:\n"
    mensaje += f"   • Área > {UMBRAL_AREA_GRANDE:.0f} px → GRANDE\n"
    mensaje += f"   • Área ≤ {UMBRAL_AREA_GRANDE:.0f} px → PEQUEÑO\n\n"
    mensaje += f"✅ Las predicciones futuras usarán este umbral."
    
    return mensaje

def limpiar_calibracion():
    """Limpia las muestras de calibración guardadas."""
    global areas_calibracion_referencia
    areas_calibracion_referencia = []
    return "🗑️ Calibración limpiada. Puedes empezar de nuevo."

def predecir_y_procesar_imagen(img, modo_tamaño, tamaño_manual):
    """Función central que toma una imagen y devuelve un diccionario con todos sus datos."""
    global modelo_final_entrenado, scaler_entrenado, label_encoder_entrenado, nombres_columnas_originales, UMBRAL_AREA_GRANDE

    try:
        if modelo_final_entrenado is None: return "❌ Error: Entrena un modelo primero."
        with tempfile.NamedTemporaryFile(delete=False, suffix=".png") as tmp: cv2.imwrite(tmp.name, cv2.cvtColor(img, cv2.COLOR_RGB2BGR))
        feats = extraer_caracteristicas(tmp.name, pred=True); os.remove(tmp.name)

        # --- NUEVA LÓGICA PARA FIGURA NO CLASIFICADA ---
        if not feats:
            datos_figura = {
                'shape': 'No Clasificada', 'color': 'N/A', 'tamaño': 'N/A', 'area': 0,
                'vector_matlab': matlab.double([0, 0, 0]), # Forma=0 indica no clasificado
                'texto_salida': '⚠️ No se detectaron figuras.\nReproduciendo sonido de advertencia.'
            }
            return datos_figura
        
        f_dict = feats[0]; color = f_dict.pop('Color', 'Desconocido'); area = f_dict.pop('Area', 0)
        tamaño_detectado = tamaño_manual if modo_tamaño == "Manual" else ("Grande" if area > UMBRAL_AREA_GRANDE else "Pequeño")
        v_full_df = pd.DataFrame([f_dict], columns=nombres_columnas_originales).fillna(0)
        
        if isinstance(modelo_final_entrenado, (VotingClassifier, GeometricMeanVotingClassifier)): v_pred = v_full_df
        else:
            if scaler_entrenado is None or indices_columnas_seleccionadas is None: return "❌ Error: Faltan escalador o índices."
            v_full_s = scaler_entrenado.transform(v_full_df.to_numpy()); v_pred = v_full_s[:, indices_columnas_seleccionadas]
        
        pred_enc = modelo_final_entrenado.predict(v_pred); shape = label_encoder_entrenado.inverse_transform(pred_enc)[0]
        texto_salida = f'Forma: {shape.capitalize()}\nColor: {color}\nTamaño: {tamaño_detectado} (Área: {area:.0f} px)'
        
        shape_map = {'circulo': 1, 'cuadrado': 2, 'triangulo': 3, 'pentagono': 4}
        color_map = {'Rojo': 1, 'Verde': 2, 'Azul': 3}
        tamaño_map = {'Pequeño': 1, 'Grande': 2}
        vector_para_matlab = matlab.double([shape_map.get(shape.lower(), 0), color_map.get(color, 0), tamaño_map.get(tamaño_detectado, 2)])
        
        datos_figura = {
            'shape': shape.capitalize(), 'color': color, 'tamaño': tamaño_detectado, 'area': area,
            'vector_matlab': vector_para_matlab, 'texto_salida': texto_salida
        }
        return datos_figura
        
    except Exception as e:
        import traceback; return f"Error al procesar: {e}\n{traceback.format_exc()}"

def enviar_a_matlab(vector_matlab, efecto_audio):
    global eng
    if eng:
        try:
            print(f"Enviando a MATLAB -> Vector: {vector_matlab}, Efecto: '{efecto_audio}'")
            eng.reproducirFigura(vector_matlab, efecto_audio, nargout=0)
            return "\n\n✅ Datos enviados a MATLAB para reproducción."
        except Exception as e_matlab:
            return f"\n\n⚠️ Error al comunicar con MATLAB: {e_matlab}"
    else:
        return "\n\n⚠️ Advertencia: Motor de MATLAB no conectado."

def iniciar_experimento(participante_nombre):
    global lista_experimento_global, indice_experimento_global
    import random
    if not lista_experimento_global:
        return "La lista del experimento está vacía.", gr.update(interactive=False), gr.update()
    random.shuffle(lista_experimento_global); indice_experimento_global = 0
    filename = f"resultados_{participante_nombre}.csv"
    mensaje = f"✅ Prueba iniciada para '{participante_nombre}' con {len(lista_experimento_global)} figuras. Haz clic en 'Reproducir Siguiente'."
    return mensaje, gr.update(interactive=True), gr.update(value=filename)

def limpiar_experimento():
    global lista_experimento_global, indice_experimento_global
    lista_experimento_global = []; indice_experimento_global = 0
    return "Lista del experimento limpiada.", gr.update(value="")

def cargar_participantes():
    """Carga la lista de participantes desde la BD"""
    try:
        import sys
        import os
        desarrollo_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'DESARROLLO')
        if desarrollo_path not in sys.path:
            sys.path.insert(0, desarrollo_path)
        
        from database_manager import DatabaseManager
        
        db = DatabaseManager()
        
        if db.conn:
            participantes = db.get_all_participants()
            db.close()
            
            if participantes:
                # Retornar lista de IDs
                ids = [p[0] for p in participantes]
                return gr.update(choices=ids)
            else:
                return gr.update(choices=["Usuario_01"])
        else:
            return gr.update(choices=["Usuario_01"])
            
    except Exception as e:
        print(f"⚠️ Error al cargar participantes: {e}")
        return gr.update(choices=["Usuario_01"])

def guardar_en_csv(datos_figura, nombre_participante):
    # ... (sin cambios)
    import csv
    if not nombre_participante: nombre_participante = "sin_nombre"
    filename = f"resultados_{nombre_participante}.csv"
    file_exists = os.path.isfile(filename)
    with open(filename, 'a', newline='', encoding='utf-8') as csvfile:
        fieldnames = ['timestamp', 'shape', 'color', 'tamaño', 'area']
        writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
        if not file_exists: writer.writeheader()
        writer.writerow({
            'timestamp': pd.Timestamp.now().strftime('%Y-%m-%d %H:%M:%S'),
            'shape': datos_figura['shape'], 'color': datos_figura['color'],
            'tamaño': datos_figura['tamaño'], 'area': datos_figura['area']
        })
    return filename
    
def pipeline_entrenamiento_sbs(dset, norm, clf, m, k, ts, use_cv, cv_folds, use_bagging, n_estimators, max_samples, max_features, bootstrap, bootstrap_features, oob_score, nombre_modelo, usar_rechazo, umbral_rechazo, *params):
    global df_original, df_sin_outliers, scaler_entrenado, label_encoder_entrenado, sbs_entrenado, modelo_final_entrenado, nombres_columnas_originales, indices_columnas_seleccionadas, modelos_entrenados
    param_keys = ['knn_neighbors','knn_metric','gnb_var_smoothing','dmc_tipo','lda_solver','qda_reg_param','svm_c','svm_kernel','svm_degree','svm_gamma','svm_strategy','svm_class_weight_mode','svm_class_weight_text','usar_priors','priors_texto','svm_simulate_priors'] + [f'svm_prior_c{i}' for i in range(5)] + ['dt_criterion', 'dt_splitter', 'dt_max_depth', 'dt_min_samples_split', 'dt_min_samples_leaf', 'dt_max_features_radio', 'dt_max_features_val', 'dt_max_leaf_nodes', 'dt_min_weight_fraction_leaf', 'dt_class_weight_mode', 'dt_class_weight_text', 'dt_ccp_alpha', 'rf_n_estimators', 'rf_criterion', 'rf_max_depth', 'rf_min_samples_split', 'rf_min_samples_leaf', 'rf_max_features_radio', 'rf_max_features_val', 'rf_bootstrap', 'rf_oob_score', 'rf_class_weight_mode', 'rf_class_weight_text', 'rf_max_samples', 'rf_ccp_alpha', 'mlp_hidden_layers','mlp_activation','mlp_solver','mlp_alpha','mlp_max_iter','mlp_tol','mlp_learning_rate_init', 'mlp_beta_1','mlp_beta_2','mlp_epsilon','mlp_learning_rate','mlp_batch_size','mlp_momentum','mlp_nesterovs','mlp_power_t','mlp_shuffle', 'ptrbf_hidden_features','ptrbf_gamma','ptrbf_rbf_type','ptrbf_init_method','ptrbf_train_centers', 'ptrbf_epochs','ptrbf_learning_rate','ptrbf_optimizer','ptrbf_weight_decay','ptrbf_batch_size','ptrbf_momentum','ptrbf_verbose', 'xgb_booster', 'xgb_eval_metric', 'xgb_n_estimators', 'xgb_learning_rate', 'xgb_max_depth', 'xgb_subsample', 'xgb_colsample_bytree', 'xgb_reg_lambda']
    p_dict = dict(zip(param_keys, params))
    df = df_sin_outliers if dset == "Sin Outliers" and df_sin_outliers is not None else df_original
    error_return_values = None, None, None, "Fallido.", None, None, "Fallido.", None, None
    if df is None: return "❌ Error: Carga un dataset.", *error_return_values
    if not nombre_modelo.strip(): return "❌ Error: Debes darle un nombre al modelo para guardarlo.", *error_return_values
    if nombre_modelo in modelos_entrenados: return f"❌ Error: Ya existe un modelo con el nombre '{nombre_modelo}'. Elige otro.", *error_return_values
    try:
        log = f"--- Iniciando Pipeline de Entrenamiento ---\n"; log += f"Dataset: {dset}, Normalización: {norm}\n"
        Xf = df.drop('clase',axis=1); nombres_columnas_originales=Xf.columns.tolist(); y=df['clase']
        scaler_entrenado = StandardScaler() if norm=="Estandarización (Z-score)" else MinMaxScaler()
        Xf_s = scaler_entrenado.fit_transform(Xf); log += "✅ Datos normalizados.\n"
        label_encoder_entrenado = LabelEncoder(); y_enc = label_encoder_entrenado.fit_transform(y)
        p_dict['num_class'] = len(label_encoder_entrenado.classes_)
        priors, err = _procesar_priors(p_dict['usar_priors'], p_dict['priors_texto'], label_encoder_entrenado)
        if err: return err, *error_return_values
        svm_w, err = _procesar_class_weights(p_dict['svm_class_weight_mode'], p_dict['svm_class_weight_text'], label_encoder_entrenado)
        if err: return err, *error_return_values
        p_dict['svm_class_weight'] = svm_w
        dt_w, err = _procesar_class_weights(p_dict['dt_class_weight_mode'], p_dict['dt_class_weight_text'], label_encoder_entrenado)
        if err: return err, *error_return_values
        p_dict['dt_class_weight'] = dt_w
        rf_w, err = _procesar_class_weights(p_dict['rf_class_weight_mode'], p_dict['rf_class_weight_text'], label_encoder_entrenado)
        if err: return err, *error_return_values
        p_dict['rf_class_weight'] = rf_w
        p_est_sbs = priors if clf not in ["Support Vector Machine (SVM)", "Árbol de Decisión", "Random Forest", "Red Neuronal (MLP)","Red RBF (PyTorch)", "XGBoost"] else None
        est_sbs = _get_estimator(clf, priors=p_est_sbs, **p_dict)
        log += f"✅ Clasificador base configurado: {clf}\n"; log += "--- Ejecutando Selección Secuencial (SBS) ---\n"
        sbs = SBS(estimator=est_sbs, k_features=k, scoring={"Accuracy":accuracy_score,"F1-Score (Weighted)":partial(f1_score,average='weighted')}[m], test_size=ts, random_state=42)
        sbs.fit(Xf_s, y_enc)
        indices_columnas_seleccionadas = sbs.indices_; sbs_entrenado = sbs
        log += "✅ SBS completado.\n"; log += "✅ Features seleccionadas: " + ", ".join([nombres_columnas_originales[i] for i in indices_columnas_seleccionadas]) + "\n"
        sbs_plot, ax = plt.subplots(figsize=(8,5)); ax.plot([len(i) for i in sbs.subsets_],sbs.scores_,marker='o'); ax.set_title('Rendimiento de SBS'); ax.set_ylabel(m); ax.set_xlabel('Nº Features'); ax.grid(True); ax.invert_xaxis(); plt.tight_layout()
        X_sel_s = Xf_s[:, indices_columnas_seleccionadas]; X_tr, X_te, y_tr, y_te = train_test_split(X_sel_s, y_enc, test_size=ts, random_state=42, stratify=y_enc)
        log += f"✅ Datos divididos: {X_tr.shape[0]} train, {X_te.shape[0]} test.\n"
        if use_cv:
            log += f"--- Ejecutando Cross-Validation ({cv_folds} folds) en el set de entrenamiento ---\n"; cv_estimator_base = _get_estimator(clf, priors=p_est_sbs, **p_dict)
            if use_bagging:
                base_for_bagging = _get_estimator(clf, priors=p_est_sbs, **p_dict, for_bagging=True)
                cv_estimator = BaggingClassifier(estimator=base_for_bagging, n_estimators=n_estimators, max_samples=float(max_samples), max_features=float(max_features), bootstrap=bootstrap, bootstrap_features=bootstrap_features, oob_score=oob_score, random_state=42, n_jobs=-1)
            else: cv_estimator = cv_estimator_base
            kfold = StratifiedKFold(n_splits=cv_folds, shuffle=True, random_state=42)
            acc_scores=cross_val_score(cv_estimator, X_tr, y_tr, cv=kfold, scoring='accuracy', n_jobs=-1); prec_scores=cross_val_score(cv_estimator, X_tr, y_tr, cv=kfold, scoring='precision_weighted', n_jobs=-1); rec_scores=cross_val_score(cv_estimator, X_tr, y_tr, cv=kfold, scoring='recall_weighted', n_jobs=-1); f1_scores=cross_val_score(cv_estimator, X_tr, y_tr, cv=kfold, scoring='f1_weighted', n_jobs=-1)
            log += f"📊 CV Accuracy:   {np.mean(acc_scores):.4f} ± {np.std(acc_scores):.4f}\n"; log += f"📊 CV Precision:  {np.mean(prec_scores):.4f} ± {np.std(prec_scores):.4f}\n"; log += f"📊 CV Recall:     {np.mean(rec_scores):.4f} ± {np.std(rec_scores):.4f}\n"; log += f"📊 CV F1-Score:   {np.mean(f1_scores):.4f} ± {np.std(f1_scores):.4f}\n"
            if hasattr(cv_estimator, 'predict_proba'):
                try: roc_auc_scores = cross_val_score(cv_estimator, X_tr, y_tr, cv=kfold, scoring='roc_auc_ovr_weighted', n_jobs=-1); log += f"📊 CV ROC AUC:    {np.mean(roc_auc_scores):.4f} ± {np.std(roc_auc_scores):.4f}\n"
                except Exception as e: log += f"⚠️ No se pudo calcular CV ROC AUC: {e}\n"
            else: log += "⚠️ CV ROC AUC no disponible para este clasificador.\n"
            log += "---\n"
        modelo_a_entrenar = None
        if use_bagging:
            log += "--- Activando Ensamble Bagging para el modelo final ---\n"
            base_estimator_for_bagging = _get_estimator(clf, priors=p_est_sbs, **p_dict, for_bagging=True)
            modelo_a_entrenar = BaggingClassifier(estimator=base_estimator_for_bagging, n_estimators=n_estimators, max_samples=float(max_samples), max_features=float(max_features), bootstrap=bootstrap, bootstrap_features=bootstrap_features, oob_score=oob_score, random_state=42, n_jobs=-1)
        else:
            log += "--- Entrenando modelo único final ---\n"; modelo_a_entrenar = _get_estimator(clf, priors=p_est_sbs, **p_dict)
        log += "⏳ Entrenando el modelo final sobre el set de entrenamiento completo...\n"; modelo_a_entrenar.fit(X_tr, y_tr); modelo_final_entrenado = modelo_a_entrenar; log += "✅ Modelo final entrenado.\n"
        modelos_entrenados[nombre_modelo] = {'model': clone(modelo_final_entrenado), 'scaler': clone(scaler_entrenado), 'label_encoder': clone(label_encoder_entrenado), 'feature_indices': list(indices_columnas_seleccionadas), 'nombres_columnas': list(nombres_columnas_originales)}
        log += f"✅ Modelo guardado en el almacén con el nombre: '{nombre_modelo}'\n"
        lr_vs_error_plot = None
        if use_bagging and oob_score and hasattr(modelo_a_entrenar, 'oob_score_'): log += f"📊 OOB Score (del modelo final): {modelo_a_entrenar.oob_score_:.4f}\n"

        log += "--- Evaluación Final sobre el Test Set (Hold-out) ---\n"
        report_full_test, cm_plot_test, metrics_plot_test = _evaluar_modelo(modelo_final_entrenado, X_te, y_te, label_encoder_entrenado, "Test Set", usar_rechazo, umbral_rechazo)

        log += "--- Evaluación sobre el Train Set (para detectar Overfitting) ---\n"
        report_full_train, cm_plot_train, metrics_plot_train = _evaluar_modelo(modelo_final_entrenado, X_tr, y_tr, label_encoder_entrenado, "Train Set", usar_rechazo, umbral_rechazo)

        return log, sbs_plot, lr_vs_error_plot, report_full_test, cm_plot_test, metrics_plot_test, report_full_train, cm_plot_train, metrics_plot_train
    except Exception as e:
        import traceback; traceback.print_exc()
        return f"❌ Error en pipeline: {e}", None, None, *error_return_values

def calcular_importancia_rf(dset_tipo):
    global df_original, df_sin_outliers
    if df_original is None: return None, "❌ Error: Carga un dataset primero.", None
    df = df_sin_outliers if dset_tipo == "Sin Outliers" and df_sin_outliers is not None else df_original
    if df is None: return None, "❌ Error: El dataset 'Sin Outliers' no ha sido generado. Aplica el filtro IQR primero.", None
    try:
        X = df.drop('clase', axis=1)
        y = df['clase']
        le = LabelEncoder()
        y_enc = le.fit_transform(y)
        forest = RandomForestClassifier(n_estimators=100, random_state=42, n_jobs=-1)
        forest.fit(X, y_enc)
        importances = forest.feature_importances_
        feat_labels = X.columns
        importances_df = pd.DataFrame({'Feature': feat_labels, 'Importance': importances}).sort_values(by='Importance', ascending=False)
        fig, ax = plt.subplots(figsize=(10, 6))
        sns.barplot(x='Importance', y='Feature', data=importances_df, ax=ax, palette='viridis')
        ax.set_title('Importancia de Características (Random Forest)')
        ax.set_xlabel('Importancia')
        ax.set_ylabel('Característica')
        plt.tight_layout()
        status_msg = "✅ Importancia calculada con éxito."
        sorted_features_list = importances_df['Feature'].tolist()
        return fig, status_msg, sorted_features_list
    except Exception as e:
        import traceback; traceback.print_exc()
        return None, f"❌ Error calculando la importancia: {e}", None

def pipeline_entrenamiento_rf(dset, norm, k, state, clf, ts, use_cv, cv_folds, use_bagging, n_estimators, max_samples, max_features, bootstrap, bootstrap_features, oob_score, nombre_modelo, usar_rechazo, umbral_rechazo, *params):
    global df_original, df_sin_outliers, scaler_entrenado, label_encoder_entrenado, sbs_entrenado, modelo_final_entrenado, nombres_columnas_originales, indices_columnas_seleccionadas, modelos_entrenados
    error_return_values = None, "Fallido.", None, None, "Fallido.", None, None, None
    if state is None: return "❌ Error: Primero debes pulsar 'Calcular Importancia' en el Paso 1.", *error_return_values
    df = df_sin_outliers if dset == "Sin Outliers" and df_sin_outliers is not None else df_original
    if df is None: return "❌ Error: Carga un dataset.", *error_return_values
    if not nombre_modelo.strip(): return "❌ Error: Debes darle un nombre al modelo para guardarlo.", *error_return_values
    if nombre_modelo in modelos_entrenados: return f"❌ Error: Ya existe un modelo con el nombre '{nombre_modelo}'. Elige otro.", *error_return_values
    param_keys = ['knn_neighbors','knn_metric','gnb_var_smoothing','dmc_tipo','lda_solver','qda_reg_param','svm_c','svm_kernel','svm_degree','svm_gamma','svm_strategy','svm_class_weight_mode','svm_class_weight_text','usar_priors','priors_texto','svm_simulate_priors'] + [f'svm_prior_c{i}' for i in range(5)] + ['dt_criterion', 'dt_splitter', 'dt_max_depth', 'dt_min_samples_split', 'dt_min_samples_leaf', 'dt_max_features_radio', 'dt_max_features_val', 'dt_max_leaf_nodes', 'dt_min_weight_fraction_leaf', 'dt_class_weight_mode', 'dt_class_weight_text', 'dt_ccp_alpha', 'rf_n_estimators', 'rf_criterion', 'rf_max_depth', 'rf_min_samples_split', 'rf_min_samples_leaf', 'rf_max_features_radio', 'rf_max_features_val', 'rf_bootstrap', 'rf_oob_score', 'rf_class_weight_mode', 'rf_class_weight_text', 'rf_max_samples', 'rf_ccp_alpha', 'mlp_hidden_layers','mlp_activation','mlp_solver','mlp_alpha','mlp_max_iter','mlp_tol','mlp_learning_rate_init', 'mlp_beta_1','mlp_beta_2','mlp_epsilon','mlp_learning_rate','mlp_batch_size','mlp_momentum','mlp_nesterovs','mlp_power_t','mlp_shuffle', 'ptrbf_hidden_features','ptrbf_gamma','ptrbf_rbf_type','ptrbf_init_method','ptrbf_train_centers', 'ptrbf_epochs','ptrbf_learning_rate','ptrbf_optimizer','ptrbf_weight_decay','ptrbf_batch_size','ptrbf_momentum','ptrbf_verbose', 'xgb_booster', 'xgb_eval_metric', 'xgb_n_estimators', 'xgb_learning_rate', 'xgb_max_depth', 'xgb_subsample', 'xgb_colsample_bytree', 'xgb_reg_lambda']
    p_dict = dict(zip(param_keys, params))
    try:
        log = f"--- Iniciando Pipeline de Entrenamiento ---\n"; log += f"Dataset: {dset}, Normalización: {norm}\n"
        Xf = df.drop('clase', axis=1); nombres_columnas_originales = Xf.columns.tolist(); y = df['clase']
        scaler_entrenado = StandardScaler() if norm == "Estandarización (Z-score)" else MinMaxScaler(); Xf_s = scaler_entrenado.fit_transform(Xf); log += "✅ Datos normalizados.\n"
        label_encoder_entrenado = LabelEncoder(); y_enc = label_encoder_entrenado.fit_transform(y); p_dict['num_class'] = len(label_encoder_entrenado.classes_)
        top_k_features = state[:k]; indices_columnas_seleccionadas = [nombres_columnas_originales.index(feat) for feat in top_k_features]
        log += f"✅ Selección de Features (RF): {k} -> {', '.join(top_k_features)}\n"
        X_sel_s = Xf_s[:, indices_columnas_seleccionadas]; X_tr, X_te, y_tr, y_te = train_test_split(X_sel_s, y_enc, test_size=ts, random_state=42, stratify=y_enc)
        log += f"✅ Datos divididos: {X_tr.shape[0]} train, {X_te.shape[0]} test.\n"
        priors, err = _procesar_priors(p_dict['usar_priors'], p_dict['priors_texto'], label_encoder_entrenado)
        if err: return err, *error_return_values
        svm_w, err = _procesar_class_weights(p_dict['svm_class_weight_mode'], p_dict['svm_class_weight_text'], label_encoder_entrenado)
        if err: return err, *error_return_values
        p_dict['svm_class_weight'] = svm_w
        dt_w, err = _procesar_class_weights(p_dict['dt_class_weight_mode'], p_dict['dt_class_weight_text'], label_encoder_entrenado)
        if err: return err, *error_return_values
        p_dict['dt_class_weight'] = dt_w
        rf_w, err = _procesar_class_weights(p_dict['rf_class_weight_mode'], p_dict['rf_class_weight_text'], label_encoder_entrenado)
        if err: return err, *error_return_values
        p_dict['rf_class_weight'] = rf_w
        p_est = priors if clf not in ["Support Vector Machine (SVM)", "Árbol de Decisión", "Random Forest", "Red Neuronal (MLP)","Red RBF (PyTorch)", "XGBoost"] else None
        if use_cv:
            log += f"--- Ejecutando Cross-Validation ({cv_folds} folds) en el set de entrenamiento ---\n"; cv_estimator_base = _get_estimator(clf, priors=p_est, **p_dict)
            if use_bagging:
                base_for_bagging = _get_estimator(clf, priors=p_est, **p_dict, for_bagging=True)
                cv_estimator = BaggingClassifier(estimator=base_for_bagging, n_estimators=n_estimators, max_samples=float(max_samples), max_features=float(max_features), bootstrap=bootstrap, bootstrap_features=bootstrap_features, oob_score=oob_score, random_state=42, n_jobs=-1)
            else: cv_estimator = cv_estimator_base
            kfold = StratifiedKFold(n_splits=cv_folds, shuffle=True, random_state=42)
            acc_scores=cross_val_score(cv_estimator, X_tr, y_tr, cv=kfold, scoring='accuracy', n_jobs=-1); prec_scores=cross_val_score(cv_estimator, X_tr, y_tr, cv=kfold, scoring='precision_weighted', n_jobs=-1); rec_scores=cross_val_score(cv_estimator, X_tr, y_tr, cv=kfold, scoring='recall_weighted', n_jobs=-1); f1_scores=cross_val_score(cv_estimator, X_tr, y_tr, cv=kfold, scoring='f1_weighted', n_jobs=-1)
            log += f"📊 CV Accuracy:   {np.mean(acc_scores):.4f} ± {np.std(acc_scores):.4f}\n"; log += f"📊 CV Precision:  {np.mean(prec_scores):.4f} ± {np.std(prec_scores):.4f}\n"; log += f"📊 CV Recall:     {np.mean(rec_scores):.4f} ± {np.std(rec_scores):.4f}\n"; log += f"📊 CV F1-Score:   {np.mean(f1_scores):.4f} ± {np.std(f1_scores):.4f}\n"
            if hasattr(cv_estimator, 'predict_proba'):
                try: roc_auc_scores = cross_val_score(cv_estimator, X_tr, y_tr, cv=kfold, scoring='roc_auc_ovr_weighted', n_jobs=-1); log += f"📊 CV ROC AUC:    {np.mean(roc_auc_scores):.4f} ± {np.std(roc_auc_scores):.4f}\n"
                except: log += "⚠️ No se pudo calcular CV ROC AUC\n"
            else: log += "⚠️ CV ROC AUC no disponible para este clasificador.\n"
            log += "---\n"
        base_estimator = _get_estimator(clf, priors=p_est, **p_dict); log += f"✅ Clasificador base configurado: {clf}\n"; modelo_a_entrenar = None
        if use_bagging:
            log += "--- Activando Ensamble Bagging para el modelo final ---\n"
            base_estimator_for_bagging = _get_estimator(clf, priors=p_est, **p_dict, for_bagging=True)
            modelo_a_entrenar = BaggingClassifier(estimator=base_estimator_for_bagging, n_estimators=n_estimators, max_samples=float(max_samples), max_features=float(max_features), bootstrap=bootstrap, bootstrap_features=bootstrap_features, oob_score=oob_score, random_state=42, n_jobs=-1)
        else:
            log += "--- Entrenando modelo único final ---\n"; modelo_a_entrenar = base_estimator
        log += "⏳ Entrenando el modelo final sobre el set de entrenamiento completo...\n"; modelo_a_entrenar.fit(X_tr, y_tr); modelo_final_entrenado = modelo_a_entrenar; log += "✅ Modelo final entrenado.\n"; sbs_entrenado = None
        modelos_entrenados[nombre_modelo] = {'model': clone(modelo_final_entrenado), 'scaler': clone(scaler_entrenado), 'label_encoder': clone(label_encoder_entrenado), 'feature_indices': list(indices_columnas_seleccionadas), 'nombres_columnas': list(nombres_columnas_originales)}
        log += f"✅ Modelo guardado en el almacén con el nombre: '{nombre_modelo}'\n"
        lr_vs_error_plot = None
        if use_bagging and oob_score and hasattr(modelo_a_entrenar, 'oob_score_'): log += f"📊 OOB Score (del modelo final): {modelo_a_entrenar.oob_score_:.4f}\n"
        elif not use_bagging and clf == "Random Forest" and p_dict['rf_oob_score'] and hasattr(modelo_a_entrenar, 'oob_score_'): log += f"📊 OOB Score (del modelo final): {modelo_a_entrenar.oob_score_:.4f}\n"

        log += "--- Evaluación Final sobre el Test Set (Hold-out) ---\n"
        report_full_test, cm_plot_test, metrics_plot_test = _evaluar_modelo(modelo_final_entrenado, X_te, y_te, label_encoder_entrenado, "Test Set", usar_rechazo, umbral_rechazo)

        log += "--- Evaluación sobre el Train Set (para detectar Overfitting) ---\n"
        report_full_train, cm_plot_train, metrics_plot_train = _evaluar_modelo(modelo_final_entrenado, X_tr, y_tr, label_encoder_entrenado, "Train Set", usar_rechazo, umbral_rechazo)

        return log, lr_vs_error_plot, report_full_test, cm_plot_test, metrics_plot_test, report_full_train, cm_plot_train, metrics_plot_train
    except Exception as e:
        import traceback; traceback.print_exc()
        return f"❌ Error en pipeline: {e}", None, *error_return_values

def pipeline_grid_search(*args):
    global df_original, df_sin_outliers, scaler_entrenado, label_encoder_entrenado, modelo_final_entrenado, nombres_columnas_originales, indices_columnas_seleccionadas
    (dset, norm, fs_method_gs, k_gs, state, clf, use_cv, cv_f, val_s, score_gs, use_bagging_gs, n_est_g, max_samp_g, max_feat_g, use_p_gs, p_txt_gs, svm_strat_gs, svm_w_mode_gs, svm_w_txt_gs, knn_k_g, knn_m_g, gnb_s_g, lda_solv_g, qda_reg_g, dmc_t_g, svm_c_g, svm_k_g, svm_d_g, svm_g_g, dt_crit_g, dt_split_g, dt_md_g, dt_mss_g, dt_msl_g, dt_mf_g, dt_ccp_g, dt_cw_mode_gs, rf_n_est_g, rf_crit_g, rf_md_g, rf_mss_g, rf_msl_g, rf_mf_g, rf_bs_g, rf_oob_g, rf_msa_g, rf_ccp_g, rf_cw_mode_gs, mlp_h_g, mlp_a_g, mlp_sol_g, mlp_al_g, mlp_max_g, mlp_bs_g, mlp_lr_adam_g, mlp_b1_g, mlp_b2_g, mlp_eps_g, mlp_lr_sgd_g, mlp_mom_g, ptrbf_hf_g, ptrbf_gamma_g, ptrbf_type_g, ptrbf_epochs_g, ptrbf_lr_g, ptrbf_opt_g, ptrbf_wd_g, ptrbf_bs_g, xgb_booster_g, xgb_eval_metric_g, xgb_n_est_g, xgb_lr_g, xgb_md_g, xgb_ss_g, xgb_cs_g, xgb_rl_g) = args
    try:
        df = df_sin_outliers if dset=="Sin Outliers" and df_sin_outliers is not None else df_original
        if df is None: return "❌ Error: Carga un dataset.", None, None
        log = f"--- Pipeline de Optimización con Grid Search ---\n"
        Xf=df.drop('clase',axis=1); nombres_columnas_originales=Xf.columns.tolist(); y=df['clase']
        if fs_method_gs == "Importancia RF (de Pestaña 3)":
            if state is None: return "❌ Error: Calcula Importancia RF en la Pestaña 3 primero.", None, None
            top_k_features = state[:k_gs]; indices_columnas_seleccionadas = [nombres_columnas_originales.index(feat) for feat in top_k_features]; log += f"✅ Usando {k_gs} features de RF: {', '.join(top_k_features)}\n"
        elif fs_method_gs == "SBS (de Pestaña 2)":
            if sbs_entrenado is None: return "❌ Error: Ejecuta un entrenamiento en la Pestaña 2 (SBS) primero.", None, None
            if k_gs > len(sbs_entrenado.indices_): return f"❌ Error: Pides {k_gs} features, pero SBS solo seleccionó {len(sbs_entrenado.indices_)}.", None, None
            indices_columnas_seleccionadas = list(sbs_entrenado.indices_)[:k_gs]; selected_features_names = [nombres_columnas_originales[i] for i in indices_columnas_seleccionadas]; log += f"✅ Usando {k_gs} features de SBS: {', '.join(selected_features_names)}\n"
        s_tmp = StandardScaler() if norm=="Estandarización (Z-score)" else MinMaxScaler(); Xf_s=s_tmp.fit_transform(Xf); log+="✅ Datos normalizados.\n"
        X_sel_s = Xf_s[:, indices_columnas_seleccionadas]; le_tmp=LabelEncoder(); y_enc=le_tmp.fit_transform(y); num_class_val = len(le_tmp.classes_)
        priors, err = _procesar_priors(use_p_gs, p_txt_gs, le_tmp);
        if err: return err,None,None
        if priors: log+=f"✅ Priors fijos para el estimador base: {priors}\n"
        svm_w, err = _procesar_class_weights(svm_w_mode_gs, svm_w_txt_gs, le_tmp)
        if err: return err,None,None
        if svm_w: log+=f"✅ Ponderación SVM fija para el estimador base: {svm_w}\n"
        base_grids_list = []
        def parse_grid_str(s, type_func=None):
            res = []
            for item in s.split(','):
                item = item.strip()
                if item.lower() == 'none': res.append(None)
                elif item.lower() == 'true': res.append(True)
                elif item.lower() == 'false': res.append(False)
                else:
                    try:
                        if type_func: res.append(type_func(item))
                        else: res.append(item)
                    except (ValueError, TypeError): res.append(item)
            return res
        if clf=="K-Nearest Neighbors (KNN)": base_grids_list.append({'n_neighbors':parse_grid_str(knn_k_g, int),'metric':parse_grid_str(knn_m_g)})
        elif clf=="Gaussian Naive Bayes": base_grids_list.append({'var_smoothing':parse_grid_str(gnb_s_g, float)})
        elif clf=="Análisis Discriminante Lineal (LDA)": base_grids_list.append({'solver':parse_grid_str(lda_solv_g)})
        elif clf=="Análisis Discriminante Cuadrático (QDA)": base_grids_list.append({'reg_param':parse_grid_str(qda_reg_g, float)})
        elif clf=="Distancia Mínima al Centroide": base_grids_list.append({'tipo':parse_grid_str(dmc_t_g)})
        elif clf=="XGBoost": base_grids_list.append({'booster':parse_grid_str(xgb_booster_g),'eval_metric':parse_grid_str(xgb_eval_metric_g),'n_estimators':parse_grid_str(xgb_n_est_g, int),'learning_rate':parse_grid_str(xgb_lr_g, float),'max_depth':parse_grid_str(xgb_md_g, int),'subsample':parse_grid_str(xgb_ss_g, float),'colsample_bytree':parse_grid_str(xgb_cs_g, float),'reg_lambda':parse_grid_str(xgb_rl_g, float)})
        elif clf=="Red RBF (PyTorch)": base_grids_list.append({'hidden_features':parse_grid_str(ptrbf_hf_g, int),'gamma':parse_grid_str(ptrbf_gamma_g, float),'rbf_type':parse_grid_str(ptrbf_type_g),'epochs':parse_grid_str(ptrbf_epochs_g, int),'learning_rate':parse_grid_str(ptrbf_lr_g, float), 'optimizer':parse_grid_str(ptrbf_opt_g), 'weight_decay':parse_grid_str(ptrbf_wd_g, float), 'batch_size':parse_grid_str(ptrbf_bs_g, int)})
        elif clf=="Support Vector Machine (SVM)":
            pfx = 'estimator__' if svm_strat_gs in ['One-vs-All (OVA)', 'Error-Correcting Output Codes (ECOC)'] and not use_bagging_gs else ''
            ks=parse_grid_str(svm_k_g); cs=parse_grid_str(svm_c_g, float); gs=[s if isinstance(s, str) else float(s) for s in parse_grid_str(svm_g_g)]
            if any(k!='poly' for k in ks): base_grids_list.append({f'{pfx}kernel':[k for k in ks if k!='poly'],f'{pfx}C':cs,f'{pfx}gamma':gs})
            if 'poly' in ks: base_grids_list.append({f'{pfx}kernel':['poly'],f'{pfx}C':cs,f'{pfx}gamma':gs,f'{pfx}degree':parse_grid_str(svm_d_g, int)})
        elif clf=="Árbol de Decisión": base_grids_list.append({'criterion': parse_grid_str(dt_crit_g), 'splitter': parse_grid_str(dt_split_g), 'max_depth': parse_grid_str(dt_md_g, int), 'min_samples_split': parse_grid_str(dt_mss_g, int), 'min_samples_leaf': parse_grid_str(dt_msl_g, int), 'max_features': [s if isinstance(s, str) else float(s) for s in parse_grid_str(dt_mf_g)], 'ccp_alpha': parse_grid_str(dt_ccp_g, float), 'class_weight': ['balanced' if dt_cw_mode_gs == 'Automática (balanced)' else None]})
        elif clf=="Random Forest": base_grids_list.append({'n_estimators': parse_grid_str(rf_n_est_g, int), 'criterion': parse_grid_str(rf_crit_g), 'max_depth': parse_grid_str(rf_md_g, int), 'min_samples_split': parse_grid_str(rf_mss_g, int), 'min_samples_leaf': parse_grid_str(rf_msl_g, int), 'max_features': [s if isinstance(s, str) else float(s) for s in parse_grid_str(rf_mf_g)], 'bootstrap': parse_grid_str(rf_bs_g), 'oob_score': parse_grid_str(rf_oob_g), 'max_samples': parse_grid_str(rf_msa_g, float), 'ccp_alpha': parse_grid_str(rf_ccp_g, float), 'class_weight': ['balanced' if rf_cw_mode_gs == 'Automática (balanced)' else None]})
        elif clf=="Red Neuronal (MLP)":
            base_grid_common = {'hidden_layer_sizes': ast.literal_eval(mlp_h_g), 'activation': parse_grid_str(mlp_a_g),'alpha': parse_grid_str(mlp_al_g, float),'max_iter':parse_grid_str(mlp_max_g, int),'batch_size': [int(i) if i.isdigit() else i for i in parse_grid_str(mlp_bs_g)]}
            for solver in [s.strip().lower() for s in parse_grid_str(mlp_sol_g)]:
                solver_grid = {'solver': [solver]}
                if solver == 'adam': solver_grid.update({'learning_rate_init': parse_grid_str(mlp_lr_adam_g, float),'beta_1': parse_grid_str(mlp_b1_g, float),'beta_2': parse_grid_str(mlp_b2_g, float),'epsilon': parse_grid_str(mlp_eps_g, float)})
                elif solver == 'sgd': solver_grid.update({'learning_rate': parse_grid_str(mlp_lr_sgd_g),'learning_rate_init': parse_grid_str(mlp_lr_adam_g, float), 'momentum': parse_grid_str(mlp_mom_g, float)})
                base_grids_list.append({**base_grid_common, **solver_grid})
        final_grids = []
        if use_bagging_gs:
            log += "--- Optimizando Ensamble Bagging y su estimador base ---\n"; bagging_grid = {'n_estimators': parse_grid_str(n_est_g, int), 'max_samples': parse_grid_str(max_samp_g, float), 'max_features': parse_grid_str(max_feat_g, float)}
            for base_grid in base_grids_list:
                prefixed_base_grid = {f'estimator__{k}': v for k, v in base_grid.items()}; combined_grid = {**bagging_grid, **prefixed_base_grid}; final_grids.append(combined_grid)
            base_estimator_instance = _get_estimator(clf, for_bagging=True, num_class=num_class_val); main_estimator = BaggingClassifier(estimator=base_estimator_instance, random_state=42, bootstrap=True)
        else:
            log += "--- Optimizando Clasificador Único ---\n"; final_grids = base_grids_list
            est_base_p = {'priors':priors, 'svm_strategy':svm_strat_gs, 'svm_class_weight':svm_w, 'num_class': num_class_val}
            if clf == "Árbol de Decisión": est_base_p['dt_class_weight'] = 'balanced' if dt_cw_mode_gs == 'Automática (balanced)' else None
            elif clf == "Random Forest": est_base_p['rf_class_weight'] = 'balanced' if rf_cw_mode_gs == 'Automática (balanced)' else None
            main_estimator = _get_estimator(clf, **est_base_p)
        cv_strategy = StratifiedKFold(n_splits=cv_f, shuffle=True, random_state=42) if use_cv else None
        log += f"✅ Rejilla(s) a probar: {final_grids}\n"; score_map_s={'Accuracy':'accuracy', 'F1 (Weighted)':'f1_weighted'}
        gs = GridSearchCV(estimator=main_estimator, param_grid=final_grids, scoring=score_map_s[score_gs], cv=cv_strategy, n_jobs=-1, verbose=2).fit(X_sel_s, y_enc)
        modelo_final_entrenado = gs.best_estimator_
        best_p_str = f"Mejor Puntuación ({score_gs}): {gs.best_score_:.4f}\n\nMejores Hiperparámetros:\n{gs.best_params_}"
        res_df = pd.DataFrame(gs.cv_results_)[['params','mean_test_score','std_test_score','rank_test_score']].sort_values('rank_test_score')
        scaler_entrenado, label_encoder_entrenado = s_tmp, le_tmp; log += "\n✅ Grid Search completado y modelo global actualizado!"
        return log, best_p_str, res_df
    except Exception as e:
        import traceback; traceback.print_exc()
        return f"❌ Error en Grid Search: {e}", None, None



def pipeline_comite(dset, ts, modelos_seleccionados, regla_combinacion, weights_str, usar_rechazo, umbral_rechazo):
    global df_original, df_sin_outliers, scaler_entrenado, label_encoder_entrenado, modelo_final_entrenado, nombres_columnas_originales, indices_columnas_seleccionadas, modelos_entrenados
    error_return_values = "Fallido.", None, None, "Fallido.", None, None, None, None
    df = df_sin_outliers if dset == "Sin Outliers" and df_sin_outliers is not None else df_original
    if df is None: return "❌ Error: Carga un dataset.", *error_return_values
    if not modelos_seleccionados: return "❌ Error: Debes seleccionar al menos un modelo para el comité.", *error_return_values
    try:
        log = f"--- Iniciando Pipeline de Entrenamiento del Comité ---\n"
        log += f"Dataset: {dset}, Regla de Combinación: {regla_combinacion}\n"
        log += f"Modelos seleccionados: {', '.join(modelos_seleccionados)}\n"
        X = df.drop('clase', axis=1)
        y = df['clase']
        le = LabelEncoder()
        y_enc = le.fit_transform(y)
        X_tr_df, X_te_df, y_tr, y_te = train_test_split(X, y_enc, test_size=ts, random_state=42, stratify=y_enc)
        log += f"✅ Datos divididos: {len(X_tr_df)} train, {len(X_te_df)} test.\n"

        comite = _crear_comite_desde_nombres(modelos_seleccionados, regla_combinacion, weights_str if "Ponderado" in regla_combinacion else None)

        log += "⏳ Entrenando el comité...\n"
        comite.fit(X_tr_df, y_tr)
        log += "✅ Comité entrenado.\n"

        modelo_final_entrenado = comite
        label_encoder_entrenado = le
        nombres_columnas_originales = list(X.columns)
        scaler_entrenado, indices_columnas_seleccionadas = None, None # No aplican a un comité heterogéneo

        log += "--- Evaluación Final sobre el Test Set (Hold-out) ---\n"
        report_full_test, cm_plot_test, metrics_plot_test = _evaluar_modelo(comite, X_te_df, y_te, le, "Test Set", usar_rechazo, umbral_rechazo)

        log += "--- Evaluación sobre el Train Set (para detectar Overfitting) ---\n"
        report_full_train, cm_plot_train, metrics_plot_train = _evaluar_modelo(comite, X_tr_df, y_tr, le, "Train Set", usar_rechazo, umbral_rechazo)

        return log, report_full_test, cm_plot_test, metrics_plot_test, report_full_train, cm_plot_train, metrics_plot_train, comite
    except Exception as e:
        import traceback; traceback.print_exc()
        return f"❌ Error en pipeline del comité: {e}", *error_return_values

def pipeline_greedy_search_comite(dset, ts, cv_folds, score_metric, regla_combinacion):
    global df_original, df_sin_outliers, modelos_entrenados

    # 1. Verificaciones iniciales
    log = "--- Iniciando Búsqueda Greedy de Comité ---\n"
    if not modelos_entrenados or len(modelos_entrenados) < 2:
        return "❌ Error: Se necesitan al menos 2 modelos entrenados para iniciar la búsqueda.", "", 0.0, None

    df = df_sin_outliers if dset == "Sin Outliers" and df_sin_outliers is not None else df_original
    if df is None:
        return "❌ Error: Carga un dataset primero.", "", 0.0, None

    # 2. Preparación de datos
    X = df.drop('clase', axis=1)
    y = df['clase']
    le = LabelEncoder()
    y_enc = le.fit_transform(y)
    X_tr, _, y_tr, _ = train_test_split(X, y_enc, test_size=ts, random_state=42, stratify=y_enc)
    kfold = StratifiedKFold(n_splits=cv_folds, shuffle=True, random_state=42)
    scoring_map = {
        "Accuracy": "accuracy",
        "F1-Score (Weighted)": "f1_weighted",
        "MCC": "matthews_corrcoef",
        "Recall (Weighted)": "recall_weighted",
        "ROC AUC (Weighted)": "roc_auc_ovr_weighted"
    }
    scorer = scoring_map[score_metric]

    log += f"Dataset: {dset}, Métrica de evaluación: {score_metric} ({cv_folds} folds CV)\n"
    log += f"Regla de combinación: {regla_combinacion}\n"

    # 3. Encontrar el mejor modelo individual
    log += "\n--- Paso 1: Buscando el mejor modelo individual ---\n"
    best_single_score = -1
    best_single_model_name = None

    available_models = list(modelos_entrenados.keys())

    for model_name in available_models:
        try:
            comite_un_miembro = _crear_comite_desde_nombres([model_name], regla_combinacion)
            scores = cross_val_score(comite_un_miembro, X_tr, y_tr, cv=kfold, scoring=scorer, n_jobs=-1)
            mean_score = np.mean(scores)
            log += f"  - Evaluando '{model_name}': {score_metric} = {mean_score:.4f}\n"
            if mean_score > best_single_score:
                best_single_score = mean_score
                best_single_model_name = model_name
        except Exception as e:
            log += f"  - ❌ ERROR al evaluar '{model_name}': {e}\n"
            continue

    if best_single_model_name is None:
        return "❌ Error: No se pudo evaluar ningún modelo.", "", 0.0, None

    best_committee_names = [best_single_model_name]
    best_committee_score = best_single_score
    remaining_models = [m for m in available_models if m != best_single_model_name]

    log += f"\n✅ Mejor modelo individual: '{best_single_model_name}' con un score de {best_committee_score:.4f}\n"

    # 4. Bucle Greedy
    iteration = 1
    while len(remaining_models) > 0:
        iteration += 1
        log += f"\n--- Paso {iteration}: Buscando el mejor modelo para añadir al comité actual ({len(best_committee_names)} miembros) ---\n"

        best_improvement_score = best_committee_score
        best_model_to_add = None

        for model_to_add in remaining_models:
            candidate_committee_names = best_committee_names + [model_to_add]

            try:
                candidate_comite = _crear_comite_desde_nombres(candidate_committee_names, regla_combinacion)
                scores = cross_val_score(candidate_comite, X_tr, y_tr, cv=kfold, scoring=scorer, n_jobs=-1)
                mean_score = np.mean(scores)
                log += f"  - Probando añadir '{model_to_add}': Score = {mean_score:.4f}\n"

                if mean_score > best_improvement_score:
                    best_improvement_score = mean_score
                    best_model_to_add = model_to_add
            except Exception as e:
                log += f"  - ❌ ERROR al probar añadir '{model_to_add}': {e}\n"
                continue

        if best_model_to_add:
            best_committee_score = best_improvement_score
            best_committee_names.append(best_model_to_add)
            remaining_models.remove(best_model_to_add)
            log += f"✅ Mejora encontrada! Añadiendo '{best_model_to_add}'.\n"
            log += f"   Nuevo comité: {best_committee_names}\n"
            log += f"   Nuevo mejor score: {best_committee_score:.4f}\n"
        else:
            log += "\n⏹️ No se encontraron más mejoras. Búsqueda finalizada.\n"
            break

    # 5. Entrenar y devolver el mejor comité encontrado
    log += "\n--- Resultado Final ---\n"
    log += f"Mejor comité encontrado: {best_committee_names}\n"
    log += f"Mejor score (CV en set de entrenamiento): {best_committee_score:.4f}\n"
    log += "Entrenando el comité final en todo el set de entrenamiento..."

    final_committee_model = _crear_comite_desde_nombres(best_committee_names, regla_combinacion)
    final_committee_model.fit(X_tr, y_tr)

    log += "\n✅ Comité final entrenado y listo para ser guardado."

    best_committee_str = f"**Mejor Comité ({len(best_committee_names)} miembros):**\n" + "\n".join([f"- {name}" for name in best_committee_names])
    best_committee_str += f"\n\n**Mejor Score ({score_metric} en CV):** {best_committee_score:.4f}"

    return log, best_committee_str, final_committee_model

def guardar_comite(nombre_comite, comite_state):
    global modelos_entrenados
    if not nombre_comite.strip():
        return "❌ Error: Proporciona un nombre para guardar el comité.", gr.update(choices=list(modelos_entrenados.keys()))
    if nombre_comite in modelos_entrenados:
        return f"❌ Error: Ya existe un modelo con el nombre '{nombre_comite}'.", gr.update(choices=list(modelos_entrenados.keys()))
    if comite_state is None:
        return "❌ Error: No hay un comité en memoria para guardar. Ejecuta el entrenamiento o la búsqueda primero.", gr.update(choices=list(modelos_entrenados.keys()))

    modelos_entrenados[nombre_comite] = {
        'model': clone(comite_state),
        'scaler': None,
        'label_encoder': clone(comite_state.le_),
        'feature_indices': None,
        'nombres_columnas': None
    }

    updated_choices = list(modelos_entrenados.keys())
    return f"✅ Comité '{nombre_comite}' guardado.", gr.update(choices=updated_choices)

def pipeline_anova_test(dset, modelos_a_comparar, metrica, folds, alfa):
    global df_original, df_sin_outliers, modelos_entrenados

    log = "--- Iniciando Comparación Estadística de Modelos ---\n"
    if len(modelos_a_comparar) < 2:
        return "❌ Error: Debes seleccionar al menos 2 modelos para comparar.", None, None

    df = df_sin_outliers if dset == "Sin Outliers" and df_sin_outliers is not None else df_original
    if df is None:
        return "❌ Error: Carga un dataset primero.", None, None

    # Preparación de datos
    X = df.drop('clase', axis=1)
    y = df['clase']
    le = LabelEncoder()
    y_enc = le.fit_transform(y)
    kfold = StratifiedKFold(n_splits=folds, shuffle=True, random_state=42)
    scoring_map = {
        "Accuracy": "accuracy",
        "F1-Score (Weighted)": "f1_weighted",
        "MCC": "matthews_corrcoef",
        "Recall (Weighted)": "recall_weighted",
        "ROC AUC (Weighted)": "roc_auc_ovr_weighted"
    }
    scorer = scoring_map[metrica]

    log += f"Dataset: {dset}, Métrica: {metrica}, Folds: {folds}, Alfa: {alfa}\n"

    # Recopilar puntuaciones de CV para cada modelo
    all_scores = []
    model_names_for_test = []
    log += "\n--- Ejecutando Validación Cruzada para cada modelo ---\n"
    for name in modelos_a_comparar:
        log += f"  - Evaluando '{name}'...\n"
        model_info = modelos_entrenados[name]

        # Reconstruir el pipeline para el modelo
        if model_info.get('scaler') is not None and model_info.get('feature_indices') is not None:
             pipe = Pipeline([
                ('scaler', clone(model_info['scaler'])),
                ('selector', ColumnSelector(indices=model_info['feature_indices'])),
                ('classifier', clone(model_info['model']))
            ])
        else: # Es un comité o un modelo sin preproceso guardado explícitamente
            pipe = clone(model_info['model'])

        try:
            scores = cross_val_score(pipe, X, y_enc, cv=kfold, scoring=scorer, n_jobs=-1)
            all_scores.append(scores)
            model_names_for_test.extend([name] * len(scores))
            log += f"    - Scores: {[f'{s:.4f}' for s in scores]}\n"
            log += f"    - Media: {np.mean(scores):.4f} ± {np.std(scores):.4f}\n"
        except Exception as e:
            log += f"    - ❌ ERROR: No se pudo evaluar '{name}' con la métrica '{metrica}'. Se omitirá del test.\n"
            log += f"      Motivo: {e}\n"
            continue

    if len(all_scores) < 2:
        log += "\n❌ Error: Menos de dos modelos pudieron ser evaluados con éxito. No se puede realizar la comparación."
        return log, None, None

    # Test de ANOVA
    log += "\n--- Realizando Test de ANOVA ---\n"
    f_statistic, p_value = f_oneway(*all_scores)
    log += f"Estadístico F: {f_statistic:.4f}\n"
    log += f"P-valor: {p_value:.4f}\n"

    if p_value < alfa:
        log += f"✅ Conclusión ANOVA (p < {alfa}): Se rechaza la hipótesis nula. Hay una diferencia estadísticamente significativa entre el rendimiento de al menos dos modelos.\n"
        log += "\n--- Realizando Test Post-Hoc (Tukey HSD) ---\n"

        # Preparar datos para Tukey
        flat_scores = np.concatenate(all_scores)
        tukey_results = pairwise_tukeyhsd(endog=flat_scores, groups=model_names_for_test, alpha=alfa)

        # Crear DataFrame de resultados y figura
        results_df = pd.DataFrame(data=tukey_results._results_table.data[1:], columns=tukey_results._results_table.data[0])
        fig = tukey_results.plot_simultaneous()
        fig.set_size_inches(10, len(modelos_a_comparar) * 1.5)
        plt.title(f"Comparación de Modelos con Test de Tukey HSD (alfa={alfa})")
        plt.tight_layout()

        log += str(tukey_results)
        return log, results_df, fig
    else:
        log += f"ℹ️ Conclusión ANOVA (p >= {alfa}): No se puede rechazar la hipótesis nula. No hay evidencia de una diferencia estadísticamente significativa entre los modelos."
        return log, None, None

def actualizar_lista_modelos():
    return gr.update(choices=list(modelos_entrenados.keys()))

def eliminar_modelos(modelos_a_eliminar):
    global modelos_entrenados
    if not modelos_a_eliminar:
        return "No se seleccionó ningún modelo para eliminar.", gr.update(), gr.update(), gr.update()

    count = 0
    for nombre in modelos_a_eliminar:
        if nombre in modelos_entrenados:
            del modelos_entrenados[nombre]
            count += 1

    msg = f"✅ Se eliminaron {count} modelos con éxito."
    updated_choices = list(modelos_entrenados.keys())

    return (
        msg,
        gr.update(choices=updated_choices, value=[]),
        gr.update(choices=updated_choices),
        gr.update(choices=updated_choices)
    )



# --- INTERFAZ GRÁFICA CON GRADIO ---
with gr.Blocks(theme=gr.themes.Soft(), css=".gr-button {font-weight: bold !important}") as demo:
    gr.Markdown("# 🤖 Plataforma Interactiva de Entrenamiento y Clasificación de Figuras")
    CLASIFICADORES_CON_PRIORS = ["Gaussian Naive Bayes", "Análisis Discriminante Lineal (LDA)", "Análisis Discriminante Cuadrático (QDA)"]
    CLASIFICADORES_UI_ORDER = ["XGBoost", "Random Forest", "Support Vector Machine (SVM)", "Árbol de Decisión", "K-Nearest Neighbors (KNN)", "Red Neuronal (MLP)", "Red RBF (PyTorch)", "Gaussian Naive Bayes", "Análisis Discriminante Lineal (LDA)", "Análisis Discriminante Cuadrático (QDA)", "Distancia Mínima al Centroide"]
    METRICAS_EVALUACION = ["Accuracy", "F1-Score (Weighted)", "MCC", "Recall (Weighted)", "ROC AUC (Weighted)"]

    def crear_bloque_clasificador():
        with gr.Column() as container:
            clf_choice = gr.Dropdown(CLASIFICADORES_UI_ORDER, label="Clasificador", value="XGBoost")
            with gr.Column(visible=True) as xgb_p:
                xgb_booster = gr.Dropdown(['gbtree', 'gblinear', 'dart'], value='gbtree', label="Booster")
                xgb_eval_metric = gr.Dropdown(['mlogloss', 'merror', 'auc'], value='mlogloss', label="Métrica de Evaluación (eval_metric)")
                xgb_n_estimators = gr.Slider(10, 500, value=100, step=10, label="Nº Estimadores (n_estimators)")
                xgb_learning_rate = gr.Slider(0.01, 0.3, value=0.1, step=0.01, label="Tasa de Aprendizaje (learning_rate)")
                xgb_max_depth = gr.Slider(2, 10, value=3, step=1, label="Profundidad Máxima (max_depth)")
                xgb_subsample = gr.Slider(0.5, 1.0, value=1.0, step=0.05, label="Subsample")
                xgb_colsample_bytree = gr.Slider(0.5, 1.0, value=1.0, step=0.05, label="Colsample by Tree")
                xgb_reg_lambda = gr.Slider(0, 5, value=1, step=0.1, label="L2 Regularization (lambda)")
            with gr.Column(visible=False) as rf_p:
                rf_n_estimators = gr.Slider(10, 500, value=100, step=10, label="Nº de Árboles (n_estimators)")
                rf_criterion = gr.Dropdown(['gini', 'entropy', 'log_loss'], value='gini', label="Criterio (criterion)")
                rf_max_depth = gr.Slider(0, 50, value=0, step=1, label="Profundidad Máxima (0 para ilimitada)")
                rf_min_samples_split = gr.Slider(2, 20, value=2, step=1, label="Muestras Mín. para Dividir")
                rf_min_samples_leaf = gr.Slider(1, 20, value=1, step=1, label="Muestras Mín. por Hoja")
                with gr.Row():
                    rf_max_features_radio = gr.Radio(['Ninguno', 'sqrt', 'log2', 'Valor Numérico'], value='sqrt', label="Máx. de Características (max_features)")
                    rf_max_features_val = gr.Textbox(placeholder="e.g., 0.5 o 5", visible=False, scale=0)
                rf_bootstrap = gr.Checkbox(value=True, label="Bootstrap")
                rf_oob_score = gr.Checkbox(value=False, label="Usar Out-of-Bag Score", interactive=True)
                rf_max_samples = gr.Textbox(placeholder="None, 0.5, 100", label="Máx. de Muestras por Árbol (max_samples)", info="Fracción (0-1), entero, o 'None' si bootstrap=True")
                rf_ccp_alpha = gr.Number(value=0.0, label="Poda de Complejidad (ccp_alpha)")
                rf_w_m = gr.Radio(["Ninguna", "Automática (balanced)", "Personalizada"], value="Ninguna", label="Ponderación de Clases")
                rf_w_t = gr.Textbox(placeholder='{"Clase0": 1, "Clase1": 5}', visible=False)
            with gr.Column(visible=False) as svm_p:
                svm_st=gr.Dropdown(["One-vs-One (OVO)","One-vs-All (OVA)","ECOC"],value="One-vs-One (OVO)",label="Estrategia")
                svm_c=gr.Number(value=1.0,label="C")
                svm_k=gr.Dropdown(["rbf","linear","poly","sigmoid"],value="rbf",label="Kernel")
                svm_d=gr.Slider(2,10,value=3,step=1,label="Grado (poly)",visible=False)
                svm_g=gr.Dropdown(["scale","auto"],value="scale",label="Gamma",allow_custom_value=True)
                svm_w_m=gr.Radio(["Ninguna","Automática (balanced)","Personalizada"],value="Ninguna",label="Ponderación")
                svm_w_t=gr.Textbox(placeholder='{"Clase0": 1, "Clase1": 5}',visible=False)
                svm_sim_p=gr.Checkbox(label="Simular Priors (Sobremuestreo)",value=False)
                with gr.Column(visible=False) as svm_p_sliders:
                    svm_prior_sliders=[gr.Slider(0,10,value=1,step=0.5,label=f"Peso Clase {i}") for i in range(5)]
            with gr.Column(visible=False) as dt_p:
                dt_criterion = gr.Dropdown(['gini', 'entropy', 'log_loss'], value='gini', label="Criterio (criterion)")
                dt_splitter = gr.Dropdown(['best', 'random'], value='best', label="Estrategia de División (splitter)")
                dt_max_depth = gr.Slider(0, 50, value=0, step=1, label="Profundidad Máxima (0 para ilimitada)")
                dt_min_samples_split = gr.Slider(2, 20, value=2, step=1, label="Muestras Mín. para Dividir")
                dt_min_samples_leaf = gr.Slider(1, 20, value=1, step=1, label="Muestras Mín. por Hoja")
                with gr.Row():
                    dt_max_features_radio = gr.Radio(['Ninguno', 'sqrt', 'log2', 'Valor Numérico'], value='Ninguno', label="Máx. de Características (max_features)")
                    dt_max_features_val = gr.Textbox(placeholder="e.g., 0.5 o 5", visible=False, scale=0)
                dt_max_leaf_nodes = gr.Slider(0, 100, value=0, step=5, label="Nodos Hoja Máximos (0 para ilimitado)")
                dt_min_weight_fraction_leaf = gr.Slider(0.0, 0.5, value=0.0, step=0.01, label="Fracción Mín. de Peso por Hoja")
                dt_ccp_alpha = gr.Number(value=0.0, label="Poda de Complejidad (ccp_alpha)")
                dt_w_m = gr.Radio(["Ninguna", "Automática (balanced)", "Personalizada"], value="Ninguna", label="Ponderación de Clases")
                dt_w_t = gr.Textbox(placeholder='{"Clase0": 1, "Clase1": 5}', visible=False)
            with gr.Column(visible=False) as knn_p:
                knn_n=gr.Slider(1,15,value=5,step=1,label="Vecinos (k)")
                knn_m=gr.Dropdown(["euclidean","manhattan","minkowski"],value="minkowski",label="Métrica")
            with gr.Column(visible=False) as mlp_p:
                mlp_h=gr.Textbox(value="100,50",label="Capas Ocultas")
                mlp_act=gr.Dropdown(['relu','identity','logistic','tanh'],value='relu',label="Activación")
                mlp_solv=gr.Dropdown(['adam','sgd','lbfgs'],value='adam',label="Solver")
                mlp_a=gr.Number(value=1e-4,label="Alpha (L2)")
                mlp_max=gr.Slider(50,1000,value=200,step=50,label="Max Iters")
                mlp_tol=gr.Number(value=1e-4,label="Tolerancia")
                with gr.Column(visible=True) as mlp_adam:
                    mlp_lr_a=gr.Number(value=1e-3,label="Tasa Aprendizaje Init")
                    mlp_b1=gr.Slider(0.8,.999,value=0.9,label="Beta 1")
                    mlp_b2=gr.Slider(0.9,.9999,value=0.999,label="Beta 2")
                    mlp_eps=gr.Number(value=1e-8,label="Epsilon")
                with gr.Column(visible=False) as mlp_sgd:
                    mlp_lr_s=gr.Dropdown(['constant','invscaling','adaptive'],value='constant',label="Esquema Tasa")
                    mlp_mom=gr.Slider(0,1,value=0.9,label="Momentum")
                    mlp_nest=gr.Checkbox(value=True,label="Nesterov")
                    mlp_pt=gr.Number(value=0.5,label="Power_t")
                    mlp_sh=gr.Checkbox(value=True,label="Shuffle")
                mlp_bs=gr.Textbox(value="auto",label="Batch Size")
            with gr.Column(visible=False) as ptrbf_p:
                gr.Markdown("#### Parámetros Red RBF (PyTorch)")
                ptrbf_hf=gr.Slider(5,100,value=20,step=1,label="Nº Centros")
                ptrbf_gamma=gr.Number(value=1.0,label="Gamma")
                ptrbf_rbf_type=gr.Dropdown(['gaussian','inverse','multiquadric'],value='gaussian',label="Tipo RBF")
                ptrbf_init_method=gr.Dropdown(['kmeans','random'],value='kmeans',label="Inicialización Centros")
                ptrbf_train_centers=gr.Checkbox(value=True,label="Entrenar Centros")
                with gr.Row():
                    ptrbf_optimizer=gr.Dropdown(['Adam','SGD'],value='Adam',label="Optimizador")
                    ptrbf_learning_rate=gr.Number(value=0.01,label="Tasa Aprendizaje")
                with gr.Row():
                    ptrbf_epochs=gr.Slider(10,500,value=100,step=10,label="Épocas")
                    ptrbf_batch_size=gr.Number(value=32,label="Batch Size (-1 para full-batch)", precision=0)
                ptrbf_weight_decay=gr.Number(value=0,label="Weight Decay (L2)")
                with gr.Column(visible=False) as ptrbf_sgd_extra:
                    ptrbf_momentum=gr.Slider(0.0, 0.99, value=0.9, label="Momentum (solo para SGD)")
                ptrbf_verbose=gr.Checkbox(value=True,label="Verbose (consola)")
            with gr.Column(visible=False) as gnb_p:
                gnb_vs=gr.Number(value=1e-9,label="Var Smoothing")
            with gr.Column(visible=False) as lda_p:
                lda_s=gr.Dropdown(["svd","lsqr","eigen"],value="svd",label="Solver")
            with gr.Column(visible=False) as qda_p:
                qda_rp=gr.Slider(0,1,value=0.0,step=0.01,label="Reg. Param")
            with gr.Column(visible=False) as dmc_p:
                dmc_t=gr.Dropdown(["Euclidiana","Manhattan","Mahalanobis"],value="Euclidiana",label="Distancia")
            with gr.Column(visible=False) as priors_p:
                use_p=gr.Checkbox(value=False,label="Usar priors")
                p_txt=gr.Textbox(value="0.1,0.6,0.3",visible=False)

            containers = [xgb_p, rf_p, svm_p, dt_p, knn_p, mlp_p, ptrbf_p, gnb_p, lda_p, qda_p, dmc_p]
            xgb_i = [xgb_booster, xgb_eval_metric, xgb_n_estimators, xgb_learning_rate, xgb_max_depth, xgb_subsample, xgb_colsample_bytree, xgb_reg_lambda]
            svm_i = [svm_c, svm_k, svm_d, svm_g, svm_st, svm_w_m, svm_w_t, use_p, p_txt, svm_sim_p] + svm_prior_sliders
            dt_i = [dt_criterion, dt_splitter, dt_max_depth, dt_min_samples_split, dt_min_samples_leaf, dt_max_features_radio, dt_max_features_val, dt_max_leaf_nodes, dt_min_weight_fraction_leaf, dt_w_m, dt_w_t, dt_ccp_alpha]
            rf_i = [rf_n_estimators, rf_criterion, rf_max_depth, rf_min_samples_split, rf_min_samples_leaf, rf_max_features_radio, rf_max_features_val, rf_bootstrap, rf_oob_score, rf_w_m, rf_w_t, rf_max_samples, rf_ccp_alpha]
            knn_i = [knn_n, knn_m]
            mlp_i = [mlp_h, mlp_act, mlp_solv, mlp_a, mlp_max, mlp_tol, mlp_lr_a, mlp_b1, mlp_b2, mlp_eps, mlp_lr_s, mlp_bs, mlp_mom, mlp_nest, mlp_pt, mlp_sh]
            ptrbf_i = [ptrbf_hf, ptrbf_gamma, ptrbf_rbf_type, ptrbf_init_method, ptrbf_train_centers, ptrbf_epochs, ptrbf_learning_rate, ptrbf_optimizer, ptrbf_weight_decay, ptrbf_batch_size, ptrbf_momentum, ptrbf_verbose]
            all_i = knn_i + [gnb_vs, dmc_t, lda_s, qda_rp] + svm_i + dt_i + rf_i + mlp_i + ptrbf_i + xgb_i

            def toggle_vis(name):
                vis = {n: gr.update(visible=name == n) for n in CLASIFICADORES_UI_ORDER}
                vis_p = gr.update(visible=name in CLASIFICADORES_CON_PRIORS)
                return (vis.get("XGBoost"), vis.get("Random Forest"), vis.get("Support Vector Machine (SVM)"), vis.get("Árbol de Decisión"),
                       vis.get("K-Nearest Neighbors (KNN)"), vis.get("Red Neuronal (MLP)"), vis.get("Red RBF (PyTorch)"), vis.get("Gaussian Naive Bayes"),
                       vis.get("Análisis Discriminante Lineal (LDA)"), vis.get("Análisis Discriminante Cuadrático (QDA)"), vis.get("Distancia Mínima al Centroide"), vis_p)

            clf_choice.change(toggle_vis, clf_choice, containers + [priors_p])
            svm_k.change(lambda k:gr.update(visible=k=='poly'),svm_k,svm_d); svm_w_m.change(lambda m:gr.update(visible=m=='Personalizada'),svm_w_m,svm_w_t); svm_sim_p.change(lambda x:gr.update(visible=x),svm_sim_p,svm_p_sliders); use_p.change(lambda x:gr.update(visible=x),use_p,p_txt)
            dt_max_features_radio.change(lambda x: gr.update(visible=x=='Valor Numérico'), dt_max_features_radio, dt_max_features_val); dt_w_m.change(lambda m: gr.update(visible=m=='Personalizada'), dt_w_m, dt_w_t)
            rf_max_features_radio.change(lambda x: gr.update(visible=x=='Valor Numérico'), rf_max_features_radio, rf_max_features_val); rf_w_m.change(lambda m: gr.update(visible=m=='Personalizada'), rf_w_m, rf_w_t); rf_bootstrap.change(lambda b: gr.update(interactive=b), rf_bootstrap, rf_oob_score)
            mlp_solv.change(lambda s:(gr.update(visible=s=='adam'),gr.update(visible=s=='sgd')),mlp_solv,[mlp_adam,mlp_sgd])
            ptrbf_optimizer.change(lambda opt: gr.update(visible=opt.lower() == 'sgd'), ptrbf_optimizer, ptrbf_sgd_extra)

        return container, clf_choice, all_i

    with gr.Tabs() as tabs:
        with gr.TabItem("1. Preprocesamiento"):
            with gr.Row():
                with gr.Column(scale=1):
                    fin = gr.File(label="Cargar CSV", type="filepath", file_types=[".csv"])
                    t_sld=gr.Slider(0.5,4.0,value=3.0,step=0.1,label="Umbral IQR")
                    iqr_btn=gr.Button("Aplicar IQR")
                    dset_sel=gr.Radio(["Original","Sin Outliers"],value="Original",label="Descargar")
                    save_btn=gr.Button("Descargar CSV")
                    fout=gr.File(label="CSV listo",interactive=False)
                with gr.Column(scale=2):
                    load_stat=gr.Textbox(label="Estado Carga",lines=10, interactive=False)
                    iqr_stat=gr.Textbox(label="Estado IQR",lines=10, interactive=False)
        with gr.TabItem("2. Entrenamiento (SBS)"):
            with gr.Row():
                with gr.Column(scale=1):
                    gr.Markdown("#### 1. Configuración General")
                    dset_sbs=gr.Radio(["Original","Sin Outliers"],value="Sin Outliers", label="Usar Dataset")
                    norm_sbs=gr.Dropdown(["Estandarización (Z-score)","Normalización (0 a 1)"],value="Estandarización (Z-score)", label="Normalización")
                    ts_sbs=gr.Slider(0.1,0.5,value=0.3,step=0.05,label="Tamaño Test Set (Hold-out)")
                    with gr.Accordion("Configuración de Validación", open=True):
                        use_cv_sbs = gr.Checkbox(label="Activar Cross-Validation (en set de entrenamiento)", value=True)
                        cv_folds_sbs = gr.Slider(2, 10, value=5, step=1, label="Folds (Pliegues) para CV", visible=True)
                        use_cv_sbs.change(lambda x: gr.update(visible=x), use_cv_sbs, cv_folds_sbs)
                    with gr.Accordion("Opción de Rechazo", open=True):
                        usar_rechazo_sbs = gr.Checkbox(label="Activar opción de rechazo", value=False)
                        umbral_rechazo_sbs = gr.Slider(0.5, 1.0, value=0.9, step=0.01, label="Umbral de Confianza para Rechazo", visible=False)
                        usar_rechazo_sbs.change(lambda x: gr.update(visible=x), usar_rechazo_sbs, umbral_rechazo_sbs)
                    gr.Markdown("#### 2. Configuración de SBS")
                    m_sbs=gr.Dropdown(["Accuracy","F1-Score (Weighted)"],value="F1-Score (Weighted)", label="Métrica SBS")
                    k_sbs=gr.Slider(2,7,value=4,step=1,label="Nº Final de Features")
                    gr.Markdown("#### 3. Configurar Clasificador Final")
                    use_bagging_sbs = gr.Checkbox(label="Activar Bagging para el clasificador", value=False)
                    with gr.Accordion("Hiperparámetros de Bagging", open=False, visible=False) as bagging_params_sbs:
                        n_est_sbs = gr.Slider(1, 200, value=50, step=1, label="Nº Estimadores (n_estimators)")
                        max_samp_sbs = gr.Slider(0.1, 1.0, value=1.0, step=0.05, label="Max Muestras (max_samples)")
                        max_feat_sbs = gr.Slider(0.1, 1.0, value=1.0, step=0.05, label="Max Features (max_features)")
                        bs_sbs = gr.Checkbox(value=True, label="Bootstrap Muestras (bootstrap)")
                        bsf_sbs = gr.Checkbox(value=False, label="Bootstrap Features (bootstrap_features)")
                        oob_sbs = gr.Checkbox(value=False, label="Evaluar OOB Score (oob_score)")
                    blk_sbs,clf_sbs,i_sbs = crear_bloque_clasificador()
                    nombre_modelo_sbs = gr.Textbox(label="Nombre para guardar este modelo", placeholder="Ej: SBS_KNN_4feat")
                    train_sbs_btn=gr.Button("🚀 Entrenar y Guardar Modelo",variant="primary")
                with gr.Column(scale=2):
                    gr.Markdown("#### Resultados");
                    log_sbs=gr.Textbox(label="Log de Entrenamiento y Validación",lines=15, interactive=False)
                    with gr.Row():
                        plot_sbs=gr.Plot(label="Rendimiento SBS", scale=1)
                        lr_plot_sbs = gr.Plot(label="Tasa de Aprendizaje vs. Error (XGBoost)", scale=1, visible=False)
                    with gr.Tabs():
                        with gr.TabItem("Resultados en Test Set"):
                            with gr.Row():
                                rep_sbs_test=gr.Textbox(label="Informe de Clasificación y Métricas (Test Set)",lines=22, scale=1, interactive=False)
                                cm_sbs_test=gr.Plot(label="Matriz Confusión (Test Set)", scale=1)
                            metrics_plot_sbs_test = gr.Plot(label="Resumen Visual de Métricas (Test Set)")
                        with gr.TabItem("Resultados en Train Set"):
                            with gr.Row():
                                rep_sbs_train=gr.Textbox(label="Informe de Clasificación y Métricas (Train Set)",lines=22, scale=1, interactive=False)
                                cm_sbs_train=gr.Plot(label="Matriz Confusión (Train Set)", scale=1)
                            metrics_plot_sbs_train = gr.Plot(label="Resumen Visual de Métricas (Train Set)")
        with gr.TabItem("3. Entrenamiento (RF)"):
            with gr.Row():
                with gr.Column(scale=1):
                    gr.Markdown("#### 1. Calcular Importancia de Features")
                    dset_rf_imp=gr.Radio(["Original","Sin Outliers"],value="Sin Outliers", label="Usar Dataset")
                    imp_btn=gr.Button("Calcular Importancia")
                    imp_state=gr.State()
                    gr.Markdown("#### 2. Configurar Entrenamiento")
                    k_rf=gr.Slider(2,7,value=4,step=1,label="Nº de Features a Usar")
                    norm_rf=gr.Dropdown(["Estandarización (Z-score)","Normalización (0 a 1)"],value="Estandarización (Z-score)", label="Normalización")
                    ts_rf=gr.Slider(0.1,0.5,value=0.3,step=0.05,label="Tamaño Test Set (Hold-out)")
                    with gr.Accordion("Configuración de Validación", open=True):
                        use_cv_rf = gr.Checkbox(label="Activar Cross-Validation (en set de entrenamiento)", value=True)
                        cv_folds_rf = gr.Slider(2, 10, value=5, step=1, label="Folds (Pliegues) para CV", visible=True)
                        use_cv_rf.change(lambda x: gr.update(visible=x), use_cv_rf, cv_folds_rf)
                    with gr.Accordion("Opción de Rechazo", open=True):
                        usar_rechazo_rf = gr.Checkbox(label="Activar opción de rechazo", value=False)
                        umbral_rechazo_rf = gr.Slider(0.5, 1.0, value=0.9, step=0.01, label="Umbral de Confianza para Rechazo", visible=False)
                        usar_rechazo_rf.change(lambda x: gr.update(visible=x), usar_rechazo_rf, umbral_rechazo_rf)
                    gr.Markdown("#### 3. Configurar Clasificador Final")
                    use_bagging_rf = gr.Checkbox(label="Activar Bagging para el clasificador", value=False)
                    with gr.Accordion("Hiperparámetros de Bagging", open=False, visible=False) as bagging_params_rf:
                        n_est_rf = gr.Slider(1, 200, value=50, step=1, label="Nº Estimadores (n_estimators)")
                        max_samp_rf = gr.Slider(0.1, 1.0, value=1.0, step=0.05, label="Max Muestras (max_samples)")
                        max_feat_rf = gr.Slider(0.1, 1.0, value=1.0, step=0.05, label="Max Features (max_features)")
                        bs_rf = gr.Checkbox(value=True, label="Bootstrap Muestras (bootstrap)")
                        bsf_rf = gr.Checkbox(value=False, label="Bootstrap Features (bootstrap_features)")
                        oob_rf = gr.Checkbox(value=False, label="Evaluar OOB Score (oob_score)")
                    blk_rf,clf_rf,i_rf=crear_bloque_clasificador();
                    nombre_modelo_rf = gr.Textbox(label="Nombre para guardar este modelo", placeholder="Ej: RF_XGB_6feat")
                    train_rf_btn=gr.Button("🚀 Entrenar y Guardar Modelo",variant="primary")
                with gr.Column(scale=2):
                    gr.Markdown("#### Resultados");
                    imp_stat=gr.Textbox(label="Estado Cálculo",lines=2, interactive=False);
                    imp_plot=gr.Plot(label="Importancia")
                    log_rf=gr.Textbox(label="Log de Entrenamiento y Validación",lines=15, interactive=False)
                    lr_plot_rf = gr.Plot(label="Tasa de Aprendizaje vs. Error (XGBoost)", visible=False)
                    with gr.Tabs():
                        with gr.TabItem("Resultados en Test Set"):
                            with gr.Row():
                                rep_rf_test=gr.Textbox(label="Informe de Clasificación y Métricas (Test Set)",lines=22, scale=1, interactive=False)
                                cm_rf_test=gr.Plot(label="Matriz Confusión (Test Set)", scale=1)
                            metrics_plot_rf_test = gr.Plot(label="Resumen Visual de Métricas (Test Set)")
                        with gr.TabItem("Resultados en Train Set"):
                            with gr.Row():
                                rep_rf_train=gr.Textbox(label="Informe de Clasificación y Métricas (Train Set)",lines=22, scale=1, interactive=False)
                                cm_rf_train=gr.Plot(label="Matriz Confusión (Train Set)", scale=1)
                            metrics_plot_rf_train = gr.Plot(label="Resumen Visual de Métricas (Train Set)")
        with gr.TabItem("4. Optimización (Grid Search)"):
            with gr.Row():
                with gr.Column(scale=1):
                    gr.Markdown("#### 1. Configuración General")
                    dset_gs=gr.Radio(["Original","Sin Outliers"],value="Sin Outliers", label="Dataset"); norm_gs=gr.Dropdown(["Estandarización (Z-score)","Normalización (0 a 1)"],value="Estandarización (Z-score)", label="Normalización")
                    gr.Markdown("#### 2. Selección de Features")
                    fs_method_gs = gr.Radio(["Importancia RF (de Pestaña 3)", "SBS (de Pestaña 2)"], label="Método de Selección de Features", value="Importancia RF (de Pestaña 3)")
                    k_gs=gr.Slider(2,7,value=4,step=1,label="Nº de Features a Usar")
                    gr.Markdown("#### 3. Configuración de Búsqueda")
                    use_cv=gr.Checkbox(value=True,label="Activar Cross-Validation", info="Recomendado para Grid Search"); cv_f=gr.Slider(2,10,value=3,step=1,label="Folds (CV)"); val_s=gr.Slider(0.1,0.5,value=0.25,step=0.05,label="Set Validación (si CV está desactivado)",visible=False);
                    score_gs=gr.Dropdown(["Accuracy","F1 (Weighted)"],value="Accuracy", label="Métrica de Puntuación")
                    gr.Markdown("#### 4. Modelo a Optimizar")
                    clf_gs=gr.Dropdown(CLASIFICADORES_UI_ORDER,label="Clasificador Base",value="XGBoost")
                    with gr.Column(visible=False) as p_p_gs: use_p_gs=gr.Checkbox(value=False,label="Usar priors fijos para el estimador base"); p_txt_gs=gr.Textbox("0.1,0.6,0.3",visible=False)
                    use_bagging_gs = gr.Checkbox(label="Activar Grid Search sobre Bagging", value=False)
                    gr.Markdown("#### 5. Rejilla de Hiperparámetros")
                    with gr.Accordion("Rejilla para Bagging", open=False, visible=False) as bagging_grid_gs:
                        n_est_g = gr.Textbox(value="50,100", label="Grid de N° Estimadores")
                        max_samp_g = gr.Textbox(value="0.8,1.0", label="Grid de Max Muestras")
                        max_feat_g = gr.Textbox(value="0.8,1.0", label="Grid de Max Features")
                    with gr.Accordion("Rejilla para Clasificador Base", open=True) as base_clf_grid_gs:
                        with gr.Column(visible=True) as xgb_g_p:
                            xgb_booster_g = gr.Textbox(value="gbtree, dart", label="Grid de Booster"); xgb_eval_metric_g = gr.Textbox(value="mlogloss, merror", label="Grid de Métrica de Evaluación"); xgb_n_est_g = gr.Textbox(value="100,200", label="Grid de N° Estimadores (n_estimators)"); xgb_lr_g = gr.Textbox(value="0.05,0.1", label="Grid de Tasa de Aprendizaje (learning_rate)"); xgb_md_g = gr.Textbox(value="3,5,7", label="Grid de Profundidad Máxima (max_depth)"); xgb_ss_g = gr.Textbox(value="0.7,1.0", label="Grid de Subsample"); xgb_cs_g = gr.Textbox(value="0.7,1.0", label="Grid de Colsample by Tree"); xgb_rl_g = gr.Textbox(value="1,2", label="Grid de L2 Regularization (lambda)")
                        with gr.Column(visible=False) as rf_g_p:
                            gr.Markdown("##### Grid para Random Forest"); rf_n_est_g = gr.Textbox(value="100,200,300", label="Grid de N° Estimadores"); rf_crit_g = gr.Textbox(value="gini,entropy", label="Grid de Criterio"); rf_md_g = gr.Textbox(value="None,10,20", label="Grid de Profundidad Máxima"); rf_mss_g = gr.Textbox(value="2,5,10", label="Grid de Muestras Mín. para Dividir"); rf_msl_g = gr.Textbox(value="1,2,4", label="Grid de Muestras Mín. por Hoja"); rf_mf_g = gr.Textbox(value="sqrt,log2,0.5", label="Grid de Máx. Características"); rf_bs_g = gr.Textbox(value="True,False", label="Grid de Bootstrap"); rf_oob_g = gr.Textbox(value="True,False", label="Grid de OOB Score"); rf_msa_g = gr.Textbox(value="None,0.7,0.9", label="Grid de Máx. Muestras"); rf_ccp_g = gr.Textbox(value="0.0,0.01", label="Grid de CCP Alpha"); rf_cw_mode_gs = gr.Radio(["Ninguna", "Automática (balanced)"], value="Ninguna", label="Ponderación de Clases Fija")
                        with gr.Column(visible=False) as svm_g_p:
                            svm_strat_gs=gr.Dropdown(["One-vs-One (OVO)","One-vs-All (OVA)","ECOC"],value="One-vs-One (OVO)", label="Estrategia"); svm_c_g=gr.Textbox(value="0.1,1,10",label="C"); svm_k_g=gr.Textbox(value="rbf,poly,linear",label="Kernel"); svm_d_g=gr.Textbox(value="2,3",label="Grado (poly)"); svm_g_g=gr.Textbox(value="scale,0.1",label="Gamma"); svm_w_mode_gs=gr.Radio(["Ninguna","Automática (balanced)","Personalizada"],value="Ninguna", label="Ponderación Fija"); svm_w_txt_gs=gr.Textbox('{"0":1,"1":5}',visible=False)
                        with gr.Column(visible=False) as dt_g_p:
                            gr.Markdown("##### Grid para Árbol de Decisión"); dt_crit_g = gr.Textbox(value="gini,entropy", label="Grid de Criterio"); dt_split_g = gr.Textbox(value="best,random", label="Grid de Splitter"); dt_md_g = gr.Textbox(value="None,5,10,20", label="Grid de Profundidad Máxima"); dt_mss_g = gr.Textbox(value="2,5,10", label="Grid de Muestras Mín. para Dividir"); dt_msl_g = gr.Textbox(value="1,5,10", label="Grid de Muestras Mín. por Hoja"); dt_mf_g = gr.Textbox(value="None,sqrt,log2,0.5", label="Grid de Máx. Características"); dt_ccp_g = gr.Textbox(value="0.0,0.01,0.02", label="Grid de CCP Alpha"); dt_cw_mode_gs = gr.Radio(["Ninguna", "Automática (balanced)"], value="Ninguna", label="Ponderación de Clases Fija")
                        with gr.Column(visible=False) as knn_g_p: knn_k_g=gr.Textbox(value="3,5,7,9",label="k"); knn_m_g=gr.Textbox(value="euclidean,manhattan",label="Métricas")
                        with gr.Column(visible=False) as gnb_g_p: gnb_s_g=gr.Textbox(value="1e-9,1e-8,1e-7",label="Var Smoothing")
                        with gr.Column(visible=False) as lda_g_p: lda_solv_g=gr.Textbox(value="svd,lsqr",label="Solver")
                        with gr.Column(visible=False) as qda_g_p: qda_reg_g=gr.Textbox(value="0.0,0.1,0.5",label="Reg Param")
                        with gr.Column(visible=False) as dmc_g_p: dmc_t_g=gr.Textbox(value="Euclidiana,Manhattan",label="Distancia")
                        with gr.Column(visible=False) as mlp_g_p:
                            gr.Markdown("##### Grid para Red Neuronal (MLP)"); mlp_sol_g=gr.Textbox(value="adam, sgd", label="Grid de Solvers a probar"); gr.Markdown("###### Parámetros Comunes"); mlp_h_g=gr.Textbox(value="((100,),(50,50))",label="Grid de Capas Ocultas"); mlp_a_g=gr.Textbox(value="relu,tanh",label="Grid de Activación"); mlp_al_g=gr.Textbox(value="0.0001,0.001",label="Grid de Alpha (L2)"); mlp_max_g=gr.Textbox(value="200,400",label="Grid de Max Iters"); mlp_bs_g=gr.Textbox(value="32,64",label="Grid de Batch Size (común a Adam/SGD)"); gr.Markdown("###### Parámetros para Adam"); mlp_lr_adam_g=gr.Textbox(value="0.001,0.01",label="Grid de Tasa Aprendizaje Init (Adam/SGD)"); mlp_b1_g=gr.Textbox(value="0.9", label="Grid Beta 1"); mlp_b2_g=gr.Textbox(value="0.999", label="Grid Beta 2"); mlp_eps_g=gr.Textbox(value="1e-8", label="Grid Epsilon"); gr.Markdown("###### Parámetros para SGD"); mlp_lr_sgd_g=gr.Textbox(value="constant,invscaling",label="Grid de Esquema Tasa (SGD)"); mlp_mom_g=gr.Textbox(value="0.9,0.95", label="Grid Momentum")
                        with gr.Column(visible=False) as ptrbf_g_p:
                            gr.Markdown("##### Grid para Red RBF (PyTorch)"); ptrbf_hf_g=gr.Textbox(value="10,20,40",label="Grid Nº Centros"); ptrbf_gamma_g=gr.Textbox(value="0.5,1.0,2.0",label="Grid Gamma"); ptrbf_type_g=gr.Textbox(value="gaussian,inverse",label="Grid Tipo RBF"); ptrbf_epochs_g=gr.Textbox(value="100,200",label="Grid Épocas"); ptrbf_lr_g=gr.Textbox(value="0.01,0.005",label="Grid Tasa Aprendizaje"); ptrbf_opt_g=gr.Textbox(value="Adam,SGD",label="Grid Optimizador"); ptrbf_wd_g=gr.Textbox(value="0,0.001",label="Grid Weight Decay"); ptrbf_bs_g=gr.Textbox(value="32,64",label="Grid Batch Size")
                    run_gs_btn=gr.Button("🚀 Iniciar Búsqueda",variant="primary")
                with gr.Column(scale=2):
                    gr.Markdown("#### Resultados"); log_gs=gr.Textbox(label="Log",lines=12, interactive=False); best_p_gs=gr.Markdown(label="Mejor Config"); res_df_gs=gr.DataFrame(label="Resultados Detallados")
        
        # --- PESTAÑA DE AUDIO MODIFICADA ---
        with gr.TabItem("5. Configuración de Audio"):
            gr.Markdown("## Selecciona los Atributos para la Reproducción Sonora")
            with gr.Row():
                with gr.Column(scale=1):
                    efecto_audio_selector = gr.Radio(
                        ["Tono", "Campana", "Viento", "Ruido blanco", "Efecto chirp"],
                        label="Efecto de Sonido (Timbre)", value="Tono"
                    )
                with gr.Column(scale=2):
                    modo_tamaño_selector = gr.Radio(
                        ["Automático (desde Visión)", "Manual"],
                        label="Modo de Detección de Tamaño", value="Automático (desde Visión)"
                    )
                    tamaño_manual_selector = gr.Radio(
                        ["Pequeño", "Grande"],
                        label="Selección Manual de Tamaño", value="Grande", visible=False 
                    )
            def cambiar_visibilidad_tamaño(modo): return gr.update(visible=(modo == "Manual"))
            modo_tamaño_selector.change(cambiar_visibilidad_tamaño, modo_tamaño_selector, tamaño_manual_selector)

        # --- NUEVA PESTAÑA DE CALIBRACIÓN ---
        with gr.TabItem("6. Calibración"):
            gr.Markdown("## 🔊 Calibración de Intensidad (Volumen)")
            gr.Markdown("Usa estos botones para familiarizarte con los niveles de intensidad asociados a cada color. El sonido se reproducirá en todos los altavoces a la vez durante 4 segundos.")
            calibracion_status = gr.Textbox(label="Estado", interactive=False)
            with gr.Row():
                cal_rojo_btn = gr.Button("🟥 Probar Rojo (Fuerte)", variant="stop")
                cal_verde_btn = gr.Button("🟩 Probar Verde (Medio)", variant="primary")
                cal_azul_btn = gr.Button("🟦 Probar Azul (Suave)", variant="secondary")
            
            gr.Markdown("---")
            gr.Markdown("## 📏 Calibración de Tamaño (SIMPLIFICADO)")
            gr.Markdown("""
            **Instrucciones Simples:**
            1. Usa la imagen `referencia_PEQUEÑO_calibracion.png` (en DESARROLLO/)
            2. Esta imagen coincide EXACTAMENTE con el recuadro interno del canvas
            3. Sube esta imagen **3 veces**
            4. Haz clic en "Aplicar Umbral"
            
            **Resultado:**
            - Todo lo que tenga área **MAYOR** que la referencia → **GRANDE**
            - Todo lo que tenga área **MENOR** que la referencia → **PEQUEÑO**
            
            **Ventaja:** Los usuarios saben exactamente qué es PEQUEÑO (dentro del recuadro) y qué es GRANDE (fuera del recuadro).
            """)
            
            with gr.Row():
                with gr.Column(scale=1):
                    img_calibracion = gr.Image(type="numpy", label="Imagen de Referencia (recuadro PEQUEÑO)", sources=['upload', 'webcam', 'clipboard'])
                    
                    with gr.Row():
                        btn_calibrar_tamaño = gr.Button("📸 Añadir Muestra de Referencia", variant="primary")
                        btn_calcular_umbral = gr.Button("🎯 Aplicar Umbral", variant="secondary")
                        btn_limpiar_cal = gr.Button("🗑️ Limpiar", variant="stop")
                
                with gr.Column(scale=1):
                    calibracion_tamaño_status = gr.Textbox(label="Estado de Calibración", lines=15, interactive=False)
        
        with gr.TabItem("7. Predicción y Experimento"):
            gr.Markdown("### Modo de Operación")
            modo_operacion_selector = gr.Radio(
                ["Directo (Predecir y Reproducir)", "Modo Dibujo (Experimento)", "Modo Prueba (Experimento)"],
                label="Elige el modo de operación", value="Directo (Predecir y Reproducir)",
            )
            with gr.Row():
                with gr.Column(scale=1):
                    main_action_container = gr.Column(visible=True)
                    with main_action_container:
                        gr.Markdown("#### 📝 Dibuja o Sube una Figura")
                        img_in = gr.Image(type="numpy", label="Entrada Visual", sources=['upload', 'webcam', 'clipboard'])
                        main_action_btn = gr.Button("Predecir y Reproducir", variant="primary")
                    
                    exp_container = gr.Column(visible=False)
                    with exp_container:
                        gr.Markdown("#### 🧪 Control del Experimento")
                        with gr.Row():
                            participante_nombre = gr.Dropdown(label="Seleccionar Participante", choices=[], allow_custom_value=True, value="Usuario_01")
                            refresh_participantes_btn = gr.Button("🔄", size="sm")
                        iniciar_exp_btn = gr.Button("Iniciar Prueba (Aleatorizar Lista)", variant="secondary")
                        siguiente_exp_btn = gr.Button("Reproducir Siguiente Figura", variant="primary", interactive=False)
                        limpiar_exp_btn = gr.Button("Limpiar Lista del Experimento", variant="stop")
                        csv_output_filename = gr.Textbox(label="Archivo de Resultados (CSV)", interactive=False)

                with gr.Column(scale=1):
                    pred_out = gr.Textbox(label="Resultados y Estado", lines=12, interactive=False)

            def cambiar_modo_operacion(modo):
                if modo == "Directo (Predecir y Reproducir)":
                    return gr.update(visible=True), gr.update(value="Predecir y Reproducir"), gr.update(visible=False)
                elif modo == "Modo Dibujo (Experimento)":
                    return gr.update(visible=True), gr.update(value="Añadir a la Lista del Experimento"), gr.update(visible=False)
                else: # Modo Prueba (Experimento)
                    return gr.update(visible=False), gr.update(value=""), gr.update(visible=True)
            
            modo_operacion_selector.change(
                cambiar_modo_operacion, 
                modo_operacion_selector, 
                [main_action_container, main_action_btn, exp_container]
            )

        with gr.TabItem("8. Comité de Máquinas"):
            comite_manual_state = gr.State(None)
            with gr.Row():
                with gr.Column(scale=1):
                    gr.Markdown("#### 1. Configuración General del Comité")
                    dset_comite=gr.Radio(["Original","Sin Outliers"],value="Sin Outliers", label="Usar Dataset")
                    ts_comite=gr.Slider(0.1,0.5,value=0.3,step=0.05,label="Tamaño Test Set (Hold-out)")
                    with gr.Accordion("Opción de Rechazo", open=True):
                        usar_rechazo_comite = gr.Checkbox(label="Activar opción de rechazo", value=False)
                        umbral_rechazo_comite = gr.Slider(0.5, 1.0, value=0.9, step=0.01, label="Umbral de Confianza para Rechazo", visible=False)
                        usar_rechazo_comite.change(lambda x: gr.update(visible=x), usar_rechazo_comite, umbral_rechazo_comite)
                    gr.Markdown("#### 2. Selección de Miembros del Comité")
                    refresh_comite_btn = gr.Button("🔄 Refrescar Lista de Modelos Disponibles")
                    modelos_disponibles_chk = gr.CheckboxGroup(choices=[], label="Selecciona los modelos entrenados para el comité")
                    gr.Markdown("#### 3. Configuración de la Regla de Combinación")
                    reglas_combinacion = ["Voto Plural / Mayoritario (Hard)", "Voto Ponderado (Hard)", "Promedio Aritmético (Soft)", "Promedio Aritmético Ponderado (Soft)", "Promedio Geométrico (Soft)", "Promedio Geométrico Ponderado (Soft)"]
                    regla_comite_radio = gr.Radio(reglas_combinacion, label="Tipo de Voto / Regla de Combinación", value="Voto Plural / Mayoritario (Hard)")
                    weights_comite_txt = gr.Textbox(label="Pesos (separados por comas, en orden de selección)", placeholder="Ej: 1.0, 0.5, 1.5", visible=False)
                    train_comite_btn = gr.Button("🚀 Entrenar Comité", variant="primary")
                    gr.Markdown("#### 4. Guardar Comité Entrenado")
                    with gr.Row():
                        nombre_modelo_comite = gr.Textbox(label="Nombre para guardar este comité", placeholder="Ej: Comite_Manual_1", scale=3)
                        save_comite_btn = gr.Button("💾 Guardar Comité", scale=1)
                    save_comite_status = gr.Textbox(label="Estado", interactive=False)

                with gr.Column(scale=2):
                    gr.Markdown("#### Resultados del Comité")
                    log_comite = gr.Textbox(label="Log de Entrenamiento", lines=15, interactive=False)
                    with gr.Tabs():
                        with gr.TabItem("Resultados en Test Set"):
                            with gr.Row():
                                rep_comite_test=gr.Textbox(label="Informe de Clasificación y Métricas (Test Set)",lines=22, scale=1, interactive=False)
                                cm_comite_test=gr.Plot(label="Matriz Confusión (Test Set)", scale=1)
                            metrics_plot_comite_test = gr.Plot(label="Resumen Visual de Métricas (Test Set)")
                        with gr.TabItem("Resultados en Train Set"):
                            with gr.Row():
                                rep_comite_train=gr.Textbox(label="Informe de Clasificación y Métricas (Train Set)",lines=22, scale=1, interactive=False)
                                cm_comite_train=gr.Plot(label="Matriz Confusión (Train Set)", scale=1)
                            metrics_plot_comite_train = gr.Plot(label="Resumen Visual de Métricas (Train Set)")

        with gr.TabItem("9. Búsqueda de Comité (Greedy)"):
            with gr.Row():
                with gr.Column(scale=1):
                    gr.Markdown("### Búsqueda Automática del Mejor Comité")
                    gr.Markdown("Esta herramienta utiliza un algoritmo 'Greedy' para encontrar la combinación de modelos que maximiza el rendimiento. Comienza con el mejor modelo individual y agrega iterativamente el modelo que proporciona la mayor mejora.")
                    dset_greedy = gr.Radio(["Original", "Sin Outliers"], value="Sin Outliers", label="Usar Dataset")
                    ts_greedy = gr.Slider(0.1, 0.5, value=0.3, step=0.05, label="Tamaño Test Set (para evaluación final)")
                    cv_folds_greedy = gr.Slider(2, 10, value=3, step=1, label="Folds (Pliegues) para CV en Búsqueda")
                    score_metric_greedy = gr.Dropdown(METRICAS_EVALUACION, value="F1-Score (Weighted)", label="Métrica de Optimización")
                    regla_combinacion_greedy = gr.Radio(
                        ["Voto Plural / Mayoritario (Hard)", "Promedio Aritmético (Soft)", "Promedio Geométrico (Soft)"],
                        label="Regla de Combinación a Optimizar",
                        value="Promedio Aritmético (Soft)"
                    )
                    run_greedy_btn = gr.Button("🔍 Iniciar Búsqueda Greedy", variant="primary")
                with gr.Column(scale=2):
                    gr.Markdown("#### Resultados de la Búsqueda")
                    log_greedy = gr.Textbox(label="Log de la Búsqueda", lines=20, interactive=False)
                    final_committee_state = gr.State(None)
                    with gr.Row():
                        best_committee_md = gr.Markdown(label="Mejor Comité Encontrado")
                        with gr.Column():
                             nombre_comite_greedy = gr.Textbox(label="Nombre para guardar el mejor comité", placeholder="Ej: Comite_Greedy_Optimo")
                             save_greedy_btn = gr.Button("💾 Guardar Mejor Comité")
                             save_greedy_status = gr.Textbox(label="Estado", interactive=False)

        with gr.TabItem("10. Comparación Estadística (ANOVA)"):
            with gr.Row():
                with gr.Column(scale=1):
                    gr.Markdown("### Comparación Estadística de Modelos")
                    gr.Markdown("Utilice esta herramienta para determinar si las diferencias de rendimiento entre los modelos son estadísticamente significativas. Se realiza un test ANOVA y, si es apropiado, un test post-hoc de Tukey HSD.")
                    dset_anova = gr.Radio(["Original", "Sin Outliers"], value="Sin Outliers", label="Usar Dataset")
                    refresh_anova_btn = gr.Button("🔄 Refrescar Lista de Modelos Disponibles")
                    modelos_anova_chk = gr.CheckboxGroup(choices=[], label="Selecciona los modelos a comparar (mínimo 2)")
                    metric_anova = gr.Dropdown(METRICAS_EVALUACION, value="F1-Score (Weighted)", label="Métrica de Comparación")
                    folds_anova = gr.Slider(3, 15, value=5, step=1, label="Folds (Pliegues) para CV")
                    alpha_anova = gr.Slider(0.01, 0.10, value=0.05, step=0.01, label="Nivel de Significancia (α)")
                    run_anova_btn = gr.Button("📊 Ejecutar Comparación", variant="primary")
                with gr.Column(scale=2):
                    gr.Markdown("#### Resultados del Análisis")
                    log_anova = gr.Textbox(label="Log del Análisis Estadístico", lines=15, interactive=False)
                    results_df_anova = gr.DataFrame(label="Resultados del Test de Tukey HSD", interactive=False)
                    plot_anova = gr.Plot(label="Gráfica del Test de Tukey HSD")

        with gr.TabItem("11. Gestión de Modelos"):
            gr.Markdown("### Administrar Modelos Guardados")
            gr.Markdown("Selecciona los modelos que deseas eliminar de la memoria de la aplicación.")
            with gr.Row():
                with gr.Column(scale=1):
                    refresh_delete_btn = gr.Button("🔄 Refrescar Lista de Modelos")
                    delete_models_btn = gr.Button("🗑️ Eliminar Modelos Seleccionados", variant="stop")
                    delete_status_txt = gr.Textbox(label="Estado", interactive=False)
                with gr.Column(scale=2):
                    modelos_a_eliminar_chk = gr.CheckboxGroup(choices=[], label="Modelos Disponibles")


    # --- Conexiones ---
    fin.change(cargar_csv, fin, load_stat); iqr_btn.click(aplicar_iqr, t_sld, iqr_stat); save_btn.click(guardar_dataset, dset_sel, fout)
    use_bagging_sbs.change(lambda x: gr.update(visible=x), use_bagging_sbs, bagging_params_sbs)
    sbs_inputs = ([dset_sbs, norm_sbs, clf_sbs, m_sbs, k_sbs, ts_sbs, use_cv_sbs, cv_folds_sbs, use_bagging_sbs, n_est_sbs, max_samp_sbs, max_feat_sbs, bs_sbs, bsf_sbs, oob_sbs, nombre_modelo_sbs, usar_rechazo_sbs, umbral_rechazo_sbs] + i_sbs)
    sbs_outputs = [log_sbs, plot_sbs, lr_plot_sbs, rep_sbs_test, cm_sbs_test, metrics_plot_sbs_test, rep_sbs_train, cm_sbs_train, metrics_plot_sbs_train]
    train_sbs_btn.click(pipeline_entrenamiento_sbs, sbs_inputs, sbs_outputs).then(lambda clf, bagging: gr.update(visible=(clf=="XGBoost" and not bagging)), [clf_sbs, use_bagging_sbs], lr_plot_sbs)

    imp_btn.click(calcular_importancia_rf, dset_rf_imp, [imp_plot,imp_stat,imp_state])

    use_bagging_rf.change(lambda x: gr.update(visible=x), use_bagging_rf, bagging_params_rf)
    rf_inputs = ([dset_rf_imp, norm_rf, k_rf, imp_state, clf_rf, ts_rf, use_cv_rf, cv_folds_rf, use_bagging_rf, n_est_rf, max_samp_rf, max_feat_rf, bs_rf, bsf_rf, oob_rf, nombre_modelo_rf, usar_rechazo_rf, umbral_rechazo_rf] + i_rf)
    rf_outputs = [log_rf, lr_plot_rf, rep_rf_test, cm_rf_test, metrics_plot_rf_test, rep_rf_train, cm_rf_train, metrics_plot_rf_train]
    train_rf_btn.click(pipeline_entrenamiento_rf, rf_inputs, rf_outputs).then(lambda clf, bagging: gr.update(visible=(clf=="XGBoost" and not bagging)), [clf_rf, use_bagging_rf], lr_plot_rf)

    use_cv.change(lambda x:(gr.update(visible=x),gr.update(visible=not x)), use_cv, [cv_f,val_s])
    use_bagging_gs.change(lambda x: gr.update(visible=x), use_bagging_gs, bagging_grid_gs)
    gs_containers = [xgb_g_p, rf_g_p, svm_g_p, dt_g_p, knn_g_p, gnb_g_p, lda_g_p, qda_g_p, dmc_g_p, mlp_g_p, ptrbf_g_p, p_p_gs]
    def toggle_gs_vis(name):
        vis = {n: gr.update(visible=name == n) for n in CLASIFICADORES_UI_ORDER}
        vis_p = gr.update(visible=name in CLASIFICADORES_CON_PRIORS)
        return (vis.get("XGBoost"), vis.get("Random Forest"), vis.get("Support Vector Machine (SVM)"), vis.get("Árbol de Decisión"), vis.get("K-Nearest Neighbors (KNN)"), vis.get("Gaussian Naive Bayes"), vis.get("Análisis Discriminante Lineal (LDA)"), vis.get("Análisis Discriminante Cuadrático (QDA)"), vis.get("Distancia Mínima al Centroide"), vis.get("Red Neuronal (MLP)"), vis.get("Red RBF (PyTorch)"), vis_p)
    clf_gs.change(toggle_gs_vis, clf_gs, gs_containers)
    use_p_gs.change(lambda x:gr.update(visible=x), use_p_gs, p_txt_gs)
    svm_w_mode_gs.change(lambda m:gr.update(visible=m=='Personalizada'), svm_w_mode_gs, svm_w_txt_gs)

    gs_inputs = ([dset_gs, norm_gs, fs_method_gs, k_gs, imp_state, clf_gs, use_cv, cv_f, val_s, score_gs] + [use_bagging_gs, n_est_g, max_samp_g, max_feat_g] + [use_p_gs, p_txt_gs, svm_strat_gs, svm_w_mode_gs, svm_w_txt_gs, knn_k_g, knn_m_g, gnb_s_g, lda_solv_g, qda_reg_g, dmc_t_g, svm_c_g, svm_k_g, svm_d_g, svm_g_g, dt_crit_g, dt_split_g, dt_md_g, dt_mss_g, dt_msl_g, dt_mf_g, dt_ccp_g, dt_cw_mode_gs, rf_n_est_g, rf_crit_g, rf_md_g, rf_mss_g, rf_msl_g, rf_mf_g, rf_bs_g, rf_oob_g, rf_msa_g, rf_ccp_g, rf_cw_mode_gs, mlp_h_g, mlp_a_g, mlp_sol_g, mlp_al_g, mlp_max_g, mlp_bs_g, mlp_lr_adam_g, mlp_b1_g, mlp_b2_g, mlp_eps_g, mlp_lr_sgd_g, mlp_mom_g, ptrbf_hf_g, ptrbf_gamma_g, ptrbf_type_g, ptrbf_epochs_g, ptrbf_lr_g, ptrbf_opt_g, ptrbf_wd_g, ptrbf_bs_g, xgb_booster_g, xgb_eval_metric_g, xgb_n_est_g, xgb_lr_g, xgb_md_g, xgb_ss_g, xgb_cs_g, xgb_rl_g])
    run_gs_btn.click(pipeline_grid_search, gs_inputs, [log_gs,best_p_gs,res_df_gs])

    # --- Conexiones para el Comité ---
    refresh_comite_btn.click(actualizar_lista_modelos, [], modelos_disponibles_chk)
    def toggle_weights_visibility(rule):
        return gr.update(visible="Ponderado" in rule)
    regla_comite_radio.change(toggle_weights_visibility, regla_comite_radio, weights_comite_txt)

    comite_inputs = [dset_comite, ts_comite, modelos_disponibles_chk, regla_comite_radio, weights_comite_txt, usar_rechazo_comite, umbral_rechazo_comite]
    comite_outputs = [log_comite, rep_comite_test, cm_comite_test, metrics_plot_comite_test, rep_comite_train, cm_comite_train, metrics_plot_comite_train, comite_manual_state]
    train_comite_btn.click(pipeline_comite, comite_inputs, comite_outputs)
    save_comite_btn.click(guardar_comite, [nombre_modelo_comite, comite_manual_state], [save_comite_status, modelos_disponibles_chk])


    # --- Conexiones para Búsqueda Greedy ---
    greedy_inputs = [dset_greedy, ts_greedy, cv_folds_greedy, score_metric_greedy, regla_combinacion_greedy]
    greedy_outputs = [log_greedy, best_committee_md, final_committee_state]
    run_greedy_btn.click(pipeline_greedy_search_comite, greedy_inputs, greedy_outputs)
    save_greedy_btn.click(guardar_comite, [nombre_comite_greedy, final_committee_state], [save_greedy_status, modelos_disponibles_chk])

    # --- Conexiones para ANOVA ---
    refresh_anova_btn.click(actualizar_lista_modelos, [], modelos_anova_chk)
    anova_inputs = [dset_anova, modelos_anova_chk, metric_anova, folds_anova, alpha_anova]
    anova_outputs = [log_anova, results_df_anova, plot_anova]
    run_anova_btn.click(pipeline_anova_test, anova_inputs, anova_outputs)

    # --- Conexiones para Gestión de Modelos ---
    refresh_delete_btn.click(actualizar_lista_modelos, [], modelos_a_eliminar_chk)
    delete_models_btn.click(
        eliminar_modelos,
        [modelos_a_eliminar_chk],
        [delete_status_txt, modelos_a_eliminar_chk, modelos_disponibles_chk, modelos_anova_chk]
    )


    # --- CONEXIONES PARA CALIBRACIÓN, PREDICCIÓN Y EXPERIMENTO (VERSIÓN 5.1) ---

    # Conexiones para los nuevos botones de la pestaña de Calibración
    cal_rojo_btn.click(lambda e: calibrar_intensidad("Rojo", e), inputs=[efecto_audio_selector], outputs=[calibracion_status])
    cal_verde_btn.click(lambda e: calibrar_intensidad("Verde", e), inputs=[efecto_audio_selector], outputs=[calibracion_status])
    cal_azul_btn.click(lambda e: calibrar_intensidad("Azul", e), inputs=[efecto_audio_selector], outputs=[calibracion_status])
    
    # Conexiones para calibración de tamaño (SIMPLIFICADO)
    btn_calibrar_tamaño.click(
        fn=calibrar_con_referencia,
        inputs=[img_calibracion],
        outputs=[calibracion_tamaño_status]
    )
    btn_calcular_umbral.click(
        fn=aplicar_umbral_referencia,
        inputs=None,
        outputs=[calibracion_tamaño_status]
    )
    btn_limpiar_cal.click(
        fn=limpiar_calibracion,
        inputs=None,
        outputs=[calibracion_tamaño_status]
    )
    
    # Conexión para el botón principal que cambia su función según el modo
    main_action_btn.click(
        fn=lambda modo, img, e, mt, tm, p: 
            predecir_y_reproducir_directo(img, e, mt, tm) if modo == "Directo (Predecir y Reproducir)" 
            else añadir_a_experimento(img, mt, tm, p, ""),
        inputs=[modo_operacion_selector, img_in, efecto_audio_selector, modo_tamaño_selector, tamaño_manual_selector, participante_nombre],
        outputs=[pred_out, csv_output_filename]
    ).then(
        # Esta función lambda limpia la caja de imagen solo si estamos en Modo Dibujo
        lambda modo: gr.update(value=None) if modo == "Modo Dibujo (Experimento)" else gr.update(),
        modo_operacion_selector,
        img_in
    )

    # Conexión para el botón "Iniciar Prueba" del Experimento
    iniciar_exp_btn.click(
        fn=iniciar_experimento,
        inputs=[participante_nombre],
        outputs=[pred_out, siguiente_exp_btn, csv_output_filename]
    )

    # Conexión para el botón "Reproducir Siguiente" en el Experimento
    siguiente_exp_btn.click(
        fn=reproducir_siguiente_experimento,
        inputs=[efecto_audio_selector],
        outputs=[pred_out, siguiente_exp_btn]
    )

    # Conexión para el botón "Limpiar Lista" del Experimento
    limpiar_exp_btn.click(
        fn=limpiar_experimento,
        inputs=None,
        outputs=[pred_out, csv_output_filename]
    )
    
    # Conexión para refrescar lista de participantes
    refresh_participantes_btn.click(
        fn=cargar_participantes,
        inputs=None,
        outputs=[participante_nombre]
    )
    
    # Cargar participantes al inicio
    demo.load(
        fn=cargar_participantes,
        inputs=None,
        outputs=[participante_nombre]
    )
# --- Lanzamiento de la App ---
if __name__ == "__main__":
    demo.launch(debug=True)