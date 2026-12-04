# Сводка SEO-сессии Longwang.ru (закрыта 2026-12-04)

## Итог сессии (1 абзац)
В ходе сессии подготовлено B2B-ТЗ для отзывов на Яндекс.Картах (Advego) и выполнен второй спринт по ликвидации поисковой каннибализации на `longwang.ru`: проведен анализ 502 запросов GSC (`34` запроса с конкуренцией), склеены `301`-редиректами 3 дубля статей блога, через WP REST API обновлены 3 ключевые информационные статьи (`8707`, `7704`, `4772`) с врезкой B2B Callout-блоков и перелинковкой на калькулятор и хабы, разведены мета-теги Yoast SEO у пары ВЭД (`619` и `122`), проверены перекрестные ссылки и отобраны 6 следующих статей для Спринта 3.

---

## Выполненные работы и измененные файлы
- **План каннибализации и точечных правок:** [CANNIBALIZATION_AND_STRUCTURE_ACTION_PLAN.md](file:///C:/Codex/projects/SEO/docs/audit/CANNIBALIZATION_AND_STRUCTURE_ACTION_PLAN.md), [CANNIBALIZATION_TARGETED_EDITS.md](file:///C:/Codex/projects/SEO/docs/content/CANNIBALIZATION_TARGETED_EDITS.md).
- **Редиректы дублей:** [redirects_cannibalization_2026.csv](file:///C:/Codex/projects/SEO/redirects_cannibalization_2026.csv) (на боевом сайте 3 дубля уже отдают `301`).
- **Обновление 3 статей в WordPress (Спринт 2):** посты `8707` (`kak-kupit-oborudovanie-kitay`), `7704` (`aviadostavka-gruzov-iz-kitaya`), `4772` (`payment-methods-china`) — зафиксировано в [ONPAGE_IMPLEMENTATION_DIFF_LOG.md](file:///C:/Codex/projects/SEO/ONPAGE_IMPLEMENTATION_DIFF_LOG.md).
- **Разведение пары ВЭД (Yoast Meta):** страницы `619` (`autsorsing-ved`) и `122` (`ved-s-kitaem`) обновлены через [update_ved_yoast_meta.py](file:///C:/Codex/projects/SEO/scripts/update_ved_yoast_meta.py).
- **Скрипты и регламент:** добавлены [analyze_cannibalization.py](file:///C:/Codex/projects/SEO/scripts/analyze_cannibalization.py) и [check_sprint3_candidates.py](file:///C:/Codex/projects/SEO/scripts/check_sprint3_candidates.py); временные скрипты перенесены в `projects/SEO/scripts/archive/`; обновлен [SEO_STRATEGIC_PLAN_2026.md](file:///C:/Codex/projects/SEO/docs/SEO_STRATEGIC_PLAN_2026.md).

## Выявленные факты и ограничения
- **ACF-шаблоны:** коммерческие хабы (`619`, `122`, `1351`, `9037`) собраны на ACF (`content.raw` пустой, `acf: []` в REST API), поэтому без риска для верстки меняются только Yoast Title/Description.
- **Проверка структуры:** на `/equipment-from-china/` уже есть 11 ссылок на термооборудование и 10 печей; на `/international/import-v-kitaj/` и `/projects/manufacturer-search-audit-china/` ссылки на старые редиректы уже очищены.
- **Главная страница:** в FAQPage JSON-LD «в обход санкций» отсутствует; осталась 1 строка в `alt` иконки `24/01/4.svg`.

---

## Промпт продолжения для следующей сессии
> Продолжаем SEO-оптимизацию `longwang.ru`: Спринт 3 по регламенту [SEO_STRATEGIC_PLAN_2026.md](file:///C:/Codex/projects/SEO/docs/SEO_STRATEGIC_PLAN_2026.md) (раздел 14) — внедрение B2B Callout-блоков и перелинковки на хабы в 6 отобранных статей блога (`torgovye-ploshadki-kitaya`, `rasschitat-dostavku-iz-kitaya`, `belaya-dostavka-iz-kitaya`, `vat-refund-china`, `konsolidacziya-sbornyh-gruzov-iz-kitaya`, `import-of-batteries`). Соблюдай pre-flight дисциплину контура, сначала проверь наличие блоков на живых страницах и выведи `--dry-run` дифф перед записью в WordPress.
