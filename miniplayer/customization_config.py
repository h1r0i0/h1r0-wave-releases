"""Plain customization settings; no GUI imports."""
CHOICES={
 'button_effect':{'none':'Без анимации','press':'Нежное нажатие','glow':'Мягкое свечение','wave':'Волна','bounce':'Лёгкий отскок'},
 'ui_sound':{'silent':'Тишина ♡','moon_click':'Лунный клик','soft_tap':'Нежный тап','pixel_pop':'Пиксельный пик'},
 'pattern':{'none':'Без узора','heart':'Сердечки','banana':'Бананы','pacman':'Пакмен','flower':'Цветочки','custom':'Свой рисунок'},
 'pattern_layout':{'grid':'Сетка','offset':'Со смещением'},
}
NEW_SECTIONS={
 'button_effects':['button_effect','effect_speed','effect_intensity','effect_preview'],
 'interface_sounds':['ui_sound','sound_volume','sound_preview'],
 'patterns':['pattern','pattern_file','pattern_size','pattern_density','pattern_gap','pattern_opacity','pattern_layout'],
}
LABELS={'button_effects':'Анимации кнопок','interface_sounds':'Звуки интерфейса','patterns':'Узоры',
 'button_effect':'Эффект','effect_speed':'Скорость','effect_intensity':'Интенсивность','effect_preview':'Предпросмотр',
 'ui_sound':'Звук','sound_volume':'Громкость','sound_preview':'Прослушать',
 'pattern':'Рисунок','pattern_file':'Своё изображение','pattern_size':'Размер','pattern_density':'Плотность',
 'pattern_gap':'Расстояние','pattern_opacity':'Прозрачность','pattern_layout':'Расположение'}
DEFAULTS={'button_effect':'press','effect_speed':100,'effect_intensity':50,'ui_sound':'silent','sound_volume':35,
 'pattern':'none','pattern_file':'','pattern_size':24,'pattern_density':70,'pattern_gap':20,'pattern_opacity':8,'pattern_layout':'offset'}
SLIDERS={k:(lo,hi,1,lambda v:f'{int(v)}%') for k,lo,hi in
         [('effect_speed',50,200),('effect_intensity',0,100),('sound_volume',0,100),('pattern_density',20,100),('pattern_opacity',0,35)]}
SLIDERS.update({k:(lo,hi,1,lambda v:f'{int(v)} px') for k,lo,hi in [('pattern_size',8,64),('pattern_gap',4,64)]})

