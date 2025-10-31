import matlab.engine
import os

print("--- INICIO DE LA PRUEBA DE DIAGNÓSTICO ---")
print("Este script intentará imprimir un mensaje directamente en tu ventana de comandos de MATLAB.")

eng = None

try:
    # --- PASO 1: CONECTAR A LA SESIÓN COMPARTIDA ---
    print("\n[Paso 1] Buscando sesión de MATLAB compartida...")
    
    nombres_sesiones = matlab.engine.find_matlab()
    if not nombres_sesiones:
        raise RuntimeError("ERROR CRÍTICO: No se encontró ninguna sesión compartida. "
                           "Asegúrate de que MATLAB está abierto y has ejecutado 'matlab.engine.shareEngine' en su ventana de comandos.")
    
    print(f"   -> Encontrada(s): {nombres_sesiones}")
    eng = matlab.engine.connect_matlab(nombres_sesiones[0])
    print("   -> Conectado con éxito.")

    # --- PASO 2: EJECUTAR UN COMANDO DIRECTO ---
    # Usamos eng.eval para ejecutar un string como si lo escribiéramos en MATLAB.
    # Las comillas simples dentro del string son para que MATLAB lo interprete como un string.
    comando_matlab = "fprintf('>>> MENSAJE DE PRUEBA DESDE PYTHON. Si ves esto, la comunicación funciona. <<<\\n')"
    
    print(f"\n[Paso 2] Enviando este comando a MATLAB: {comando_matlab}")
    
    eng.eval(comando_matlab, nargout=0)
    
    print("\n   -> Comando enviado a MATLAB. Revisa AHORA MISMO la ventana de comandos de MATLAB.")
    print("   -> Deberías ver el mensaje '>>> MENSAJE DE PRUEBA...' impreso allí.")

    # --- PASO 3: DIAGNÓSTICO DE RUTA (PATH) ---
    print("\n[Paso 3] Preguntando a MATLAB dónde encontraría 'reproducirFigura'...")
    # Primero añadimos la ruta para asegurarnos de que debería encontrarla
    project_path = os.getcwd()
    eng.addpath(project_path, nargout=0)
    print(f"   -> Ruta del proyecto '{project_path}' añadida al path de MATLAB.")
    
    # Ahora preguntamos con 'which'
    ruta_encontrada = eng.which('reproducirFigura', nargout=1)
    
    if ruta_encontrada:
        print(f"   -> ¡Buenas noticias! MATLAB dice que encuentra 'reproducirFigura' en:")
        print(f"      {ruta_encontrada}")
    else:
        print("   -> ¡PROBLEMA! MATLAB reporta que NO encuentra el archivo 'reproducirFigura.m' en su path.")
        
except Exception as e:
    print("\n!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!")
    print(f"LA PRUEBA FALLÓ CON UN ERROR EN PYTHON: {e}")
    print("!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!")
finally:
    if eng:
        print("\nCerrando la conexión.")
        eng.quit()

print("\n--- FIN DE LA PRUEBA ---")