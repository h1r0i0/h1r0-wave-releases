# Project agent instructions


## Mandatory universal H1R0 protocol v3.3
Read [the complete H1R0 development protocol](docs/H1R0_DEVELOPMENT_PROTOCOL.md) before planning, implementation or acceptance. It is the owner's mandatory cumulative standard: all 32 roles accounted for, separate ownership and branches, independent QA pairs and controllers, both 10/10 acceptance series, DQC/Animator and continuous visual review, preflight and visual reports. Apply project-specific instructions without silently weakening the universal standard. Record justified N/A roles or cases; preserve existing local requirements. Bridge-specific examples are not product requirements for this project.


## Wave — обязательная локальная специализация

- Репозиторий `h1r0i0/h1r0-wave-releases`: `main` — принятые релизы, `development` — интеграция. Не менять main, теги, опубликованные EXE, пользовательские файлы или настройки без отдельного согласования владельца. Роли работают в `agent/<role>` / `agent/<role>-<task>`, PR направлять в development. Использовать узкие изолированные worktree, не дублировать реализацию.
- Прочитать [канонический протокол v3.3](docs/H1R0_DEVELOPMENT_PROTOCOL.md) целиком, [роль-каталог](docs/BRIDGE_TEAM_28.md), [двойную QA-приёмку](docs/DUAL_QA_PROTOCOL.md), [матрицу ролей Wave](docs/WAVE_ROLE_MATRIX.md), [handoff](docs/WAVE_DEVELOPMENT_HANDOFF.md), [SOURCE_PROVENANCE.txt](SOURCE_PROVENANCE.txt), README и текущий backlog/PR/CI. Примеры Bridge не становятся функциями Wave; актуальная v3.3 имеет приоритет.
- Цель: довести существующий H1R0 Wave 2.0 до проверенного стабильного кандидата следующего релиза, сохранив текущие функции/дизайн и совместимость Windows 10/11 x64. Версию следующего публичного релиза и существенные изменения UX согласовать; не переписывать приложение с нуля и не менять стек без основания и одобрения.
- Воспроизводить дефект, добавлять регрессионный тест, исправлять корневую причину, проверять изменённую и смежную логику. Сначала P0/P1, безопасность, запуск/сборка, затем функциональность, UI, производительность. Проверять действия на отдельном тестовом профиле и не заменять установленный пользовательский EXE.
- Реальные независимые агенты только если среда поддерживает их; иначе роли исполняются последовательно с явным ограничением независимости. Не выдавать одну роль, один тест или один запуск CI за две независимые полные приёмки.
- Строго две серии 10/10 на одном неизменном финальном SHA-256, DQC по каждому применимому элементу (целевой порог >=9/10 по каждой категории), Animator, независимые QA-A/B и Controller-A/B. Физические Windows, OBS, устройства и измерения FPS/CPU/GPU/RAM не заменять CI. Подписывать статус blocked/not run при отсутствии доступа.
- Вести доказательства, визуальные сравнения, сырые метрики и handoff в Git. Проверять квоты Actions, не платить, не публиковать, не извлекать секреты и не подключать внешнее ПО/платные API без согласования. Продолжать полезную работу до достижения цели или реального ограничения текущего запуска. Не обещать фоновый процесс.
