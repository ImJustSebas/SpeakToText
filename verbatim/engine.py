from __future__ import annotations

import os
import threading
from dataclasses import dataclass, field

import numpy as np

MODELOS = {
    "Máxima precisión (large-v3)": "large-v3",
    "Rápido y preciso (large-v3-turbo)": "large-v3-turbo",
    "Equilibrado (medium)": "medium",
    "Ligero (small)": "small",
    "Muy ligero (base)": "base",
}

IDIOMAS = {
    "Detectar automáticamente": None,
    "Español": "es", "Inglés": "en", "Portugués": "pt", "Francés": "fr",
    "Alemán": "de", "Italiano": "it", "Catalán": "ca", "Japonés": "ja",
    "Chino": "zh", "Coreano": "ko", "Ruso": "ru", "Árabe": "ar",
}

EXTENSIONES = (
    "*.mp3 *.wav *.m4a *.flac *.ogg *.opus *.aac *.wma "
    "*.mp4 *.mkv *.mov *.avi *.webm *.flv *.wmv *.m4v"
)


@dataclass
class Palabra:
    inicio: float
    fin: float
    texto: str
    prob: float


@dataclass
class Segmento:
    inicio: float
    fin: float
    texto: str
    palabras: list[Palabra] = field(default_factory=list)


@dataclass
class Opciones:
    modelo: str = "large-v3-turbo"
    idioma: str | None = None
    prompt: str = ""
    hotwords: str = ""
    filtro_vad: bool = True
    precision_alta: bool = True
    mejorar_audio: bool = True
    por_lotes: bool = False


@dataclass
class Resultado:
    segmentos: list[Segmento]
    idioma: str
    prob_idioma: float
    duracion: float


class Cancelado(Exception):
    pass


def mejorar(audio: np.ndarray) -> np.ndarray:
    if audio.size == 0:
        return audio
    audio = audio - audio.mean()
    activo = audio[np.abs(audio) > 0.01]
    if activo.size == 0:
        return audio
    rms = float(np.sqrt(np.mean(activo ** 2)))
    pico = float(np.max(np.abs(audio))) or 1.0
    ganancia = min(0.1 / max(rms, 1e-6), 0.98 / pico, 8.0)
    return audio * ganancia if ganancia > 1.0 else audio


def hay_gpu() -> bool:
    try:
        import ctranslate2
        return ctranslate2.get_cuda_device_count() > 0
    except Exception:
        return False


class Transcriptor:
    def __init__(self) -> None:
        self._modelo = None
        self._clave = None
        self._lock = threading.Lock()

    def _cargar(self, nombre: str):
        gpu = hay_gpu()
        clave = (nombre, gpu)
        if self._clave != clave:
            from faster_whisper import WhisperModel
            self._modelo = WhisperModel(
                nombre,
                device="cuda" if gpu else "cpu",
                compute_type="float16" if gpu else "int8",
                cpu_threads=max(4, (os.cpu_count() or 8) // 2),
            )
            self._clave = clave
        return self._modelo

    def transcribir(self, ruta, op: Opciones, on_estado, on_progreso,
                    cancelar: threading.Event) -> Resultado:
        with self._lock:
            on_estado("Cargando modelo (la primera vez se descarga)…")
            modelo = self._cargar(op.modelo)
        if cancelar.is_set():
            raise Cancelado

        from faster_whisper.audio import decode_audio
        on_estado("Leyendo audio…")
        audio = decode_audio(str(ruta), sampling_rate=16000)
        if op.mejorar_audio:
            audio = mejorar(audio)
        if cancelar.is_set():
            raise Cancelado

        on_estado("Transcribiendo…")
        comun = dict(
            language=op.idioma,
            task="transcribe",
            beam_size=5 if op.precision_alta else 1,
            word_timestamps=True,
            initial_prompt=op.prompt.strip() or None,
            hotwords=op.hotwords.strip() or None,
        )
        if op.por_lotes:
            from faster_whisper import BatchedInferencePipeline
            tubo = BatchedInferencePipeline(modelo)
            gen, info = tubo.transcribe(
                audio, batch_size=16 if hay_gpu() else 8, **comun)
        else:
            gen, info = modelo.transcribe(
                audio,
                best_of=5 if op.precision_alta else 1,
                vad_filter=op.filtro_vad,
                vad_parameters={"min_silence_duration_ms": 500},
                condition_on_previous_text=False,
                hallucination_silence_threshold=2.0,
                **comun)
        total = max(info.duration, 0.001)
        segmentos: list[Segmento] = []
        for s in gen:
            if cancelar.is_set():
                raise Cancelado
            texto = s.text.strip()
            if not texto:
                continue
            palabras = [Palabra(w.start, w.end, w.word, w.probability)
                        for w in (s.words or [])]
            segmentos.append(Segmento(s.start, s.end, texto, palabras))
            on_progreso(min(s.end / total, 1.0), segmentos[-1])
        return Resultado(segmentos, info.language, info.language_probability,
                         info.duration)
