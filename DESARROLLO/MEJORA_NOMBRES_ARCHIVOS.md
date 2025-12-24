# 📁 MEJORA: Nombres de Archivos con Ordenamiento Automático

## 📅 Fecha: 1 de Diciembre 2025

---

## 🎯 CAMBIO IMPLEMENTADO

Se modificó el formato de nombres de archivos de imágenes para que incluyan el **número de trial al inicio**, permitiendo ordenamiento automático por nombre.

---

## 📝 FORMATO ANTERIOR

```
Círculo_Azul_GRANDE_TRIAL_1.png
Cuadrado_Verde_PEQUEÑO_TRIAL_2.png
Triángulo_Rojo_GRANDE_TRIAL_3.png
...
Círculo_Azul_PEQUEÑO_TRIAL_10.png
Cuadrado_Verde_GRANDE_TRIAL_11.png
Pentágono_Rojo_PEQUEÑO_TRIAL_12.png
```

**Problema:** Al ordenar por nombre, los archivos quedan desordenados:
```
Círculo_Azul_GRANDE_TRIAL_1.png
Círculo_Azul_PEQUEÑO_TRIAL_10.png  ← Trial 10 antes que Trial 2
Cuadrado_Verde_GRANDE_TRIAL_11.png  ← Trial 11 antes que Trial 2
Pentágono_Rojo_PEQUEÑO_TRIAL_12.png ← Trial 12 antes que Trial 2
Cuadrado_Verde_PEQUEÑO_TRIAL_2.png
Triángulo_Rojo_GRANDE_TRIAL_3.png
...
```

---

## ✅ FORMATO NUEVO

```
01_TRIAL_Círculo_Azul_GRANDE.png
02_TRIAL_Cuadrado_Verde_PEQUEÑO.png
03_TRIAL_Triángulo_Rojo_GRANDE.png
04_TRIAL_Pentágono_Azul_PEQUEÑO.png
05_TRIAL_Círculo_Verde_GRANDE.png
06_TRIAL_Cuadrado_Rojo_PEQUEÑO.png
07_TRIAL_Triángulo_Azul_GRANDE.png
08_TRIAL_Pentágono_Verde_PEQUEÑO.png
09_TRIAL_Círculo_Rojo_GRANDE.png
10_TRIAL_Cuadrado_Azul_PEQUEÑO.png
11_TRIAL_Triángulo_Verde_GRANDE.png
12_TRIAL_Pentágono_Rojo_PEQUEÑO.png
```

**Ventaja:** Al ordenar por nombre, los archivos quedan en orden cronológico perfecto ✅

---

## 🔧 IMPLEMENTACIÓN

### Código Modificado

**Archivo:** `DESARROLLO/main_v2.py`
**Método:** `DrawingApp.process_submission()`
**Línea:** ~1796

**Antes:**
```python
filename = f"{current_task['figura']}_{current_task['color']}_{current_task['tamaño']}_TRIAL_{self.current_task_index + 1}.png"
```

**Después:**
```python
trial_number = self.current_task_index + 1
filename = f"{trial_number:02d}_TRIAL_{current_task['figura']}_{current_task['color']}_{current_task['tamaño']}.png"
```

**Explicación:**
- `trial_number:02d` - Formatea el número con 2 dígitos (01, 02, ..., 12)
- Número va al inicio del nombre
- Mantiene toda la información: Trial, Figura, Color, Tamaño

---

## 📊 COMPARACIÓN

### Ordenamiento en Explorador de Archivos

#### Antes (Desordenado)
```
📁 datos_usuarios/Usuario_01/
  📄 Círculo_Azul_GRANDE_TRIAL_1.png
  📄 Círculo_Azul_PEQUEÑO_TRIAL_10.png
  📄 Círculo_Rojo_GRANDE_TRIAL_9.png
  📄 Cuadrado_Azul_PEQUEÑO_TRIAL_11.png
  📄 Cuadrado_Rojo_PEQUEÑO_TRIAL_6.png
  📄 Cuadrado_Verde_GRANDE_TRIAL_2.png
  📄 Pentágono_Azul_PEQUEÑO_TRIAL_4.png
  📄 Pentágono_Rojo_PEQUEÑO_TRIAL_12.png
  📄 Pentágono_Verde_PEQUEÑO_TRIAL_8.png
  📄 Triángulo_Azul_GRANDE_TRIAL_7.png
  📄 Triángulo_Rojo_GRANDE_TRIAL_3.png
  📄 Triángulo_Verde_GRANDE_TRIAL_5.png
```

#### Después (Ordenado) ✅
```
📁 datos_usuarios/Usuario_01/
  📄 01_TRIAL_Círculo_Azul_GRANDE.png
  📄 02_TRIAL_Cuadrado_Verde_PEQUEÑO.png
  📄 03_TRIAL_Triángulo_Rojo_GRANDE.png
  📄 04_TRIAL_Pentágono_Azul_PEQUEÑO.png
  📄 05_TRIAL_Círculo_Verde_GRANDE.png
  📄 06_TRIAL_Cuadrado_Rojo_PEQUEÑO.png
  📄 07_TRIAL_Triángulo_Azul_GRANDE.png
  📄 08_TRIAL_Pentágono_Verde_PEQUEÑO.png
  📄 09_TRIAL_Círculo_Rojo_GRANDE.png
  📄 10_TRIAL_Cuadrado_Azul_PEQUEÑO.png
  📄 11_TRIAL_Triángulo_Verde_GRANDE.png
  📄 12_TRIAL_Pentágono_Rojo_PEQUEÑO.png
```

