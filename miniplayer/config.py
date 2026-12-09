"""Название, размеры интерфейса, значения по умолчанию и описание настроек.

Все размеры «логические»: при рисовании они умножаются на масштаб из настроек.
"""

APP_NAME = "h1r0 wave"                # branding of the adapted Drift player
APP_VERSION = "2.0"
APP_ID = "h1r0.wave"                  # Windows taskbar application id

# --- геометрия ---
W = 380                    # ширина карточки
HC = 92                    # свёрнутая карточка: обложка + автор + название
H_BASE = 237               # развёрнутая горизонтальная карточка
CHIP_H = 34                # нижняя полоса с переключателем источников
R = 20                     # скругление карточки
C = 60                     # размер обложки
CX, CY = 18, 16            # положение обложки
TX0, TX1 = CX + C + 14, W - 101    # справа место под историю, шестерёнку и крестик
PX0, PX1, PROG_Y = 54, W - 54, 98  # полоса прогресса
VX0, VX1, VOL_Y = 54, W - 54, 160  # полоса громкости
BTN_Y = 128
BTN_X = {"prev": 120, "play": 190, "next": 260}
BTN_R = {"prev": 19, "play": 22, "next": 19}
CHIP_Y = 197

# --- частота обновления ---
FRAME_MS = 16              # во время анимации (~60 кадров/с)
IDLE_MS = 50               # когда ничего не происходит

# --- панель настроек ---
ROWS = ["player", "appearance", "behavior", "audio_devices", "devices", "obs", "hotkeys", "reset"]
DEVICE_ROWS = ["devices_enabled", "device_mouse", "device_keyboard", "device_headset", "battery_style"]
ROW0, ROW_STEP = 94, 26
SL_X0, SL_X1 = 176, W - 62
SETTINGS_H = 460  # grouped settings and device pickers stay inside this viewport
H_WIN = max(H_BASE + CHIP_H, SETTINGS_H + len(DEVICE_ROWS) * ROW_STEP) + 2
HISTORY_H = 354

ROW_LABELS = {
    "player": "Плеер", "appearance": "Оформление", "behavior": "Поведение",
    "audio_devices": "Звук", "output_device": "Вывод звука", "input_device": "Микрофон",
    "obs": "OBS · для стрима", "hotkeys": "Горячие клавиши",
    "obs_enabled": "Включить оверлей", "obs_theme": "Тема оверлея", "obs_accent": "Цвет оверлея",
    "obs_font": "Размер текста", "obs_cover": "Показывать обложку", "obs_hide_paused": "Скрывать на паузе",
    "obs_link": "Ссылка для OBS", "obs_preview": "Предпросмотр", "obs_help": "OBS → Браузер · 640 × 160",
    "equalizer_real": "Эквалайзер от звука",
    "key_click": "Клик сквозь виджет", "key_play": "Пауза / воспроизведение",
    "key_prev": "Предыдущий трек", "key_next": "Следующий трек", "key_visible": "Показать / скрыть",
    "key_audio": "Устройства звука", "key_help": "2 модификатора + клавиша",
    "click_through": "Клик сквозь виджет",
    "theme": "Тема", "shape": "Форма плеера", "dynamic": "Цвета от обложки", "accent": "Акцентный цвет",
    "background": "Фоновая картинка", "bg_alpha": "Прозрачность картинки",
    "button_style": "Стиль кнопок", "animation_profile": "Анимации", "equalizer": "Анимированный эквалайзер", "monitor": "Монитор",
    "alpha_c": "Прозрачность: свёрнуто", "alpha_e": "Прозрачность: открыто",
    "scale": "Масштаб", "delay": "Задержка сворачивания", "always_expanded": "Всегда развернутый режим",
    "topmost": "Поверх всех окон", "taskbar": "На панели задач", "autostart": "Автозапуск",
    "devices": "Заряд устройств", "devices_enabled": "Показывать панель",
    "device_mouse": "Мышь", "device_keyboard": "Клавиатура", "device_headset": "Наушники",
    "battery_style": "Вид заряда",
}
TOGGLES = ("dynamic", "equalizer", "always_expanded", "topmost", "taskbar", "autostart", "click_through",
           "obs_enabled", "obs_cover", "obs_hide_paused", "equalizer_real",
           "devices_enabled", "device_mouse", "device_keyboard", "device_headset")
SLIDERS = {   # ключ: (минимум, максимум, шаг, формат значения)
    "bg_alpha": (0, 100, 1, lambda v: f"{int(v)}%"),
    "alpha_c": (20, 100, 1, lambda v: f"{int(v)}%"),
    "alpha_e": (40, 100, 1, lambda v: f"{int(v)}%"),
    "scale": (25, 150, 5, lambda v: f"{int(v)}%"),
    "delay": (0.1, 2.0, 0.05, lambda v: f"{v:.2f} с"),
}
ACCENTS = [0.13, 0.07, 0.99, 0.90, 0.76, 0.60, 0.50, 0.36]   # оттенки для фиксированного акцента

DEFAULTS = {
    "obs_enabled": False, "obs_theme": "dark", "obs_accent": 0, "obs_font": 24,
    "obs_cover": True, "obs_hide_paused": False, "obs_token": "",
    "equalizer_real": True, "shortcuts": {},
    "click_through": False,
    "theme": "dark",        # dark / light
    "shape": "horizontal",  # horizontal / square / vertical
    "dynamic": True,        # цвета подстраиваются под обложку
    "background_image": "",
    "bg_alpha": 45,
    "button_style": "glass",
    "animation_profile": "smooth",
    "equalizer": True,
    "always_expanded": False,
    "devices_enabled": False,
    "device_mouse": True,
    "device_keyboard": True,
    "device_headset": True,
    "device_mouse_id": "",
    "device_keyboard_id": "",
    "device_headset_id": "",
    "battery_style": "both",
    "monitor": 0,
    "accent": 0,            # номер фиксированного цвета, если dynamic выключен
    "alpha_c": 68,          # прозрачность свёрнутого окна, %
    "alpha_e": 98,          # прозрачность развёрнутого окна, %
    "scale": 100,           # масштаб интерфейса, %
    "position_anchor": None,  # screen DIP point and corner; independent of animated bounds
    "delay": 0.35,          # задержка перед сворачиванием, сек
    "topmost": True,        # поверх всех окон
    "taskbar": True,        # кнопка на панели задач
    "autostart": False,     # запуск вместе с Windows
    "x": None, "y": None,   # положение окна
}

# Shared customization schema, used by settings and rendering.
from .customization_config import DEFAULTS as CUSTOM_DEFAULTS, LABELS as CUSTOM_LABELS, SLIDERS as CUSTOM_SLIDERS
DEFAULTS.update(CUSTOM_DEFAULTS)
ROW_LABELS.update(CUSTOM_LABELS)
SLIDERS.update(CUSTOM_SLIDERS)
ROWS[2:2] = ["button_effects", "interface_sounds", "patterns"]
