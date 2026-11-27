# SpeakToText

Transcriptor local de audio y video para Windows, basado en Whisper mediante [faster-whisper](https://github.com/SYSTRAN/faster-whisper). El audio se procesa en tu equipo, sin servicios en la nube y sin instalar ffmpeg.

## Características

- **Perfiles** (General, Clase de matemáticas / cálculo, Ciencias e ingeniería, Reunión o entrevista) que orientan el modelo hacia el vocabulario esperado.
- **Vocabulario extra** y correcciones automáticas con el formato `mal => bien`.
- **Precisión:** mejora de volumen, filtro de silencios (VAD), tiempos por palabra y marcado de palabras de baja confianza.
- **Notación matemática** opcional: "x al cuadrado más tres x menos dos" se convierte en `x² + 3x − 2`. El texto original se conserva.
- **Velocidad:** uso automático de GPU CUDA, `int8` en CPU, modo por lotes, cola de archivos, tiempo restante estimado y bloqueo de la suspensión.
- **Exportación:** TXT, Markdown, SRT, VTT y JSON con la confianza de cada palabra.

## Requisitos

- Windows 10 u 11
- Python 3.10 o superior
- Conexión a internet la primera vez que se usa cada modelo, para descargarlo
- Opcional: GPU NVIDIA con CUDA

## Instalación

```powershell
git clone https://github.com/ImJustSebas/SpeakToText.git
cd SpeakToText
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

## Uso

```powershell
python main.py
```

Si instalaste las dependencias en el Python del sistema, también puedes abrir la aplicación con doble clic en `SpeakToText.bat`.

1. Añade o arrastra archivos de audio o video.
2. Elige perfil, modelo e idioma.
3. Pulsa **Transcribir**.
4. Revisa el texto y expórtalo.

Las transcripciones se guardan automáticamente en `Transcripciones/`. La carpeta se puede cambiar en **Ajustes**.

## Estructura

```
├── main.py              Punto de entrada
├── SpeakToText.bat      Lanzador para Windows
├── requirements.txt     Dependencias
└── speaktotext/
    ├── app.py           Interfaz gráfica
    ├── config.py        Persistencia de ajustes
    ├── engine.py        Motor de transcripción
    ├── exportar.py      Formatos de salida
    ├── perfiles.py      Perfiles de contenido
    ├── post.py          Glosario y notación matemática
    └── servicio.py      Cola de transcripción
```