---

## ✅ VENTAJAS

### 1. Ordenamiento Automático
- Los archivos se ordenan cronológicamente por defecto
- No requiere ordenar por fecha de creación
- Funciona en cualquier sistema operativo

### 2. Identificación Rápida
- El número de trial es lo primero que se ve
- Fácil encontrar un trial específico
- Formato consistente y predecible

### 3. Compatibilidad
- Funciona en Windows, Mac, Linux
- Compatible con scripts de procesamiento
- Fácil de parsear programáticamente

### 4. Legibilidad
- Mantiene toda la información relevante
- Formato claro: `NN_TRIAL_Figura_Color_Tamaño.png`
- Fácil de entender para humanos y máquinas

---

## 🔄 COMPATIBILIDAD

### Con Base de Datos
✅ **Compatible** - La ruta completa se guarda en BD
- Campo `RutaImagen` contiene la ruta completa
- No afecta consultas existentes
- Funciona con `app.py` sin cambios

### Con Archivos Existentes
⚠️ **Archivos antiguos mantienen formato anterior**
- Archivos ya guardados NO se renombran
- Nuevos archivos usan formato nuevo
- Ambos formatos coexisten sin problemas

### Con Scripts de Procesamiento
✅ **Compatible** - Scripts usan ruta de BD
- `app.py` lee ruta desde BD
- No depende del formato del nombre
- Procesamiento batch funciona igual

---

## 📋 EJEMPLOS DE USO

### Ejemplo 1: Secuencia A
```
01_TRIAL_Círculo_Azul_GRANDE.png
02_TRIAL_Cuadrado_Azul_PEQUEÑO.png
03_TRIAL_Triángulo_Azul_GRANDE.png
04_TRIAL_Pentágono_Azul_PEQUEÑO.png
05_TRIAL_Círculo_Verde_GRANDE.png
06_TRIAL_Cuadrado_Verde_PEQUEÑO.png
07_TRIAL_Triángulo_Verde_GRANDE.png
08_TRIAL_Pentágono_Verde_PEQUEÑO.png
09_TRIAL_Círculo_Rojo_GRANDE.png
10_TRIAL_Cuadrado_Rojo_PEQUEÑO.png
11_TRIAL_Triángulo_Rojo_GRANDE.png
12_TRIAL_Pentágono_Rojo_PEQUEÑO.png
```

### Ejemplo 2: Secuencia B
```
01_TRIAL_Pentágono_Rojo_PEQUEÑO.png
02_TRIAL_Triángulo_Rojo_GRANDE.png
03_TRIAL_Cuadrado_Rojo_PEQUEÑO.png
04_TRIAL_Círculo_Rojo_GRANDE.png
05_TRIAL_Pentágono_Verde_PEQUEÑO.png
06_TRIAL_Triángulo_Verde_GRANDE.png
07_TRIAL_Cuadrado_Verde_PEQUEÑO.png
08_TRIAL_Círculo_Verde_GRANDE.png
09_TRIAL_Pentágono_Azul_PEQUEÑO.png
10_TRIAL_Triángulo_Azul_GRANDE.png
11_TRIAL_Cuadrado_Azul_PEQUEÑO.png
12_TRIAL_Círculo_Azul_GRANDE.png
```

---

## 🔍 VERIFICACIÓN

### Cómo Verificar el Cambio

1. **Ejecutar main_v2.py**
```bash
cd DESARROLLO
python main_v2.py
```

2. **Registrar participante y completar trials**

3. **Verificar carpeta de usuario**
```bash
# Windows
dir datos_usuarios\Usuario_XX

# Linux/Mac
ls -la datos_usuarios/Usuario_XX/
```

4. **Resultado esperado:**
```
01_TRIAL_Círculo_Azul_GRANDE.png
02_TRIAL_Cuadrado_Verde_PEQUEÑO.png
03_TRIAL_Triángulo_Rojo_GRANDE.png
...
```

---

## 📊 IMPACTO

### Antes
```
❌ Archivos desordenados al ordenar por nombre
❌ Difícil encontrar trial específico
❌ Requiere ordenar por fecha
```

### Después
```
✅ Archivos ordenados automáticamente
✅ Fácil encontrar trial específico
✅ Ordenamiento por nombre funciona perfecto
✅ Formato profesional y consistente
```

---

## 🎯 CONCLUSIÓN

### ✅ MEJORA IMPLEMENTADA EXITOSAMENTE

**Beneficios:**
- Ordenamiento automático por nombre
- Identificación rápida de trials
- Formato profesional y consistente
- Compatible con todo el sistema existente

**Sin efectos secundarios:**
- No afecta base de datos
- No afecta procesamiento
- No requiere cambios en otros archivos
- Archivos antiguos siguen funcionando

**Recomendación:**
Esta mejora hace que el sistema sea más profesional y fácil de usar, especialmente cuando se revisan manualmente las imágenes guardadas.

---

**Implementación completada:** 1 de Diciembre 2025  
**Archivo modificado:** `DESARROLLO/main_v2.py`  
**Estado:** ✅ FUNCIONAL  
**Impacto:** Positivo - Mejora la organización

