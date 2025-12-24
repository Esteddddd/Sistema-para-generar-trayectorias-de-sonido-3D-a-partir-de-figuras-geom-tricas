"""
Sistema de Adquisición de Datos - Aplicación Principal
======================================================

IMPORTANTE: Antes de ejecutar, instalar dependencias:
    pip install -r requirements.txt

Para gráficas (opcional):
    pip install kivy-garden
    garden install matplotlib

Aplicación Kivy para experimentos de audio 3D que permite el registro de participantes
y la captura de dibujos de figuras geométricas con análisis posterior.

Funcionalidades principales:
- Registro completo de participantes con datos demográficos
- Canvas de dibujo interactivo para figuras geométricas
- Sistema de 12 trials por sesión con secuencias predefinidas
- Guardado automático de imágenes en formato PNG
- Almacenamiento de datos en base de datos MySQL
- Visualización de resultados con gráficas matplotlib
- Interfaz moderna con temas claro/oscuro
- Control de flujo de sesión y validaciones

Arquitectura:
- DrawingApp: Aplicación principal y gestor de pantallas
- RegistrationScreen: Pantalla de registro de participantes
- DrawingScreen: Pantalla principal con canvas de dibujo
- PredictionsScreen: Visualización de resultados y estadísticas
- CompletionScreen: Pantalla de finalización de sesión
- InfoScreen: Panel informativo del sistema

Componentes clave:
- DrawingCanvas: Widget personalizado para captura de dibujos
- TaskCard: Tarjeta animada con instrucciones de trial
- ModernButton: Botón personalizado con efectos visuales
- DatabaseManager: Gestor de operaciones de base de datos

Flujo de trabajo:
1. Registro de participante (8 campos demográficos)
2. Asignación automática de secuencia A o B (12 trials)
3. Para cada trial:
   - Mostrar instrucción (figura, color, tamaño)
   - Capturar dibujo en canvas
   - Guardar imagen PNG con nomenclatura estándar
   - Registrar trial en base de datos
   - Avanzar automáticamente al siguiente
4. Finalización con opción de ver resultados

Características técnicas:
- Interfaz responsiva con layouts flexibles
- Animaciones suaves y transiciones
- Manejo robusto de errores y validaciones
- Exportación automática a Excel
- Integración con matplotlib para gráficas
- Soporte para temas visuales personalizables

Dependencias:
- Kivy: Framework de interfaz gráfica
- MySQL: Base de datos para almacenamiento
- matplotlib: Generación de gráficas (opcional)
- pandas/openpyxl: Exportación de datos

Uso:
    python main_v2.py

Configuración:
- Requiere MySQL corriendo en localhost
- Base de datos 'estudio_audio3d' configurada
- Carpeta 'datos_usuarios/' para imágenes

Última actualización: Diciembre 2025
"""

import os
import datetime
import time
from kivy.app import App
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.relativelayout import RelativeLayout
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.button import Button
from kivy.uix.slider import Slider
from kivy.uix.label import Label
from kivy.uix.modalview import ModalView
from kivy.uix.textinput import TextInput
from kivy.uix.scrollview import ScrollView
from kivy.uix.gridlayout import GridLayout
from kivy.uix.screenmanager import ScreenManager, Screen, SlideTransition
from kivy.uix.widget import Widget
from kivy.graphics import Color, Rectangle, Line, RoundedRectangle, Ellipse
from kivy.core.window import Window
from kivy.properties import ColorProperty, NumericProperty, ListProperty, ObjectProperty, StringProperty
from kivy.animation import Animation
from kivy.clock import Clock

from database_manager import DatabaseManager

# Importaciones opcionales para gráficas
GRAFICAS_DISPONIBLES = False
try:
    # Intentar importación con punto (garden install)
    from kivy.garden.matplotlib.backend_kivyagg import FigureCanvasKivyAgg
    import matplotlib.pyplot as plt
    import matplotlib
    matplotlib.use('Agg')
    GRAFICAS_DISPONIBLES = True
    print(" Matplotlib disponible - Gráficas habilitadas")
except ImportError:
    try:
        # Intentar importación con guión bajo (pip install)
        from kivy_garden.matplotlib.backend_kivyagg import FigureCanvasKivyAgg
        import matplotlib.pyplot as plt
        import matplotlib
        matplotlib.use('Agg')
        GRAFICAS_DISPONIBLES = True
        print(" Matplotlib disponible - Gráficas habilitadas")
    except ImportError:
        print("  Matplotlib no disponible - Gráficas deshabilitadas")
        print(" Para habilitar gráficas, ejecuta:")
        print("   pip install kivy_garden.matplotlib")

# ==============================================================================
# CONFIGURACIÓN
# ==============================================================================
SECUENCIA_A = [
    {'figura': 'Círculo', 'color': 'Azul', 'tamaño': 'GRANDE'},
    {'figura': 'Cuadrado', 'color': 'Azul', 'tamaño': 'PEQUEÑO'},
    {'figura': 'Triángulo', 'color': 'Azul', 'tamaño': 'GRANDE'},
    {'figura': 'Pentágono', 'color': 'Azul', 'tamaño': 'PEQUEÑO'},
    {'figura': 'Cuadrado', 'color': 'Verde', 'tamaño': 'GRANDE'},
    {'figura': 'Pentágono', 'color': 'Verde', 'tamaño': 'PEQUEÑO'},
    {'figura': 'Círculo', 'color': 'Verde', 'tamaño': 'GRANDE'},
    {'figura': 'Triángulo', 'color': 'Verde', 'tamaño': 'PEQUEÑO'},
    {'figura': 'Triángulo', 'color': 'Rojo', 'tamaño': 'GRANDE'},
    {'figura': 'Círculo', 'color': 'Rojo', 'tamaño': 'PEQUEÑO'},
    {'figura': 'Pentágono', 'color': 'Rojo', 'tamaño': 'GRANDE'},
    {'figura': 'Cuadrado', 'color': 'Rojo', 'tamaño': 'PEQUEÑO'},
]

SECUENCIA_B = [
    {'figura': 'Pentágono', 'color': 'Verde', 'tamaño': 'PEQUEÑO'},
    {'figura': 'Triángulo', 'color': 'Verde', 'tamaño': 'GRANDE'},
    {'figura': 'Cuadrado', 'color': 'Verde', 'tamaño': 'PEQUEÑO'},
    {'figura': 'Círculo', 'color': 'Verde', 'tamaño': 'GRANDE'},
    {'figura': 'Círculo', 'color': 'Rojo', 'tamaño': 'PEQUEÑO'},
    {'figura': 'Cuadrado', 'color': 'Rojo', 'tamaño': 'GRANDE'},
    {'figura': 'Triángulo', 'color': 'Rojo', 'tamaño': 'PEQUEÑO'},
    {'figura': 'Pentágono', 'color': 'Rojo', 'tamaño': 'GRANDE'},
    {'figura': 'Cuadrado', 'color': 'Azul', 'tamaño': 'PEQUEÑO'},
    {'figura': 'Pentágono', 'color': 'Azul', 'tamaño': 'GRANDE'},
    {'figura': 'Círculo', 'color': 'Azul', 'tamaño': 'PEQUEÑO'},
    {'figura': 'Triángulo', 'color': 'Azul', 'tamaño': 'GRANDE'},
]

COLORES_RGB = {'Rojo': (1, 0, 0, 1), 'Verde': (0, 1, 0, 1), 'Azul': (0, 0, 1, 1)}

# Temas mejorados con gradientes y efectos
# Tema Oscuro Moderno (estilo Flet)
THEME_DARK = {
    'bg': (0.04, 0.05, 0.10, 1),              # #0A0E1A - Fondo principal
    'bg_gradient': (0.08, 0.11, 0.18, 1),     # #141B2D - Fondo secundario
    'canvas_bg': (0.10, 0.14, 0.20, 1),       # #1A2332 - Fondo canvas
    'canvas_inner': (0.14, 0.20, 0.28, 1),    # #243447 - Canvas interno
    'canvas_border': (0.17, 0.24, 0.31, 1),   # #2C3E50 - Bordes
    'button_normal': (0.00, 0.85, 0.64, 1),   # #00D9A3 - Verde brillante
    'button_hover': (0.00, 0.95, 0.74, 1),    # Verde más brillante
    'button_down': (0.00, 0.75, 0.54, 1),     # Verde más oscuro
    'button_send': (0.00, 0.90, 0.46, 1),     # #00E676 - Verde éxito
    'text': (1.00, 1.00, 1.00, 1),            # #FFFFFF - Texto principal
    'text_dim': (0.69, 0.75, 0.77, 1),        # #B0BEC5 - Texto secundario
    'panel_bg': (0.06, 0.08, 0.10, 1),        # #0F1419 - Panel lateral
    'panel_border': (0.17, 0.24, 0.31, 1),    # #2C3E50 - Bordes
    'accent': (0.00, 0.85, 0.64, 1),          # #00D9A3 - Acento primario
    'success': (0.00, 0.90, 0.46, 1),         # #00E676 - Verde éxito
    'warning': (1.00, 0.72, 0.30, 1),         # #FFB74D - Naranja advertencia
    'error': (1.00, 0.32, 0.32, 1),           # #FF5252 - Rojo error
}

