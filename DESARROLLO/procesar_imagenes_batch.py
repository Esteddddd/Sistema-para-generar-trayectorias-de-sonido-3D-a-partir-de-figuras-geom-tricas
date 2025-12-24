"""
Procesamiento en Lote de Imágenes - Automatización de Análisis ML
=================================================================

Este script automatiza el procesamiento masivo de imágenes guardadas por main_v2.py,
aplicando el modelo de visión artificial y actualizando la base de datos con resultados.

Propósito:
- Procesar automáticamente todas las imágenes en datos_usuarios/
- Aplicar modelo ML de app.py a cada imagen
- Actualizar tabla Trials con predicciones (FiguraRespondida, ColorRespondido, etc.)
- Generar estadísticas de precisión y reportes de procesamiento
- Facilitar análisis masivo sin intervención manual

Funcionalidades principales:
1. Procesamiento de todos los usuarios o usuario específico
2. Carga automática de imágenes PNG desde carpetas de usuarios
3. Aplicación del modelo de visión artificial (usando prediccion_wrapper)
4. Actualización automática de base de datos
5. Generación de reportes con estadísticas de éxito/fallo
6. Interfaz de menú interactivo para facilidad de uso

Flujo de trabajo:
1. Escanea carpetas en datos_usuarios/ (Usuario_01, Usuario_02, etc.)
2. Para cada imagen PNG encontrada:
   - Carga imagen con OpenCV
   - Convierte a formato RGB
   - Ejecuta predicción usando PrediccionIntegrada
   - Actualiza trial correspondiente en BD
   - Registra resultado (exitoso/fallido)
3. Genera reporte final con estadísticas por usuario

Dependencias:
- prediccion_wrapper.py: Interfaz de predicción
- app.py: Modelo de visión artificial entrenado
- OpenCV: Carga y procesamiento de imágenes
- MySQL: Base de datos con estructura de trials

Uso típico:
    python procesar_imagenes_batch.py
    > Seleccionar opción 1 (todos los usuarios)
    > Ver estadísticas de procesamiento

Requisitos previos:
- Modelo entrenado en app.py
- Imágenes guardadas en datos_usuarios/
- MySQL corriendo con base de datos estudio_audio3d

Última actualización: Diciembre 2025
"""

import os
import sys
import cv2
from pathlib import Path

# Añadir el directorio padre al path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from DESARROLLO.prediccion_wrapper import PrediccionIntegrada

def procesar_usuario(predictor, usuario_id, carpeta_usuario, verbose=True):
    """
    Procesa todas las imágenes de un usuario específico y actualiza los trials
    
    Args:
        predictor: Instancia de PrediccionIntegrada
        usuario_id: ID del usuario (ej: "Usuario_01")
        carpeta_usuario: Ruta a la carpeta del usuario
        verbose: Si True, imprime información detallada
    
    Returns:
        Tupla (exitosas, fallidas, total)
    """
    exitosas = 0
    fallidas = 0
    
    # Obtener todas las imágenes PNG en la carpeta
    imagenes = list(Path(carpeta_usuario).glob("*.png"))
    total = len(imagenes)
    
    if verbose:
        print(f"\n{'='*80}")
        print(f"Procesando {usuario_id}: {total} imágenes encontradas")
        print(f"{'='*80}")
    
    for idx, ruta_imagen in enumerate(imagenes, 1):
        try:
            # Cargar imagen
            imagen = cv2.imread(str(ruta_imagen))
            if imagen is None:
                if verbose:
                    print(f"❌ [{idx}/{total}] No se pudo cargar: {ruta_imagen.name}")
                fallidas += 1
                continue
            
            # Convertir a RGB
            imagen_rgb = cv2.cvtColor(imagen, cv2.COLOR_BGR2RGB)
            
            # Predecir y actualizar trial
            resultado = predictor.predecir_y_actualizar_trial(
                imagen=imagen_rgb,
                ruta_imagen=str(ruta_imagen),
                modo_tamaño='Automático'
            )
            
            if resultado:
                if verbose:
                    print(f"✅ [{idx}/{total}] {ruta_imagen.name}")
                    print(f"    → {resultado['shape']} {resultado['color']} {resultado['tamaño']} ({resultado['area']:.0f} px)")
                exitosas += 1
            else:
                if verbose:
                    print(f"❌ [{idx}/{total}] Error en predicción: {ruta_imagen.name}")
                fallidas += 1
                
        except Exception as e:
            if verbose:
                print(f"❌ [{idx}/{total}] Excepción: {ruta_imagen.name} - {e}")
            fallidas += 1
    
    return exitosas, fallidas, total

