"""Website copy. Pin editorial content and screenshots to the reviewed manifest."""

RUSSIAN = {
    "Zerus Extensions": "Расширения Zerus",
    "Skip to content": "Перейти к содержимому",
    "Catalog": "Каталог",
    "Author guide": "Руководство для авторов",
    "For authors": "Для авторов",
    "Submit an extension": "Предложить расширение",
    "Language": "Язык",
    "Add new views and metrics to your Zerus workspace.":
        "Добавьте новые панели и показатели в рабочее пространство Zerus.",
    "Search by name, publisher or feature": "Поиск по названию, автору или функции",
    "Search extensions": "Поиск расширений",
    "Clear search": "Очистить поиск",
    "All": "Все",
    "Session inspector": "Боковая панель",
    "Team phase": "Этап команды",
    "Overview": "Обзор",
    "Sessions": "Сессии",
    "Other": "Другие",
    "Filter by location": "Где показывать",
    "No matches": "Ничего не найдено",
    "Try another search or clear the filters.": "Измените запрос или сбросьте фильтры.",
    "Clear filters": "Сбросить фильтры",
    "No extensions are currently listed.": "В каталоге пока нет расширений.",
    "Details": "Подробнее",
    "Install in Zerus": "Установить в Zerus",
    "Zerus didn’t open?": "Zerus не открылся?",
    "In Zerus, open Settings → Extensions → Catalog and search for the package ID. "
    "If the catalog or version is missing, check Settings → Updates for a recent Dev build. "
    "Stable 0.51.0 predates the catalog.":
        "Откройте в Zerus «Настройки → Расширения → Каталог» и найдите расширение по идентификатору. "
        "Если каталога или нужной версии нет, проверьте наличие свежей сборки Dev в разделе «Настройки → Обновления». "
        "В версии Stable 0.51.0 каталога ещё нет.",
    "Opening the review from this page requires a recent Zerus Dev build with extension links. "
    "Check the publisher and permissions before installing, then enable the package in My extensions.":
        "Чтобы открыть окно проверки по ссылке с этой страницы, нужна свежая сборка Zerus Dev с поддержкой ссылок на расширения. "
        "Проверьте автора и права доступа перед установкой, затем включите расширение в разделе «Мои расширения».",
    "Update instructions": "Как обновить Zerus",
    "Back to catalog": "Вернуться в каталог",
    "Example in Zerus": "Пример в Zerus",
    "Enlarge screenshot": "Увеличить снимок",
    "Close": "Закрыть",
    "How to use it": "Как пользоваться",
    "Data and permissions": "Данные и права доступа",
    "Version history": "История версий",
    "Withdrawn": "Отозвана",
    "Package details": "Сведения о расширении",
    "Package ID": "Идентификатор",
    "Publisher": "Автор",
    "Version": "Версия",
    "License": "Лицензия",
    "Install from a file": "Установка из файла",
    "Download package JSON": "Скачать пакет JSON",
    "To use this version without waiting for a bundled catalog update, save its JSON file. "
    "In Zerus open Settings → Extensions → More → Import. "
    "Review the package ID, version, SHA-256 and permissions. You need a compatible API. "
    "A saved file will not receive future withdrawal notices on its own.":
        "Чтобы получить эту версию до обновления встроенного каталога, сохраните JSON. "
        "В Zerus откройте «Настройки → Расширения → Ещё → Импорт». "
        "Сверьте ID, версию, SHA-256 и разрешения. Нужен совместимый API. "
        "Сам файл не получает уведомлений об отзыве.",
    "Manifest SHA-256": "SHA-256 манифеста",
    "Support": "Поддержка",
    "Project": "Сайт проекта",
    "Copy ID": "Скопировать идентификатор",
    "Copied": "Скопировано",
    "Select and copy the ID manually.": "Выделите и скопируйте идентификатор вручную.",
}

