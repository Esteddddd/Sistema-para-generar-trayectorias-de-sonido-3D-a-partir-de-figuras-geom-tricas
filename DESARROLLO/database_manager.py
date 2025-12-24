"""
DatabaseManager - Gestor de Base de Datos para Sistema de Audio 3D
===================================================================

Este módulo maneja todas las operaciones de base de datos del sistema,
incluyendo:
- Conexión a MySQL
- CRUD de participantes, trials y predicciones
- Consultas de estadísticas y análisis
- Exportación de datos


última Fecha Atualización: 27 de Noviembre 2025
"""

import mysql.connector
import datetime
import pandas as pd
import os

class DatabaseManager:
    """
    Clase principal para gestionar todas las operaciones con la base de datos MySQL.
    
    Responsabilidades:
    - Establecer y mantener conexión con MySQL
    - Insertar participantes, trials y predicciones
    - Consultar datos para visualización y análisis
    - Generar estadísticas y reportes
    - Exportar datos a Excel
    
    Atributos:
        conn: Conexión activa a MySQL
        cursor: Cursor para ejecutar consultas SQL
    """
    def __init__(self, host='localhost', user='root', password='12345', database='estudio_audio3d'):
        """
        Constructor - Inicializa la conexión a la base de datos MySQL.
        
        Args:
            host (str): Dirección del servidor MySQL (default: 'localhost')
            user (str): Usuario de MySQL (default: 'root')
            password (str): Contraseña del usuario (default: '12345')
            database (str): Nombre de la base de datos (default: 'estudio_audio3d')
        
        Comportamiento:
            - Intenta establecer conexión con MySQL
            - Si tiene éxito, crea cursor para ejecutar consultas
            - Si falla, muestra mensaje de error detallado y establece conn=None
        
        Nota:
            Siempre verificar self.conn antes de ejecutar operaciones
        """
        try:
            # Establecer conexión con MySQL usando mysql-connector-python
            self.conn = mysql.connector.connect(
                host=host,
                user=user,
                password=password,
                database=database
            )
            # Crear cursor para ejecutar consultas SQL
            self.cursor = self.conn.cursor()
            print("==============================================")
            print("CONEXIÓN A LA BASE DE DATOS EXITOSA.")
            print("==============================================")
        except mysql.connector.Error as err:
            # Manejo de errores de conexión con mensajes informativos
            print("!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!")
            print("!!! ERROR CRÍTICO AL CONECTAR CON LA BASE DE DATOS !!!")
            print(f"!!! DETALLES DEL ERROR: {err}")
            print("!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!")
            print("\nPOSIBLES CAUSAS:")
            print("1. ¿El servidor MySQL de XAMPP está ENCENDIDO?")
            print("2. ¿El Firewall de Windows está bloqueando la conexión?")
            print("3. ¿El usuario/contraseña son correctos?")
            # Establecer conn y cursor como None para indicar fallo
            self.conn = None
            self.cursor = None

    def add_participant(self, data):
        """
        Inserta un nuevo participante en la tabla Participantes.
        
        Args:
            data (dict): Diccionario con los datos del participante:
                - ParticipanteID: ID único (ej: "Usuario_01")
                - Nombre: Nombre completo
                - CodigoEstudiantil: Código de estudiante
                - Carrera: Carrera universitaria
                - Edad: Edad en años
                - Genero: Género del participante
                - ExperienciaAudio3D: Nivel de experiencia (Baja/Media/Alta)
                - PracticaMusical: Si/No
        
        Returns:
            bool: True si se insertó correctamente, False si hubo error
        
        Efectos secundarios:
            - Registra FechaRegistro automáticamente (fecha actual)
            - Registra HoraIngreso automáticamente (timestamp actual)
            - Exporta todos los participantes a Excel después de insertar
        
        Nota:
            Usa prepared statements (%s) para prevenir SQL injection
        """
        # Verificar que hay conexión activa
        if not self.conn: return False
        
        # Query SQL con placeholders para seguridad
        sql = """INSERT INTO Participantes 
                (ParticipanteID, Nombre, CodigoEstudiantil, Carrera, Edad, Genero, ExperienciaAudio3D, PracticaMusical, FechaRegistro, HoraIngreso) 
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)"""
        
        # Tupla de valores en el mismo orden que los placeholders
        values = (
            data['ParticipanteID'],
            data['Nombre'],
            data['CodigoEstudiantil'],
            data['Carrera'],
            data['Edad'],
            data['Genero'],
            data['ExperienciaAudio3D'],
            data['PracticaMusical'],
            datetime.date.today(),          # Fecha actual
            datetime.datetime.now()          # Hora exacta de ingreso
        )
        
        try:
            # Ejecutar query con valores
            self.cursor.execute(sql, values)
            # Confirmar cambios en la base de datos
            self.conn.commit()
            print(f"Participante {data['ParticipanteID']} añadido a la base de datos.")
            # Exportar automáticamente a Excel para backup
            self.export_participants_to_excel()
            return True
        except mysql.connector.Error as err:
            # Mostrar error específico para debugging
            print(f"ERROR REAL DE LA BASE DE DATOS: {err}")
            # Revertir cambios si hubo error
            self.conn.rollback()
            return False
    def add_trial(self, data):
        """
        Registra un trial (intento de dibujo) en la tabla Trials.
        
        Args:
            data (dict): Datos del trial con campos:
                - ParticipanteID: ID del participante
                - SesionID: Número de sesión (normalmente 1)
                - FiguraPresentada: Figura solicitada (Círculo, Cuadrado, etc.)
                - ColorPresentado: Color solicitado (Rojo, Verde, Azul)
                - TamañoPresentado: Tamaño solicitado (Grande, Pequeño)
                - TiempoRespuesta_ms: Tiempo en milisegundos
                - Timestamp: Momento del dibujo
                - RutaImagen: Path del archivo PNG guardado
        
        Returns:
            int: TrialID del registro insertado (usado para vincular predicciones)
            None: Si hubo error
        
        Nota:
            El TrialID retornado es crucial para vincular predicciones posteriores
        """
        if not self.conn: return None
        
        # Query SQL - Usar solo los campos que existen en la nueva estructura
        sql = """INSERT INTO Trials 
                 (ParticipanteID, SesionID, FiguraPresentada, ColorPresentado, TamañoPresentado, 
                  TiempoRespuesta_ms, Timestamp, RutaImagen) 
                 VALUES (%s, %s, %s, %s, %s, %s, %s, %s)"""
                 
        values = (
            data['ParticipanteID'], 
            data['SesionID'], 
            data['FiguraPresentada'],
            data['ColorPresentado'], 
            data['TamañoPresentado'],
            data['TiempoRespuesta_ms'], 
            data['Timestamp'], 
            data['RutaImagen']
        )
        
        try:
            self.cursor.execute(sql, values)
            self.conn.commit()
            trial_id = self.cursor.lastrowid
            print(f"✅ Trial {trial_id} para {data['ParticipanteID']} añadido correctamente.")
            return trial_id
        except mysql.connector.Error as err:
            print(f"❌ Error al añadir trial: {err}")
            self.conn.rollback()
            return None
    
    def add_prediction_only(self, data):
        """
        Añade una predicción a la tabla Predicciones usando el TrialID del último trial del participante
        """
        if not self.conn: return False
        
        participante_id = data['ParticipanteID']
        
        try:
            # 1. Verificar/crear participante
            check_sql = "SELECT ParticipanteID FROM Participantes WHERE ParticipanteID = %s"
            self.cursor.execute(check_sql, (participante_id,))
            result = self.cursor.fetchone()
            
            if not result:
                print(f"⚠️ Participante '{participante_id}' no existe. Creándolo automáticamente...")
                import datetime
                insert_participante = """INSERT INTO Participantes 
                                        (ParticipanteID, Nombre, CodigoEstudiantil, Carrera, Edad, Genero, 
                                         ExperienciaAudio3D, PracticaMusical, FechaRegistro) 
                                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)"""
                
                valores_participante = (
                    participante_id, participante_id, 'N/A', 'N/A', 0, 'N/A', 'N/A', 'N/A', datetime.date.today()
                )
                
                self.cursor.execute(insert_participante, valores_participante)
                self.conn.commit()
                print(f"✅ Participante '{participante_id}' creado automáticamente")
            
            # 2. Obtener el último TrialID del participante (sin predicción)
            get_trial_sql = """SELECT t.TrialID 
                              FROM Trials t
                              LEFT JOIN Predicciones p ON t.TrialID = p.TrialID
                              WHERE t.ParticipanteID = %s 
                                AND t.FiguraPresentada != 'N/A'
                                AND p.TrialID IS NULL
                              ORDER BY t.Timestamp ASC
                              LIMIT 1"""
            
            self.cursor.execute(get_trial_sql, (participante_id,))
            trial_result = self.cursor.fetchone()
            
            if not trial_result:
                print(f"⚠️ No hay trials sin predicción para {participante_id}")
                print(f"💡 Asegúrate de que el participante haya dibujado figuras en main_v2.py primero")
                return False
            
            trial_id = trial_result[0]
            print(f"🔗 Asociando predicción con TrialID: {trial_id}")
            
            # 3. Normalizar formato (GRANDE → Grande, etc.)
            figura = data['FiguraRespondida'].capitalize()
            color = data['ColorRespondido'].capitalize()
            tamaño = data['TamañoRespondido'].capitalize()
            
            # 4. Insertar en tabla Predicciones
            sql = """INSERT INTO Predicciones 
                     (TrialID, FiguraPredicha, ColorPredicho, TamañoPredicho, AreaPixeles, TimestampPrediccion) 
                     VALUES (%s, %s, %s, %s, %s, %s)"""
                     
            values = (
                trial_id,
                figura,
                color,
                tamaño,
                data.get('AreaPixeles', 0),
                data['Timestamp']
            )
            
            self.cursor.execute(sql, values)
            self.conn.commit()
            print(f"✅ Predicción guardada para TrialID {trial_id}: {figura} {color} {tamaño}")
            return True
            
        except mysql.connector.Error as err:
            print(f"❌ Error al guardar predicción: {err}")
            self.conn.rollback()
            return False
            
    def export_participants_to_excel(self):
        if not self.conn: return False
        
        try:
            # Leer todos los datos de la tabla de participantes
            df = pd.read_sql("SELECT * FROM Participantes", self.conn)
            
            # Guardar en un archivo de Excel
            excel_path = "registro_participantes.xlsx"
            df.to_excel(excel_path, index=False)
            print(f"Datos de participantes exportados a {excel_path}")
            
        except Exception as e:
            print(f"Error al exportar a Excel: {e}")

    def get_trials_by_user(self, participante_id):
        """Obtiene todos los trials (incluyendo predicciones) de un usuario específico"""
        if not self.conn: return []
        
        sql = """SELECT FiguraPresentada, ColorPresentado, TamañoPresentado,
                        FiguraRespondida, ColorRespondido, TamañoRespondido,
                        EsCorrecto, TiempoRespuesta_ms, Timestamp, RutaImagen 
                 FROM Trials 
                 WHERE ParticipanteID = %s 
                 ORDER BY Timestamp DESC"""
        
        try:
            self.cursor.execute(sql, (participante_id,))
            results = self.cursor.fetchall()
            return results
        except mysql.connector.Error as err:
            print(f"❌ Error al obtener trials: {err}")
            return []
    
    def get_trials_and_predictions(self, participante_id):
        """
        Obtiene trials con sus predicciones usando la vista Vista_Comparacion
        
        Returns:
            list: Lista de trials con predicciones y comparación
        """
        if not self.conn: return []
        
        # Usar la vista que hace la comparación automática
        sql = """SELECT 
                    TrialID,
                    FiguraPresentada,
                    ColorPresentado,
                    TamañoPresentado,
                    FiguraPredicha,
                    ColorPredicho,
                    TamañoPredicho,
                    EsCorrecto,
                    TiempoRespuesta_ms,
                    TimestampDibujo,
                    RutaImagen
                 FROM Vista_Comparacion
                 WHERE ParticipanteID = %s
                 ORDER BY TrialID ASC"""
        
        try:
            self.cursor.execute(sql, (participante_id,))
            results = self.cursor.fetchall()
            return results
            
        except mysql.connector.Error as err:
            print(f"❌ Error al obtener trials y predicciones: {err}")
            # Si la vista no existe, usar consulta alternativa
            print("💡 Intentando consulta alternativa...")
            sql_alt = """SELECT 
                            t.TrialID,
                            t.FiguraPresentada,
                            t.ColorPresentado,
                            t.TamañoPresentado,
                            p.FiguraPredicha,
                            p.ColorPredicho,
                            p.TamañoPredicho,
                            CASE 
                                WHEN LOWER(t.FiguraPresentada) = LOWER(p.FiguraPredicha) AND
                                     LOWER(t.ColorPresentado) = LOWER(p.ColorPredicho) AND
                                     LOWER(t.TamañoPresentado) = LOWER(p.TamañoPredicho)
                                THEN 1
                                ELSE 0
                            END AS EsCorrecto,
                            t.TiempoRespuesta_ms,
                            t.Timestamp,
                            t.RutaImagen
                         FROM Trials t
                         LEFT JOIN Predicciones p ON t.TrialID = p.TrialID
                         WHERE t.ParticipanteID = %s AND t.FiguraPresentada != 'N/A'
                         ORDER BY t.TrialID ASC"""
            
            try:
                self.cursor.execute(sql_alt, (participante_id,))
                return self.cursor.fetchall()
            except mysql.connector.Error as err2:
                print(f"❌ Error en consulta alternativa: {err2}")
                return []
    
    def update_trial_prediction(self, ruta_imagen, figura_predicha, color_predicho, tamaño_predicho):
        """
        Actualiza un trial existente con la predicción del sistema de visión artificial
        Busca el trial por la ruta de imagen y actualiza los campos de respuesta
        """
        if not self.conn: 
            print("❌ No hay conexión a la base de datos")
            return False
        
        print(f"\n🔍 Buscando trial con ruta: {ruta_imagen}")
        
        # Primero verificar si existe el trial
        check_sql = "SELECT TrialID, FiguraPresentada, ColorPresentado, TamañoPresentado FROM Trials WHERE RutaImagen = %s"
        try:
            self.cursor.execute(check_sql, (ruta_imagen,))
            result = self.cursor.fetchone()
            
            if not result:
                print(f"❌ No se encontró ningún trial con la ruta: {ruta_imagen}")
                print("💡 Verifica que:")
                print("   1. La ruta sea exactamente la misma que está en la BD")
                print("   2. El trial haya sido creado desde main.py")
                print("   3. No haya espacios o caracteres extra")
                return False
            
            trial_id, fig_pres, col_pres, tam_pres = result
            print(f"✅ Trial encontrado (ID: {trial_id})")
            print(f"   Presentado: {fig_pres} {col_pres} {tam_pres}")
            print(f"   Predicción: {figura_predicha} {color_predicho} {tamaño_predicho}")
            
        except mysql.connector.Error as err:
            print(f"❌ Error al buscar trial: {err}")
            return False
        
        # Ahora actualizar
        sql = """UPDATE Trials 
                 SET FiguraRespondida = %s, 
                     ColorRespondido = %s, 
                     TamañoRespondido = %s,
                     EsCorrecto = (FiguraPresentada = %s AND 
                                   ColorPresentado = %s AND 
                                   TamañoPresentado = %s)
                 WHERE RutaImagen = %s"""
        
        values = (
            figura_predicha, color_predicho, tamaño_predicho,
            figura_predicha, color_predicho, tamaño_predicho,
            ruta_imagen
        )
        
        try:
            self.cursor.execute(sql, values)
            self.conn.commit()
            
            if self.cursor.rowcount > 0:
                # Verificar si es correcto
                es_correcto = (fig_pres == figura_predicha and 
                              col_pres == color_predicho and 
                              tam_pres == tamaño_predicho)
                estado = "✅ CORRECTO" if es_correcto else "❌ INCORRECTO"
                print(f"✅ Trial actualizado exitosamente - {estado}")
                return True
            else:
                print(f"⚠️ No se actualizó ningún registro")
                return False
                
        except mysql.connector.Error as err:
            print(f"❌ Error al actualizar trial: {err}")
            self.conn.rollback()
            return False
    
    def get_all_participants(self):
        """Obtiene la lista de todos los participantes"""
        if not self.conn: return []
        
        sql = "SELECT ParticipanteID, Nombre FROM Participantes ORDER BY FechaRegistro DESC"
        
        try:
            self.cursor.execute(sql)
            results = self.cursor.fetchall()
            return results
        except mysql.connector.Error as err:
            print(f"❌ Error al obtener participantes: {err}")
            return []
    
    def get_participant_stats(self, participante_id):
        """Obtiene estadísticas completas de un participante incluyendo hora de ingreso"""
        if not self.conn: return None
        
        sql = """SELECT 
                    p.ParticipanteID,
                    p.Nombre,
                    p.Edad,
                    p.Genero,
                    p.Carrera,
                    p.HoraIngreso,
                    COUNT(t.TrialID) as TotalTrials,
                    SUM(CASE WHEN pred.FiguraPredicha IS NOT NULL THEN 1 ELSE 0 END) as TrialsConPrediccion,
                    SUM(CASE 
                        WHEN LOWER(t.FiguraPresentada) = LOWER(pred.FiguraPredicha) AND
                             LOWER(t.ColorPresentado) = LOWER(pred.ColorPredicho) AND
                             LOWER(t.TamañoPresentado) = LOWER(pred.TamañoPredicho)
                        THEN 1 ELSE 0 
                    END) as Correctos,
                    AVG(t.TiempoRespuesta_ms) as TiempoPromedio
                 FROM Participantes p
                 LEFT JOIN Trials t ON p.ParticipanteID = t.ParticipanteID
                 LEFT JOIN Predicciones pred ON t.TrialID = pred.TrialID
                 WHERE p.ParticipanteID = %s
                 GROUP BY p.ParticipanteID"""
        
        try:
            self.cursor.execute(sql, (participante_id,))
            result = self.cursor.fetchone()
            return result
        except mysql.connector.Error as err:
            print(f"❌ Error al obtener estadísticas: {err}")
            return None
    
    def get_accuracy_by_category(self, participante_id):
        """Obtiene precisión por categoría (figura, color, tamaño) para gráficas"""
        if not self.conn: return None
        
        sql = """SELECT 
                    -- Por Figura
                    SUM(CASE WHEN LOWER(t.FiguraPresentada) = LOWER(pred.FiguraPredicha) THEN 1 ELSE 0 END) as FiguraCorrecta,
                    COUNT(pred.FiguraPredicha) as TotalFigura,
                    -- Por Color
                    SUM(CASE WHEN LOWER(t.ColorPresentado) = LOWER(pred.ColorPredicho) THEN 1 ELSE 0 END) as ColorCorrecto,
                    COUNT(pred.ColorPredicho) as TotalColor,
                    -- Por Tamaño
                    SUM(CASE WHEN LOWER(t.TamañoPresentado) = LOWER(pred.TamañoPredicho) THEN 1 ELSE 0 END) as TamañoCorrecto,
                    COUNT(pred.TamañoPredicho) as TotalTamaño
                 FROM Trials t
                 LEFT JOIN Predicciones pred ON t.TrialID = pred.TrialID
                 WHERE t.ParticipanteID = %s AND pred.FiguraPredicha IS NOT NULL"""
        
        try:
            self.cursor.execute(sql, (participante_id,))
            result = self.cursor.fetchone()
            return result
        except mysql.connector.Error as err:
            print(f"❌ Error al obtener precisión por categoría: {err}")
            return None
    
    def get_accuracy_by_shape(self, participante_id):
        """Obtiene precisión por cada tipo de figura"""
        if not self.conn: return {}
        
        sql = """SELECT 
                    t.FiguraPresentada,
                    COUNT(*) as Total,
                    SUM(CASE WHEN LOWER(t.FiguraPresentada) = LOWER(pred.FiguraPredicha) THEN 1 ELSE 0 END) as Correctos
                 FROM Trials t
                 LEFT JOIN Predicciones pred ON t.TrialID = pred.TrialID
                 WHERE t.ParticipanteID = %s AND pred.FiguraPredicha IS NOT NULL
                 GROUP BY t.FiguraPresentada"""
        
        try:
            self.cursor.execute(sql, (participante_id,))
            results = self.cursor.fetchall()
            return {row[0]: {'total': row[1], 'correctos': row[2]} for row in results}
        except mysql.connector.Error as err:
            print(f"❌ Error al obtener precisión por figura: {err}")
            return {}
    
    def get_all_participants_summary(self):
        """Obtiene resumen de todos los participantes incluyendo duración de sesión"""
        if not self.conn: return []
        
        sql = """SELECT 
                    p.ParticipanteID,
                    p.Nombre,
                    COUNT(t.TrialID) as TotalTrials,
                    SUM(CASE WHEN pred.FiguraPredicha IS NOT NULL THEN 1 ELSE 0 END) as TrialsConPrediccion,
                    SUM(CASE 
                        WHEN LOWER(t.FiguraPresentada) = LOWER(pred.FiguraPredicha) AND
                             LOWER(t.ColorPresentado) = LOWER(pred.ColorPredicho) AND
                             LOWER(t.TamañoPresentado) = LOWER(pred.TamañoPredicho)
                        THEN 1 ELSE 0 
                    END) as Correctos,
                    AVG(t.TiempoRespuesta_ms) as TiempoPromedio,
                    p.HoraIngreso,
                    p.HoraFinalizacion
                 FROM Participantes p
                 LEFT JOIN Trials t ON p.ParticipanteID = t.ParticipanteID
                 LEFT JOIN Predicciones pred ON t.TrialID = pred.TrialID
                 GROUP BY p.ParticipanteID
                 ORDER BY p.HoraIngreso DESC"""
        
        try:
            self.cursor.execute(sql)
            return self.cursor.fetchall()
        except mysql.connector.Error as err:
            print(f"❌ Error al obtener resumen de participantes: {err}")
            return []
    
    def get_next_participant_id(self):
        """Genera el siguiente ID de participante (Usuario_01, Usuario_02, etc.)"""
        if not self.conn: return "Usuario_01"
        
        sql = "SELECT ParticipanteID FROM Participantes WHERE ParticipanteID LIKE 'Usuario_%' ORDER BY ParticipanteID DESC LIMIT 1"
        
        try:
            self.cursor.execute(sql)
            result = self.cursor.fetchone()
            
            if result:
                # Extraer el número del último ID
                last_id = result[0]  # Ej: "Usuario_05"
                try:
                    number = int(last_id.split('_')[1])
                    next_number = number + 1
                    return f"Usuario_{next_number:02d}"  # Formato: Usuario_01, Usuario_02, etc.
                except:
                    return "Usuario_01"
            else:
                return "Usuario_01"
                
        except mysql.connector.Error as err:
            print(f"❌ Error al obtener siguiente ID: {err}")
            return "Usuario_01"

    def close(self):
        if self.conn and self.conn.is_connected():
            self.cursor.close()
            self.conn.close()
            print("Conexión a la base de datos cerrada.")