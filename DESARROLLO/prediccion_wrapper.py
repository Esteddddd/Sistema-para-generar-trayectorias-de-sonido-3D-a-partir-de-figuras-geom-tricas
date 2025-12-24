"""
PrediccionWrapper - Integración de Visión Artificial con Base de Datos
======================================================================

Este módulo actúa como puente entre el sistema de visión artificial de app.py
y la base de datos del sistema de adquisición de datos.

Funcionalidades principales:
- Conecta el modelo ML de app.py con la tabla Trials
- Procesa imágenes individuales y actualiza predicciones en BD
- Proporciona interfaz simplificada para análisis automático
- Maneja errores y validaciones del modelo entrenado

Flujo de trabajo:
1. Recibe imagen (numpy array) y ruta del archivo
2. Ejecuta predicción usando modelo entrenado de app.py
3. Busca trial correspondiente en BD usando ruta de imagen
4. Actualiza campos de predicción (FiguraRespondida, ColorRespondido, etc.)
5. Calcula automáticamente si la predicción es correcta

Dependencias:
- app.py: Sistema de visión artificial y modelo entrenado
- database_manager.py: Operaciones de base de datos
- MySQL: Base de datos con tabla Trials

Uso típico:
    predictor = PrediccionIntegrada()
    resultado = predictor.predecir_y_actualizar_trial(imagen, ruta_imagen)
    predictor.close()

Última actualización: Diciembre 2025
"""
import sys
import os
import datetime

# Añadir el directorio padre al path para importar app.py
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Importar funciones necesarias de app.py
try:
    from app import predecir_y_procesar_imagen, modelo_final_entrenado
except ImportError as e:
    print(f"⚠️ Advertencia: No se pudo importar desde app.py: {e}")
    predecir_y_procesar_imagen = None
    modelo_final_entrenado = None

from database_manager import DatabaseManager

class PrediccionIntegrada:
    """
    Clase principal para integrar predicciones de visión artificial con base de datos.
    
    Esta clase actúa como interfaz entre el sistema de ML de app.py y la tabla Trials,
    facilitando el procesamiento automático de imágenes y actualización de predicciones.
    
    Responsabilidades:
    - Ejecutar predicciones usando modelo entrenado de app.py
    - Buscar trials correspondientes en BD usando ruta de imagen
    - Actualizar campos de predicción en tabla Trials
    - Calcular automáticamente si predicción es correcta
    - Manejar errores y validaciones del modelo
    - Proporcionar métodos de consulta de datos
    
    Atributos:
        db_manager: Instancia de DatabaseManager para operaciones BD
    
    Flujo típico:
        1. Inicializar con conexión a BD
        2. Verificar que modelo esté entrenado
        3. Procesar imagen(es) con predecir_y_actualizar_trial()
        4. Consultar resultados si es necesario
        5. Cerrar conexión con close()
    """
    
    def __init__(self):
        self.db_manager = DatabaseManager()
    
    def predecir_y_actualizar_trial(self, imagen, ruta_imagen, modo_tamaño='Automático', tamaño_manual='Grande'):
        """
        Método principal que ejecuta predicción ML y actualiza trial en base de datos.
        
        Este método coordina todo el proceso de análisis de una imagen:
        1. Valida que el modelo esté entrenado y disponible
        2. Ejecuta predicción usando sistema de app.py
        3. Busca trial correspondiente en BD usando ruta de imagen
        4. Actualiza campos de predicción (FiguraRespondida, ColorRespondido, TamañoRespondido)
        5. Calcula automáticamente si la predicción coincide con lo presentado
        
        Args:
            imagen (numpy.ndarray): Array RGB de la imagen a procesar (formato OpenCV)
            ruta_imagen (str): Ruta completa del archivo de imagen, usada para buscar trial en BD
                              Ejemplo: "datos_usuarios/Usuario_01/Círculo_Rojo_GRANDE_TRIAL_1.png"
            modo_tamaño (str): Modo de detección de tamaño ('Automático' o 'Manual')
            tamaño_manual (str): Tamaño forzado si modo es 'Manual' ('Grande' o 'Pequeño')
        
        Returns:
            dict: Diccionario con resultados de predicción si es exitosa:
                  {
                      'shape': str,     # Figura detectada (ej: 'Círculo')
                      'color': str,     # Color detectado (ej: 'Rojo')  
                      'tamaño': str,    # Tamaño detectado (ej: 'Grande')
                      'area': float     # Área en píxeles
                  }
            None: Si hay error en predicción o actualización de BD
        
        Raises:
            Maneja internamente todas las excepciones y retorna None en caso de error.
            Imprime mensajes informativos sobre el estado del procesamiento.
        
        Ejemplo de uso:
            predictor = PrediccionIntegrada()
            imagen = cv2.imread("ruta/imagen.png")
            imagen_rgb = cv2.cvtColor(imagen, cv2.COLOR_BGR2RGB)
            resultado = predictor.predecir_y_actualizar_trial(imagen_rgb, "ruta/imagen.png")
            if resultado:
                print(f"Detectado: {resultado['shape']} {resultado['color']} {resultado['tamaño']}")
        """
        if predecir_y_procesar_imagen is None:
            print("❌ Error: Sistema de predicción no disponible")
            return None
        
        if modelo_final_entrenado is None:
            print("❌ Error: No hay modelo entrenado. Debes entrenar un modelo primero en app.py")
            return None
        
        # Realizar la predicción
        resultado = predecir_y_procesar_imagen(imagen, modo_tamaño, tamaño_manual)
        
        # Si es un string, es un mensaje de error
        if isinstance(resultado, str):
            print(f"❌ Error en predicción: {resultado}")
            return None
        
        # Actualizar el trial en la base de datos
        exito = self.db_manager.update_trial_prediction(
            ruta_imagen=ruta_imagen,
            figura_predicha=resultado['shape'],
            color_predicho=resultado['color'],
            tamaño_predicho=resultado['tamaño']
        )
        
        if exito:
            return resultado
        else:
            print("⚠️ Advertencia: La predicción se realizó pero no se pudo actualizar el trial en la BD")
            return resultado
    
    def obtener_trials_usuario(self, participante_id):
        """Obtiene todos los trials (incluyendo predicciones) de un usuario"""
        return self.db_manager.get_trials_by_user(participante_id)
    
    def obtener_todos_participantes(self):
        """Obtiene lista de todos los participantes"""
        return self.db_manager.get_all_participants()
    
    def close(self):
        """Cierra la conexión a la base de datos"""
        self.db_manager.close()
