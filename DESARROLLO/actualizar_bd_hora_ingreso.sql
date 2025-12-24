-- Agregar campo HoraIngreso a la tabla Participantes
-- Este campo registrará la hora exacta en que el participante inicia su sesión

ALTER TABLE Participantes 
ADD COLUMN HoraIngreso DATETIME DEFAULT NULL AFTER FechaRegistro;

-- Verificar que se agregó correctamente
DESCRIBE Participantes;