# Tema Claro Moderno (estilo Flet)
THEME_LIGHT = {
    'bg': (0.96, 0.97, 0.98, 1),              # #F5F7FA - Fondo principal
    'bg_gradient': (1.00, 1.00, 1.00, 1),     # #FFFFFF - Fondo secundario
    'canvas_bg': (0.98, 0.98, 0.99, 1),       # #FAFBFC - Fondo canvas
    'canvas_inner': (0.91, 0.92, 0.94, 1),    # #E8EAF0 - Canvas interno
    'canvas_border': (0.88, 0.88, 0.88, 1),   # #E0E0E0 - Bordes
    'button_normal': (0.13, 0.59, 0.95, 1),   # #2196F3 - Azul material
    'button_hover': (0.23, 0.69, 1.00, 1),    # Azul más brillante
    'button_down': (0.03, 0.49, 0.85, 1),     # Azul más oscuro
    'button_send': (0.30, 0.69, 0.31, 1),     # #4CAF50 - Verde éxito
    'text': (0.13, 0.13, 0.13, 1),            # #212121 - Texto principal
    'text_dim': (0.46, 0.46, 0.46, 1),        # #757575 - Texto secundario
    'panel_bg': (0.94, 0.95, 0.96, 1),        # #F0F2F5 - Panel lateral
    'panel_border': (0.88, 0.88, 0.88, 1),    # #E0E0E0 - Bordes
    'accent': (0.13, 0.59, 0.95, 1),          # #2196F3 - Acento primario
    'success': (0.30, 0.69, 0.31, 1),         # #4CAF50 - Verde éxito
    'warning': (1.00, 0.60, 0.00, 1),         # #FF9800 - Naranja advertencia
    'error': (0.96, 0.26, 0.21, 1),           # #F44336 - Rojo error
}

# ==============================================================================
# WIDGETS PERSONALIZADOS
# ==============================================================================

class ModernButton(Button):
    """Botón moderno con efectos hover y animaciones (estilo Flet)"""
    def __init__(self, bg_color=None, **kwargs):
        super().__init__(**kwargs)
        self.background_normal = ''
        self.background_down = ''
        # Usar color del tema si no se especifica
        self.bg_color_value = bg_color if bg_color else THEME_DARK['button_normal']
        self.background_color = self.bg_color_value
        self.color = THEME_DARK['text']
        self.font_size = '15sp'
        self.bold = True
        self.size_hint_y = None
        self.height = 48
        
        with self.canvas.before:
            self.bg_color = Color(*self.background_color)
            self.bg_rect = RoundedRectangle(size=self.size, pos=self.pos, radius=[10])
        
        self.bind(pos=self.update_rect, size=self.update_rect)
        self.bind(on_press=self.on_button_press)
        self.bind(on_release=self.on_button_release)
    
    def update_rect(self, *args):
        self.bg_rect.pos = self.pos
        self.bg_rect.size = self.size
    
    def on_button_press(self, instance):
        anim = Animation(background_color=self.background_color, duration=0.1)
        anim.start(self)
    
    def on_button_release(self, instance):
        anim = Animation(background_color=(0.3, 0.6, 0.9, 1), duration=0.1)
        anim.start(self)
    
    def update_theme(self, theme):
        self.background_color = theme['button_normal']
        self.color = theme['text']
        self.bg_color.rgba = self.background_color


class DrawingCanvas(RelativeLayout):
    """Canvas de dibujo mejorado con efectos visuales"""
    drawing_color = ColorProperty([1, 1, 1, 1])
    line_width = NumericProperty(3)
    
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.lines = []
        self.current_theme = THEME_DARK
        
        with self.canvas.before:
            # Borde exterior con efecto glow
            self.border_color = Color(*self.current_theme['canvas_border'])
            self.border_rect = RoundedRectangle(
                size=(self.width + 4, self.height + 4),
                pos=(self.x - 2, self.y - 2),
                radius=[18]
            )
            
            # Fondo del canvas
            self.bg_color = Color(*self.current_theme['canvas_bg'])
            self.rect = RoundedRectangle(size=self.size, pos=self.pos, radius=[15])
            
            # Recuadro interno para PEQUEÑO con borde sutil
            self.inner_border_color = Color(*(list(self.current_theme['canvas_border'])[:3] + [0.3]))
            self.small_area_border = Line(
                rounded_rectangle=(
                    self.x + self.width * 0.3, self.y + self.height * 0.3,
                    self.width * 0.4, self.height * 0.4, 10
                ),
                width=2
            )
            
            self.inner_color = Color(*self.current_theme['canvas_inner'])
            self.small_area_rect = RoundedRectangle(
                size=(self.width * 0.4, self.height * 0.4),
                pos=(self.x + self.width * 0.3, self.y + self.height * 0.3),
                radius=[10]
            )
        
        self.bind(pos=self.update_rect, size=self.update_rect)
    
    def update_rect(self, *args):
        self.border_rect.pos = (self.x - 2, self.y - 2)
        self.border_rect.size = (self.width + 4, self.height + 4)
        self.rect.pos = self.pos
        self.rect.size = self.size
        
        # Actualizar recuadro pequeño
        small_w = self.width * 0.4
        small_h = self.height * 0.4
        small_x = self.x + self.width * 0.3
        small_y = self.y + self.height * 0.3
        
        self.small_area_rect.size = (small_w, small_h)
        self.small_area_rect.pos = (small_x, small_y)
        self.small_area_border.rounded_rectangle = (small_x, small_y, small_w, small_h, 10)
    
    def on_touch_down(self, touch):
        if self.collide_point(*touch.pos):
            local_pos = self.to_local(*touch.pos)
            with self.canvas:
                color = Color(rgba=self.drawing_color)
                line = Line(points=(local_pos[0], local_pos[1]), width=self.line_width, cap='round', joint='round')
                touch.ud['line'] = line
                self.lines.append({'color': color, 'line': line})
            return True
    
    def on_touch_move(self, touch):
        if self.collide_point(*touch.pos) and 'line' in touch.ud:
            local_pos = self.to_local(*touch.pos)
            touch.ud['line'].points += (local_pos[0], local_pos[1])
            return True
    
    def clear_canvas(self):
        self.canvas.clear()
        self.lines = []
        with self.canvas.before:
            self.border_color = Color(*self.current_theme['canvas_border'])
            self.border_rect = RoundedRectangle(
                size=(self.width + 4, self.height + 4),
                pos=(self.x - 2, self.y - 2),
                radius=[18]
            )
            self.bg_color = Color(*self.current_theme['canvas_bg'])
            self.rect = RoundedRectangle(size=self.size, pos=self.pos, radius=[15])
            self.inner_border_color = Color(*(list(self.current_theme['canvas_border'])[:3] + [0.3]))
            self.small_area_border = Line(
                rounded_rectangle=(
                    self.x + self.width * 0.3, self.y + self.height * 0.3,
                    self.width * 0.4, self.height * 0.4, 10
                ),
                width=2
            )
            self.inner_color = Color(*self.current_theme['canvas_inner'])
            self.small_area_rect = RoundedRectangle(
                size=(self.width * 0.4, self.height * 0.4),
                pos=(self.x + self.width * 0.3, self.y + self.height * 0.3),
                radius=[10]
            )
        self.update_rect()
    
    def update_theme(self, theme):
        self.current_theme = theme
        self.bg_color.rgba = theme['canvas_bg']
        self.inner_color.rgba = theme['canvas_inner']
        self.border_color.rgba = theme['canvas_border']
        self.inner_border_color.rgba = list(theme['canvas_border'])[:3] + [0.3]
    
    def export_drawing_with_background(self, filepath, bg_color=(1, 1, 1, 1)):
        """Exporta el dibujo"""
        export_widget = Widget(size=self.size)
        with export_widget.canvas:
            Color(*bg_color)
            Rectangle(size=self.size, pos=(0, 0))
            for stroke in self.lines:
                Color(*stroke['color'].rgba)
                Line(points=stroke['line'].points, width=stroke['line'].width,
                     cap=stroke['line'].cap, joint=stroke['line'].joint)
        export_widget.export_to_png(filepath)


class TaskCard(BoxLayout):
    """Tarjeta moderna para mostrar la tarea actual"""
    figura = StringProperty("")
    color_nombre = StringProperty("")
    tamaño = StringProperty("")
    
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.orientation = 'vertical'
        self.padding = 20
        self.spacing = 15
        self.size_hint_y = None
        self.height = 250
        
        with self.canvas.before:
            self.bg_color = Color(0.12, 0.12, 0.18, 1)
            self.bg_rect = RoundedRectangle(size=self.size, pos=self.pos, radius=[15])
            # Borde sutil
            self.border_color = Color(0.3, 0.3, 0.4, 0.5)
            self.border_line = Line(rounded_rectangle=(self.x, self.y, self.width, self.height, 15), width=1.5)
        
        self.bind(pos=self.update_graphics, size=self.update_graphics)
        
        # Título
        title = Label(
            text="[b]TAREA ACTUAL[/b]",
            markup=True,
            font_size='18sp',
            size_hint_y=None,
            height=30,
            color=(0.6, 0.6, 0.65, 1)
        )
        self.add_widget(title)
        
        # Figura
        self.figura_label = Label(
            text="",
            font_size='32sp',
            bold=True,
            size_hint_y=None,
            height=50,
            color=(0.95, 0.95, 0.98, 1)
        )
        self.add_widget(self.figura_label)
        
        # Color
        self.color_label = Label(
            text="",
            font_size='28sp',
            size_hint_y=None,
            height=40,
            color=(0.95, 0.95, 0.98, 1)
        )
        self.add_widget(self.color_label)
        
        # Tamaño
        self.tamaño_label = Label(
            text="",
            font_size='32sp',
            bold=True,
            size_hint_y=None,
            height=50,
            color=(0.95, 0.95, 0.98, 1)
        )
        self.add_widget(self.tamaño_label)
        
        # Instrucción
        self.instruccion = Label(
            text="[i]Dibuja la figura con el color\ny tamaño indicados[/i]",
            markup=True,
            font_size='14sp',
            size_hint_y=None,
            height=40,
            color=(0.6, 0.6, 0.65, 1),
            halign='center'
        )
        self.instruccion.bind(size=self.instruccion.setter('text_size'))
        self.add_widget(self.instruccion)
    
    def update_graphics(self, *args):
        self.bg_rect.pos = self.pos
        self.bg_rect.size = self.size
        self.border_line.rounded_rectangle = (self.x, self.y, self.width, self.height, 15)
    
    def set_task(self, figura, color, tamaño):
        self.figura_label.text = figura
        self.color_label.text = color
        self.tamaño_label.text = tamaño
        
        # Cambiar color del texto según el color de la figura
        color_rgb = COLORES_RGB.get(color, (0.95, 0.95, 0.98, 1))
        self.color_label.color = color_rgb
        
        # Animar entrada
        self.opacity = 0
        anim = Animation(opacity=1, duration=0.3)
        anim.start(self)