def procesar_todos_usuarios(carpeta_base="datos_usuarios", verbose=True):
    """
    Procesa todos los usuarios en la carpeta datos_usuarios/
    
    Args:
        carpeta_base: Ruta a la carpeta base con datos de usuarios
        verbose: Si True, imprime información detallada
    
    Returns:
        Diccionario con estadísticas por usuario
    """
    # Inicializar predictor
    predictor = PrediccionIntegrada()
    
    # Verificar que hay modelo entrenado
    from app import modelo_final_entrenado
    if modelo_final_entrenado is None:
        print("❌ ERROR: No hay modelo entrenado.")
        print("   Debes entrenar un modelo en app.py primero.")
        predictor.close()
        return None
    
    print("\n" + "="*80)
    print("🤖 PROCESAMIENTO EN LOTE DE IMÁGENES")
    print("="*80)
    print(f"Carpeta base: {carpeta_base}")
    print(f"Modelo: ✅ Cargado")
    
    # Obtener todas las carpetas de usuarios
    carpeta_base_path = Path(carpeta_base)
    if not carpeta_base_path.exists():
        print(f"\n❌ ERROR: La carpeta {carpeta_base} no existe")
        predictor.close()
        return None
    
    carpetas_usuarios = [d for d in carpeta_base_path.iterdir() if d.is_dir()]
    
    if not carpetas_usuarios:
        print(f"\n⚠️  No se encontraron carpetas de usuarios en {carpeta_base}")
        predictor.close()
        return None
    
    print(f"Usuarios encontrados: {len(carpetas_usuarios)}")
    
    # Procesar cada usuario
    estadisticas = {}
    
    for carpeta_usuario in carpetas_usuarios:
        usuario_id = carpeta_usuario.name
        exitosas, fallidas, total = procesar_usuario(
            predictor, 
            usuario_id, 
            carpeta_usuario, 
            verbose
        )
        
        estadisticas[usuario_id] = {
            'exitosas': exitosas,
            'fallidas': fallidas,
            'total': total
        }
    
    # Cerrar conexión
    predictor.close()
    
    # Mostrar resumen
    print("\n" + "="*80)
    print("📊 RESUMEN GENERAL")
    print("="*80)
    
    total_exitosas = sum(e['exitosas'] for e in estadisticas.values())
    total_fallidas = sum(e['fallidas'] for e in estadisticas.values())
    total_imagenes = sum(e['total'] for e in estadisticas.values())
    
    for usuario_id, stats in estadisticas.items():
        porcentaje = (stats['exitosas'] / stats['total'] * 100) if stats['total'] > 0 else 0
        print(f"\n{usuario_id}:")
        print(f"  ✅ Exitosas: {stats['exitosas']}/{stats['total']} ({porcentaje:.1f}%)")
        if stats['fallidas'] > 0:
            print(f"  ❌ Fallidas: {stats['fallidas']}")
    
    print("\n" + "-"*80)
    porcentaje_total = (total_exitosas / total_imagenes * 100) if total_imagenes > 0 else 0
    print(f"TOTAL: {total_exitosas}/{total_imagenes} exitosas ({porcentaje_total:.1f}%)")
    
    if total_fallidas > 0:
        print(f"       {total_fallidas} fallidas")
    
    print("="*80 + "\n")
    
    return estadisticas

def procesar_usuario_especifico(usuario_id, carpeta_base="datos_usuarios"):
    """
    Procesa solo un usuario específico
    
    Args:
        usuario_id: ID del usuario (ej: "Usuario_01")
        carpeta_base: Ruta a la carpeta base
    """
    carpeta_usuario = Path(carpeta_base) / usuario_id
    
    if not carpeta_usuario.exists():
        print(f"❌ ERROR: No existe la carpeta {carpeta_usuario}")
        return
    
    predictor = PrediccionIntegrada()
    
    # Verificar modelo
    from app import modelo_final_entrenado
    if modelo_final_entrenado is None:
        print("❌ ERROR: No hay modelo entrenado.")
        predictor.close()
        return
    
    exitosas, fallidas, total = procesar_usuario(
        predictor, 
        usuario_id, 
        carpeta_usuario, 
        verbose=True
    )
    
    predictor.close()
    
    print(f"\n{'='*80}")
    print(f"Resultado: {exitosas}/{total} exitosas")
    if fallidas > 0:
        print(f"          {fallidas} fallidas")
    print(f"{'='*80}\n")

def main():
    """Función principal con menú interactivo"""
    print("\n" + "="*80)
    print("🖼️  PROCESAMIENTO EN LOTE DE IMÁGENES")
    print("="*80)
    print("\nOpciones:")
    print("1. Procesar TODOS los usuarios")
    print("2. Procesar un usuario específico")
    print("3. Salir")
    
    opcion = input("\nSelecciona una opción (1-3): ").strip()
    
    if opcion == "1":
        print("\n⏳ Procesando todos los usuarios...")
        procesar_todos_usuarios(verbose=True)
        
    elif opcion == "2":
        usuario_id = input("\nIngresa el ID del usuario (ej: Usuario_01): ").strip()
        if usuario_id:
            print(f"\n⏳ Procesando {usuario_id}...")
            procesar_usuario_especifico(usuario_id)
        else:
            print("❌ ID de usuario no válido")
            
    elif opcion == "3":
        print("\n👋 ¡Hasta luego!")
        
    else:
        print("\n❌ Opción no válida")

if __name__ == "__main__":
    # Verificar que estamos en el directorio correcto
    if not os.path.exists("datos_usuarios"):
        print("\n⚠️  ADVERTENCIA: No se encuentra la carpeta 'datos_usuarios'")
        print("   Asegúrate de ejecutar este script desde el directorio DESARROLLO/")
        print("   o ajusta la ruta en el código.\n")
    
    # Ejecutar menú
    main()
