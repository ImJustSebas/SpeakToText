from __future__ import annotations

import os
import sys
import threading
from pathlib import Path

from PySide6.QtCore import QThread, Qt, Signal
from PySide6.QtGui import QColor, QTextCharFormat, QTextCursor, QTextDocument
from PySide6.QtWidgets import (QApplication, QFileDialog, QHBoxLayout,
                               QListWidgetItem, QTextEdit, QVBoxLayout,
                               QWidget)
from qfluentwidgets import (BodyLabel, CaptionLabel, CardWidget, CheckBox,
                            ComboBox, FluentIcon as FIF, FluentWindow,
                            InfoBar, InfoBarPosition, LineEdit, ListWidget,
                            NavigationItemPosition, PlainTextEdit,
                            PrimaryPushButton, ProgressBar, PushButton,
                            ScrollArea, SearchLineEdit, SettingCard,
                            StrongBodyLabel, SubtitleLabel, SwitchButton,
                            TextEdit, Theme, TitleLabel, setTheme,
                            setThemeColor)

from . import config, exportar, post
from .engine import (EXTENSIONES, IDIOMAS, MODELOS, Opciones, Transcriptor,
                     hay_gpu)
from .perfiles import PERFILES, prompt_para
from .servicio import procesar_cola

RAIZ = Path(__file__).resolve().parent.parent
SALIDA_DEF = RAIZ / "Transcripciones"
EXT_OK = {e.lstrip("*") for e in EXTENSIONES.split()}
UMBRAL_DUDA = 0.55

ACENTO = "#7C5CFF"
ESTADOS = {"pendiente": "○", "procesando": "◉", "listo": "✓",
           "error": "✕", "cancelado": "–"}
COLOR_ESTADO = {"pendiente": None, "procesando": ACENTO,
                "listo": "#4ADE80", "error": "#F87171", "cancelado": "#FBBF24"}
FORMATOS_UI = ("txt", "md", "srt", "vtt", "json")
FILTROS_EXPORT = {
    "Texto (*.txt)": "txt", "Apuntes Markdown (*.md)": "md",
    "Subtítulos SRT (*.srt)": "srt", "Subtítulos VTT (*.vtt)": "vtt",
    "JSON con palabras (*.json)": "json",
}


def fmt_t(seg: float) -> str:
    return exportar.ts(seg, "", horas=True)


class Trabajador(QThread):
    evento = Signal(object)

    def __init__(self, motor, trabajos, op, guardar, formatos, salida, mate,
                 glosario, cancelar: threading.Event) -> None:
        super().__init__()
        self._args = (motor, trabajos, op, guardar, formatos, salida, mate,
                      glosario, cancelar)

    def run(self) -> None:
        procesar_cola(*self._args, lambda *ev: self.evento.emit(ev))


def interruptor(valor: bool = False) -> SwitchButton:
    sw = SwitchButton()
    sw.setOnText("Sí")
    sw.setOffText("No")
    sw.setChecked(valor)
    return sw


def fila(titulo: str, ayuda: str, control: QWidget, padre) -> SettingCard:
    c = SettingCard(FIF.CHEVRON_RIGHT_MED, titulo, ayuda, padre)
    c.hBoxLayout.addWidget(control, 0, Qt.AlignRight)
    c.hBoxLayout.addSpacing(16)
    return c