# ==============================================================================
# PANTALLAS
# ==============================================================================

class BaseScreen(Screen):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.current_theme = THEME_DARK
        with self.canvas.before:
            self.bg_color = Color(*self.current_theme['bg'])
            self.bg_rect = Rectangle(size=self.size, pos=self.pos)
        self.bind(size=lambda *x: setattr(self.bg_rect, 'size', self.size))
    
    def update_theme(self, theme):
        self.current_theme = theme
        self.bg_color.rgba = theme['bg']


class DrawingScreen(BaseScreen):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        
        main_layout = BoxLayout(orientation='vertical', padding=0, spacing=0)
        
        # HEADER con gradiente
        header = BoxLayout(orientation='horizontal', size_hint_y=None, height=70, padding=(20, 10))
        with header.canvas.before:
            Color(0.12, 0.12, 0.18, 1)
            self.header_rect = Rectangle(size=header.size, pos=header.pos)
        header.bind(pos=lambda *x: setattr(self.header_rect, 'pos', header.pos),
                   size=lambda *x: setattr(self.header_rect, 'size', header.size))
        
        self.title_label = Label(
            text="[b]🎨 Sistema de Reconocimiento de Figuras[/b]",
            markup=True,
            font_size='22sp',
            color=(0.95, 0.95, 0.98, 1),
            halign='left',
            valign='middle'
        )
        self.title_label.bind(size=self.title_label.setter('text_size'))
        
        self.theme_button = ModernButton(text="☀️ Claro", size_hint_x=None, width=120)
        self.theme_button.bind(on_press=self.toggle_theme)
        
        header.add_widget(self.title_label)
        header.add_widget(self.theme_button)
        
        # CONTENIDO
        content = BoxLayout(orientation='horizontal', padding=20, spacing=20)
        
        # CANVAS AREA
        canvas_area = BoxLayout(orientation='vertical', size_hint_x=0.7, spacing=15)
        
        self.drawing_canvas = DrawingCanvas()
        canvas_area.add_widget(self.drawing_canvas)
        
        # TOOLBAR
        toolbar = self.create_toolbar()
        canvas_area.add_widget(toolbar)
        
        # PANEL LATERAL
        side_panel = BoxLayout(orientation='vertical', size_hint_x=0.3, spacing=12)
        
        self.task_card = TaskCard()
        side_panel.add_widget(self.task_card)
        
        # Progreso
        self.progress_label = Label(
            text="Trial 0/12",
            font_size='16sp',
            size_hint_y=None,
            height=30,
            color=(0.7, 0.7, 0.75, 1)
        )
        side_panel.add_widget(self.progress_label)
        
        # Botón ver resultados
        btn_predictions = ModernButton(text="📊 Ver Resultados")
        btn_predictions.bind(on_press=lambda x: setattr(App.get_running_app().root, 'current', 'predictions'))
        side_panel.add_widget(btn_predictions)
        
        # Botón información del sistema
        btn_info = ModernButton(text="ℹ️ Información")
        btn_info.bind(on_press=lambda x: setattr(App.get_running_app().root, 'current', 'info'))
        side_panel.add_widget(btn_info)
        
        # Botón nuevo participante
        self.btn_new_participant = ModernButton(text="👤 Nuevo Participante")
        self.btn_new_participant.background_color = (0.3, 0.6, 0.3, 1)
        self.btn_new_participant.bind(on_press=self.new_participant)
        self.btn_new_participant.disabled = True  # Deshabilitado hasta completar
        self.btn_new_participant.opacity = 0.5
        side_panel.add_widget(self.btn_new_participant)
        
        content.add_widget(canvas_area)
        content.add_widget(side_panel)
        
        main_layout.add_widget(header)
        main_layout.add_widget(content)
        
        self.add_widget(main_layout)
        self.toolbar_buttons = []
    
    def create_toolbar(self):
        toolbar = BoxLayout(size_hint_y=None, height=60, spacing=10)
        
        btn_color = ModernButton(text=" Color")
        btn_color.bind(on_press=self.show_color_popup)
        
        btn_width = ModernButton(text=" Grosor")
        btn_width.bind(on_press=self.show_width_popup)
        
        btn_clear = ModernButton(text=" Limpiar")
        btn_clear.bind(on_press=lambda x: self.drawing_canvas.clear_canvas())
        
        btn_send = ModernButton(text=" ENVIAR")
        btn_send.background_color = (0.2, 0.6, 0.95, 1)
        btn_send.bind(on_press=lambda x: App.get_running_app().process_submission())
        
        self.toolbar_buttons = [btn_color, btn_width, btn_clear, btn_send]
        
        toolbar.add_widget(btn_color)
        toolbar.add_widget(btn_width)
        toolbar.add_widget(btn_send)
        toolbar.add_widget(btn_clear)
        
        return toolbar
    
    def show_color_popup(self, instance):
        content = BoxLayout(orientation='vertical', padding=20, spacing=10)
        for name, color_val in COLORES_RGB.items():
            btn = Button(background_color=color_val, text=name, size_hint_y=None, height=50)
            btn.bind(on_press=lambda x, c=color_val: self.change_color(c, x))
            content.add_widget(btn)
        popup = ModalView(size_hint=(0.3, 0.4), auto_dismiss=True)
        popup.add_widget(content)
        self.current_popup = popup
        popup.open()
    
    def show_width_popup(self, instance):
        content = BoxLayout(padding=20, spacing=20)
        slider = Slider(min=1, max=20, value=3)
        slider.bind(value=lambda x, v: setattr(self.drawing_canvas, 'line_width', v))
        content.add_widget(slider)
        popup = ModalView(size_hint=(0.5, 0.15), auto_dismiss=True)
        popup.add_widget(content)
        popup.open()
    
    def change_color(self, color, instance):
        self.drawing_canvas.drawing_color = color
        self.current_popup.dismiss()
    
    def toggle_theme(self, instance):
        app = App.get_running_app()
        if app.current_theme == THEME_DARK:
            app.current_theme = THEME_LIGHT
            self.theme_button.text = " Oscuro"
        else:
            app.current_theme = THEME_DARK
            self.theme_button.text = " Claro"
        
        self.update_theme(app.current_theme)
        self.drawing_canvas.update_theme(app.current_theme)
        for btn in self.toolbar_buttons:
            btn.update_theme(app.current_theme)
        self.theme_button.update_theme(app.current_theme)
        self.title_label.color = app.current_theme['text']
    
    def new_participant(self, instance):
        """Reinicia para nuevo participante"""
        app = App.get_running_app()
        app.session_completed = False
        app.current_participant_id = None
        app.current_task_index = 0
        app.assigned_sequence = []
        app.task_start_time = None
        self.btn_new_participant.disabled = True
        self.btn_new_participant.opacity = 0.5
        app.root.current = 'register'
        print(" Listo para nuevo participante")
    
    def on_enter(self):
        """Verificar si la sesión está completada"""
        app = App.get_running_app()
        if app.session_completed and app.current_participant_id:
            # Bloquear canvas si ya terminó
            for btn in self.toolbar_buttons:
                btn.disabled = True
                btn.opacity = 0.5
            self.btn_new_participant.disabled = False
            self.btn_new_participant.opacity = 1.0
        else:
            # Habilitar canvas
            for btn in self.toolbar_buttons:
                btn.disabled = False
                btn.opacity = 1.0
    
    def update_progress(self, current, total):
        """Actualiza el label de progreso"""
        self.progress_label.text = f"Trial {current}/{total}"