# Entries without a matching digest still render their validated listing and
# permissions. Remote screenshot fields are never used as website assets.
EXAMPLES = {
    "88604fd8f3487830ccf841651fa7f275180468c707c5e43bf2c8ab83fa3df2cd": {
        "art": "batch-watch",
        "en": {
            "summary": "Track plan progress alongside successful and failed tool calls.",
            "example": "Open the session side panel during a long run. Here, 8 of 12 steps are complete. "
                       "The agent finished 37 tool calls successfully and 2 failed. "
                       "Only recent activity is counted, so these numbers can change as the window moves.",
            "alt": "Plan progress shows 8 of 12 steps complete. Activity groups show 37 successful and 2 failed tool calls.",
        },
        "ru": {
            "summary": "Следите за выполнением плана и за числом успешных и неудачных вызовов инструментов.",
            "description": "Узнайте, как продвигается долгая задача. В боковой панели сессии видны ход выполнения плана и результаты вызовов инструментов.",
            "dataUse": "Zerus показывает ход выполнения плана и подсчитывает результаты недавних вызовов инструментов для выбранной сессии.",
            "example": "Откройте боковую панель работающей сессии. В примере выполнено 8 из 12 шагов. "
                       "Из вызовов инструментов 37 завершились успешно, а 2 — с ошибкой. "
                       "Учитываются только недавние события, поэтому счётчики могут уменьшаться.",
            "alt": "Выполнено 8 из 12 шагов. Из вызовов инструментов 37 успешных и 2 с ошибкой.",
            "history": {"1.1.0": "Рядом со счётчиками вызовов появился ход выполнения плана.",
                        "1.0.0": "Добавлены счётчики успешных и неудачных вызовов инструментов."},
        },
    },
    "ad39e5a8cd02c121f4cd38e20b04b91bfa60ec451e3ccd8775ccc9282fcb86f1": {
        "art": "fleet-pulse",
        "en": {
            "summary": "Compare active sessions with the total across all your computers.",
            # The original listing predates the all-computers scope clarification.
            "description": "See how many sessions are active across all your computers. Fleet Pulse adds two counters to Overview so you can check the workload at a glance.",
            "dataUse": "Zerus shows aggregate counts of active sessions and all sessions across all computers.",
            "example": "Open Overview and look for Extension metrics. Here, 9 of 32 sessions are active. "
                       "Check the data status before comparing the numbers. If a computer stops sending updates, Zerus may show partial data.",
            "alt": "Overview shows current data for all computers, with 9 active sessions out of 32.",
        },
        "ru": {
            "summary": "Сравнивайте число активных сессий с общим числом сессий на всех компьютерах.",
            "description": "Оцените нагрузку на все компьютеры. Fleet Pulse добавляет в «Обзор» два счётчика, чтобы сразу было видно, сколько сессий сейчас активно.",
            "dataUse": "Zerus показывает общее число сессий и число активных сессий на всех компьютерах.",
            "example": "Откройте «Обзор» и найдите показатели расширений. Здесь активны 9 из 32 сессий. "
                       "Обратите внимание на актуальность данных. Если компьютер перестал присылать обновления, данные могут быть неполными.",
            "alt": "В обзоре показаны актуальные данные по всем компьютерам. Активны 9 из 32 сессий.",
            "history": {"1.0.0": "Добавлены счётчики активных сессий и общего числа сессий."},
        },
    },
    "cf7e394aba01cc7d285f8fad6961ccd543868d418e409be47dbd406b44857a9a": {
        "art": "shift-handoff",
        "en": {
            "summary": "Catch up on a session’s plan, subagents and recent activity.",
            "example": "Before taking over, check which subagents need attention. Here, 3 are working and 1 needs a response. "
                       "Use the activity breakdown to see the mix of prompts, replies and tool events, then check the remaining plan steps. "
                       "A tool start and its finish count as separate events.",
            "alt": "3 subagents working and 1 needing attention, a breakdown of 97 events and 8 of 12 plan steps complete.",
        },
        "ru": {
            "summary": "Проверьте план, состояние субагентов и недавние события перед продолжением работы.",
            "description": "Продолжите сессию коллеги. В боковой панели собраны план, состояние субагентов и сводка недавних событий по типам.",
            "dataUse": "Zerus показывает ход выполнения плана, активность субагентов и число событий каждого типа в выбранной сессии.",
            "example": "Прежде чем продолжить работу, проверьте, кому нужно внимание. Здесь 3 субагента работают, а 1 ждёт ответа. "
                       "Посмотрите на число запросов, ответов и событий инструментов, затем проверьте оставшиеся шаги плана. "
                       "Начало и завершение вызова инструмента считаются отдельно.",
            "alt": "3 субагента работают, 1 требует внимания. Показаны 97 событий по типам и 8 выполненных шагов из 12.",
            "history": {"1.0.0": "Добавлены сводки по плану, субагентам и событиям."},
        },
    },
}
