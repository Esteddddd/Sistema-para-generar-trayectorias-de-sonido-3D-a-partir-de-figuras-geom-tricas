-- ============================================================================
-- NUEVA ESTRUCTURA DE BASE DE DATOS
-- Separa Trials (dibujos) de Predicciones (modelo)
-- ============================================================================

USE estudio_audio3d;

-- ============================================================================
-- 1. CREAR TABLA DE PREDICCIONES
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
-- 2. MODIFICAR TABLA TRIALS (Limpiar campos de predicción)
-- ============================================================================

-- Nota: Si ya tienes datos, primero respáldalos
-- Estos campos ya no se usarán en Trials, solo en Predicciones

-- Opcional: Eliminar columnas de predicción de Trials
-- (Comentado por seguridad - descomenta si quieres limpiar la tabla)
/*
ALTER TABLE Trials 
DROP COLUMN FiguraRespondida,
DROP COLUMN ColorRespondido,
DROP COLUMN TamañoRespondido,
DROP COLUMN EsCorrecto;
*/

-- ============================================================================
-- 3. CREAR VISTA PARA COMPARACIÓN AUTOMÁTICA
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
    -- Comparación normalizada (case-insensitive)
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
WHERE t.FiguraPresentada != 'N/A';  -- Solo trials dibujados

-- ============================================================================
-- 4. FUNCIÓN PARA OBTENER EL ÚLTIMO TRIAL ID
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
-- 5. CONSULTAS ÚTILES
-- ============================================================================

-- Ver todos los trials con sus predicciones
SELECT * FROM Vista_Comparacion ORDER BY TrialID;

-- Ver solo trials con predicciones correctas
SELECT * FROM Vista_Comparacion WHERE EsCorrecto = 1;

-- Ver solo trials con predicciones incorrectas
SELECT * FROM Vista_Comparacion WHERE EsCorrecto = 0;

-- Ver trials sin predicción
SELECT t.TrialID, t.ParticipanteID, t.FiguraPresentada, t.ColorPresentado, t.TamañoPresentado
FROM Trials t
LEFT JOIN Predicciones p ON t.TrialID = p.TrialID
WHERE t.FiguraPresentada != 'N/A' AND p.TrialID IS NULL;

-- Estadísticas por participante
SELECT 
    ParticipanteID,
    COUNT(*) as TotalTrials,
    SUM(EsCorrecto) as Correctos,
    COUNT(*) - SUM(EsCorrecto) as Incorrectos,
    ROUND(SUM(EsCorrecto) / COUNT(*) * 100, 2) as PorcentajeAcierto
FROM Vista_Comparacion
GROUP BY ParticipanteID;

-- ============================================================================
-- 6. MIGRAR DATOS EXISTENTES (Si ya tienes datos)
-- ============================================================================

-- Migrar predicciones existentes de Trials a Predicciones
-- (Solo ejecutar si ya tienes datos y quieres migrarlos)
/*
INSERT INTO Predicciones (TrialID, FiguraPredicha, ColorPredicho, TamañoPredicho, TimestampPrediccion)
SELECT 
    TrialID,
    FiguraRespondida,
    ColorRespondido,
    TamañoRespondido,
    Timestamp
FROM Trials
WHERE FiguraRespondida IS NOT NULL 
  AND FiguraRespondida != 'Pendiente'
  AND FiguraRespondida != 'N/A';
*/

-- ============================================================================
-- VERIFICACIÓN
-- ============================================================================

-- Verificar estructura
DESCRIBE Trials;
DESCRIBE Predicciones;

-- Verificar vista
SELECT * FROM Vista_Comparacion LIMIT 5;

-- ============================================================================
-- FIN DEL SCRIPT
-- ============================================================================
