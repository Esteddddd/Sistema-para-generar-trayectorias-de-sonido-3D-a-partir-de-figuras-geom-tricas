-- ============================================================================
-- CONFIGURACIÓN COMPLETA DE BASE DE DATOS - SISTEMA AUDIO 3D
-- ============================================================================
-- INSTRUCCIONES:
-- 1. Crear base de datos: CREATE DATABASE estudio_audio3d;
-- 2. Ejecutar este script completo
-- ============================================================================

USE estudio_audio3d;

-- ============================================================================
-- 1. CREAR TABLA PARTICIPANTES
-- ============================================================================

CREATE TABLE IF NOT EXISTS Participantes (
    ParticipanteID VARCHAR(50) PRIMARY KEY,
    Nombre VARCHAR(100) NOT NULL,
    CodigoEstudiantil VARCHAR(20),
    Carrera VARCHAR(100),
    Edad INT,
    Genero VARCHAR(20),
    ExperienciaAudio3D VARCHAR(50),
    ExperienciaMusical VARCHAR(50),
    FechaRegistro DATE,
    HoraIngreso DATETIME DEFAULT NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- ============================================================================
-- 2. CREAR TABLA TRIALS
-- ============================================================================

CREATE TABLE IF NOT EXISTS Trials (
    TrialID INT AUTO_INCREMENT PRIMARY KEY,
    ParticipanteID VARCHAR(50),
    SesionID INT,
    FiguraPresentada VARCHAR(50),
    ColorPresentado VARCHAR(50),
    TamañoPresentado VARCHAR(50),
    FiguraRespondida VARCHAR(50),
    ColorRespondido VARCHAR(50),
    TamañoRespondido VARCHAR(50),
    EsCorrecto BOOLEAN,
    TiempoRespuesta_ms INT,
    Timestamp DATETIME,
    RutaImagen VARCHAR(255),
    FOREIGN KEY (ParticipanteID) REFERENCES Participantes(ParticipanteID) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- ============================================================================
-- 3. CREAR TABLA PREDICCIONES
-- ============================================================================

CREATE TABLE IF NOT EXISTS Predicciones (
    TrialID INT PRIMARY KEY,
    FiguraPredicha VARCHAR(50) NOT NULL,
    ColorPredicho VARCHAR(50) NOT NULL,
    TamañoPredicho VARCHAR(50) NOT NULL,
    AreaPixeles FLOAT,
    TimestampPrediccion DATETIME,
    FOREIGN KEY (TrialID) REFERENCES Trials(TrialID) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- ============================================================================
-- 4. CREAR VISTA PARA COMPARACIÓN AUTOMÁTICA
-- ============================================================================

CREATE OR REPLACE VIEW Vista_Comparacion AS
SELECT 
    t.TrialID,
    t.ParticipanteID,
    t.SesionID,
    t.FiguraPresentada,
    t.ColorPresentado,
    t.TamañoPresentado,
    p.FiguraPredicha,
    p.ColorPredicho,
    p.TamañoPredicho,
    -- Comparación automática
    CASE 
        WHEN LOWER(t.FiguraPresentada) = LOWER(p.FiguraPredicha) AND
             LOWER(t.ColorPresentado) = LOWER(p.ColorPredicho) AND
             LOWER(t.TamañoPresentado) = LOWER(p.TamañoPredicho)
        THEN 1
        ELSE 0
    END AS EsCorrecto,
    t.TiempoRespuesta_ms,
    t.Timestamp AS TimestampDibujo,
    p.TimestampPrediccion,
    t.RutaImagen
FROM Trials t
LEFT JOIN Predicciones p ON t.TrialID = p.TrialID
WHERE t.FiguraPresentada != 'N/A';

-- ============================================================================
-- 5. FUNCIÓN AUXILIAR
-- ============================================================================

DELIMITER //

CREATE FUNCTION IF NOT EXISTS GetUltimoTrialID(participante VARCHAR(50))
RETURNS INT
DETERMINISTIC
BEGIN
    DECLARE ultimo_id INT;
    
    SELECT TrialID INTO ultimo_id
    FROM Trials
    WHERE ParticipanteID = participante
      AND FiguraPresentada != 'N/A'
    ORDER BY Timestamp DESC
    LIMIT 1;
    
    RETURN IFNULL(ultimo_id, 0);
END //

DELIMITER ;

-- ============================================================================
-- VERIFICACIÓN
-- ============================================================================

-- Mostrar estructura de tablas
DESCRIBE Participantes;
DESCRIBE Trials;
DESCRIBE Predicciones;

-- Verificar vista
SELECT 'Vista_Comparacion creada correctamente' as Status;

-- ============================================================================
-- FIN DE CONFIGURACIÓN
-- ============================================================================