class PaginaTranscribir(QWidget):
    def __init__(self, app: "Ventana") -> None:
        super().__init__()
        self.setObjectName("paginaTranscribir")
        self.app = app
        self.setAcceptDrops(True)
        raiz = QHBoxLayout(self)
        raiz.setContentsMargins(24, 24, 24, 20)
        raiz.setSpacing(16)

        cola = CardWidget(self)
        cola.setFixedWidth(280)
        lc = QVBoxLayout(cola)
        lc.setContentsMargins(16, 16, 16, 12)
        lc.setSpacing(12)
        lc.addWidget(TitleLabel("SpeakToText"))
        lc.addWidget(CaptionLabel("Cada palabra, tal como fue dicha."))
        self.b_add = PrimaryPushButton(FIF.ADD, "Añadir archivos")
        lc.addWidget(self.b_add)
        lc.addWidget(StrongBodyLabel("Cola  (o arrastra aquí)"))
        self.lista = ListWidget()
        self.lista.setAcceptDrops(False)
        lc.addWidget(self.lista, 1)
        fb = QHBoxLayout()
        fb.setSpacing(8)
        self.b_limpiar = PushButton("Quitar terminados")
        self.b_quitar = PushButton("Quitar selección")
        fb.addWidget(self.b_limpiar)
        fb.addWidget(self.b_quitar)
        lc.addLayout(fb)
        hw = "GPU CUDA detectada" if hay_gpu() else "Modo CPU (sin GPU)"
        lc.addWidget(CaptionLabel(hw), 0, Qt.AlignHCenter)
        raiz.addWidget(cola)

        der = QVBoxLayout()
        der.setSpacing(16)
        raiz.addLayout(der, 1)

        aj = CardWidget(self)
        la = QVBoxLayout(aj)
        la.setContentsMargins(16, 12, 16, 14)
        la.setSpacing(8)
        combos = QHBoxLayout()
        combos.setSpacing(16)
        self.c_perfil, self.c_modelo, self.c_idioma = (
            ComboBox(), ComboBox(), ComboBox())
        self.c_perfil.addItems(list(PERFILES))
        self.c_modelo.addItems(list(MODELOS))
        self.c_idioma.addItems(list(IDIOMAS))
        for nombre, c in (("Perfil", self.c_perfil), ("Modelo", self.c_modelo),
                          ("Idioma", self.c_idioma)):
            col = QVBoxLayout()
            col.setSpacing(4)
            col.addWidget(CaptionLabel(nombre))
            col.addWidget(c)
            combos.addLayout(col, 1)
        la.addLayout(combos)
        la.addWidget(CaptionLabel(
            "Vocabulario extra (nombres, siglas, términos del profesor)"))
        self.e_vocab = LineEdit()
        self.e_vocab.setPlaceholderText(
            "Ej.: Cauchy, Weierstrass, teorema de Rolle…")
        self.e_vocab.setClearButtonEnabled(True)
        la.addWidget(self.e_vocab)
        der.addWidget(aj)

        caja = CardWidget(self)
        lx = QVBoxLayout(caja)
        lx.setContentsMargins(16, 12, 16, 14)
        lx.setSpacing(8)
        self.lbl_titulo = SubtitleLabel("Añade o arrastra un archivo para empezar")
        lx.addWidget(self.lbl_titulo)
        barra = QHBoxLayout()
        barra.setSpacing(8)
        self.s_tiempos = interruptor(True)
        self.s_dud = interruptor(True)
        self.s_mate = interruptor(True)
        for txt, sw in (("Tiempos", self.s_tiempos),
                        ("Marcar dudosas", self.s_dud),
                        ("Notación matemática ∑", self.s_mate)):
            barra.addWidget(BodyLabel(txt))
            barra.addWidget(sw)
            barra.addSpacing(10)
        barra.addStretch(1)
        self.e_buscar = SearchLineEdit()
        self.e_buscar.setPlaceholderText("Buscar en el texto")
        self.e_buscar.setFixedWidth(220)
        barra.addWidget(self.e_buscar)
        lx.addLayout(barra)
        self.txt = TextEdit()
        self.txt.setReadOnly(True)
        self.txt.setAcceptDrops(False)
        self.txt.setFontPointSize(11)
        lx.addWidget(self.txt, 1)
        der.addWidget(caja, 1)

        self.barra = ProgressBar()
        self.barra.setRange(0, 1000)
        self.barra.setValue(0)
        der.addWidget(self.barra)
        pie = QHBoxLayout()
        pie.setSpacing(8)
        self.lbl_estado = BodyLabel("Listo")
        pie.addWidget(self.lbl_estado, 1)
        self.b_carpeta = PushButton(FIF.FOLDER, "Carpeta")
        self.b_copiar = PushButton(FIF.COPY, "Copiar")
        self.b_exportar = PushButton(FIF.SAVE, "Exportar…")
        self.b_cancelar = PushButton(FIF.CANCEL, "Cancelar")
        self.b_go = PrimaryPushButton(FIF.PLAY, "Transcribir")
        self.b_cancelar.setEnabled(False)
        for b in (self.b_carpeta, self.b_copiar, self.b_exportar,
                  self.b_cancelar, self.b_go):
            pie.addWidget(b)
        der.addLayout(pie)

    def dragEnterEvent(self, e) -> None:
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dropEvent(self, e) -> None:
        self.app.agregar([u.toLocalFile() for u in e.mimeData().urls()])