class RegistrationScreen(BaseScreen):
    """Pantalla de registro moderna"""
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        
        main_layout = BoxLayout(orientation='vertical', padding=40, spacing=20)
        
        # Título
        title = Label(
            text="[b]Registro de Participante[/b]",
            markup=True,
            font_size='28sp',
            size_hint_y=None,
            height=60,
            color=(0.95, 0.95, 0.98, 1)
        )
        main_layout.add_widget(title)
        
        # Formulario en scroll
        scroll = ScrollView()
        form = GridLayout(cols=2, spacing=15, size_hint_y=None, padding=20)
        form.bind(minimum_height=form.setter('height'))
        
        self.inputs = {}
        
        # ID (auto-generado)
        form.add_widget(Label(text="ID:", size_hint_y=None, height=40))
        self.inputs['ParticipanteID'] = Label(
            text="(Se generará automáticamente)",
            size_hint_y=None,
            height=40,
            color=(0.6, 0.6, 0.65, 1)
        )
        form.add_widget(self.inputs['ParticipanteID'])
        
        # Nombre
        form.add_widget(Label(text="Nombre Completo:", size_hint_y=None, height=40))
        self.inputs['Nombre'] = TextInput(multiline=False, size_hint_y=None, height=40)
        form.add_widget(self.inputs['Nombre'])
        
        # Código
        form.add_widget(Label(text="Código Estudiantil:", size_hint_y=None, height=40))
        self.inputs['CodigoEstudiantil'] = TextInput(multiline=False, size_hint_y=None, height=40)
        form.add_widget(self.inputs['CodigoEstudiantil'])
        
        # Carrera
        form.add_widget(Label(text="Carrera:", size_hint_y=None, height=40))
        self.inputs['Carrera'] = ModernButton(text="Seleccionar Carrera", size_hint_y=None, height=40)
        self.inputs['Carrera'].bind(on_press=self.show_carrera_menu)
        form.add_widget(self.inputs['Carrera'])
        
        # Edad
        form.add_widget(Label(text="Edad:", size_hint_y=None, height=40))
        self.inputs['Edad'] = TextInput(multiline=False, input_filter='int', size_hint_y=None, height=40)
        form.add_widget(self.inputs['Edad'])
        
        # Género
        form.add_widget(Label(text="Género:", size_hint_y=None, height=40))
        self.inputs['Genero'] = ModernButton(text="Seleccionar Género", size_hint_y=None, height=40)
        self.inputs['Genero'].bind(on_press=self.show_genero_menu)
        form.add_widget(self.inputs['Genero'])
        
        # Experiencia Audio 3D
        form.add_widget(Label(text="Experiencia Audio 3D:", size_hint_y=None, height=40))
        self.inputs['ExperienciaAudio3D'] = ModernButton(text="Seleccionar", size_hint_y=None, height=40)
        self.inputs['ExperienciaAudio3D'].bind(on_press=self.show_experiencia_menu)
        form.add_widget(self.inputs['ExperienciaAudio3D'])
        
        # Práctica Musical
        form.add_widget(Label(text="Práctica Musical:", size_hint_y=None, height=40))
        self.inputs['PracticaMusical'] = ModernButton(text="Seleccionar", size_hint_y=None, height=40)
        self.inputs['PracticaMusical'].bind(on_press=self.show_practica_menu)
        form.add_widget(self.inputs['PracticaMusical'])
        
        scroll.add_widget(form)
        main_layout.add_widget(scroll)
        
        # Botón registrar
        btn_register = ModernButton(text="✅ Registrar y Comenzar")
        btn_register.background_color = (0.2, 0.7, 0.3, 1)
        btn_register.bind(on_press=self.register_user)
        main_layout.add_widget(btn_register)
        
        self.add_widget(main_layout)
    
    def show_carrera_menu(self, instance):
        content = BoxLayout(orientation='vertical', spacing=5, padding=10)
        carreras = ["Ingeniería de Sistemas", "Ingeniería Electrónica", "Ingeniería Industrial", 
                   "Medicina", "Derecho", "Psicología", "Otra"]
        for carrera in carreras:
            btn = Button(text=carrera, size_hint_y=None, height=40)
            btn.bind(on_press=lambda x, c=carrera: self.select_option('Carrera', c))
            content.add_widget(btn)
        self.show_popup(content)
    
    def show_genero_menu(self, instance):
        content = BoxLayout(orientation='vertical', spacing=5, padding=10)
        generos = ["Masculino", "Femenino", "Otro", "Prefiero no decir"]
        for genero in generos:
            btn = Button(text=genero, size_hint_y=None, height=40)
            btn.bind(on_press=lambda x, g=genero: self.select_option('Genero', g))
            content.add_widget(btn)
        self.show_popup(content)
    
    def show_experiencia_menu(self, instance):
        content = BoxLayout(orientation='vertical', spacing=5, padding=10)
        experiencias = ["Baja", "Media", "Alta"]
        for exp in experiencias:
            btn = Button(text=exp, size_hint_y=None, height=40)
            btn.bind(on_press=lambda x, e=exp: self.select_option('ExperienciaAudio3D', e))
            content.add_widget(btn)
        self.show_popup(content)
    
    def show_practica_menu(self, instance):
        content = BoxLayout(orientation='vertical', spacing=5, padding=10)
        opciones = ["Sí", "No"]
        for opcion in opciones:
            btn = Button(text=opcion, size_hint_y=None, height=40)
            btn.bind(on_press=lambda x, o=opcion: self.select_option('PracticaMusical', o))
            content.add_widget(btn)
        self.show_popup(content)
    
    def show_popup(self, content):
        self.current_popup = ModalView(size_hint=(0.6, 0.6), auto_dismiss=True)
        self.current_popup.add_widget(content)
        self.current_popup.open()
    
    def select_option(self, field, value):
        self.inputs[field].text = value
        self.current_popup.dismiss()
    
    def register_user(self, instance):
        app = App.get_running_app()
        
        # Validar campos obligatorios
        if not self.inputs['Nombre'].text:
            print(" Error: El nombre es obligatorio")
            return
        
        if not self.inputs['Edad'].text:
            print(" Error: La edad es obligatoria")
            return
        
        # Validar que se hayan seleccionado las opciones
        if self.inputs['Carrera'].text == "Seleccionar Carrera":
            print(" Error: Selecciona una carrera")
            return
        
        if self.inputs['Genero'].text == "Seleccionar Género":
            print(" Error: Selecciona un género")
            return
        
        if self.inputs['ExperienciaAudio3D'].text == "Seleccionar":
            print(" Error: Selecciona experiencia con Audio 3D")
            return
        
        if self.inputs['PracticaMusical'].text == "Seleccionar":
            print(" Error: Selecciona si tienes práctica musical")
            return
        
        # Generar ID
        next_id = app.db_manager.get_next_participant_id()
        
        user_data = {
            'ParticipanteID': next_id,
            'Nombre': self.inputs['Nombre'].text,
            'CodigoEstudiantil': self.inputs['CodigoEstudiantil'].text,
            'Carrera': self.inputs['Carrera'].text,
            'Edad': int(self.inputs['Edad'].text),
            'Genero': self.inputs['Genero'].text,
            'ExperienciaAudio3D': self.inputs['ExperienciaAudio3D'].text,
            'PracticaMusical': self.inputs['PracticaMusical'].text
        }
        
        # Guardar en BD
        success = app.db_manager.add_participant(user_data)
        if success:
            print(f" Participante {next_id} registrado correctamente")
            app.load_user_session(user_data['ParticipanteID'])
            app.root.current = 'drawing'
        else:
            print(" Error al registrar en la base de datos")


