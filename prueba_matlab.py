import matlab.engine
import os

print("--- INICIO DE LA PRUEBA DE CONEXIÓN CON MATLAB ---")

eng = None  # Inicializamos la variable

try:
    # 1. Conectar con el motor de MATLAB
    print("Paso 1: Intentando conectar con el motor de MATLAB...")
    
    # Encuentra los nombres de las sesiones de MATLAB compartidas
    nombres_sesiones = matlab.engine.find_matlab()
    if not nombres_sesiones:
       raise RuntimeError("No se encontró ninguna sesión de MATLAB compartida. Asegúrate de haber ejecutado 'matlab.engine.shareEngine' en MATLAB.")

    print(f"Sesiones de MATLAB encontradas: {nombres_sesiones}")
    # Conéctate a la primera sesión encontrada
    eng = matlab.engine.connect_matlab(nombres_sesiones[0])
    
    print("✅ ¡Éxito! Motor de MATLAB conectado.")

    # 2. Añadir la ruta del proyecto
    print("\nPaso 2: Añadiendo la ruta del proyecto al path de MATLAB...")
    project_path = os.getcwd() # Obtiene la ruta de la carpeta actual
    eng.addpath(project_path, nargout=0)
    print(f"✅ ¡Éxito! Ruta '{project_path}' añadida.")

    # 3. Probar un comando simple de MATLAB
    print("\nPaso 3: Probando un comando simple (cálculo de raíz cuadrada)...")
    resultado = eng.sqrt(16.0)
    print(f"✅ ¡Éxito! Resultado de eng.sqrt(16.0) es: {resultado}")

    # 4. Probar la llamada a tu función con datos de prueba
    print("\nPaso 4: Intentando llamar a 'reproducirFigura' con datos fijos...")
    
    # Preparamos los datos en el formato correcto que MATLAB espera
    vector_de_prueba = matlab.double([2.0, 1.0]) # Cuadrado (2), Rojo (1)
    efecto_de_prueba = "Prueba de Sonido"
    
    print(f"   - Enviando vector: {vector_de_prueba}")
    print(f"   - Enviando efecto: '{efecto_de_prueba}'")
    
    # Llamamos a la función. El try/except capturará cualquier error de MATLAB
    eng.reproducirFigura(vector_de_prueba, efecto_de_prueba, nargout=0)
    
    print("✅ ¡Éxito! La función 'reproducirFigura' fue llamada sin errores desde Python.")
    print("   -> Revisa la ventana de comandos de MATLAB para ver el resultado impreso.")

except Exception as e:
    print("\n----------------------------------------------------")
    print("❌ ERROR: La prueba falló.")
    print(f"   El error ocurrió aquí: {e}")
    print("----------------------------------------------------")

finally:
    if eng:
        print("\nCerrando la conexión con MATLAB.")
        eng.quit()

print("\n--- FIN DE LA PRUEBA ---")