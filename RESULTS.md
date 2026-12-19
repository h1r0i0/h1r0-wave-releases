# H1R0 Wave 2.0 · Результаты P0-01 + Motion 02

Ветка `agent/release-wave-2.0-results-p0-01-motion-02` · [Коммит кода и тестов 1d0d40151b803623ace41062053be42170952c0f](https://github.com/h1r0i0/h1r0-wave-releases/commit/1d0d40151b803623ace41062053be42170952c0f) · [база development](https://github.com/h1r0i0/h1r0-wave-releases/commit/a74f5e6a543f1e309830eb77ac3252d28c6402f9).

Это сводная версия для просмотра. Номер приложения 2.0 сохранён. Код и тесты из 16 PR сверены по Git-деревьям. Обе записи handoff объединены. Windows CI прошёл для каждого PR отдельно. Общая сборка на Windows не проверена. Физическая приёмка и оптимизация 0/10 + 0/10. Релиз не опубликован.

## С чего начать

- [Сравнение до и после, PDF](docs/motion02/compare.pdf) · [36 PNG до](docs/motion02/before.zip) · [36 PNG после](docs/motion02/after.zip)
- [Кадры заставки](docs/dqc/splash.pdf) · [216 измерений](docs/dqc/alpha.csv) · [Аудит анимаций](docs/motion-dqc.md)
- [Отчёт P0](docs/WAVE_P0_01.md) · [Отчёт Motion](docs/motion02/README.md) · [Следующие проверки](docs/WAVE_DEVELOPMENT_HANDOFF.md)
- [Исходники](miniplayer/) · [Точка входа](main.py) · [Тесты](tests/) · [Ассеты](assets/) · [Сборка](docs/packaging.md)

Для ChatGPT укажите репозиторий `h1r0i0/h1r0-wave-releases`, ветку `agent/release-wave-2.0-results-p0-01-motion-02` и файл `RESULTS.md`. Если просмотрщик не читает ZIP или PDF, скачайте их по ссылкам и приложите к чату.

## Все изменения и доказательства

### [#2](https://github.com/h1r0i0/h1r0-wave-releases/pull/2) WAVE-002 Protect settings against interrupted writes

[9064c9786acc9d2ada64743ae62193dcb22c4941](https://github.com/h1r0i0/h1r0-wave-releases/commit/9064c9786acc9d2ada64743ae62193dcb22c4941) · [Windows CI PASS](https://github.com/h1r0i0/h1r0-wave-releases/actions/runs/50473873689)

- [docs/state.md](docs/state.md)
- [miniplayer/settings.py](miniplayer/settings.py)
- [tests/test_state.py](tests/test_state.py)

### [#3](https://github.com/h1r0i0/h1r0-wave-releases/pull/3) WAVE-003 Reject relative HID deltas as charge levels

[833af5d799f1809498e26570efda84a2a34a4a67](https://github.com/h1r0i0/h1r0-wave-releases/commit/833af5d799f1809498e26570efda84a2a34a4a67) · [Windows CI PASS](https://github.com/h1r0i0/h1r0-wave-releases/actions/runs/50473943673)

- [docs/hid.md](docs/hid.md)
- [miniplayer/core/standard_battery.py](miniplayer/core/standard_battery.py)
- [tests/test_hid.py](tests/test_hid.py)

### [#4](https://github.com/h1r0i0/h1r0-wave-releases/pull/4) WAVE-008 Define Windows functional and performance scenarios

[f8212c72a5fb7b928ac5fcf138bd4d39ddb40520](https://github.com/h1r0i0/h1r0-wave-releases/commit/f8212c72a5fb7b928ac5fcf138bd4d39ddb40520) · [Windows CI PASS](https://github.com/h1r0i0/h1r0-wave-releases/actions/runs/50473981215)

- [docs/qa.md](docs/qa.md)

### [#5](https://github.com/h1r0i0/h1r0-wave-releases/pull/5) WAVE-004 Exercise OBS loopback lifecycle

[338668235557b5721214c4ab113f49a66336ee22](https://github.com/h1r0i0/h1r0-wave-releases/commit/338668235557b5721214c4ab113f49a66336ee22) · [Windows CI PASS](https://github.com/h1r0i0/h1r0-wave-releases/actions/runs/50474094507)

- [tests/test_overlay.py](tests/test_overlay.py)

### [#6](https://github.com/h1r0i0/h1r0-wave-releases/pull/6) WAVE-001 Verify portable ZIP and record Windows build versions

[7152e859ca7b39a9ef45a1b6e6f7d83ac4a28e65](https://github.com/h1r0i0/h1r0-wave-releases/commit/7152e859ca7b39a9ef45a1b6e6f7d83ac4a28e65) · [Windows CI PASS](https://github.com/h1r0i0/h1r0-wave-releases/actions/runs/50474132786)

- [build-windows.ps1](build-windows.ps1)
- [docs/packaging.md](docs/packaging.md)
- [package_wave.py](package_wave.py)
- [requirements-windows.txt](requirements-windows.txt)
- [tests/test_package.py](tests/test_package.py)

### [#7](https://github.com/h1r0i0/h1r0-wave-releases/pull/7) WAVE-005/006 Audit splash source frames and record visual queues

[fbbf43d0f42bdd6ef9f4391f3895a988389d4e34](https://github.com/h1r0i0/h1r0-wave-releases/commit/fbbf43d0f42bdd6ef9f4391f3895a988389d4e34) · [Windows CI PASS](https://github.com/h1r0i0/h1r0-wave-releases/actions/runs/50474169745)

- [docs/dqc/.gitattributes](docs/dqc/.gitattributes)
- [docs/dqc/README.md](docs/dqc/README.md)
- [docs/dqc/alpha.csv](docs/dqc/alpha.csv)
- [docs/dqc/splash.pdf](docs/dqc/splash.pdf)
- [docs/dqc/splash_audit.py](docs/dqc/splash_audit.py)

### [#8](https://github.com/h1r0i0/h1r0-wave-releases/pull/8) Wave P0-01 Record provenance, regression evidence and handoff

[4a07b10def95e0a3b3739a19fecd6c9d7a013582](https://github.com/h1r0i0/h1r0-wave-releases/commit/4a07b10def95e0a3b3739a19fecd6c9d7a013582) · [Windows CI PASS](https://github.com/h1r0i0/h1r0-wave-releases/actions/runs/50474250326)

- [docs/WAVE_DEVELOPMENT_HANDOFF.md](docs/WAVE_DEVELOPMENT_HANDOFF.md)
- [docs/WAVE_P0_01.md](docs/WAVE_P0_01.md)

### [#9](https://github.com/h1r0i0/h1r0-wave-releases/pull/9) WAVE-006-G Exercise expand, collapse and reversal geometry

[d2c3088127e18ed9766568ee6ffae329478f0dbf](https://github.com/h1r0i0/h1r0-wave-releases/commit/d2c3088127e18ed9766568ee6ffae329478f0dbf) · [Windows CI PASS](https://github.com/h1r0i0/h1r0-wave-releases/actions/runs/50476841847)

- [docs/motion-geometry.md](docs/motion-geometry.md)
- [tests/test_motion_geometry.py](tests/test_motion_geometry.py)

### [#10](https://github.com/h1r0i0/h1r0-wave-releases/pull/10) WAVE-006-B Cancel old button pulses on effect change

[2615672bc9885eae7079cf706c639e2b2ea11aa6](https://github.com/h1r0i0/h1r0-wave-releases/commit/2615672bc9885eae7079cf706c639e2b2ea11aa6) · [Windows CI PASS](https://github.com/h1r0i0/h1r0-wave-releases/actions/runs/50476845118)

- [docs/motion-buttons.md](docs/motion-buttons.md)
- [miniplayer/ui/anim.py](miniplayer/ui/anim.py)
- [tests/test_motion_buttons.py](tests/test_motion_buttons.py)

### [#11](https://github.com/h1r0i0/h1r0-wave-releases/pull/11) WAVE-006-D Record motion audit and separate UI and animation queues

[23d1fb22b892b63d8c6edf1257e4ebd92d0d0fb4](https://github.com/h1r0i0/h1r0-wave-releases/commit/23d1fb22b892b63d8c6edf1257e4ebd92d0d0fb4) · [Windows CI PASS](https://github.com/h1r0i0/h1r0-wave-releases/actions/runs/50476931587)

- [docs/motion-dqc.md](docs/motion-dqc.md)

### [#12](https://github.com/h1r0i0/h1r0-wave-releases/pull/12) WAVE-006-T Reset popup on reopen and finish entrance once

[3db265863b82e76f8d5b190949e539e2f60c4e6a](https://github.com/h1r0i0/h1r0-wave-releases/commit/3db265863b82e76f8d5b190949e539e2f60c4e6a) · [Windows CI PASS](https://github.com/h1r0i0/h1r0-wave-releases/actions/runs/50476952830)

- [docs/motion-tray.md](docs/motion-tray.md)
- [miniplayer/ui/tray_popup.py](miniplayer/ui/tray_popup.py)
- [tests/test_tray_motion.py](tests/test_tray_motion.py)

### [#13](https://github.com/h1r0i0/h1r0-wave-releases/pull/13) WAVE-005-HIT Limit history clicks to six painted rows

[9970fba0c9017f63c75a2dac2f7b89dca22b4589](https://github.com/h1r0i0/h1r0-wave-releases/commit/9970fba0c9017f63c75a2dac2f7b89dca22b4589) · [Windows CI PASS](https://github.com/h1r0i0/h1r0-wave-releases/actions/runs/50476983848)

- [docs/motion-history.md](docs/motion-history.md)
- [miniplayer/ui/history_panel.py](miniplayer/ui/history_panel.py)
- [tests/test_history_hit.py](tests/test_history_hit.py)

### [#14](https://github.com/h1r0i0/h1r0-wave-releases/pull/14) WAVE-006-W Restore window motion, history fade and delayed OBS covers

[aeb6f1223d9199e54f22b4d566a0b86ffef45fbc](https://github.com/h1r0i0/h1r0-wave-releases/commit/aeb6f1223d9199e54f22b4d566a0b86ffef45fbc) · [Windows CI PASS](https://github.com/h1r0i0/h1r0-wave-releases/actions/runs/50477442268)

- [docs/motion-window.md](docs/motion-window.md)
- [miniplayer/ui/device_panel.py](miniplayer/ui/device_panel.py)
- [miniplayer/ui/layouts.py](miniplayer/ui/layouts.py)
- [miniplayer/ui/render.py](miniplayer/ui/render.py)
- [miniplayer/ui/window.py](miniplayer/ui/window.py)
- [tests/test_shaped_controls.py](tests/test_shaped_controls.py)
- [tests/test_window_motion.py](tests/test_window_motion.py)

### [#15](https://github.com/h1r0i0/h1r0-wave-releases/pull/15) WAVE-006-Q Exercise Qt raster output of expansion and Play feedback

[4a99804cb99d60ffb4c39c4dcfa7bfd36497b218](https://github.com/h1r0i0/h1r0-wave-releases/commit/4a99804cb99d60ffb4c39c4dcfa7bfd36497b218) · [Windows CI PASS](https://github.com/h1r0i0/h1r0-wave-releases/actions/runs/50477154959)

- [docs/qt-frames.md](docs/qt-frames.md)
- [tests/test_qt_frames.py](tests/test_qt_frames.py)

### [#16](https://github.com/h1r0i0/h1r0-wave-releases/pull/16) WAVE-006-S Check splash frame sequence and bounded shutdown

[2b13486dcbb816ad78d989d6216340f54f69c1ef](https://github.com/h1r0i0/h1r0-wave-releases/commit/2b13486dcbb816ad78d989d6216340f54f69c1ef) · [Windows CI PASS](https://github.com/h1r0i0/h1r0-wave-releases/actions/runs/50477532359)

- [docs/splash-sequence.log](docs/splash-sequence.log)
- [tests/test_splash_sequence.py](tests/test_splash_sequence.py)

### [#17](https://github.com/h1r0i0/h1r0-wave-releases/pull/17) Motion 02: compare 36 frame pairs and preserve regression evidence

[42f78fa4be77b275cb598d942618b181566451cf](https://github.com/h1r0i0/h1r0-wave-releases/commit/42f78fa4be77b275cb598d942618b181566451cf) · [Windows CI PASS](https://github.com/h1r0i0/h1r0-wave-releases/actions/runs/50477692872)

- [docs/WAVE_DEVELOPMENT_HANDOFF.md](docs/WAVE_DEVELOPMENT_HANDOFF.md)
- [docs/motion02/.gitattributes](docs/motion02/.gitattributes)
- [docs/motion02/README.md](docs/motion02/README.md)
- [docs/motion02/after.zip](docs/motion02/after.zip)
- [docs/motion02/before.zip](docs/motion02/before.zip)
- [docs/motion02/compare.pdf](docs/motion02/compare.pdf)
- [docs/motion02/regression.txt](docs/motion02/regression.txt)

## Итоговый локальный прогон 39/39

Linux Python 3.13.5, системный Qt 5.15.15 вместо PySide6, изолированные методы Player, подмена импорта HID, локальный HTTP OBS. Кадры получены отрисовкой тестовых данных. Плавность на физическом экране не измерялась.

```text
test_cooldown_does_not_replace_an_unknown_level_with_a_cached_value (test_battery_discovery.BatteryDiscoveryTests.test_cooldown_does_not_replace_an_unknown_level_with_a_cached_value) ... ok
test_schedule_reacts_to_inventory_changes_and_avoids_repeat_polling (test_battery_discovery.BatteryDiscoveryTests.test_schedule_reacts_to_inventory_changes_and_avoids_repeat_polling) ... ok
test_standard_hid_battery_system_charge (test_battery_discovery.BatteryDiscoveryTests.test_standard_hid_battery_system_charge) ... ok
test_windows_keeps_unclassified_device_with_a_real_reading (test_battery_discovery.BatteryDiscoveryTests.test_windows_keeps_unclassified_device_with_a_real_reading) ... ok
test_xinput_returns_bands_only_for_wireless_batteries (test_battery_discovery.BatteryDiscoveryTests.test_xinput_returns_bands_only_for_wireless_batteries) ... ok
test_relative_feature_still_occupies_space_before_absolute_charge (test_hid.HidChargeTests.test_relative_feature_still_occupies_space_before_absolute_charge) ... ok
test_relative_input_is_not_a_battery_level (test_hid.HidChargeTests.test_relative_input_is_not_a_battery_level) ... ok
test_footer_cannot_select_unpainted_track (test_history_hit.HistoryHitTests.test_footer_cannot_select_unpainted_track) ... ok
test_margins_and_row_gaps_are_inactive (test_history_hit.HistoryHitTests.test_margins_and_row_gaps_are_inactive) ... ok
test_scrolled_buttons_and_partial_page (test_history_hit.HistoryHitTests.test_scrolled_buttons_and_partial_page) ... ok
test_same_effect_keeps_progress_and_none_stops_new_triggers (test_motion_buttons.ButtonMotionTests.test_same_effect_keeps_progress_and_none_stops_new_triggers) ... ok
test_switch_cancels_old_pulses_before_new_preview (test_motion_buttons.ButtonMotionTests.test_switch_cancels_old_pulses_before_new_preview) ... ok
test_drag_dead_band_keeps_previous_direction_per_axis (test_motion_geometry.MotionGeometryTests.test_drag_dead_band_keeps_previous_direction_per_axis) ... ok
test_recover_after_monitor_is_removed (test_motion_geometry.MotionGeometryTests.test_recover_after_monitor_is_removed) ... ok
test_reversals_and_panel_transitions_keep_the_same_corner (test_motion_geometry.MotionGeometryTests.test_reversals_and_panel_transitions_keep_the_same_corner) ... ok
test_invalid_key_does_not_create_listener (test_overlay.OverlayTests.test_invalid_key_does_not_create_listener) ... ok
test_publish_pause_resume_and_shutdown (test_overlay.OverlayTests.test_publish_pause_resume_and_shutdown) ... ok
test_reject_incomplete_build (test_package.PortableTests.test_reject_incomplete_build) ... ok
test_roundtrip_hashes_and_timestamp_independence (test_package.PortableTests.test_roundtrip_hashes_and_timestamp_independence) ... ok

test_expansion_frames (test_qt_frames.QtFrameTests.test_expansion_frames) ... ok
test_play_pulse_changes_button_and_returns_to_idle (test_qt_frames.QtFrameTests.test_play_pulse_changes_button_and_returns_to_idle) ... ok
test_controls_fit_intermediate_width (test_shaped_controls.ShapedControlsTests.test_controls_fit_intermediate_width) ... ok
test_square_volume_fade_and_spectrum_bounds (test_shaped_controls.ShapedControlsTests.test_square_volume_fade_and_spectrum_bounds) ... ok
test_vertical_bars_clear_volume_when_visible (test_shaped_controls.ShapedControlsTests.test_vertical_bars_clear_volume_when_visible) ... ok
test_decode_all_original_frames (test_splash_sequence.SplashSequenceTests.test_decode_all_original_frames) ... ok
test_delayed_tick_skips_old_frames_and_preserves_next (test_splash_sequence.SplashSequenceTests.test_delayed_tick_skips_old_frames_and_preserves_next) ... ok
test_empty_queue_has_bounded_wait (test_splash_sequence.SplashSequenceTests.test_empty_queue_has_bounded_wait) ... ok
test_failed_decode_exits_without_waiting (test_splash_sequence.SplashSequenceTests.test_failed_decode_exits_without_waiting) ... ok
test_failed_replace_preserves_profile_and_allows_retry (test_state.SettingsPersistenceTests.test_failed_replace_preserves_profile_and_allows_retry) ... ok
test_serialization_failure_preserves_profile (test_state.SettingsPersistenceTests.test_serialization_failure_preserves_profile) ... ok
test_entrance_finishes_once_and_outside_click_still_closes (test_tray_motion.TrayMotionTests.test_entrance_finishes_once_and_outside_click_still_closes) ... ok
test_reopen_clears_interaction_and_cover (test_tray_motion.TrayMotionTests.test_reopen_clears_interaction_and_cover) ... ok
test_cover_arriving_after_empty_obs_update (test_window_motion.WindowMotionTests.test_cover_arriving_after_empty_obs_update) ... ok
test_exiting_history_keeps_its_own_content (test_window_motion.WindowMotionTests.test_exiting_history_keeps_its_own_content) ... ok
test_hide_cannot_suspend_close_fade (test_window_motion.WindowMotionTests.test_hide_cannot_suspend_close_fade) ... ok
test_hide_mid_drag_then_restore (test_window_motion.WindowMotionTests.test_hide_mid_drag_then_restore) ... ok
test_minimized_toggle_restores_in_one_action (test_window_motion.WindowMotionTests.test_minimized_toggle_restores_in_one_action) ... ok
test_outgoing_history_cannot_activate_settings (test_window_motion.WindowMotionTests.test_outgoing_history_cannot_activate_settings) ... ok
test_settings_from_tray_resumes_frame_clock (test_window_motion.WindowMotionTests.test_settings_from_tray_resumes_frame_clock) ... ok

----------------------------------------------------------------------
Ran 39 tests in 1.414s

OK
```
