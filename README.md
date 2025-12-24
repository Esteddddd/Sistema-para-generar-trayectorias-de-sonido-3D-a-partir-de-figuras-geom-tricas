# 🎨 Sistema de Adquisición de Datos - Audio 3D

Sistema completo para experimentos de dibujo geométrico con análisis ML y reproducción de audio espacial.

## 🚀 Inicio Rápido

### Ejecutar Aplicación
```bash
cd DESARROLLO
python main_kivy_modern.py
```

## ✨ Características

- ✅ **Interfaz moderna** con canvas de dibujo funcional
- ✅ **Registro automático** de participantes (Usuario_01, Usuario_02...)
- ✅ **Base de datos MySQL** con exportación a Excel
- ✅ **12 trials por secuencia** (A o B)
- ✅ **Guardado de imágenes** PNG de cada dibujo
- ✅ **Estable y sin bloqueos**

## 📦 Instalación

### 1. Dependencias
```bash
pip install kivy pillow mysql-connector-python pandas openpyxl
```

### 2. MySQL
- Instalar XAMPP: https://www.apachefriends.org/
- Iniciar módulo MySQL
- Crear base de datos:
```bash
mysql -u root -p12345 -e "CREATE DATABASE estudio_audio3d"
mysql -u root -p12345 estudio_audio3d < DESARROLLO/nueva_estructura_bd.sql
```

## 📖 Uso

### 1. Registrar Participante
- Clic en "👤 Registrar"
- Completar formulario (ID automático)
- Clic en "Registrar"

### 2. Realizar Experimento
- Leer instrucción (ej: "Dibuje un círculo azul grande")
- Dibujar con el mouse en el canvas
- Clic en "📤 Enviar"
- Repetir 12 veces

### 3. Nueva Sesión
- Clic en "🔄 Nuevo" para otro participante

## 📁 Aplicaciones Disponibles

### main_kivy_modern.py ⭐ **RECOMENDADO**
Interfaz moderna con estilo Flet, canvas funcional, estable.

### main_v2.py
Versión completa con panel de bienvenida, modo claro/oscuro, todas las características.

### app_flet_completa.py
Versión Flet (NO USAR - tiene bugs de renderizado en Windows).

## 📚 Documentación

- **Documentación completa:** `DESARROLLO/DOCUMENTACION_COMPLETA.md`
- **Guía de aplicaciones:** `DESARROLLO/README_APLICACIONES.md`
- **Instalación MySQL:** `DESARROLLO/INSTALAR_MYSQL.md`
- **Integración ML:** `DESARROLLO/README_INTEGRACION.md`

## 🗄️ Estructura de Datos

### Participantes
- ID, Nombre, Código, Carrera, Edad, Género
- Experiencia Audio 3D, Práctica Musical
- Secuencia asignada (A o B)

### Trials
- Figura, Color, Tamaño presentados
- Tiempo de respuesta
- Ruta de imagen guardada

### Imágenes
- Ubicación: `DESARROLLO/datos_usuarios/`
- Formato: `Usuario_XX_trial_Y_TIMESTAMP.png`

## 🎨 Secuencias

### Secuencia A (12 trials)
Círculo Azul Grande → Cuadrado Azul Pequeño → Triángulo Azul Grande → ...

### Secuencia B (12 trials)
Pentágono Verde Pequeño → Triángulo Verde Grande → Cuadrado Verde Pequeño → ...

## 🐛 Solución de Problemas

### Error de conexión MySQL
```bash
# Verificar que MySQL esté corriendo
# En XAMPP: Iniciar módulo MySQL
```

### Canvas no dibuja
- Registrar un participante primero
- El canvas se habilita después del registro

### Aplicación se bloquea
- NO usar `app_flet_completa.py`
- Usar `main_kivy_modern.py` (estable)

## 📞 Soporte

Ver logs en consola para mensajes de error.

Verificar sistema:
```bash
python --version  # Debe ser 3.11+
pip list | grep kivy
mysql -u root -p12345 -e "SHOW DATABASES;"
```

---

**Versión:** 1.0  
**Estado:** ✅ Funcional  
**Última actualización:** 26 de Noviembre 2025
