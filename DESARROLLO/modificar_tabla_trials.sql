-- Script para modificar la tabla Trials y permitir valores NULL
-- Ejecuta este script en phpMyAdmin o MySQL Workbench

USE estudio_audio3d;

-- Modificar las columnas para permitir NULL
ALTER TABLE Trials 
MODIFY COLUMN FiguraRespondida VARCHAR(50) NULL,
MODIFY COLUMN ColorRespondido VARCHAR(50) NULL,
MODIFY COLUMN TamañoRespondido VARCHAR(50) NULL,
MODIFY COLUMN EsCorrecto TINYINT(1) NULL;

-- Verificar los cambios
DESCRIBE Trials;

-- Mensaje de confirmación
SELECT 'Tabla Trials modificada correctamente. Ahora permite valores NULL en las columnas de predicción.' AS Resultado;
