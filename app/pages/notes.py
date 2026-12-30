"""Notes page: all rules in simple Bangla + English, where to get models."""
from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QHBoxLayout, QPushButton, QScrollArea, QVBoxLayout, QWidget

from app.widgets.common import label

LINKS = (
    ("Bangla voice models (Hugging Face)",
     "https://huggingface.co/models?pipeline_tag=text-to-speech&language=bn"),
    ("English voice models (Hugging Face)",
     "https://huggingface.co/models?pipeline_tag=text-to-speech&language=en"),
    ("Piper voices (free, CPU)",
     "https://huggingface.co/rhasspy/piper-voices"),
    ("MMS voices, all languages (Meta)",
     "https://huggingface.co/facebook/mms-tts"),
    ("Whisper subtitle models (faster-whisper)",
     "https://huggingface.co/models?search=faster-whisper"),
)

NOTES = """MODEL KOTHA THEKE DOWNLOAD KORBA / WHERE TO DOWNLOAD MODELS
• App er vitorei Models page theke Download dilei hobe — alada kichu lagbe na.
• Nije model khujte chaile Hugging Face: huggingface.co (uporer button gula).
• Bangla voice: search "bangla tts" / "bengali text to speech". Piper ar MMS model choto, CPU teo chole.
• Boro model (Qwen, Chatterbox) GPU te valo chole; choto model (Piper, MMS, Kokoro) CPU teo chole.

NIJE MODEL ADD KORAR NIYOM / RULES FOR ADDING YOUR OWN MODEL
1. Models page → "Add custom model" button.
2. Dui vabe add kora jay: (a) Hugging Face repo ID (jemon: facebook/mms-tts-ben), (b) computer e download kora model folder.
3. Model type thik moto select korte hobe: MMS/VITS voice, Piper voice, ba Whisper subtitles. Onno type er model add korle kaj korbe na.
4. Gated model (Hugging Face e "accept terms" lage) download hobe na — emon model add koiro na. HTTP 401 error mane model ta gated.
5. Add korar por Download / Install & Verify dite hobe. Verify pass na korle model ta oi type er na.
6. Local folder add korle puro model folder ta select korba (vitore .onnx / config.json / model file thakbe).

LICENSE NIYOM / LICENSE RULES (KHUB IMPORTANT)
• Prottek model er license alada. Model page e license dekhe niba.
• "Non-commercial" / CC-BY-NC lekha thakle oi voice diye banano audio becha / monetized video te use kora jabe na. (Jemon: Meta MMS-TTS Bengali.)
• MIT / Apache-2.0 lekha thakle commercial use kora jay.
• Voice clone korle shudhu nijer voice, ba jar permission ase tar voice clone korba. Onner voice permission chara clone kora thik na.

BANGLA MODEL USE ER NIYOM / USING BANGLA MODELS
• Bangla model e Bangla script e likhte hobe (যেমন: আমি ভালো আছি), English letter e Banglish likhle voice vul hobe.
• Piper Bengali te 16 ta speaker ase — Studio te speaker select kore test kore nao konta valo lage.
• MMS Bengali ekta fixed voice, choto ar fast, kintu non-commercial.

VOICE CLONE NIYOM / VOICE CLONING RULES
• Reference recording 5–15 second, porishkar (background noise chara), ekjon manush er voice.
• Recording e ki bola hoise seta likhe dile (transcript) clone aro valo hoy — kichu model e eta lagbei.
• Clone model age Download + Install & Verify kore Ready korte hobe.

PROBLEM HOILE / IF SOMETHING FAILS
• "Could not create a Python environment" / error 448: app pura close kore (tray theke Quit) Start menu theke khulo, tarpor Install & Verify dao.
• Model CPU te cholle (slow): update er por Models page e Re-verify dao, GPU te cholbe. Tao na hoile NVIDIA driver update koro (580+).
• D:\\JisAnStudioLab folder delete koiro na — model, voice, output shob okhane thake. App update korle egula muche na.
• Internet chara prothom download/install hobe na; ekbar Ready hoile offline chole.
• Disk e jayga rakho: boro model 2–5 GB kore jayga ney.

ENGLISH SUMMARY
Download models from the Models page, or add your own with "Add custom model" (Hugging Face repo ID or a local folder) — it must match a supported type (MMS/VITS, Piper, faster-whisper). Gated models cannot download. Always check the model license: non-commercial models must not be used in monetized work. Type Bengali script for Bangla models. Clone only voices you have permission for, with a clean 5–15 second reference. After updating the app, press Re-verify on models. Never delete the D:\\JisAnStudioLab data folder.
"""


class NotesPage(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(14)
        outer.addWidget(label("Notes / Niyom", "title"))
        outer.addWidget(label("Model download, add kora ar use korar shob niyom ek jaygay.", "subtitle"))
        row = QHBoxLayout()
        row.setSpacing(8)
        for text, url in LINKS:
            b = QPushButton(text)
            b.setObjectName("ghost")
            b.clicked.connect(lambda _=False, u=url: QDesktopServices.openUrl(QUrl(u)))
            row.addWidget(b)
        row.addStretch(1)
        outer.addLayout(row)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        body = label(NOTES, "", True)
        body.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        scroll.setWidget(body)
        outer.addWidget(scroll, 1)