class PaginaAjustes(ScrollArea):
    def __init__(self, app: "Ventana") -> None:
        super().__init__()
        self.setObjectName("paginaAjustes")
        self.app = app
        cont = QWidget()
        cont.setObjectName("contAjustes")
        self.setWidget(cont)
        self.setWidgetResizable(True)
        self.enableTransparentBackground()
        lay = QVBoxLayout(cont)
        lay.setContentsMargins(36, 24, 36, 24)
        lay.setSpacing(12)
        lay.addWidget(TitleLabel("Ajustes"))

        self.s_vad = interruptor(True)
        self.s_alta = interruptor(True)
        self.s_mejora = interruptor(True)
        self.s_lotes = interruptor(False)
        self.s_auto = interruptor(True)
        for t, a, s in (
                ("Filtrar silencios y ruido", "Ignora tramos sin voz (VAD).", self.s_vad),
                ("Máxima precisión", "Más lento, mejores resultados.", self.s_alta),
                ("Mejorar volumen del audio", "Normaliza grabaciones bajas.", self.s_mejora),
                ("Modo por lotes", "Decodificación por lotes (más rápido).", self.s_lotes),
                ("Guardar automáticamente", "Escribe las salidas al terminar cada archivo.", self.s_auto)):
            lay.addWidget(fila(t, a, s, cont))

        self.fmt = {fm: CheckBox(fm.upper()) for fm in FORMATOS_UI}
        fmts = QWidget()
        lf = QHBoxLayout(fmts)
        lf.setContentsMargins(0, 0, 0, 0)
        for cb in self.fmt.values():
            lf.addWidget(cb)
        lay.addWidget(fila("Formatos a guardar", "Se guardan junto a cada transcripción.", fmts, cont))

        self.lbl_salida = CaptionLabel("")
        self.b_salida = PushButton(FIF.FOLDER, "Cambiar carpeta…")
        lay.addWidget(fila("Carpeta de salida", "", self.b_salida, cont))
        lay.addWidget(self.lbl_salida)

        lay.addWidget(StrongBodyLabel(
            "Correcciones automáticas  (una por línea:  mal => bien)"))
        self.t_glos = PlainTextEdit()
        self.t_glos.setFixedHeight(130)
        lay.addWidget(self.t_glos)
        lay.addStretch(1)