class PredictionsScreen(BaseScreen):
    """Pantalla de predicciones moderna"""
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        
        main_layout = BoxLayout(orientation='vertical', padding=20, spacing=15)
        
        # Header
        header = BoxLayout(orientation='horizontal', size_hint_y=None, height=60, spacing=10)
        title = Label(
            text="[b]Predicciones del Sistema[/b]",
            markup=True,
            font_size='24sp',
            color=(0.95, 0.95, 0.98, 1),
            size_hint_x=0.4
        )
        
        # Selector de participante
        self.participant_button = ModernButton(text="Seleccionar Participante", size_hint_x=0.25)
        self.participant_button.bind(on_press=self.show_participant_menu)
        
        btn_all_users = ModernButton(text="👥 Todos", size_hint_x=None, width=100)
        btn_all_users.bind(on_press=self.show_all_users)
        
        btn_refresh = ModernButton(text="🔄", size_hint_x=None, width=60)
        btn_refresh.bind(on_press=self.load_predictions)
        
        btn_back = ModernButton(text="←", size_hint_x=None, width=60)
        btn_back.bind(on_press=lambda x: setattr(App.get_running_app().root, 'current', 'drawing'))
        
        header.add_widget(title)
        header.add_widget(self.participant_button)
        header.add_widget(btn_all_users)
        header.add_widget(btn_refresh)
        header.add_widget(btn_back)
        main_layout.add_widget(header)
        
        self.selected_participant = None
        
        # Área de resultados con scroll
        scroll = ScrollView()
        self.results_grid = GridLayout(cols=1, spacing=10, size_hint_y=None, padding=10)
        self.results_grid.bind(minimum_height=self.results_grid.setter('height'))
        scroll.add_widget(self.results_grid)
        main_layout.add_widget(scroll)
        
        self.add_widget(main_layout)
    
    def on_enter(self):
        """Se ejecuta cuando se entra a esta pantalla"""
        app = App.get_running_app()
        # Usar participante actual por defecto
        if app.current_participant_id and not self.selected_participant:
            self.selected_participant = app.current_participant_id
            self.participant_button.text = app.current_participant_id
        self.load_predictions(None)
    
    def show_participant_menu(self, instance):
        """Muestra menú para seleccionar participante"""
        app = App.get_running_app()
        participants = app.db_manager.get_all_participants()
        
        if not participants:
            return
        
        content = BoxLayout(orientation='vertical', spacing=5, padding=10)
        scroll = ScrollView()
        buttons_layout = GridLayout(cols=1, spacing=5, size_hint_y=None)
        buttons_layout.bind(minimum_height=buttons_layout.setter('height'))
        
        for participant_id, nombre in participants:
            btn = Button(
                text=f"{participant_id} - {nombre}",
                size_hint_y=None,
                height=40
            )
            btn.bind(on_press=lambda x, pid=participant_id: self.select_participant(pid))
            buttons_layout.add_widget(btn)
        
        scroll.add_widget(buttons_layout)
        content.add_widget(scroll)
        
        self.current_popup = ModalView(size_hint=(0.6, 0.7), auto_dismiss=True)
        self.current_popup.add_widget(content)
        self.current_popup.open()
    
    def select_participant(self, participant_id):
        """Selecciona un participante"""
        self.selected_participant = participant_id
        self.participant_button.text = participant_id
        self.current_popup.dismiss()
        self.load_predictions(None)
    
    def show_all_users(self, instance):
        """Muestra resumen de todos los usuarios"""
        self.results_grid.clear_widgets()
        self.selected_participant = None
        self.participant_button.text = "Todos los Usuarios"
        
        app = App.get_running_app()
        all_participants = app.db_manager.get_all_participants_summary()
        
        if not all_participants:
            self.results_grid.add_widget(Label(
                text="No hay participantes registrados",
                size_hint_y=None,
                height=40,
                color=(0.6, 0.6, 0.65, 1)
            ))
            return
        
        # Título
        title = Label(
            text="[b]👥 RESUMEN DE TODOS LOS PARTICIPANTES[/b]",
            markup=True,
            font_size='22sp',
            size_hint_y=None,
            height=50,
            color=(0.2, 0.8, 0.4, 1)
        )
        self.results_grid.add_widget(title)
        
        # Crear tarjeta para cada participante
        for participant_data in all_participants:
            card = self.create_user_summary_card(participant_data)
            self.results_grid.add_widget(card)
    
    def create_user_summary_card(self, data):
        """Crea una tarjeta de resumen para un usuario"""
        participant_id, nombre, total_trials, trials_con_pred, correctos, tiempo_prom, hora_ingreso, hora_fin = data
        
        card = BoxLayout(orientation='vertical', size_hint_y=None, height=180, padding=15, spacing=8)
        
        # Calcular precisión
        if trials_con_pred and trials_con_pred > 0:
            precision = (correctos / trials_con_pred * 100)
            # Color según precisión
            if precision >= 80:
                border_color = (0.00, 0.90, 0.46, 1)  # Verde
            elif precision >= 50:
                border_color = (1.00, 0.72, 0.30, 1)  # Naranja
            else:
                border_color = (1.00, 0.32, 0.32, 1)  # Rojo
        else:
            precision = 0
            border_color = (0.5, 0.5, 0.5, 1)  # Gris
        
        with card.canvas.before:
            Color(0.12, 0.12, 0.18, 1)
            card.bg_rect = RoundedRectangle(size=card.size, pos=card.pos, radius=[12])
            Color(*border_color)
            card.border_line = Line(rounded_rectangle=(card.x, card.y, card.width, card.height, 12), width=2.5)
        
        card.bind(
            pos=lambda x, y, c=card: (setattr(c.bg_rect, 'pos', c.pos), setattr(c.border_line, 'rounded_rectangle', (c.x, c.y, c.width, c.height, 12))),
            size=lambda x, y, c=card: (setattr(c.bg_rect, 'size', c.size), setattr(c.border_line, 'rounded_rectangle', (c.x, c.y, c.width, c.height, 12)))
        )
        
        # Header con ID y nombre
        header_layout = BoxLayout(orientation='horizontal', size_hint_y=None, height=30)
        header_layout.add_widget(Label(
            text=f"[b]{participant_id}[/b]",
            markup=True,
            font_size='18sp',
            color=(0.95, 0.95, 0.98, 1),
            halign='left'
        ))
        header_layout.add_widget(Label(
            text=nombre,
            font_size='16sp',
            color=(0.7, 0.7, 0.75, 1),
            halign='right'
        ))
        card.add_widget(header_layout)
        
        # Estadísticas en grid
        stats_grid = GridLayout(cols=3, spacing=10, size_hint_y=None, height=90)
        
        # Trials
        stats_grid.add_widget(self.create_stat_widget("📝 Trials", f"{total_trials}", (0.00, 0.85, 0.64, 1)))
        
        # Precisión
        stats_grid.add_widget(self.create_stat_widget("🎯 Precisión", f"{precision:.1f}%", border_color))
        
        # Tiempo promedio
        tiempo_seg = (tiempo_prom / 1000) if tiempo_prom else 0
        stats_grid.add_widget(self.create_stat_widget("⏱️ Tiempo", f"{tiempo_seg:.1f}s", (0.13, 0.59, 0.95, 1)))
        
        card.add_widget(stats_grid)
        
        # Hora de ingreso y duración
        if hora_ingreso:
            hora_text = hora_ingreso.strftime('%d/%m/%Y %H:%M')
        else:
            hora_text = "N/A"
        
        # Calcular duración si hay hora de finalización
        duracion_text = ""
        if hora_ingreso and hora_fin:
            duracion = hora_fin - hora_ingreso
            minutos = int(duracion.total_seconds() // 60)
            segundos = int(duracion.total_seconds() % 60)
            duracion_text = f"  |  Duración: {minutos}:{segundos:02d}"
        
        footer = Label(
            text=f"Ingreso: {hora_text}{duracion_text}",
            font_size='12sp',
            size_hint_y=None,
            height=20,
            color=(0.6, 0.6, 0.65, 1)
        )
        card.add_widget(footer)
        
        # Hacer clickeable para ver detalles
        btn_details = Button(
            text="Ver Detalles →",
            size_hint_y=None,
            height=30,
            background_color=(0, 0, 0, 0),
            color=(0.2, 0.8, 0.4, 1)
        )
        btn_details.bind(on_press=lambda x, pid=participant_id: self.select_participant(pid))
        card.add_widget(btn_details)
        
        return card
    
    def create_stat_widget(self, label, value, color):
        """Crea un widget de estadística"""
        widget = BoxLayout(orientation='vertical', spacing=2)
        
        widget.add_widget(Label(
            text=label,
            font_size='12sp',
            size_hint_y=None,
            height=18,
            color=(0.7, 0.7, 0.75, 1)
        ))
        
        widget.add_widget(Label(
            text=f"[b]{value}[/b]",
            markup=True,
            font_size='20sp',
            size_hint_y=None,
            height=30,
            color=color
        ))
        
        return widget
    
    def load_predictions(self, instance):
        """Carga y muestra los trials con sus predicciones"""
        self.results_grid.clear_widgets()
        
        # Usar participante seleccionado o el actual
        participant_id = self.selected_participant
        if not participant_id:
            app = App.get_running_app()
            participant_id = app.current_participant_id
        
        if not participant_id:
            self.results_grid.add_widget(Label(
                text="Selecciona un participante",
                size_hint_y=None,
                height=40,
                color=(0.95, 0.6, 0.2, 1)
            ))
            return
        
        # Obtener trials con predicciones
        app = App.get_running_app()
        trials = app.db_manager.get_trials_and_predictions(participant_id)
        
        if not trials:
            self.results_grid.add_widget(Label(
                text="No hay trials para este participante.\nDibuja algunas figuras primero.",
                size_hint_y=None,
                height=80,
                color=(0.6, 0.6, 0.65, 1)
            ))
            return
        
        # Mostrar cada trial con su predicción
        for idx, trial in enumerate(trials, 1):
            trial_id, fig_pres, col_pres, tam_pres, fig_pred, col_pred, tam_pred, es_correcto, tiempo, timestamp, ruta = trial
            
            # Crear card para el trial
            trial_card = BoxLayout(orientation='vertical', size_hint_y=None, height=180, padding=15, spacing=5)
            
            # Determinar color de fondo según estado
            if fig_pred is None or col_pred is None:
                # Pendiente
                bg_color = (0.4, 0.4, 0.2, 1)  # Amarillo oscuro
                estado = " PENDIENTE"
                estado_color = (0.95, 0.8, 0.2, 1)
            elif es_correcto == 1:
                # Correcto
                bg_color = (0.2, 0.4, 0.2, 1)  # Verde oscuro
                estado = " CORRECTO"
                estado_color = (0.2, 0.9, 0.4, 1)
            else:
                # Incorrecto
                bg_color = (0.4, 0.2, 0.2, 1)  # Rojo oscuro
                estado = " INCORRECTO"
                estado_color = (0.9, 0.3, 0.3, 1)
            
            with trial_card.canvas.before:
                Color(*bg_color)
                trial_card.bg_rect = RoundedRectangle(size=trial_card.size, pos=trial_card.pos, radius=[12])
            trial_card.bind(
                pos=lambda x, y, tc=trial_card: setattr(tc.bg_rect, 'pos', tc.pos),
                size=lambda x, y, tc=trial_card: setattr(tc.bg_rect, 'size', tc.size)
            )
            
            # Header del card
            card_header = BoxLayout(orientation='horizontal', size_hint_y=None, height=30)
            card_header.add_widget(Label(
                text=f"[b]Trial #{trial_id}[/b]",
                markup=True,
                font_size='16sp',
                color=(0.95, 0.95, 0.98, 1),
                halign='left',
                valign='middle'
            ))
            card_header.add_widget(Label(
                text=f"[b]{estado}[/b]",
                markup=True,
                font_size='16sp',
                color=estado_color,
                halign='right',
                valign='middle'
            ))
            trial_card.add_widget(card_header)
            
            # Información del trial
            info_layout = GridLayout(cols=2, spacing=10, size_hint_y=None, height=100)
            
            # Columna izquierda: Dibujado
            left_col = BoxLayout(orientation='vertical', spacing=5)
            left_col.add_widget(Label(
                text="[b]DIBUJADO:[/b]",
                markup=True,
                font_size='14sp',
                color=(0.7, 0.7, 0.75, 1),
                size_hint_y=None,
                height=20
            ))
            left_col.add_widget(Label(
                text=f"{fig_pres} {col_pres} {tam_pres}",
                font_size='16sp',
                color=(0.95, 0.95, 0.98, 1),
                size_hint_y=None,
                height=25
            ))
            left_col.add_widget(Label(
                text=f"Tiempo: {tiempo} ms",
                font_size='12sp',
                color=(0.6, 0.6, 0.65, 1),
                size_hint_y=None,
                height=20
            ))
            info_layout.add_widget(left_col)
            
            # Columna derecha: Predicción
            right_col = BoxLayout(orientation='vertical', spacing=5)
            right_col.add_widget(Label(
                text="[b]PREDICCIÓN:[/b]",
                markup=True,
                font_size='14sp',
                color=(0.7, 0.7, 0.75, 1),
                size_hint_y=None,
                height=20
            ))
            
            if fig_pred is None or col_pred is None:
                right_col.add_widget(Label(
                    text="(Pendiente)",
                    font_size='14sp',
                    color=(0.95, 0.8, 0.2, 1),
                    italic=True,
                    size_hint_y=None,
                    height=25
                ))
                right_col.add_widget(Label(
                    text="Procesar en app.py",
                    font_size='12sp',
                    color=(0.6, 0.6, 0.65, 1),
                    size_hint_y=None,
                    height=20
                ))
            else:
                right_col.add_widget(Label(
                    text=f"{fig_pred} {col_pred} {tam_pred}",
                    font_size='16sp',
                    color=(0.95, 0.95, 0.98, 1),
                    size_hint_y=None,
                    height=25
                ))
                right_col.add_widget(Label(
                    text=timestamp.strftime('%H:%M:%S') if timestamp else "",
                    font_size='12sp',
                    color=(0.6, 0.6, 0.65, 1),
                    size_hint_y=None,
                    height=20
                ))
            
            info_layout.add_widget(right_col)
            trial_card.add_widget(info_layout)
            
            self.results_grid.add_widget(trial_card)
        
        # Resumen al final
        total = len(trials)
        correctos = sum(1 for t in trials if t[7] == 1)  # es_correcto
        pendientes = sum(1 for t in trials if t[4] is None)  # fig_pred is None
        incorrectos = total - correctos - pendientes
        
        summary = BoxLayout(orientation='vertical', size_hint_y=None, height=100, padding=15)
        with summary.canvas.before:
            Color(0.15, 0.15, 0.20, 1)
            summary.bg_rect = RoundedRectangle(size=summary.size, pos=summary.pos, radius=[12])
        summary.bind(
            pos=lambda x, y: setattr(summary.bg_rect, 'pos', summary.pos),
            size=lambda x, y: setattr(summary.bg_rect, 'size', summary.size)
        )
        
        summary.add_widget(Label(
            text="[b]RESUMEN[/b]",
            markup=True,
            font_size='16sp',
            color=(0.95, 0.95, 0.98, 1),
            size_hint_y=None,
            height=30
        ))
        
        summary_text = f"Total: {total}  | Correctos: {correctos}  |   Incorrectos: {incorrectos}  |  ⏳ Pendientes: {pendientes}"
        if total > 0 and (total - pendientes) > 0:
            precision = (correctos / (total - pendientes)) * 100
            summary_text += f"  |   Precisión: {precision:.1f}%"
        
        summary.add_widget(Label(
            text=summary_text,
            font_size='14sp',
            color=(0.95, 0.95, 0.98, 1),
            size_hint_y=None,
            height=30
        ))
        
        self.results_grid.add_widget(summary)
        
        # Agregar tarjetas de accuracy por categoría
        if correctos > 0 or incorrectos > 0:
            self.add_accuracy_cards(participant_id)
        
        # Agregar gráficas si hay datos procesados
        if correctos > 0 or incorrectos > 0:
            self.add_charts(participant_id)
    
    def add_accuracy_cards(self, participant_id):
        """Agrega tarjetas de accuracy por categoría"""
        app = App.get_running_app()
        accuracy_data = app.db_manager.get_accuracy_by_category(participant_id)
        
        if not accuracy_data:
            return
        
        fig_correcta, total_fig, col_correcto, total_col, tam_correcto, total_tam = accuracy_data
        
        # Título de sección
        title = Label(
            text="[b] PRECISIÓN POR CATEGORÍA[/b]",
            markup=True,
            font_size='20sp',
            size_hint_y=None,
            height=40,
            color=(0.2, 0.8, 0.4, 1)
        )
        self.results_grid.add_widget(title)
        
        # Contenedor de tarjetas
        cards_container = BoxLayout(orientation='horizontal', size_hint_y=None, height=150, spacing=10)
        
        # Tarjeta Figura
        fig_pct = (fig_correcta / total_fig * 100) if total_fig > 0 else 0
        fig_card = self.create_accuracy_card(" Figura", fig_pct, fig_correcta, total_fig, (0.00, 0.85, 0.64, 1))
        cards_container.add_widget(fig_card)
        
        # Tarjeta Color
        col_pct = (col_correcto / total_col * 100) if total_col > 0 else 0
        col_card = self.create_accuracy_card(" Color", col_pct, col_correcto, total_col, (0.13, 0.59, 0.95, 1))
        cards_container.add_widget(col_card)
        
        # Tarjeta Tamaño
        tam_pct = (tam_correcto / total_tam * 100) if total_tam > 0 else 0
        tam_card = self.create_accuracy_card(" Tamaño", tam_pct, tam_correcto, total_tam, (1.00, 0.60, 0.00, 1))
        cards_container.add_widget(tam_card)
        
        self.results_grid.add_widget(cards_container)
    
    def create_accuracy_card(self, title, percentage, correctos, total, accent_color):
        """Crea una tarjeta de accuracy individual"""
        card = BoxLayout(orientation='vertical', padding=15, spacing=8)
        
        with card.canvas.before:
            Color(0.12, 0.12, 0.18, 1)
            card.bg_rect = RoundedRectangle(size=card.size, pos=card.pos, radius=[12])
            # Borde con color de acento
            Color(*accent_color)
            card.border_line = Line(rounded_rectangle=(card.x, card.y, card.width, card.height, 12), width=2)
        
        card.bind(
            pos=lambda x, y, c=card: (setattr(c.bg_rect, 'pos', c.pos), setattr(c.border_line, 'rounded_rectangle', (c.x, c.y, c.width, c.height, 12))),
            size=lambda x, y, c=card: (setattr(c.bg_rect, 'size', c.size), setattr(c.border_line, 'rounded_rectangle', (c.x, c.y, c.width, c.height, 12)))
        )
        
        # Título
        title_label = Label(
            text=f"[b]{title}[/b]",
            markup=True,
            font_size='16sp',
            size_hint_y=None,
            height=25,
            color=(0.95, 0.95, 0.98, 1)
        )
        card.add_widget(title_label)
        
        # Porcentaje grande
        pct_label = Label(
            text=f"[b]{percentage:.1f}%[/b]",
            markup=True,
            font_size='32sp',
            size_hint_y=None,
            height=50,
            color=accent_color
        )
        card.add_widget(pct_label)
        
        # Conteo
        count_label = Label(
            text=f"{correctos}/{total} correctos",
            font_size='14sp',
            size_hint_y=None,
            height=25,
            color=(0.7, 0.7, 0.75, 1)
        )
        card.add_widget(count_label)
        
        return card
    
    def add_charts(self, participant_id):
        """Agrega gráficas de comparación"""
        # Verificar si matplotlib está disponible
        if not GRAFICAS_DISPONIBLES:
            # Mostrar mensaje informativo
            info_label = Label(
                text="[b] ANÁLISIS GRÁFICO[/b]\n\n"
                     "Las gráficas no están disponibles.\n"
                     "Para habilitarlas, ejecuta:\n\n"
                     "[color=#00D9A3]pip install kivy-garden[/color]\n"
                     "[color=#00D9A3]garden install matplotlib[/color]",
                markup=True,
                font_size='16sp',
                size_hint_y=None,
                height=180,
                color=(0.95, 0.95, 0.98, 1)
            )
            self.results_grid.add_widget(info_label)
            return
        
        app = App.get_running_app()
        
        # Obtener datos para gráficas
        accuracy_data = app.db_manager.get_accuracy_by_category(participant_id)
        shape_data = app.db_manager.get_accuracy_by_shape(participant_id)
        
        if not accuracy_data:
            return
        
        # Título de sección de gráficas
        charts_title = Label(
            text="[b] ANÁLISIS GRÁFICO[/b]",
            markup=True,
            font_size='20sp',
            size_hint_y=None,
            height=40,
            color=(0.2, 0.8, 0.4, 1)
        )
        self.results_grid.add_widget(charts_title)
        
        # Gráfica 1: Precisión por Categoría
        try:
            fig1 = self.create_category_chart(accuracy_data)
            if fig1:
                canvas1 = FigureCanvasKivyAgg(fig1)
                canvas1.size_hint_y = None
                canvas1.height = 300
                self.results_grid.add_widget(canvas1)
        except Exception as e:
            print(f" Error al crear gráfica de categorías: {e}")
        
        # Gráfica 2: Precisión por Figura
        try:
            if shape_data:
                fig2 = self.create_shape_chart(shape_data)
                if fig2:
                    canvas2 = FigureCanvasKivyAgg(fig2)
                    canvas2.size_hint_y = None
                    canvas2.height = 300
                    self.results_grid.add_widget(canvas2)
        except Exception as e:
            print(f" Error al crear gráfica de figuras: {e}")
    
    def create_category_chart(self, data):
        """Crea gráfica de barras por categoría (Figura, Color, Tamaño)"""
        fig_correcta, total_fig, col_correcto, total_col, tam_correcto, total_tam = data
        
        if total_fig == 0:
            return None
        
        # Calcular porcentajes
        fig_pct = (fig_correcta / total_fig * 100) if total_fig > 0 else 0
        col_pct = (col_correcto / total_col * 100) if total_col > 0 else 0
        tam_pct = (tam_correcto / total_tam * 100) if total_tam > 0 else 0
        
        # Crear figura
        fig, ax = plt.subplots(figsize=(8, 4))
        fig.patch.set_facecolor('#0A0E1A')
        ax.set_facecolor('#141B2D')
        
        categories = ['Figura', 'Color', 'Tamaño']
        percentages = [fig_pct, col_pct, tam_pct]
        colors_bar = ['#00D9A3', '#2196F3', '#FF9800']
        
        bars = ax.bar(categories, percentages, color=colors_bar, alpha=0.8, edgecolor='white', linewidth=1.5)
        
        # Agregar valores en las barras
        for bar, pct in zip(bars, percentages):
            height = bar.get_height()
            ax.text(bar.get_x() + bar.get_width()/2., height,
                   f'{pct:.1f}%',
                   ha='center', va='bottom', color='white', fontsize=12, fontweight='bold')
        
        ax.set_ylabel('Precisión (%)', color='white', fontsize=12)
        ax.set_title('Precisión por Categoría', color='white', fontsize=14, fontweight='bold', pad=20)
        ax.set_ylim(0, 110)
        ax.tick_params(colors='white')
        ax.spines['bottom'].set_color('white')
        ax.spines['left'].set_color('white')
        ax.spines['top'].set_visible(False)
        ax.spines['right'].set_visible(False)
        ax.grid(axis='y', alpha=0.3, color='white', linestyle='--')
        
        plt.tight_layout()
        return fig
    
    def create_shape_chart(self, shape_data):
        """Crea gráfica de barras por tipo de figura"""
        if not shape_data:
            return None
        
        # Preparar datos
        shapes = list(shape_data.keys())
        percentages = [(shape_data[s]['correctos'] / shape_data[s]['total'] * 100) 
                      if shape_data[s]['total'] > 0 else 0 
                      for s in shapes]
        
        # Crear figura
        fig, ax = plt.subplots(figsize=(8, 4))
        fig.patch.set_facecolor('#0A0E1A')
        ax.set_facecolor('#141B2D')
        
        # Colores según precisión
        colors_bar = []
        for pct in percentages:
            if pct >= 80:
                colors_bar.append('#00E676')  # Verde
            elif pct >= 50:
                colors_bar.append('#FFB74D')  # Naranja
            else:
                colors_bar.append('#FF5252')  # Rojo
        
        bars = ax.bar(shapes, percentages, color=colors_bar, alpha=0.8, edgecolor='white', linewidth=1.5)
        
        # Agregar valores en las barras
        for bar, pct, shape in zip(bars, percentages, shapes):
            height = bar.get_height()
            total = shape_data[shape]['total']
            correctos = shape_data[shape]['correctos']
            ax.text(bar.get_x() + bar.get_width()/2., height,
                   f'{pct:.1f}%\n({correctos}/{total})',
                   ha='center', va='bottom', color='white', fontsize=10, fontweight='bold')
        
        ax.set_ylabel('Precisión (%)', color='white', fontsize=12)
        ax.set_title('Precisión por Tipo de Figura', color='white', fontsize=14, fontweight='bold', pad=20)
        ax.set_ylim(0, 110)
        ax.tick_params(colors='white')
        ax.spines['bottom'].set_color('white')
        ax.spines['left'].set_color('white')
        ax.spines['top'].set_visible(False)
        ax.spines['right'].set_visible(False)
        ax.grid(axis='y', alpha=0.3, color='white', linestyle='--')
        
        plt.tight_layout()
        return fig


class InfoScreen(BaseScreen):
    """Pantalla de información del sistema"""
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        
        main_layout = BoxLayout(orientation='vertical', padding=20, spacing=15)
        
        # Header
        header = BoxLayout(orientation='horizontal', size_hint_y=None, height=60, spacing=10)
        title = Label(
            text="[b]ℹ Información del Sistema[/b]",
            markup=True,
            font_size='24sp',
            color=(0.95, 0.95, 0.98, 1),
            size_hint_x=0.8
        )
        btn_back = ModernButton(text="← Volver", size_hint_x=0.2)
        btn_back.bind(on_press=lambda x: setattr(App.get_running_app().root, 'current', 'drawing'))
        header.add_widget(title)
        header.add_widget(btn_back)
        main_layout.add_widget(header)
        
        # Contenido con scroll
        scroll = ScrollView()
        content = BoxLayout(orientation='vertical', spacing=20, size_hint_y=None, padding=20)
        content.bind(minimum_height=content.setter('height'))
        
        # Sección 1: Descripción General
        content.add_widget(self.create_section(
            " Sistema de Adquisición de Datos - Audio 3D",
            """Bienvenido al sistema integrado de reconocimiento de figuras geométricas con audio espacial 3D. Esta plataforma combina interfaces intuitivas, inteligencia artificial y procesamiento de audio para crear una experiencia de investigación completa.

Los participantes interactúan con un canvas de dibujo donde crean figuras según instrucciones específicas. Cada trazo es capturado y analizado por un modelo de aprendizaje automático que identifica la forma, color y tamaño. Los resultados se utilizan para generar retroalimentación auditiva espacializada, creando un ciclo completo de interacción multimodal."""
        ))
        
        # Sección 2: Componentes
        content.add_widget(self.create_section(
            " Componentes del Sistema",
            """El sistema está construido sobre cuatro pilares fundamentales que trabajan en armonía.

MAIN_V2.PY actúa como la interfaz principal donde los participantes se registran y realizan sus dibujos. Proporciona un canvas interactivo con herramientas de dibujo, gestión de sesiones y almacenamiento automático de cada interacción.

La BASE DE DATOS MYSQL funciona como el cerebro del sistema, almacenando información demográfica de participantes, registros detallados de cada trial y los resultados de las predicciones. Mantiene la integridad referencial entre todas las tablas para garantizar consistencia.

APP.PY contiene el modelo de visión artificial entrenado que analiza cada dibujo. Utiliza técnicas de procesamiento de imágenes y machine learning para identificar con precisión la forma geométrica, el color utilizado y el tamaño relativo de cada figura.

MATLAB gestiona la reproducción de audio espacial 3D, transformando las predicciones del modelo en experiencias auditivas inmersivas que simulan posicionamiento tridimensional del sonido."""
        ))
        
        # Sección 3: Flujo de Datos
        content.add_widget(self.create_section(
            " Flujo de Datos",
            """El flujo de información sigue un camino cuidadosamente diseñado desde el registro hasta el análisis final.

Todo comienza cuando un participante ingresa sus datos demográficos. El sistema genera automáticamente un identificador único y registra la hora exacta de ingreso, estableciendo el punto de partida de la sesión.

Durante cada trial, el participante dibuja una figura específica en el canvas. Cada trazo es capturado en tiempo real y, al finalizar, la imagen se guarda como archivo PNG en una carpeta dedicada al participante. Simultáneamente, se crea un registro en la base de datos que incluye la figura solicitada, el tiempo de respuesta y la ruta del archivo.

El sistema de predicción procesa la imagen guardada, extrayendo características visuales y aplicando el modelo entrenado. Los resultados se vinculan automáticamente con el trial correspondiente en la base de datos.

Finalmente, los datos pueden consultarse en cualquier momento para generar visualizaciones, gráficas comparativas y reportes detallados del desempeño de cada participante."""
        ))
        
        # Sección 4: Características
        content.add_widget(self.create_section(
            "✨ Características Principales",
            """El sistema ofrece una experiencia completa y profesional diseñada para investigación seria.

La interfaz cuenta con temas claro y oscuro intercambiables, permitiendo adaptar la visualización a las preferencias del usuario o condiciones de iluminación del entorno. Cada participante completa 12 trials organizados en secuencias balanceadas (A o B) para controlar efectos de orden.

El registro de tiempos es completamente automático, capturando desde la hora de ingreso hasta el tiempo de respuesta en cada trial con precisión de milisegundos. Las predicciones del modelo de machine learning se ejecutan y almacenan sin intervención manual.

Los resultados están disponibles inmediatamente a través de visualizaciones interactivas que incluyen tarjetas de precisión por categoría, gráficas de barras comparativas y tablas detalladas. Todos los datos pueden exportarse a Excel para análisis posteriores, mientras que las imágenes se respaldan automáticamente en carpetas organizadas por participante."""
        ))
        
        # Sección 5: Tecnologías
        content.add_widget(self.create_section(
            " Tecnologías Utilizadas",
            """El sistema está construido sobre un stack tecnológico robusto y moderno.

Python 3.x sirve como lenguaje base, proporcionando flexibilidad y acceso a un ecosistema rico de librerías científicas. Kivy maneja toda la interfaz gráfica, ofreciendo widgets personalizables y rendimiento fluido incluso con gráficas complejas.

MySQL gestiona el almacenamiento persistente de datos, garantizando integridad referencial y consultas eficientes. OpenCV procesa las imágenes capturadas, mientras que Scikit-learn proporciona los algoritmos de machine learning para el reconocimiento de patrones.

MATLAB se encarga de la síntesis y reproducción de audio espacial 3D, aprovechando sus capacidades avanzadas de procesamiento de señales. Matplotlib genera visualizaciones científicas de alta calidad, y Pandas facilita el análisis y exportación de datos tabulares.

Esta combinación de tecnologías crea un sistema completo, desde la captura de datos hasta la generación de reportes finales."""
        ))
        
        scroll.add_widget(content)
        main_layout.add_widget(scroll)
        self.add_widget(main_layout)
    
    def create_section(self, title, content):
        """Crea una sección de información con estilo - versión simplificada"""
        section = BoxLayout(orientation='vertical', size_hint_y=None, padding=15, spacing=5)
        
        # Calcular altura basada en líneas (máximo 600px)
        num_lines = content.count('\n') + 1
        section.height = min(150 + (num_lines * 18), 600)
        
        with section.canvas.before:
            Color(0.12, 0.12, 0.18, 1)
            section.bg_rect = RoundedRectangle(size=section.size, pos=section.pos, radius=[12])
        section.bind(
            pos=lambda x, y, s=section: setattr(s.bg_rect, 'pos', s.pos),
            size=lambda x, y, s=section: setattr(s.bg_rect, 'size', s.size)
        )
        
        # Título
        title_label = Label(
            text=f"[b]{title}[/b]",
            markup=True,
            font_size='16sp',
            size_hint_y=None,
            height=30,
            color=(0.2, 0.8, 0.4, 1)
        )
        section.add_widget(title_label)
        
        # Dividir contenido en líneas más pequeñas para evitar MemoryError
        lines = content.split('\n')
        for i in range(0, len(lines), 5):  # Procesar 5 líneas a la vez
            chunk = '\n'.join(lines[i:i+5])
            if chunk.strip():
                content_label = Label(
                    text=chunk,
                    font_size='13sp',
                    size_hint_y=None,
                    height=90,
                    color=(0.9, 0.9, 0.92, 1),
                    text_size=(None, None)
                )
                section.add_widget(content_label)
        
        return section


class CompletionScreen(BaseScreen):
    """Pantalla de finalización moderna"""
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        
        layout = BoxLayout(orientation='vertical', padding=40, spacing=30)
        
        # Título
        title = Label(
            text="[b]🎉 ¡Sesión Completada![/b]",
            markup=True,
            font_size='32sp',
            size_hint_y=None,
            height=80,
            color=(0.2, 0.8, 0.4, 1)
        )
        layout.add_widget(title)
        
        # Mensaje dinámico
        self.message = Label(
            text="",
            font_size='18sp',
            size_hint_y=None,
            height=100,
            color=(0.95, 0.95, 0.98, 1),
            markup=True
        )
        layout.add_widget(self.message)
        
        # Botones
        buttons_layout = BoxLayout(orientation='vertical', spacing=15, size_hint_y=None, height=200)
        
        btn_predictions = ModernButton(text=" Ver Predicciones")
        btn_predictions.bind(on_press=lambda x: setattr(App.get_running_app().root, 'current', 'predictions'))
        buttons_layout.add_widget(btn_predictions)
        
        btn_new_user = ModernButton(text=" Registrar Nuevo Participante")
        btn_new_user.background_color = (0.2, 0.6, 0.95, 1)
        btn_new_user.bind(on_press=self.new_participant)
        buttons_layout.add_widget(btn_new_user)
        
        btn_exit = ModernButton(text=" Salir")
        btn_exit.background_color = (0.6, 0.2, 0.2, 1)
        btn_exit.bind(on_press=self.exit_app)
        buttons_layout.add_widget(btn_exit)
        
        layout.add_widget(buttons_layout)
        self.add_widget(layout)
    
    def on_enter(self):
        """Actualiza el mensaje con información del participante y registra hora de finalización"""
        app = App.get_running_app()
        if app.current_participant_id:
            # Registrar hora de finalización en la base de datos
            try:
                sql = "UPDATE Participantes SET HoraFinalizacion = %s WHERE ParticipanteID = %s"
                hora_fin = datetime.datetime.now()
                app.db_manager.cursor.execute(sql, (hora_fin, app.current_participant_id))
                app.db_manager.conn.commit()
                print(f" Hora de finalización registrada: {hora_fin.strftime('%H:%M:%S')}")
                
                # Obtener hora de ingreso para calcular duración
                sql_ingreso = "SELECT HoraIngreso FROM Participantes WHERE ParticipanteID = %s"
                app.db_manager.cursor.execute(sql_ingreso, (app.current_participant_id,))
                result = app.db_manager.cursor.fetchone()
                
                duracion_texto = ""
                if result and result[0]:
                    hora_ingreso = result[0]
                    duracion = hora_fin - hora_ingreso
                    minutos = int(duracion.total_seconds() // 60)
                    segundos = int(duracion.total_seconds() % 60)
                    duracion_texto = f"\n[b]Duración de sesión:[/b] {minutos} min {segundos} seg"
                    print(f" Duración de sesión: {minutos}:{segundos:02d}")
                
                self.message.text = (
                    f"[b]Participante:[/b] {app.current_participant_id}\n"
                    f"[b]Trials completados:[/b] {len(app.assigned_sequence)}"
                    f"{duracion_texto}\n\n"
                    f"Gracias por tu participación."
                )
                
            except Exception as e:
                print(f" Error al registrar hora de finalización: {e}")
                self.message.text = (
                    f"[b]Participante:[/b] {app.current_participant_id}\n"
                    f"[b]Trials completados:[/b] {len(app.assigned_sequence)}\n\n"
                    f"Gracias por tu participación."
                )
    
    def new_participant(self, instance):
        """Reinicia para nuevo participante"""
        app = App.get_running_app()
        app.current_participant_id = None
        app.current_task_index = 0
        app.assigned_sequence = []
        app.task_start_time = None
        app.root.current = 'register'
        print(" Listo para nuevo participante")
    
    def exit_app(self, instance):
        """Cierra la aplicación"""
        App.get_running_app().stop()


class DrawingApp(App):
    current_participant_id = None
    current_task_index = 0
    assigned_sequence = []
    task_start_time = None
    current_theme = THEME_DARK
    session_completed = False
    
    def build(self):
        self.title = "Sistema de Reconocimiento - Audio 3D"
        Window.clearcolor = self.current_theme['bg']
        self.db_manager = DatabaseManager()
        
        sm = ScreenManager(transition=SlideTransition())
        sm.add_widget(RegistrationScreen(name='register'))
        sm.add_widget(DrawingScreen(name='drawing'))
        sm.add_widget(PredictionsScreen(name='predictions'))
        sm.add_widget(InfoScreen(name='info'))
        sm.add_widget(CompletionScreen(name='complete'))
        
        return sm
    
    def load_user_session(self, participant_id):
        self.current_participant_id = participant_id
        self.session_completed = False
        try:
            user_number = int(participant_id.split('_')[-1])
            self.assigned_sequence = SECUENCIA_B if user_number % 2 == 0 else SECUENCIA_A
        except:
            self.assigned_sequence = SECUENCIA_A
        self.current_task_index = 0
        self.load_next_task()
    
    def load_next_task(self):
        if self.current_task_index >= len(self.assigned_sequence):
            # Sesión completada
            self.session_completed = True
            print(f"✅ Sesión completada para {self.current_participant_id}")
            print(f"📊 Total de trials: {len(self.assigned_sequence)}")
            self.root.current = 'complete'
            return
        
        task = self.assigned_sequence[self.current_task_index]
        drawing_screen = self.root.get_screen('drawing')
        drawing_screen.task_card.set_task(task['figura'], task['color'], task['tamaño'])
        drawing_screen.update_progress(self.current_task_index + 1, len(self.assigned_sequence))
        
        # Mostrar progreso
        progreso = f"{self.current_task_index + 1}/{len(self.assigned_sequence)}"
        print(f"📝 Tarea {progreso}: {task['figura']} {task['color']} {task['tamaño']}")
        
        self.task_start_time = time.time()
    
    def process_submission(self):
        if not self.current_participant_id or self.task_start_time is None:
            return
        
        tiempo_respuesta = int((time.time() - self.task_start_time) * 1000)
        drawing_screen = self.root.get_screen('drawing')
        canvas = drawing_screen.drawing_canvas
        
        current_task = self.assigned_sequence[self.current_task_index]
        
        # Crear carpeta para el usuario
        user_folder = os.path.join("datos_usuarios", self.current_participant_id)
        os.makedirs(user_folder, exist_ok=True)
        
        # Guardar imagen con número de trial al inicio para ordenamiento automático
        trial_number = self.current_task_index + 1
        filename = f"{trial_number:02d}_TRIAL_{current_task['figura']}_{current_task['color']}_{current_task['tamaño']}.png"
        filepath = os.path.join(user_folder, filename)
        
        canvas.export_drawing_with_background(filepath, bg_color=(1, 1, 1, 1))
        print(f"✅ Imagen guardada: {filepath}")
        
        # Normalizar formato para BD
        tamaño_normalizado = current_task['tamaño'].capitalize()  # GRANDE -> Grande
        
        # Preparar datos para BD
        trial_data = {
            'ParticipanteID': self.current_participant_id,
            'SesionID': 1,
            'FiguraPresentada': current_task['figura'],
            'ColorPresentado': current_task['color'],
            'TamañoPresentado': tamaño_normalizado,
            'TiempoRespuesta_ms': tiempo_respuesta,
            'Timestamp': datetime.datetime.now(),
            'RutaImagen': filepath
        }
        
        # Guardar en BD
        try:
            trial_id = self.db_manager.add_trial(trial_data)
            if trial_id:
                print(f" Trial guardado en BD con ID: {trial_id}")
            else:
                print(" Advertencia: No se pudo guardar en BD")
        except Exception as e:
            print(f" Error al guardar en BD: {e}")
        
        # Limpiar canvas y continuar
        canvas.clear_canvas()
        self.current_task_index += 1
        self.load_next_task()
    
    def on_stop(self):
        self.db_manager.close()


if __name__ == '__main__':
    DrawingApp().run()
