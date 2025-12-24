# 🔧 Solución: No module named 'mysql'

## 🐛 Error

```
ModuleNotFoundError: No module named 'mysql'
```

## ✅ Solución

Necesitas instalar `mysql-connector-python` en el entorno donde ejecutas `app.py`.

### Opción 1: Instalar con pip

```bash
pip install mysql-connector-python
```

### Opción 2: Si usas un entorno virtual

```bash
# Activar el entorno virtual primero
.venv\Scripts\activate

# Luego instalar
pip install mysql-connector-python
```

### Opción 3: Si usas conda

```bash
conda install -c anaconda mysql-connector-python
```

## 🧪 Verificar Instalación

```bash
python -c "import mysql.connector; print('✅ MySQL connector instalado correctamente')"
```

Deberías ver:
```
✅ MySQL connector instalado correctamente
```

## 🔄 Después de Instalar

1. Cierra `app.py` si está ejecutándose (Ctrl+C)
2. Ejecuta de nuevo:
   ```bash
   python app.py
   ```
3. Ahora debería funcionar sin errores

## 📦 Dependencias Completas

Si quieres instalar todas las dependencias de una vez:

```bash
pip install mysql-connector-python pandas openpyxl
```

## ⚠️ Nota Importante

- `main.py` funciona porque se ejecuta desde `DESARROLLO/` donde está el entorno
- `app.py` se ejecuta desde la raíz del proyecto
- Necesitas tener `mysql-connector-python` instalado en ambos entornos

## 🎯 Verificar en qué Python estás

```bash
# Ver qué Python estás usando
python --version
where python

# Ver qué paquetes tienes instalados
pip list | findstr mysql
```

## 💡 Si Sigue Sin Funcionar

**Opción Temporal:** Usa el sistema sin actualizar la BD

En `app.py`, simplemente **deja vacío** el campo "Ruta de la imagen" y el sistema funcionará sin intentar conectarse a la BD.

Luego puedes actualizar la BD con:
```bash
cd DESARROLLO
python procesar_imagenes_batch.py
```

---

**Última actualización:** 2024
