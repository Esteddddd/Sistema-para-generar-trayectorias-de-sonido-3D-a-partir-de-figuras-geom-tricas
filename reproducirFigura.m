function reproducirFigura(vectorFigura, efectoAudio)
    % =========================================================================
    % FUNCIÓN PRINCIPAL - v3.0 con Modos de Calibración y No Clasificado
    % =========================================================================
    
    % --- 1. DECODIFICAR DATOS DE PYTHON ---
    Forma = vectorFigura(1); % {1-4: Figuras, 99: Calibración, 0: No Clasificado}
    Color = vectorFigura(2); % {1:Rojo, 2:Verde, 3:Azul}
    Tamano = vectorFigura(3); % {1:Pequeño, 2:Grande}

    % --- 2. LÓGICA DE MODOS ---
    if Forma >= 1 && Forma <= 4 % Modo Normal: Dibujar Figura
        if Tamano == 1; tiempo = 3; else; tiempo = 6; end
        fs = 44100;
        numMuestras = tiempo * fs;
        t = (0:numMuestras-1) / fs;
        
        % Generar fuente, definir ángulos, generar trayectoria y reproducir
        [Funcion, ~] = generarFuenteSonora(t, fs, tiempo, Color, efectoAudio, Forma);
        Angles.AngleS1 = 0; Angles.AngleN  = pi/4; Angles.AngleS2 = pi/2;
        Angles.AngleS3 = pi; Angles.AngleS4 = 3*pi/2; Angles.AngleN2 = 2*pi;
        Estereo = generarTrayectoria(Funcion, Angles, Forma, Color, t, tiempo, fs);
        
        % Loggear solo en modo normal
        loggearDatos(vectorFigura, efectoAudio);
        
        if ~isempty(Estereo)
            reproducirAudio(Estereo, fs);
            fprintf('Reproducción de Figura completada.\n');
        end

    elseif Forma == 99 % Modo Calibración de Intensidad
        tiempo = 4;
        fs = 44100;
        numMuestras = tiempo * fs;
        t = (0:numMuestras-1) / fs;
        
        [Funcion, ~] = generarFuenteSonora(t, fs, tiempo, Color, efectoAudio, Forma);
        
        % Crear señal omnidireccional (todos los canales iguales)
        canal_unico = Funcion * obtenerGananciaColor(Color);
        Estereo = repmat(canal_unico', 1, 5); % Repetir como 5 columnas idénticas
        
        reproducirAudio(Estereo, fs);
        fprintf('Reproducción de Calibración de Intensidad completada.\n');

    elseif Forma == 0 % Modo No Clasificado
        tiempo = 4;
        fs = 44100;
        numMuestras = tiempo * fs;
        t = (0:numMuestras-1) / fs;
        
        [Funcion, ~] = generarFuenteSonora(t, fs, tiempo, Color, efectoAudio, Forma);
        
        % Crear señal omnidireccional con ganancia por defecto
        canal_unico = Funcion * 0.65; % Intensidad media
        Estereo = repmat(canal_unico', 1, 5);
        
        reproducirAudio(Estereo, fs);
        fprintf('Reproducción de Sonido "No Clasificado" completada.\n');
    end
end

% =========================================================================
% SUB-FUNCIONES MODULARES
% =========================================================================

function ganancia = obtenerGananciaColor(color)
    % Función auxiliar para centralizar la lógica de ganancia por color.
    if color == 1; ganancia = 1.0;      % Rojo -> Fuerte
    elseif color == 2; ganancia = 0.65; % Verde -> Medio
    elseif color == 3; ganancia = 0.4;  % Azul -> Suave
    else; ganancia = 0.65; end          % Por defecto
end

function [Fuente, ft] = generarFuenteSonora(t, fs, tiempo, Color, efectoAudio, Forma)
    % ... (Esta función no cambia, solo se usa 'Forma' para el chirp) ...
    ft = 500; A = 1;
    if strcmpi(efectoAudio, 'Tono'); Fuente = A * sin(2 * pi * ft * t);
    elseif strcmpi(efectoAudio, 'Campana'); Fuente = simular_golpe_tenis(fs, tiempo);
    elseif strcmpi(efectoAudio, 'Viento'); Fuente = generarSonidoViento(fs, tiempo);
    elseif strcmpi(efectoAudio, 'Ruido blanco'); Fuente = rand(size(t)) - 0.5;
    elseif strcmpi(efectoAudio, 'Efecto chirp'); tipo = Forma - 1; if tipo < 0; tipo = 0; end; Fuente = generarEfectoChirp(tiempo, fs, 500, 100, 30, tipo, 0.1);
    else; Fuente = zeros(size(t));
    end
    if length(Fuente) < length(t); Fuente(end+1:length(t)) = 0; elseif length(Fuente) > length(t); Fuente = Fuente(1:length(t)); end
end

function Estereo = generarTrayectoria(Fuente, Angles, forma, color, t, tiempo, fs)
    % ... (Esta función no cambia, excepto que ahora usa obtenerGananciaColor) ...
    Estereo = [];
    ganancia_color = obtenerGananciaColor(color);

    switch forma
        case {1, 2, 3, 4}
            if forma == 1 || forma == 3; movement = variacion_lineal_constante(t, tiempo);
            elseif forma == 2; movement = variacion_lineal_trozos(t, tiempo);
            elseif forma == 4; movement = variacion_lineal_trozos_Pent(t, tiempo); end

            GS1 = coorPolarAvanzado(Angles.AngleS1, movement); GSN = coorPolarAvanzado(Angles.AngleN, movement);
            GS2 = coorPolarAvanzado(Angles.AngleS2, movement); GS3 = coorPolar(Angles.AngleS3, movement);
            GS4 = coorPolarAvanzado(Angles.AngleS4, movement); GSN2 = coorPolarAvanzado(Angles.AngleN2,movement);
            
            resultado1 = Fuente;
            pulso_a_sumar = [];
            if forma == 2; pulso_a_sumar = pulso(tiempo, fs, 1);
            elseif forma == 3; pulso_a_sumar = pulso(tiempo, fs, 2);
            elseif forma == 4; pulso_a_sumar = pulso(tiempo, fs, 3); end
            
            if ~isempty(pulso_a_sumar)
                len_res = length(resultado1);
                if length(pulso_a_sumar) < len_res; pulso_a_sumar(end+1:len_res) = 0; else; pulso_a_sumar = pulso_a_sumar(1:len_res); end
                resultado1 = resultado1 + pulso_a_sumar;
            end
            
            resultado1_con_intensidad = resultado1 * ganancia_color;

            if forma == 3 
                F = (GSN.*resultado1_con_intensidad + GSN2.*resultado1_con_intensidad);
            else
                F = GSN.*resultado1_con_intensidad;
            end
            L = GS2.*resultado1_con_intensidad; R = GS1.*resultado1_con_intensidad; 
            LS = GS4.*resultado1_con_intensidad; RS = GS3.*resultado1_con_intensidad;
            v = zeros(1, length(resultado1_con_intensidad));
            
            if forma == 1 || forma == 4; Estereo = [R', L', F', LS', RS'];
            elseif forma == 2; Estereo = [R', L', v', LS', RS'];
            elseif forma == 3; Estereo = [v', v', F', LS', RS'];
            end
    end
end

function loggearDatos(vectorFigura, efectoAudio)
    try
        nombreArchivoLog = 'log_datos_recibidos.mat';
        datosParaGuardar = struct('figura_vector', vectorFigura, 'audio_efecto', efectoAudio, 'timestamp', datetime('now'));
        if isfile(nombreArchivoLog); load(nombreArchivoLog, 'logCompleto'); logCompleto(end+1) = datosParaGuardar;
        else; logCompleto = datosParaGuardar; end
        save(nombreArchivoLog, 'logCompleto');
    catch ME; fprintf('Advertencia: No se pudo guardar el log. Error: %s\n', ME.message); end
end

function reproducirAudio(Estereo, fs)
    % Esta función se encarga de la reproducción del audio de 5 canales,
    % unificada con la lógica del script de prueba original.
    
    try
        % Usamos los mismos parámetros que en tu script de prueba.
        bufferSize = 512;
        frameSize = 512;

        deviceWriter = audioDeviceWriter('SampleRate', fs, ...
                                         'SupportVariableSizeInput', true, ...
                                         'BufferSize', bufferSize, ...
                                         'ChannelMappingSource', 'Auto');
        
        numFrames = floor(size(Estereo, 1) / frameSize);
        
        fprintf('Iniciando reproducción de audio con frameSize=%d...\n', frameSize);
        for i = 1:numFrames
            frame = Estereo((i-1)*frameSize + (1:frameSize), :);
            deviceWriter(frame);
        end
        
        % Manejar las muestras sobrantes es una buena práctica, las mantenemos.
        remainingSamples = Estereo(numFrames*frameSize + 1:end, :);
        if ~isempty(remainingSamples)
            deviceWriter(remainingSamples);
        end
        
        fprintf('Reproducción casi finalizada, esperando al buffer de audio...\n');
        
        % Pausa de seguridad para asegurar que el último buffer se reproduzca
        pause(0.2); 
        
        release(deviceWriter);
        fprintf('Dispositivo de audio liberado. Reproducción finalizada.\n');

    catch ME
        fprintf('ERROR DURANTE LA REPRODUCCIÓN DE AUDIO: %s\n', ME.message);
        fprintf('Asegúrate de tener un dispositivo de audio de 5 canales configurado.\n');
    end
end