class Ventana(FluentWindow):
    def __init__(self) -> None:
        super().__init__()
        setTheme(Theme.AUTO)
        setThemeColor(ACENTO)
        self.setWindowTitle("SpeakToText · Transcriptor de audio y video")
        self.resize(1180, 700)
        self.setMinimumSize(1000, 620)
        self.setAcceptDrops(True)
        self.cfg = config.cargar()

        self.motor = Transcriptor()
        self.items: list[dict] = []
        self.sel: int | None = None
        self.cancelar = threading.Event()
        self.trabajando = False
        self.hilo: Trabajador | None = None
        self.salida = Path(self.cfg.get("salida", SALIDA_DEF))
        self._reglas = []

        self.p = PaginaTranscribir(self)
        self.aj = PaginaAjustes(self)
        self.addSubInterface(self.p, FIF.DOCUMENT, "Transcribir")
        self.addSubInterface(self.aj, FIF.SETTING, "Ajustes",
                             NavigationItemPosition.BOTTOM)
        self._conectar()
        self._cargar_ajustes()

    def _conectar(self) -> None:
        p, a = self.p, self.aj
        p.b_add.clicked.connect(self.añadir)
        p.b_limpiar.clicked.connect(self.limpiar)
        p.b_quitar.clicked.connect(self.quitar)
        p.lista.currentRowChanged.connect(self._fila_elegida)
        p.c_perfil.currentTextChanged.connect(self._cambio_perfil)
        for s in (p.s_tiempos, p.s_dud, p.s_mate):
            s.checkedChanged.connect(lambda _c: self.refrescar())
        p.e_buscar.textChanged.connect(lambda _t: self.resaltar())
        p.b_carpeta.clicked.connect(self.abrir_salida)
        p.b_copiar.clicked.connect(self.copiar)
        p.b_exportar.clicked.connect(self.exportar)
        p.b_cancelar.clicked.connect(self.cancelar_todo)
        p.b_go.clicked.connect(self.iniciar)
        a.b_salida.clicked.connect(self.cambiar_salida)
        a.t_glos.textChanged.connect(self._glosario_cambio)

    def dragEnterEvent(self, e) -> None:
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dropEvent(self, e) -> None:
        self.agregar([u.toLocalFile() for u in e.mimeData().urls()])

    def _aviso(self, nivel: str, titulo: str, texto: str, ms: int = 4000) -> None:
        getattr(InfoBar, nivel)(
            title=titulo, content=texto, orient=Qt.Horizontal,
            isClosable=True, position=InfoBarPosition.TOP_RIGHT,
            duration=ms, parent=self)

    def _estado(self, texto: str) -> None:
        self.p.lbl_estado.setText(texto)

    def _cambio_perfil(self, nombre: str) -> None:
        if nombre in PERFILES:
            self.p.s_mate.setChecked(PERFILES[nombre]["mate"])
        self.refrescar()

    def _cargar_ajustes(self) -> None:
        c, p, a = self.cfg, self.p, self.aj
        for w in (p.c_perfil, p.c_modelo, p.c_idioma, p.s_tiempos, p.s_dud,
                  p.s_mate, a.t_glos):
            w.blockSignals(True)
        for combo, k in ((p.c_perfil, "perfil"), (p.c_modelo, "modelo"),
                         (p.c_idioma, "idioma")):
            if c.get(k) in [combo.itemText(i) for i in range(combo.count())]:
                combo.setCurrentText(c[k])
            else:
                combo.setCurrentIndex(1)
        if p.c_perfil.currentText() not in PERFILES:
            p.c_perfil.setCurrentText("General")
        for sw, k in ((a.s_vad, "vad"), (a.s_alta, "alta"),
                      (a.s_mejora, "mejora"), (a.s_lotes, "lotes"),
                      (a.s_auto, "auto"), (p.s_tiempos, "tiempos"),
                      (p.s_dud, "dudosas"), (p.s_mate, "mate")):
            if k in c:
                sw.setChecked(bool(c[k]))
        for fm, cb in a.fmt.items():
            cb.setChecked(c.get("formatos", {}).get(fm, fm in ("txt", "srt")))
        p.e_vocab.setText(c.get("vocab", ""))
        a.t_glos.setPlainText(c.get("glosario", ""))
        for w in (p.c_perfil, p.c_modelo, p.c_idioma, p.s_tiempos, p.s_dud,
                  p.s_mate, a.t_glos):
            w.blockSignals(False)
        a.lbl_salida.setText(f"Guardar en: {self.salida}")
        self._glosario_cambio()

    def _guardar_ajustes(self) -> None:
        p, a = self.p, self.aj
        config.guardar({
            "perfil": p.c_perfil.currentText(),
            "modelo": p.c_modelo.currentText(),
            "idioma": p.c_idioma.currentText(),
            "vad": a.s_vad.isChecked(), "alta": a.s_alta.isChecked(),
            "mejora": a.s_mejora.isChecked(), "lotes": a.s_lotes.isChecked(),
            "auto": a.s_auto.isChecked(), "tiempos": p.s_tiempos.isChecked(),
            "dudosas": p.s_dud.isChecked(), "mate": p.s_mate.isChecked(),
            "vocab": p.e_vocab.text(),
            "glosario": a.t_glos.toPlainText().strip(),
            "formatos": {k: v.isChecked() for k, v in a.fmt.items()},
            "salida": str(self.salida),
        })

    def _glosario_cambio(self) -> None:
        self._reglas = post.parse_glosario(self.aj.t_glos.toPlainText() + "\n")
        self.refrescar()

    def cambiar_salida(self) -> None:
        d = QFileDialog.getExistingDirectory(self, "Carpeta de salida",
                                             str(self.salida))
        if d:
            self.salida = Path(d)
            self.aj.lbl_salida.setText(f"Guardar en: {self.salida}")

    def abrir_salida(self) -> None:
        self.salida.mkdir(parents=True, exist_ok=True)
        os.startfile(self.salida)

    def agregar(self, rutas) -> None:
        nuevos = 0
        for r in rutas:
            pth = Path(r)
            if pth.suffix.lower() in EXT_OK and pth.is_file() and \
                    all(i["ruta"] != pth for i in self.items):
                self.items.append({"ruta": pth, "estado": "pendiente",
                                   "segs": [], "res": None})
                nuevos += 1
        self._pintar_lista()
        if self.sel is None and self.items:
            self.seleccionar(0)
        if rutas and not nuevos:
            self._aviso("warning", "Sin archivos nuevos",
                        "Formato no admitido o ya estaban en la cola.")

    def añadir(self) -> None:
        rutas, _ = QFileDialog.getOpenFileNames(
            self, "Elige audios o videos", "",
            f"Audio y video ({EXTENSIONES});;Todos (*.*)")
        self.agregar(rutas)

    def limpiar(self) -> None:
        if self.trabajando:
            return
        self.items = [i for i in self.items if i["estado"] != "listo"]
        self.sel = 0 if self.items else None
        self._pintar_lista()
        self.refrescar()

    def quitar(self) -> None:
        if self.trabajando or self.sel is None:
            return
        del self.items[self.sel]
        self.sel = min(self.sel, len(self.items) - 1) if self.items else None
        self._pintar_lista()
        self.refrescar()

    def _pintar_lista(self) -> None:
        lst = self.p.lista
        lst.blockSignals(True)
        lst.clear()
        for it in self.items:
            w = QListWidgetItem(f"{ESTADOS[it['estado']]}  {it['ruta'].name}")
            col = COLOR_ESTADO[it["estado"]]
            if col:
                w.setForeground(QColor(col))
            lst.addItem(w)
        if self.sel is not None:
            lst.setCurrentRow(self.sel)
        lst.blockSignals(False)

    def _fila_elegida(self, n: int) -> None:
        if n >= 0 and n != self.sel:
            self.seleccionar(n)

    def seleccionar(self, n: int) -> None:
        self.sel = n
        self._pintar_lista()
        self.refrescar()

    def iniciar(self) -> None:
        if self.trabajando:
            return
        p, a = self.p, self.aj
        pend = [i for i, it in enumerate(self.items)
                if it["estado"] in ("pendiente", "error", "cancelado")]
        if not pend:
            self._aviso("info", "SpeakToText", "No hay archivos pendientes.")
            return
        for i in pend:
            self.items[i].update(estado="pendiente", segs=[], res=None)
        idioma = IDIOMAS[p.c_idioma.currentText()]
        prompt, hot = prompt_para(p.c_perfil.currentText(), idioma,
                                  p.e_vocab.text())
        op = Opciones(
            modelo=MODELOS[p.c_modelo.currentText()], idioma=idioma,
            prompt=prompt, hotwords=hot, filtro_vad=a.s_vad.isChecked(),
            precision_alta=a.s_alta.isChecked(),
            mejorar_audio=a.s_mejora.isChecked(),
            por_lotes=a.s_lotes.isChecked())
        formatos = [f for f, v in a.fmt.items() if v.isChecked()]
        self.cancelar.clear()
        self.trabajando = True
        p.b_go.setEnabled(False)
        p.b_cancelar.setEnabled(True)
        p.barra.setValue(0)
        self._guardar_ajustes()
        self._pintar_lista()
        self.refrescar()
        self.hilo = Trabajador(
            self.motor, [(i, self.items[i]["ruta"]) for i in pend], op,
            a.s_auto.isChecked(), formatos, self.salida, p.s_mate.isChecked(),
            a.t_glos.toPlainText(), self.cancelar)
        self.hilo.evento.connect(self._evento)
        self.hilo.start()

    def _evento(self, ev: tuple) -> None:
        p = self.p
        k = ev[0]
        if k == "msg":
            self._estado(ev[1])
        elif k == "estado_item":
            self.items[ev[1]]["estado"] = ev[2]
            self._pintar_lista()
        elif k == "prog":
            _, i, frac, seg, dt, tag = ev
            self.items[i]["segs"].append(seg)
            p.barra.setValue(int(frac * 1000))
            vel = seg.fin / dt if dt > 0 else 0
            resto = (dt / frac - dt) if frac > 0.02 else 0
            eta = f" · faltan ~{fmt_t(resto)}" if resto else ""
            self._estado(f"{tag} · {frac*100:.0f}% · {vel:.1f}× tiempo real{eta}")
            if i == self.sel:
                self._añadir_seg(seg)
        elif k == "fin":
            it = self.items[ev[1]]
            it["res"], it["estado"] = ev[2], "listo"
            p.barra.setValue(1000)
            self._pintar_lista()
            if ev[1] == self.sel:
                self.refrescar()
        elif k == "error":
            self.items[ev[1]]["estado"] = "error"
            self._pintar_lista()
            self._estado(f"Error: {ev[2]}")
            self._aviso("error", "Error de transcripción", ev[2], 10000)
        elif k == "cola_fin":
            self.trabajando = False
            p.b_go.setEnabled(True)
            p.b_cancelar.setEnabled(False)
            ok = sum(i["estado"] == "listo" for i in self.items)
            guardado = (f" · guardados en {self.salida}"
                        if self.aj.s_auto.isChecked() and ok else "")
            self._estado(f"Terminado · {ok} archivo(s) listo(s)" + guardado)
            if ok:
                self._aviso("success", "Transcripción terminada",
                            f"{ok} archivo(s) listo(s){guardado}", 6000)
            try:
                import winsound
                winsound.MessageBeep()
            except Exception:
                pass

    def cancelar_todo(self) -> None:
        self.cancelar.set()
        self._estado("Cancelando…")

    def _texto(self, t: str) -> str:
        return post.procesar(t, self.p.s_mate.isChecked(), self._reglas)

    def _linea(self, seg) -> None:
        p = self.p
        t = self._texto(seg.texto)
        doc = p.txt.document()
        cur = QTextCursor(doc)
        cur.movePosition(QTextCursor.End)
        if p.s_tiempos.isChecked():
            f = QTextCharFormat()
            f.setForeground(QColor(ACENTO))
            cur.insertText(f"[{fmt_t(seg.inicio)}] ", f)
        ini = cur.position()
        cur.insertText(t + "\n", QTextCharFormat())
        if p.s_dud.isChecked():
            fd = QTextCharFormat()
            fd.setForeground(QColor("#D97706"))
            fd.setFontUnderline(True)
            pos = 0
            for w in seg.palabras:
                pal = w.texto.strip().strip(".,;:¿?¡!()\"'")
                if not pal:
                    continue
                k = t.lower().find(pal.lower(), pos)
                if k < 0:
                    continue
                pos = k + len(pal)
                if w.prob < UMBRAL_DUDA:
                    m = QTextCursor(doc)
                    m.setPosition(ini + k)
                    m.setPosition(ini + pos, QTextCursor.KeepAnchor)
                    m.mergeCharFormat(fd)

    def _añadir_seg(self, seg) -> None:
        self._linea(seg)
        sb = self.p.txt.verticalScrollBar()
        sb.setValue(sb.maximum())
        self.resaltar()

    def refrescar(self) -> None:
        p = getattr(self, "p", None)
        if p is None or not hasattr(p, "txt"):
            return
        p.txt.clear()
        if self.sel is None or self.sel >= len(self.items):
            p.lbl_titulo.setText("Añade o arrastra un archivo para empezar")
            return
        it = self.items[self.sel]
        extra = ""
        if it["res"]:
            r = it["res"]
            dud = sum(w.prob < UMBRAL_DUDA for s in r.segmentos
                      for w in s.palabras)
            extra = (f"   ·   {r.idioma.upper()} ({r.prob_idioma*100:.0f}%)"
                     f"   ·   {fmt_t(r.duracion)}   ·   {dud} palabras dudosas")
        p.lbl_titulo.setText(it["ruta"].name + extra)
        for s in (it["res"].segmentos if it["res"] else it["segs"]):
            self._linea(s)
        self.resaltar()

    def resaltar(self) -> None:
        txt = self.p.txt
        q = self.p.e_buscar.text()
        sels = []
        if q:
            doc = txt.document()
            cur = QTextCursor(doc)
            while True:
                cur = doc.find(q, cur)
                if cur.isNull():
                    break
                s = QTextEdit.ExtraSelection()
                s.cursor = cur
                s.format.setBackground(QColor("#FBBF24"))
                s.format.setForeground(QColor("black"))
                sels.append(s)
        txt.setExtraSelections(sels)

    def _actual(self):
        if self.sel is None or not self.items[self.sel]["res"]:
            self._aviso("info", "SpeakToText", "Selecciona un archivo ya transcrito.")
            return None
        it = self.items[self.sel]
        return it, post.aplicar(it["res"], self.p.s_mate.isChecked(),
                                self.aj.t_glos.toPlainText())

    def copiar(self) -> None:
        a = self._actual()
        if a:
            QApplication.clipboard().setText(
                exportar.a_txt(a[1], self.p.s_tiempos.isChecked()))
            self._estado("Texto copiado al portapapeles")
            self._aviso("success", "Copiado", "Texto copiado al portapapeles.", 2500)

    def exportar(self) -> None:
        a = self._actual()
        if not a:
            return
        it, res = a
        ruta, filtro = QFileDialog.getSaveFileName(
            self, "Exportar", it["ruta"].stem, ";;".join(FILTROS_EXPORT))
        if not ruta:
            return
        ruta = Path(ruta)
        if not ruta.suffix:
            ruta = ruta.with_suffix("." + FILTROS_EXPORT.get(filtro, "txt"))
        fmt = ruta.suffix.lstrip(".").lower()
        if fmt not in exportar.FORMATOS:
            fmt = "txt"
        if fmt == "txt" and self.p.s_tiempos.isChecked():
            fmt = "txt+tiempos"
        if fmt == "md":
            cont = exportar.a_md(res, it["ruta"].stem)
        else:
            cont = exportar.FORMATOS[fmt](res)
        ruta.write_text(cont, encoding="utf-8")
        self._estado(f"Exportado: {ruta}")
        self._aviso("success", "Exportado", str(ruta))

    def closeEvent(self, e) -> None:
        self._guardar_ajustes()
        self.cancelar.set()
        if self.hilo is not None and self.hilo.isRunning():
            if not self.hilo.wait(3000):
                self.hilo.terminate()
                self.hilo.wait(1000)
        super().closeEvent(e)


def main() -> None:
    app = QApplication.instance() or QApplication(sys.argv)
    v = Ventana()
    v.show()
    sys.exit(app.exec())
