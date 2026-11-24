# AGENTS.md — правила для ИИ-агентов и разработчиков

## Проект
«Слепок» (репозиторий `fixsnap`) — Android-приложение (Kotlin, Jetpack Compose) для фотофиксации состояния съёмного жилья:
опись «комната → предмет» с неизменяемыми таймстампами, акты заезда и выезда, AI-помощник по ремонту, AI-сравнение «до/после».
Роли: Владелец (в юридическом тексте — арендодатель) и Арендатор. Роль задаётся договором, а не аккаунтом.

## Текущий этап: только вёрстка
Статичные экраны на фейковых данных. Без сети, БД, CameraX, DI, ViewModel с логикой. Каждый экран и каждое состояние — с `@Preview`.

## Источники правды (по убыванию приоритета)
1. `docs/design/DELTAS.md` — где макет устарел.
2. `docs/design/png/<id>.png` — как должно выглядеть. Откройте PNG до написания кода.
3. `docs/design/strings.md` — точные тексты.
4. `docs/design/svg/<id>.svg` — размеры и отступы, если по PNG неясно (читать точечно, не целиком всю папку).
5. `app/src/main/java/com/example/fixsnap/ui/theme/` и `docs/design/tokens.json` — цвета, шрифты, формы.
6. `docs/product/LOGIC.md` — поведение, статусы, правила переходов.
Какой кадр к какому экрану относится — `docs/design/screens.md`.

## Стек и структура
Kotlin, Compose + Material 3, Navigation Compose, один Activity. Тема только светлая (`FixsnapTheme`).
Новые зависимости не добавлять без согласования; версии — только через `gradle/libs.versions.toml`.

```
app/src/main/java/com/example/fixsnap/
├─ MainActivity.kt
├─ navigation/        Routes.kt, AppNavHost.kt
├─ domain/model/      Enums.kt и модели (без Android-зависимостей)
├─ ui/
│  ├─ theme/          Color, Type, Shape, Spacing, Theme — не менять без правки tokens.json
│  └─ components/     переиспользуемые компоненты (кнопки, чипы, аватар, бейдж таймстампа…)
└─ feature/<name>/    onboarding, properties, property, room, camera, item,
                      assistant, compare, inspection, acts, requests,
                      notifications, profile, newproperty
                      ├─ <Name>Screen.kt       Composable без состояния
                      ├─ <Name>UiState.kt      data class / sealed interface
                      └─ <Name>PreviewData.kt  фейковые данные для превью
```

## Правила вёрстки
- Экран: `fun XScreen(state: XUiState, onAction: (XAction) -> Unit, modifier: Modifier = Modifier)`. Состояние поднято наверх, внутри `remember`-состояния только для чисто визуальных вещей.
- Цвета, шрифты, формы, отступы — только из темы (`MaterialTheme.colorScheme/typography/shapes`, `AppTheme.extra`, `Spacing`, `Dimens`). Никаких `Color(0xFF…)`, `.sp` и `.dp` «из головы» в экранах.
- Повторяющийся элемент (встречается в 2+ кадрах) — в `ui/components`, а не копией внутри экрана. Сначала поищите готовый.
- Строки — в `strings.xml`, ключи вида `<feature>_<смысл>` (например `properties_title`). Тексты брать из `strings.md` дословно.
- Состояния экрана (пусто, загрузка, ошибка, роль) — это разные `UiState`, а не разные Composable.
- Статус-бар и home-индикатор из макета не верстать. Учитывать `WindowInsets`.
- Фото в макете — заглушки: использовать `PhotoPlaceholder`, не рисовать вектором.
- Enum-ы статусов — из `domain/model/Enums.kt`. Не вводить свои названия статусов.
- Не трогать чужие файлы, кроме регистрации маршрута в `navigation/`.

## Определение «готово»
- `./gradlew :app:assembleDebug` проходит без ошибок и новых warning-ов.
- Для каждого кадра группы есть `@Preview` (`showBackground = true`, ширина 390dp), визуально совпадающий с PNG.
- Нет захардкоженных строк и цветов.
- В описании PR перечислены созданные файлы и **расхождения с макетом** (если были).

## Коммиты
Conventional Commits: `feat(room): …`, `fix(theme): …`, `docs: …`, `chore: …`. Один логический шаг — один коммит. Ветка на группу экранов: `feat/<группа>`.
