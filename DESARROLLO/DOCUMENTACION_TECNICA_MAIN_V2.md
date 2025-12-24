# 📚 DOCUMENTACIÓN TÉCNICA COMPLETA - main_v2.py

## 📅 Fecha: 1 de Diciembre 2025
## 📄 Archivo: DESARROLLO/main_v2.py
## 📏 Tamaño: ~1,850 líneas de código
## 🎯 Propósito: Sistema de adquisición de datos para experimento Audio 3D

---

## 📋 ÍNDICE

1. [Resumen Ejecutivo](#resumen-ejecutivo)
2. [Librerías y Dependencias](#librerías-y-dependencias)
3. [Configuración Global](#configuración-global)
4. [Widgets Personalizados](#widgets-personalizados)
5. [Pantallas (Screens)](#pantallas-screens)
6. [Aplicación Principal](#aplicación-principal)
7. [Flujo de Ejecución](#flujo-de-ejecución)
8. [Base de Datos](#base-de-datos)
9. [Archivos Generados](#archivos-generados)

---

## 1. RESUMEN EJECUTIVO

### Propósito
Sistema de interfaz gráfica para experimentos de Audio 3D que permite:
- Registro de participantes con datos demográficos
- Presentación de 12 trials de dibujo de figuras geométricas
- Captura de dibujos en canvas interactivo
- Almacenamiento en base de datos MySQL
- Visualización de resultados con gráficas
- Registro completo de tiempos de sesión

### Tecnología Principal
- **Framework:** Kivy 2.x (Python GUI framework)
- **Base de Datos:** MySQL (vía mysql-connector-python)
- **Gráficas:** Matplotlib + kivy-garden (opcional)
- **Lenguaje:** Python 3.8+

### Arquitectura
- **Patrón:** MVC (Model-View-Controller)
- **Navegación:** ScreenManager con 5 pantallas
- **Persistencia:** MySQL + archivos PNG
- **Temas:** Claro/Oscuro intercambiables

---

## 2. LIBRERÍAS Y DEPENDENCIAS

### Librerías Estándar de Python
```python
import os              # Manejo de archivos y directorios
import datetime        # Registro de timestamps
import time            # Medición de tiempos de respuesta
```

### Kivy Framework (GUI)
```python
from kivy.app import App                    # Clase base de aplicación
from kivy.uix.boxlayout import BoxLayout    # Layout vertical/horizontal
from kivy.uix.relativelayout import RelativeLayout  # Layout relativo
from kivy.uix.floatlayout import FloatLayout        # Layout flotante
from kivy.uix.button import Button          # Botones
from kivy.uix.slider import Slider          # Sliders
from kivy.uix.label import Label            # Etiquetas de texto
from kivy.uix.modalview import ModalView    # Ventanas modales
from kivy.uix.textinput import TextInput    # Campos de texto
from kivy.uix.scrollview import ScrollView  # Scroll vertical
from kivy.uix.gridlayout import GridLayout  # Layout en cuadrícula
from kivy.uix.screenmanager import ScreenManager, Screen, SlideTransition
from kivy.uix.widget import Widget          # Widget base
```

### Kivy Graphics
```python
from kivy.graphics import Color, Rectangle, Line, RoundedRectangle, Ellipse
from kivy.core.window import Window         # Ventana principal
```

### Kivy Properties
```python
from kivy.properties import ColorProperty, NumericProperty, ListProperty, 
                            ObjectProperty, StringProperty
```

### Kivy Animation
```python
from kivy.animation import Animation        # Animaciones
from kivy.clock import Clock                # Temporizador
```

### Base de Datos (Custom)
```python
from database_manager import DatabaseManager  # Gestor MySQL personalizado
```

### Gráficas (Opcional)
```python
# Intenta dos formas de importación
from kivy.garden.matplotlib.backend_kivyagg import FigureCanvasKivyAgg
# O
from kivy_garden.matplotlib.backend_kivyagg import FigureCanvasKivyAgg

import matplotlib.pyplot as plt
import matplotlib
matplotlib.use('Agg')  # Backend sin GUI
```

**Nota:** Si matplotlib no está disponible, el sistema funciona sin gráficas.

---

## 3. CONFIGURACIÓN GLOBAL

### Secuencias de Trials

#### SECUENCIA_A (12 trials)
Asignada a participantes con ID impar (Usuario_01, Usuario_03, etc.)
```python
SECUENCIA_A = [
    {'figura': 'Círculo', 'color': 'Azul', 'tamaño': 'GRANDE'},
    {'figura': 'Cuadrado', 'color': 'Azul', 'tamaño': 'PEQUEÑO'},
    # ... 10 más
]
```

#### SECUENCIA_B (12 trials)
Asignada a participantes con ID par (Usuario_02, Usuario_04, etc.)
```python
SECUENCIA_B = [
    {'figura': 'Pentágono', 'color': 'Verde', 'tamaño': 'PEQUEÑO'},
    {'figura': 'Triángulo', 'color': 'Verde', 'tamaño': 'GRANDE'},
    # ... 10 más
]
```

**Propósito:** Balancear efectos de orden en el experimento

### Colores RGB
```python
COLORES_RGB = {
    'Rojo': (1, 0, 0, 1),   # RGB normalizado (0-1)
    'Verde': (0, 1, 0, 1),
    'Azul': (0, 0, 1, 1)
}
```

### Temas Visuales

#### THEME_DARK (Tema Oscuro - Por defecto)
```python
THEME_DARK = {
    'bg': (0.04, 0.05, 0.10, 1),           # Fondo principal #0A0E1A
    'canvas_bg': (0.10, 0.14, 0.20, 1),    # Fondo canvas #1A2332
    'button_normal': (0.00, 0.85, 0.64, 1), # Verde brillante #00D9A3
    'text': (1.00, 1.00, 1.00, 1),         # Blanco
    # ... más colores
}
```

#### THEME_LIGHT (Tema Claro)
```python
THEME_LIGHT = {
    'bg': (0.96, 0.97, 0.98, 1),           # Fondo claro #F5F7F9
    'canvas_bg': (0.98, 0.98, 0.99, 1),    # Canvas claro
    'button_normal': (0.13, 0.59, 0.95, 1), # Azul Material
    'text': (0.13, 0.13, 0.13, 1),         # Gris oscuro
    # ... más colores
}
```

---


## 4. WIDGETS PERSONALIZADOS

### 4.1 ModernButton
**Clase:** `ModernButton(Button)`
**Propósito:** Botón con estilo moderno y efectos de animación

**Características:**
- Bordes redondeados (radius=10)
- Animación al presionar (scale down)
- Animación al soltar (scale up)
- Actualizable con temas

**Métodos:**
- `update_rect()` - Actualiza posición del rectángulo de fondo
- `on_button_press()` - Animación al presionar (escala 0.95)
- `on_button_release()` - Animación al soltar (escala 1.0)
- `update_theme(theme)` - Cambia colores según tema

**Uso:**
```python
btn = ModernButton(text="Enviar")
btn.bind(on_press=self.mi_funcion)
```

---

### 4.2 DrawingCanvas
**Clase:** `DrawingCanvas(RelativeLayout)`
**Propósito:** Canvas interactivo para dibujar figuras

**Propiedades:**
- `drawing_color` - Color actual del trazo (ColorProperty)
- `line_width` - Grosor de línea (NumericProperty, default=3)
- `lines` - Lista de trazos dibujados (ListProperty)

**Métodos:**
- `on_touch_down(touch)` - Inicia nuevo trazo al tocar
- `on_touch_move(touch)` - Continúa trazo al mover
- `clear_canvas()` - Limpia todos los trazos
- `export_drawing_with_background(filepath, bg_color)` - Exporta a PNG
- `update_theme(theme)` - Actualiza colores del canvas

**Características Especiales:**
- Recuadro interno para tamaño "PEQUEÑO" (400x400px)
- Bordes redondeados con efecto glow
- Captura color y grosor de cada trazo
- Exportación con fondo blanco para ML

**Uso:**
```python
canvas = DrawingCanvas()
canvas.drawing_color = (1, 0, 0, 1)  # Rojo
canvas.line_width = 5
canvas.export_drawing_with_background("imagen.png", (1,1,1,1))
```

---

### 4.3 TaskCard
**Clase:** `TaskCard(BoxLayout)`
**Propósito:** Tarjeta que muestra la tarea actual

**Propiedades:**
- `figura` - Nombre de la figura (StringProperty)
- `color_nombre` - Color a usar (StringProperty)
- `tamaño` - GRANDE o PEQUEÑO (StringProperty)

**Métodos:**
- `set_task(figura, color, tamaño)` - Actualiza tarea con animación
- `update_graphics()` - Actualiza posición de gráficos

**Características:**
- Color del texto cambia según color de figura
- Animación fade-in al cambiar tarea
- Diseño con bordes redondeados
- Altura dinámica según contenido

**Uso:**
```python
card = TaskCard()
card.set_task("Círculo", "Rojo", "GRANDE")
```

---

## 5. PANTALLAS (SCREENS)

### 5.1 BaseScreen
**Clase:** `BaseScreen(Screen)`
**Propósito:** Clase base para todas las pantallas

**Características:**
- Fondo con color del tema actual
- Método `update_theme()` heredable por todas las pantallas

---

### 5.2 RegistrationScreen
**Clase:** `RegistrationScreen(BaseScreen)`
**Propósito:** Pantalla de registro de participantes

**Campos del Formulario:**
1. ParticipanteID (auto-generado, no editable)
2. Nombre Completo (TextInput)
3. Código Estudiantil (TextInput)
4. Carrera (Dropdown)
5. Edad (TextInput, solo números)
6. Género (Dropdown)
7. Experiencia Audio 3D (Dropdown)
8. Práctica Musical (Dropdown)

**Métodos Principales:**
- `on_enter()` - Genera ID automático al entrar
- `show_carrera_menu()` - Muestra opciones de carrera
- `show_genero_menu()` - Muestra opciones de género
- `show_experiencia_menu()` - Muestra niveles de experiencia
- `show_practica_menu()` - Muestra Sí/No
- `select_option(field, value)` - Guarda opción seleccionada
- `register_user()` - Valida y guarda en BD

**Validaciones:**
- Nombre obligatorio
- Edad obligatoria y numérica
- Todas las opciones deben seleccionarse

**Flujo:**
1. Usuario llena formulario
2. Clic en "Registrar"
3. Validación de campos
4. Guardado en BD
5. Exportación a Excel
6. Navegación a DrawingScreen

---

### 5.3 DrawingScreen
**Clase:** `DrawingScreen(BaseScreen)`
**Propósito:** Pantalla principal de dibujo

**Componentes:**
- **Header:** Título y botón de tema
- **Canvas:** Área de dibujo (70% ancho)
- **Panel Lateral:** (30% ancho)
  - TaskCard (muestra tarea actual)
  - Label de progreso (Trial X/12)
  - Botón "Ver Resultados"
  - Botón "Información"
  - Botón "Nuevo Participante"
- **Toolbar:** Herramientas de dibujo

**Métodos Principales:**
- `create_toolbar()` - Crea barra de herramientas
- `show_color_popup()` - Muestra selector de color
- `show_width_popup()` - Muestra selector de grosor
- `toggle_theme()` - Cambia entre claro/oscuro
- `new_participant()` - Reinicia para nuevo participante
- `on_enter()` - Verifica estado de sesión
- `update_progress(current, total)` - Actualiza "Trial X/12"

**Control de Sesión:**
- Bloquea canvas si `session_completed=True`
- Habilita botón "Nuevo Participante" al terminar
- Previene regreso sin registro

---

### 5.4 PredictionsScreen
**Clase:** `PredictionsScreen(BaseScreen)`
**Propósito:** Pantalla de resultados y análisis

**Componentes:**
- **Header:**
  - Selector de participante (Dropdown)
  - Botón "👥 Todos"
  - Botón refrescar
  - Botón volver
- **Área de Resultados:** (ScrollView)
  - Tarjetas de trials
  - Resumen estadístico
  - Tarjetas de accuracy
  - Gráficas matplotlib

**Métodos Principales:**

#### `load_predictions(instance)`
Carga y muestra trials del participante seleccionado

**Muestra:**
- Tarjetas de cada trial con estado (Correcto/Incorrecto/Pendiente)
- Figura presentada vs predicha
- Tiempo de respuesta
- Resumen con estadísticas
- Tarjetas de accuracy
- Gráficas (si matplotlib disponible)

#### `add_accuracy_cards(participant_id)`
Crea 3 tarjetas de precisión:
- 🔷 Figura (verde)
- 🎨 Color (azul)
- 📏 Tamaño (naranja)

Cada tarjeta muestra:
- Porcentaje grande
- Conteo (correctos/total)
- Borde con color de acento

#### `show_all_users(instance)`
Muestra resumen de TODOS los participantes

**Para cada usuario:**
- ID y nombre
- Total de trials
- Precisión con color según desempeño:
  - Verde: ≥80%
  - Naranja: 50-79%
  - Rojo: <50%
- Tiempo promedio
- Hora de ingreso
- Duración de sesión
- Botón "Ver Detalles"

#### `add_charts(participant_id)`
Agrega gráficas de matplotlib (si disponible)

**Gráficas:**
1. Precisión por categoría (barras)
2. Precisión por tipo de figura (barras con colores dinámicos)

---

### 5.5 InfoScreen
**Clase:** `InfoScreen(BaseScreen)`
**Propósito:** Pantalla informativa del sistema

**Secciones:**
1. 🎯 Descripción General
2. 🔧 Componentes del Sistema
3. 🔄 Flujo de Datos
4. ✨ Características Principales
5. 💻 Tecnologías Utilizadas

**Características:**
- Texto narrativo (no listas de puntos)
- Scroll vertical
- Diseño con tarjetas redondeadas
- Botón "← Volver"

**Método:**
- `create_section(title, content)` - Crea sección con título y contenido

---

### 5.6 CompletionScreen
**Clase:** `CompletionScreen(BaseScreen)`
**Propósito:** Pantalla de finalización de sesión

**Componentes:**
- Título "🎉 ¡Sesión Completada!"
- Mensaje con datos del participante
- Botones:
  - Ver Predicciones
  - Registrar Nuevo Participante
  - Salir

**Métodos:**
- `on_enter()` - Actualiza mensaje y registra hora de finalización
- `new_participant()` - Reinicia sistema
- `exit_app()` - Cierra aplicación

**Funcionalidad Especial:**
- Registra `HoraFinalizacion` en BD
- Calcula duración de sesión
- Muestra duración en mensaje

---

## 6. APLICACIÓN PRINCIPAL

### DrawingApp
**Clase:** `DrawingApp(App)`
**Propósito:** Clase principal de la aplicación Kivy

**Atributos de Clase:**
```python
current_participant_id = None      # ID del participante actual
current_task_index = 0             # Índice del trial actual (0-11)
assigned_sequence = []             # Secuencia A o B asignada
task_start_time = None             # Timestamp de inicio del trial
current_theme = THEME_DARK         # Tema actual
session_completed = False          # Si terminó la sesión
db_manager = None                  # Instancia de DatabaseManager
```

**Métodos Principales:**

#### `build()`
Construye la interfaz de la aplicación

**Crea:**
- ScreenManager con transición SlideTransition
- 5 pantallas: register, drawing, predictions, info, complete
- Conexión a base de datos

**Retorna:** ScreenManager

#### `load_user_session(participant_id)`
Inicia sesión para un participante

**Comportamiento:**
1. Guarda participant_id
2. Determina secuencia (A o B) según número de usuario
3. Resetea índice a 0
4. Llama a `load_next_task()`

**Lógica de secuencia:**
```python
# Usuarios pares → Secuencia B
# Usuarios impares → Secuencia A
user_number = int(participant_id.split('_')[-1])
sequence = SECUENCIA_B if user_number % 2 == 0 else SECUENCIA_A
```

#### `load_next_task()`
Carga el siguiente trial

**Comportamiento:**
1. Verifica si quedan trials
2. Si terminó: marca `session_completed=True` y va a 'complete'
3. Si no: actualiza TaskCard con nueva tarea
4. Actualiza progreso "Trial X/12"
5. Inicia timer con `time.time()`

#### `process_submission()`
Procesa el envío de un dibujo

**Flujo:**
1. Calcula tiempo de respuesta (ms)
2. Crea carpeta del usuario
3. Genera nombre de archivo con formato: `NN_TRIAL_Figura_Color_Tamaño.png`
4. Exporta canvas a PNG con fondo blanco
5. Prepara datos del trial
6. Guarda en BD con `add_trial()`
7. Limpia canvas
8. Incrementa índice
9. Llama a `load_next_task()`

**Formato de archivo:**
```
01_TRIAL_Círculo_Azul_GRANDE.png
02_TRIAL_Cuadrado_Verde_PEQUEÑO.png
...
```

#### `on_stop()`
Se ejecuta al cerrar la aplicación

**Comportamiento:**
- Cierra conexión a BD con `db_manager.close()`

---

## 7. FLUJO DE EJECUCIÓN

### Inicio de Aplicación
```
DrawingApp.build()
  ├── Crea ScreenManager
  ├── Agrega 5 pantallas
  ├── Conecta a MySQL
  └── Muestra RegistrationScreen
```

### Registro de Participante
```
RegistrationScreen
  ├── Usuario llena formulario
  ├── Valida campos
  ├── Genera ID automático (Usuario_XX)
  ├── Guarda en BD (add_participant)
  │   ├── Registra HoraIngreso
  │   └── Exporta a Excel
  └── Llama a load_user_session()
```

### Sesión de Dibujo
```
DrawingScreen
  ├── load_next_task() muestra tarea
  ├── Usuario dibuja en canvas
  ├── Usuario presiona "ENVIAR"
  ├── process_submission()
  │   ├── Guarda PNG (formato: NN_TRIAL_Figura_Color_Tamaño.png)
  │   ├── Registra trial en BD
  │   └── Limpia canvas
  └── Repite 12 veces
```

### Finalización
```
CompletionScreen
  ├── Marca session_completed=True
  ├── Registra HoraFinalizacion en BD
  ├── Calcula duración de sesión
  ├── Muestra resumen
  └── Opciones:
      ├── Ver Resultados → PredictionsScreen
      ├── Nuevo Participante → RegistrationScreen
      └── Salir → Cierra app
```

### Visualización de Resultados
```
PredictionsScreen
  ├── Carga trials del participante
  ├── Muestra tarjetas de cada trial
  ├── Calcula estadísticas
  ├── Muestra tarjetas de accuracy
  ├── Genera gráficas (si matplotlib disponible)
  └── Opción "👥 Todos" para ver todos los usuarios
```

---

## 8. BASE DE DATOS

### Conexión
```python
self.db_manager = DatabaseManager()
# Conecta a: localhost, usuario: root, BD: estudio_audio3d
```

### Tablas Utilizadas

#### Participantes
- ParticipanteID (PK)
- Nombre
- CodigoEstudiantil
- Carrera
- Edad
- Genero
- ExperienciaAudio3D
- PracticaMusical
- FechaRegistro
- HoraIngreso
- HoraFinalizacion

#### Trials
- TrialID (PK, auto-increment)
- ParticipanteID (FK)
- SesionID
- FiguraPresentada
- ColorPresentado
- TamañoPresentado
- TiempoRespuesta_ms
- Timestamp
- RutaImagen

#### Predicciones
- PrediccionID (PK, auto-increment)
- TrialID (FK)
- ParticipanteID (FK)
- FiguraPredicha
- ColorPredicho
- TamañoPredicho
- AreaPixeles
- Timestamp

### Métodos Utilizados
- `add_participant(data)` - Inserta participante
- `add_trial(data)` - Inserta trial
- `get_trials_and_predictions(participant_id)` - Obtiene trials con predicciones
- `get_accuracy_by_category(participant_id)` - Precisión por categoría
- `get_accuracy_by_shape(participant_id)` - Precisión por figura
- `get_all_participants_summary()` - Resumen de todos
- `get_next_participant_id()` - Genera siguiente ID
- `export_participants_to_excel()` - Exporta a Excel

---

## 9. ARCHIVOS GENERADOS

### Estructura de Carpetas
```
datos_usuarios/
├── Usuario_01/
│   ├── 01_TRIAL_Círculo_Azul_GRANDE.png
│   ├── 02_TRIAL_Cuadrado_Verde_PEQUEÑO.png
│   └── ... (12 archivos PNG)
├── Usuario_02/
│   └── ... (12 archivos PNG)
└── ...
```

### Formato de Nombres
```
NN_TRIAL_Figura_Color_Tamaño.png

Donde:
- NN = Número de trial con 2 dígitos (01-12)
- Figura = Círculo, Cuadrado, Triángulo, Pentágono
- Color = Rojo, Verde, Azul
- Tamaño = GRANDE, PEQUEÑO
```

**Ejemplo:**
```
01_TRIAL_Círculo_Azul_GRANDE.png
02_TRIAL_Cuadrado_Verde_PEQUEÑO.png
03_TRIAL_Triángulo_Rojo_GRANDE.png
```

### Archivo Excel
```
registro_participantes.xlsx
```
Contiene todos los participantes registrados, actualizado automáticamente.

---

## 10. CARACTERÍSTICAS TÉCNICAS

### Resolución de Canvas
- **Canvas completo:** 800x600 px
- **Recuadro PEQUEÑO:** 400x400 px (centrado)

### Formato de Imágenes
- **Formato:** PNG
- **Fondo:** Blanco (1, 1, 1, 1)
- **Contenido:** Trazos del usuario

### Tiempos Registrados
- **HoraIngreso:** Al registrar participante
- **HoraFinalizacion:** Al completar 12 trials
- **TiempoRespuesta_ms:** Por cada trial (precisión de milisegundos)

### Temas
- **Tema Oscuro:** Por defecto, estilo moderno
- **Tema Claro:** Alternativo, estilo Material Design
- **Toggle:** Botón en header de DrawingScreen

---

## 11. DEPENDENCIAS EXTERNAS

### Requeridas
- Python 3.8+
- Kivy 2.x
- mysql-connector-python
- pandas (para exportación Excel)

### Opcionales
- matplotlib (para gráficas)
- kivy-garden (para integración matplotlib)

### Instalación
```bash
pip install kivy mysql-connector-python pandas
pip install kivy_garden.matplotlib  # Opcional
```

---

**Documento creado:** 1 de Diciembre 2025  
**Versión:** 1.0  
**Estado:** Completo

