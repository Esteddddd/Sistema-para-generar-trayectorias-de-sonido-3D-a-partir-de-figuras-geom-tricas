# 📊 Instalación de Dependencias para Gráficas

## Requisitos Adicionales para main_v2.py

Para que las gráficas de comparación funcionen correctamente, necesitas instalar:

### 1. Matplotlib (Ya incluido en requirements.txt)
```bash
pip install matplotlib
```

### 2. Kivy Garden - Matplotlib Backend
```bash
pip install kivy-garden
garden install matplotlib
```

O alternativamente:
```bash
pip install kivy_garden.matplotlib
```

## Verificar Instalación

Ejecuta este comando para verificar:
```python
python -c "from kivy.garden.matplotlib.backend_kivyagg import FigureCanvasKivyAgg; print('✅ Instalación correcta')"
```

## Solución de Problemas

### Error: "No module named 'kivy.garden.matplotlib'"

**Solución 1:**
```bash
garden install matplotlib
```

**Solución 2:**
```bash
pip install kivy_garden.matplotlib
```

**Solución 3 (Manual):**
1. Descargar: https://github.com/kivy-garden/garden.matplotlib
2. Copiar carpeta `matplotlib` a: `C:\Users\TU_USUARIO\.kivy\garden\`

### Error: "garden command not found"

```bash
pip install --upgrade kivy-garden
```

## Notas

- Las gráficas se generan automáticamente en la pantalla de resultados
- Si hay error al cargar gráficas, la aplicación seguirá funcionando
- Los errores se mostrarán en consola con el prefijo ⚠️

## Alternativa Sin Gráficas

Si no puedes instalar las dependencias, puedes comentar las líneas de importación en main_v2.py:

```python
# from kivy.garden.matplotlib.backend_kivyagg import FigureCanvasKivyAgg
# import matplotlib.pyplot as plt
# import matplotlib
# matplotlib.use('Agg')
```

Y comentar el método `add_charts()` en la clase `PredictionsScreen`.
