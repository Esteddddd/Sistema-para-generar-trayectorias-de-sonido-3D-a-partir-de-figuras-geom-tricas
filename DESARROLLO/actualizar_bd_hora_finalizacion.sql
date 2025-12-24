-- Script para agregar campo HoraFinalizacion a tabla Participantes
-- Fecha: 1 de Diciembre 2025
-- Propósito: Registrar hora de finalización de sesión para calcular duración total

USE estudio_audio3d;

-- Agregar campo HoraFinalizacion después de HoraIngreso
ALTER TABLE Participantes 
ADD COLUMN HoraFinalizacion DATETIME DEFAULT NULL 
AFTER HoraIngreso;

-- Verificar que el campo se agregó correctamente
DESCRIBE Participantes;

-- Mensaje de confirmación
SELECT 'Campo HoraFinalizacion agregado exitosamente' AS Estado;
