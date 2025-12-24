# Sistema de Canvas de Dibujo - Audio 3D

## 🚀 Instalación

1. **Instalar dependencias:** `pip install -r requirements.txt`
2. **Configurar MySQL:** Crear BD `estudio_audio3d` y ejecutar `configuracion_bd.sql`
3. **Ejecutar:** `python main_v2.py`

## 📦 Archivos

- `main_v2.py` - Aplicación principal
- `database_manager.py` - Gestor de BD
- `configuracion_bd.sql` - Configuración de BD
- `requirements.txt` - Dependencias

## 🎯 Funcionalidades

- Canvas de dibujo interactivo
- Registro de participantes
- Base de datos MySQL
- Visualización de resultados
- Sistema de 12 trials por sesión
- 12 trials predefinidos por participante
- Secuencia A: Usuarios impares
- Secuencia B: Usuarios pares
- Combinaciones de figura/color/tamaño

#### Visualización de Resultados
- Pantalla de resultados por participante
- Comparación: Presentado vs Predicción
- Gráficas de precisión por categoría
- Vista de todos los usuarios
- Estadísticas de desempeño

### 📁 Estructura de Archivos

#### Archivos Principales
- `main_v2.py` - Aplicación principal
- `database_manager.py` - Gestor de base de datos
- `prediccion_wrapper.py` - Integración con ML
- `procesar_imagenes_batch.py` - Procesamiento masivo

#### Configuración
- `nueva_estructura_bd.sql` - Estructura de BD
- `actualizar_bd_hora_ingreso.sql` - Campo HoraIngreso
- `requirements.txt` - Dependencias Python

#### Recursos
- `referencia_PEQUEÑO_calibracion.png` - Imagen de referencia

### 🗄️ Base de Datos

#### Tabla: Participantes
- Datos demográficos (8 campos)
- Auto-generación de ID
- Registro de hora de ingreso

#### Tabla: Trials
- 12 trials por participante
- Figura/Color/Tamaño presentado vs predicho
- Tiempo de respuesta y timestamp
- Ruta de imagen guardada

#### Tabla: Predicciones
- Resultados de visión artificial
- Confianza del modelo ML
- Vinculación con trials

#### Vista: Vista_Comparacion
- Combina Trials + Predicciones
- Calcula automáticamente si es correcto
- Simplifica consultas de análisis

### 🔄 Flujo de Trabajo

1. **Registro** → Participante en BD
2. **Dibujo** → Canvas interactivo (12 trials)
3. **Guardado** → Imagen PNG + Trial en BD
4. **Análisis** → Predicción ML (opcional)
5. **Visualización** → Gráficas y estadísticas
6. **Exportación** → Excel y reportes

### 📊 Datos Generados

#### Imágenes
- **Ubicación:** `datos_usuarios/Usuario_XX/`
- **Formato:** `XX_TRIAL_Figura_Color_Tamaño.png`

#### Base de Datos
- **Participantes:** Datos demográficos y tiempos
- **Trials:** Cada dibujo realizado
- **Predicciones:** Resultados ML (opcional)

#### Exportación
- **Excel:** `registro_participantes.xlsx`

### 🛠️ Solución de Problemas

#### Error: "No module named 'mysql'"
```bash
pip install mysql-connector-python
```

#### Error: "No module named 'kivy.garden.matplotlib'"
```bash
pip install kivy-garden
garden install matplotlib
```

#### Gráficas no aparecen
- Normal si no hay predicciones procesadas
- Las gráficas son opcionales

#### Error: "Column 'HoraIngreso' doesn't exist"
```bash
mysql -u root -p estudio_audio3d < actualizar_bd_hora_ingreso.sql
```

### 🎯 Estado del Proyecto

#### ✅ Completamente Funcional
- Sistema de registro de participantes
- Canvas de dibujo interactivo
- Base de datos MySQL estructurada
- Guardado de imágenes y datos
- Visualización de resultados
- Gráficas de análisis
- Control de sesión
- Registro de tiempos
- Panel de información
- Exportación a Excel

#### 🚀 Mejoras Futuras (Opcionales)
- Predicción automática ML
- Comunicación en tiempo real con app.py
- Integración con MATLAB para audio 3D
- Exportación de resultados a PDF

### 📞 Soporte

Para problemas:
1. Verificar que MySQL esté corriendo
2. Verificar que todas las dependencias estén instaladas
3. Revisar logs en consola
4. Consultar documentación en archivos incluidos

### 🏆 Características Destacadas

- **Interfaz moderna** con temas claro/oscuro
- **Validación robusta** de datos
- **Manejo de errores** completo
- **Exportación automática** de datos
- **Gráficas interactivas** con matplotlib
- **Documentación exhaustiva**
- **Código bien estructurado** y comentado

---

**Versión:** 2.0  
**Fecha:** Diciembre 2025  
**Estado:** ✅ Listo para producción

**Desarrollado para:** Experimentos de Audio 3D  
**Tecnologías:** Python, Kivy, MySQL, matplotlib