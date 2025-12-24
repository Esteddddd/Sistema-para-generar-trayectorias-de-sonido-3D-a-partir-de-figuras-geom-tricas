"""
Script de prueba para verificar que las nuevas funcionalidades están correctamente implementadas
"""

print("=" * 60)
print("🧪 PRUEBA DE NUEVAS FUNCIONALIDADES - main_v2.py")
print("=" * 60)

# Test 1: Importaciones básicas
print("\n1️⃣ Verificando importaciones básicas...")
try:
    from database_manager import DatabaseManager
    print("   ✅ DatabaseManager importado correctamente")
except Exception as e:
    print(f"   ❌ Error al importar DatabaseManager: {e}")

# Test 2: Matplotlib
print("\n2️⃣ Verificando Matplotlib...")
try:
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    print(f"   ✅ Matplotlib {matplotlib.__version__} disponible")
except Exception as e:
    print(f"   ❌ Error con Matplotlib: {e}")

# Test 3: Kivy Garden Matplotlib (opcional)
print("\n3️⃣ Verificando Kivy Garden Matplotlib...")
try:
    from kivy.garden.matplotlib.backend_kivyagg import FigureCanvasKivyAgg
    print("   ✅ FigureCanvasKivyAgg disponible")
except Exception as e:
    print(f"   ⚠️  FigureCanvasKivyAgg no disponible: {e}")
    print("   💡 Ejecuta: garden install matplotlib")

# Test 4: Conexión a Base de Datos
print("\n4️⃣ Verificando conexión a Base de Datos...")
try:
    db = DatabaseManager()
    if db.conn:
        print("   ✅ Conexión a MySQL exitosa")
        
        # Verificar campo HoraIngreso
        try:
            db.cursor.execute("DESCRIBE Participantes")
            columns = [col[0] for col in db.cursor.fetchall()]
            if 'HoraIngreso' in columns:
                print("   ✅ Campo HoraIngreso existe en tabla Participantes")
            else:
                print("   ⚠️  Campo HoraIngreso NO existe")
                print("   💡 Ejecuta: actualizar_bd_hora_ingreso.sql")
        except Exception as e:
            print(f"   ⚠️  Error al verificar estructura: {e}")
        
        db.close()
    else:
        print("   ❌ No se pudo conectar a MySQL")
        print("   💡 Verifica que XAMPP esté corriendo")
except Exception as e:
    print(f"   ❌ Error: {e}")

# Test 5: Métodos nuevos en DatabaseManager
print("\n5️⃣ Verificando nuevos métodos en DatabaseManager...")
try:
    db = DatabaseManager()
    if db.conn:
        # Verificar que existan los métodos
        metodos_requeridos = [
            'get_participant_stats',
            'get_accuracy_by_category',
            'get_accuracy_by_shape'
        ]
        
        for metodo in metodos_requeridos:
            if hasattr(db, metodo):
                print(f"   ✅ Método {metodo}() existe")
            else:
                print(f"   ❌ Método {metodo}() NO existe")
        
        db.close()
except Exception as e:
    print(f"   ❌ Error: {e}")

# Test 6: Crear gráfica de prueba
print("\n6️⃣ Probando generación de gráfica...")
try:
    import matplotlib.pyplot as plt
    
    fig, ax = plt.subplots(figsize=(8, 4))
    fig.patch.set_facecolor('#0A0E1A')
    ax.set_facecolor('#141B2D')
    
    categories = ['Figura', 'Color', 'Tamaño']
    percentages = [85, 92, 78]
    colors = ['#00D9A3', '#2196F3', '#FF9800']
    
    ax.bar(categories, percentages, color=colors, alpha=0.8)
    ax.set_ylabel('Precisión (%)', color='white')
    ax.set_title('Gráfica de Prueba', color='white', fontweight='bold')
    
    # Guardar en archivo
    plt.savefig('test_grafica.png', facecolor='#0A0E1A')
    plt.close()
    
    print("   ✅ Gráfica generada correctamente")
    print("   📁 Archivo guardado: test_grafica.png")
except Exception as e:
    print(f"   ❌ Error al generar gráfica: {e}")

# Resumen
print("\n" + "=" * 60)
print("📊 RESUMEN DE PRUEBAS")
print("=" * 60)
print("""
✅ = Funcionalidad lista para usar
⚠️  = Requiere configuración adicional
❌ = Error que debe corregirse

Si todas las pruebas pasaron (✅), puedes ejecutar:
    cd DESARROLLO
    python main_v2.py

Si hay advertencias (⚠️), revisa:
    - INSTALAR_GRAFICAS.md (para gráficas)
    - actualizar_bd_hora_ingreso.sql (para campo HoraIngreso)
""")
print("=" * 60)
