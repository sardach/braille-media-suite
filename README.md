# Braille Media Suite

Braille Media Suite es un visor de imagen/video en Braille de enfoque comercial (software libre), con:

- CLI profesional (`braille-media`) para terminal.
- App web local para uso inmediato en navegador.
- Audio/TTS, subtítulos, perfiles y exportaciones.
- Base inicial de core en Rust para migración de rendimiento.

## Componentes

- `src/braille_media/`: paquete principal Python.
- `terminal/braille_terminal_viewer.py`: wrapper de compatibilidad.
- `web/`: app web local (HTML/CSS/JS).
- `core-rs/`: núcleo Rust inicial (`braille-media-core`).
- `tests/`: pruebas de configuración y subtítulos.

## Instalación (CLI)

```bash
cd /home/chema/braille-media-suite
python3 -m venv .venv
source .venv/bin/activate
pip install -e .
```

Opcional (TTS Python):

```bash
pip install -e .[audio]
```

Para permitir backend `pyttsx3` (desactivado por defecto):

```bash
export BRAILLE_MEDIA_ENABLE_PYTTSX3=1
```

## Comandos principales

### Diagnóstico

```bash
braille-media doctor
```

### Reproducir imagen/video en terminal

```bash
braille-media play /ruta/media.mp4 --width 120 --fps 24 --loop --speak
```

Opciones útiles:

- `--subtitle archivo.srt` seguimiento de subtítulos con TTS.
- `--no-clear` para debug sin limpiar terminal.
- `--profile nombre` para usar perfil guardado.
- `--speak` activa TTS de forma explícita (opt-in).
- `--fit-terminal` (por defecto) ajusta automáticamente la resolución al ancho de tu terminal.
- `--no-fit-terminal` desactiva el autoajuste.
- `--render-mode braille|ansi-blocks|ascii` cambia el motor de render en terminal.
- `--color auto|off|ansi256|truecolor` salida Braille ANSI a color en terminal.
- `--no-color` desactiva color ANSI.
- `--mute` silencia audio original del video.
- `--audio-backend auto|ffplay|mpv` backend de audio del video.
- `--audio-volume 0..100` volumen del audio del video.
- `--audio-debug` muestra logs del backend de audio.
- `--ffmpeg-read-attempts N` sube tolerancia de lectura FFmpeg en OpenCV.
- `--max-read-failures N` tolerancia a frames corruptos antes de reiniciar/parar.
- `--seek-on-fail-ms N` salto en milisegundos al recuperar de un frame corrupto.
- `--max-reopen-attempts N` cantidad de reaperturas del decoder antes de abortar.
- `--opencv-log-level silent|error|warning|info|debug` controla spam de logs.

Para modo ANSI de alta definición visual:

```bash
braille-media play /ruta/video.mp4 --render-mode ansi-blocks --color truecolor --loop
```

## Licencia

GPL-3.0-or-later.

Autor: JOSE MARIA RADILLO VILLEGAS.
Aliases: SARDACH / TELTIATZIN.

### Convertir a TXT Braille

```bash
braille-media convert /ruta/media.mp4 --time 12.5 --out out/frame.txt
```

### Exportar PNG/GIF Braille

```bash
braille-media export /ruta/media.mp4 --out-dir out --png --gif --seconds 3 --fps 12
```

### Perfiles

```bash
braille-media profile list
braille-media profile save cine --width 140 --threshold 135 --fps 30 --tts-enabled
braille-media profile set-default cine
braille-media profile show cine
```

### Plugins

```bash
braille-media plugin init-example
braille-media plugin list
```

Los plugins se leen desde `~/.config/braille-media/plugins`.

## App web local

```bash
cd web
python3 -m http.server 8080
```

Abrir `http://localhost:8080`.

Funciones:

- Carga imagen/video + subtítulos SRT/VTT.
- Render Braille en tiempo real.
- Audio de video, TTS (Web Speech API), lectura de subtítulos.
- Control de tamaño Braille en pantalla (px) y botón `Auto HD`.
- Perfiles persistentes en `localStorage`.
- Exportar TXT/PNG, copiar al portapapeles.
- Atajos: `Espacio`, `P`, `V`, `←/→`.

## Core Rust (inicial)

```bash
cd core-rs
cargo test
```

Incluye función `gray_to_braille` con tests unitarios base.

## Licencia

AGPL-3.0-or-later (base actual del repositorio).
