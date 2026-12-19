# WAVE-006-G · F08/F18 · геометрия переходов

QA, agent/qa-motion02 → development, reviewer Architect. База a74f5e6a543f1e309830eb77ac3252d28c6402f9. READY FOR REVIEW.

Linux, Python 3.12. Запуск из корня проекта

```
python -B -m unittest discover -s tests -p test_motion_geometry.py -v
test_drag_dead_band_keeps_previous_direction_per_axis ... ok
test_recover_after_monitor_is_removed ... ok
test_reversals_and_panel_transitions_keep_the_same_corner ... ok
Ran 3 tests in 0.281s
OK
```

Вызовы place_card с реальной card_rect. Три формы × четыре угла × 26 значений масштаба Wave (25–150%, шаг 5%) × три перехода (карточка, история, настройки) × 28 точек = 26 208 проверенных прямоугольников на логическом экране с отрицательными координатами. Проверены размер, неподвижность угла и исходная позиция при повторных сменах направления. Отдельно проверены возврат в границы 1280×720 при исчезновении монитора и выбор угла вблизи порога 24 DIP.

Это синтетические последовательности прогресса. Физические Windows, Qt, анимационные часы, реальный drag, DPI и плавность NOT_RUN. Следующий шаг — снять F08/F18 на смешанных DPI с временными метками кадров и сравнить видимую границу с расчётом. Обе серии остаются 0/10.
