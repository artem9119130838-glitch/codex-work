# SESSION SUMMARY — Итоги сессии и handoff-контекст

**Дата и время сжатия (DT):** 2026-11-30 13:25:00

---

## 🔍 Итог сессии в один абзац

В ходе сессии проведена правовая экспертиза и подготовлена встречная вариативная редакция Дополнительного соглашения № 1 КС от АО «Концерн «Созвездие» к Договору от 23.07.2026 г. для ООО «ЦИ ЛИНЬ» (импорт продукции из КНР): заблокированы неисполнимые требования 275-ФЗ по открытию счетов в опорном банке РФ китайскими нерезидентами, защищена твердая цена контракта с заменой закрытой заводской калькуляции на подтверждение по ПП РФ № 1465 (ГТД, инвойс, контракт ВЭД), согласован механизм транзитного перевода аванса из ПСБ на расчетный счет в неподсанкционном банке (Банк «Санкт-Петербург» / АО «ФИНАМ») для бесперебойной оплаты в КНР, подготовлены готовый Word-документ соглашения, сопоставительная записка и текст официального обращения к закупщику, а также внесен регламент защиты ГОЗ-импорта в [TENDER_SUPPLY_SLA_POLICY.md](file:///C:/Codex/codex_kb/20_domains/tenders/TENDER_SUPPLY_SLA_POLICY.md) и скорректирован порог фильтрации посредников в `process_b24_inbound_leads.py`.

Параллельно в контуре возврата клиентов решена проблема «слепоты» автореанимации к переписке из 1С:УНФ: разработан сервис [onec_events_service.py](file:///C:/Codex/projects/lead_reactivation/app/services/onec_events_service.py), выгружающий историю `Document_Событие` в DWH `marketing_db` для снятия ложных статусов `cold_lead`, и боевой скрипт [rewrite_drafts_with_1c_history.py](file:///C:/Codex/projects/lead_reactivation/scripts/rewrite_drafts_with_1c_history.py), который полностью переписал все 11 черновиков в папке `Drafts` почты `sales@longwang.ru`, снабдив каждое письмо цитатой предыдущего диалога (`<blockquote>`), заголовками цепочки (`In-Reply-To` / `References`) и презентацией компании.

В блоке HR и регламентов взаимодействия завершена масштабная систематизация: на основе анализа сотен сообщений переписок собраны два прикладных вопросника с `Ctrl+F` навигацией ([alexandra_unanswered_and_missing_faq.md](file:///C:/Codex/projects/HR/alexandra_unanswered_and_missing_faq.md) на 19 кейсов и [azat_supply_and_erp_faq.docx](file:///C:/Codex/projects/HR/azat_supply_and_erp_faq.docx) на 17 кейсов с паролями и 1С), в Битрикс24 создана [Задача #5244](https://b24-g4wfjq.bitrix24.ru/company/personal/user/1/tasks/task/view/5244/) для Азата со сроком до 31.10.2026, кодифицированы «Золотые правила» снабжения КНР (воронка 90–120, торг 5–15%, DeepSeek 12ч, запрет сброса первого КП в чат, 1 КП = 1 Карточка поставщика + Aiqicha PDF), разработан парсер отчетов благонадежности КНР [parse_aiqicha_supplier_report.py](file:///C:/Codex/projects/1c_odata/scripts/parse_aiqicha_supplier_report.py), проведен аппаратный аудит 50 задач Группы 14 ([GROUP_14_AUDIT_REPORT.md](file:///C:/Codex/projects/HR/data_dumps/GROUP_14_AUDIT_REPORT.md)), а единый мастер-реестр выложен на Рабочий стол: [БОЕВЫЕ_ДОКУМЕНТЫ_И_РЕЕСТР_HR_ПРОЕКТЫ_И_СОТРУДНИКИ.md](file:///C:/Users/Артем/Desktop/Основные%20правила%20ИИ/БОЕВЫЕ_ДОКУМЕНТЫ_И_РЕЕСТР_HR_ПРОЕКТЫ_И_СОТРУДНИКИ.md).

---

## 1. Выполненные задачи (Успехи)

1. **Правовая экспертиза ДС № 1 КС по ГОЗ (АО «Концерн «Созвездие» / ООО «ЦИ ЛИНЬ»):**
   - Проанализирован проект соглашения по договору № 187/248/3/П/2627-10/30-10/06-01585 от 23.07.2026 г.
   - Выявлены критические риски персональной ответственности генерального директора (ст. 14.55.2 КоАП РФ, 275-ФЗ) при подписании типовой «простыни» требований ГОЗ по зарубежным поставкам.
2. **Формирование безопасной вариативной редакции соглашения:**
   - **Твердая цена (п. 1.3):** Фиксация твердой цены контракта, исключающая попытки ретроспективного пересмотра прибыли.
   - **Освобождение нерезидентов (п. 10.2.24):** Прямое изъятие для иностранных поставщиков КНР в силу ч. 2 ст. 8.4 275-ФЗ.
   - **Замена калькуляции себестоимости (п. 10.2.25):** Обоснование цены импорта комплектом первичных документов (контракт ВЭД, инвойс, ГТД, транспорт).
   - **Транзитный счет для оплат в КНР (п. 10.2.26 «д»):** Прямое согласование права вывода аванса из ПСБ на расчетный счет в Банк «Санкт-Петербург» / АО «ФИНАМ» для трансграничного платежа в Китай.
   - **Территориальная локализация инспекций (п. 10.2.8):** Приемка в РФ; выезд в КНР возможен по согласованию за счет заказчика без штрафных санкций для поставщика.
3. **Генерация артефактов и коммуникаций:**
   - Сгенерирован готовый Word-файл: [DS_1_KS_Sozvezdie_Qi_Lin_v_red_Postavschika.docx](file:///C:/Codex/docs/legal/DS_1_KS_Sozvezdie_Qi_Lin_v_red_Postavschika.docx).
   - Составлена сравнительная таблица рисков: [DS_1_KS_COMPARISON_NOTE.md](file:///C:/Codex/docs/legal/DS_1_KS_COMPARISON_NOTE.md).
   - Подготовлен текст сообщения для заместителя руководителя УМТР Митина В.А.
4. **Интеграция опыта в базу знаний и кодовую базу:**
   - В [TENDER_SUPPLY_SLA_POLICY.md](file:///C:/Codex/codex_kb/20_domains/tenders/TENDER_SUPPLY_SLA_POLICY.md) внесен Раздел 14 («Импортные закупки по ГОЗ (275-ФЗ)»).
   - В [process_b24_inbound_leads.py](file:///C:/Codex/projects/1c_odata/scripts/process_b24_inbound_leads.py) скорректирован порог признака посредника по тендерам (`p_tenders >= 100`).
5. **Устранение слепоты к переписке 1С и регенерация 11 черновиков реанимации:**
   - Расширены суточные квоты в `crontab` на VPS (`--limit 10 --cold-limit 10 --max-daily-drafts 20`).
   - Расследован инцидент с лидом «Арзамасский Хлеб» (`equipment@arzamas-hleb.ru`): доказано, что переписка велась в 1С `Document_Событие`, а робот искал письма только в IMAP Hostland и ложно помечал лиды как `cold_lead`.
   - Разработан сервис [onec_events_service.py](file:///C:/Codex/projects/lead_reactivation/app/services/onec_events_service.py) для сквозной выгрузки событий 1С в DWH и обогащения досье `clients_intel`.
   - Создан скрипт [rewrite_drafts_with_1c_history.py](file:///C:/Codex/projects/lead_reactivation/scripts/rewrite_drafts_with_1c_history.py) с ретраями к IMAP и алгоритмом `extract_best_historical_quote()`.
   - Все 11 черновиков в папке `Drafts` почты `sales@longwang.ru` переписаны с точной номенклатурой (Kubler, Lenze, Rexroth, Cat, Honeywell, ZYS), оформлением цитат `<blockquote>`, склейкой заголовков `In-Reply-To` и вложением `Презентация и референс-лист.pdf`.
   - Аппаратная проверка инспектором `inspect_roundcube_drafts.py` подтвердила: ровно 11 черновиков, 0 дублей, `Quote tag blockquote: True`, `In-Reply-To: PRESENT`.
6. **Практические вопросники отделов и постановка задач в CRM:**
   - Для Александры (Тендерный отдел) собран вопросник [alexandra_unanswered_and_missing_faq.md](file:///C:/Codex/projects/HR/alexandra_unanswered_and_missing_faq.md) на 19 кейсов (сроки от аванса, СС vs ДС, шильдики, выписки в 1С).
   - Для Азата Денишова (Снабжение и ВЭД) собран вопросник [azat_supply_and_erp_faq.md](file:///C:/Codex/projects/HR/azat_supply_and_erp_faq.md) и [azat_supply_and_erp_faq.docx](file:///C:/Codex/projects/HR/azat_supply_and_erp_faq.docx) на 17 кейсов (пароли, папка ВЭД, шаблон Ideal Basic, 1С).
   - В Битрикс24 поставлена [Задача #5244](https://b24-g4wfjq.bitrix24.ru/company/personal/user/1/tasks/task/view/5244/) для Азата со сроком до 31.10.2026 и прикреплением docx-файла (ID 119286).
7. **Кодификация «Золотых правил» снабжения КНР (Задачи #5442, #5066):**
   - Закреплены инварианты воронки 90–120 процедур, запрета закрытия по НМЦК, веерного опроса 3–5 фабрик, торга на 5–15%, 12ч каденса DeepSeek, запрета преждевременного сброса первого КП в чат, сведения 2–3 альтернатив в единую таблицу и правила «1 КП = 1 Карточка поставщика + Aiqicha PDF».
8. **Автоматизация и аудит регламентов:**
   - Разработан и протестирован боевой парсер [parse_aiqicha_supplier_report.py](file:///C:/Codex/projects/1c_odata/scripts/parse_aiqicha_supplier_report.py) (извлечение USCC, капитала, директоров, судебных рисков с автообогащением CRM).
   - Скриптом [audit_group14_compliance.py](file:///C:/Codex/projects/HR/scripts/audit_group14_compliance.py) проверено 50 задач Группы 14: выявлено 13 отклонений ([GROUP_14_AUDIT_REPORT.md](file:///C:/Codex/projects/HR/data_dumps/GROUP_14_AUDIT_REPORT.md)).
   - Мастер-реестр выложен на Рабочий стол: [БОЕВЫЕ_ДОКУМЕНТЫ_И_РЕЕСТР_HR_ПРОЕКТЫ_И_СОТРУДНИКИ.md](file:///C:/Users/Артем/Desktop/Основные%20правила%20ИИ/БОЕВЫЕ_ДОКУМЕНТЫ_И_РЕЕСТР_HR_ПРОЕКТЫ_И_СОТРУДНИКИ.md).

---

## 2. Измененные и новые файлы

- [docs/legal/DS_1_KS_Sozvezdie_Qi_Lin_v_red_Postavschika.docx](file:///C:/Codex/docs/legal/DS_1_KS_Sozvezdie_Qi_Lin_v_red_Postavschika.docx) — согласованная редакция ДС № 1 КС для АО «Концерн «Созвездие».
- [docs/legal/DS_1_KS_COMPARISON_NOTE.md](file:///C:/Codex/docs/legal/DS_1_KS_COMPARISON_NOTE.md) — сопоставительная таблица редакций и рисков.
- [scripts/generate_ds_docx.py](file:///C:/Codex/scripts/generate_ds_docx.py) — канонический генератор документа ДС.
- [codex_kb/20_domains/tenders/TENDER_SUPPLY_SLA_POLICY.md](file:///C:/Codex/codex_kb/20_domains/tenders/TENDER_SUPPLY_SLA_POLICY.md) — раздел 14 регламента ГОЗ-импорта и золотые правила снабжения.
- [projects/1c_odata/scripts/process_b24_inbound_leads.py](file:///C:/Codex/projects/1c_odata/scripts/process_b24_inbound_leads.py) — оптимизация порога скоринга посредников.
- [projects/lead_reactivation/app/services/onec_events_service.py](file:///C:/Codex/projects/lead_reactivation/app/services/onec_events_service.py) — сервис выгрузки событий из 1С:УНФ и обогащения досье `clients_intel`.
- [projects/lead_reactivation/scripts/rewrite_drafts_with_1c_history.py](file:///C:/Codex/projects/lead_reactivation/scripts/rewrite_drafts_with_1c_history.py) — боевой скрипт регенерации черновиков с цитированием `<blockquote>` и заголовками тредов.
- [projects/lead_reactivation/LEAD_REACTIVATION_POLICY.md](file:///C:/Codex/projects/lead_reactivation/LEAD_REACTIVATION_POLICY.md) — разделы 6 (интеграция переписки 1С) и 7 (Anti-Recidivism Log).
- [codex_kb/SCRIPTS_CATALOG.md](file:///C:/Codex/codex_kb/SCRIPTS_CATALOG.md) — регистрация скриптов `rewrite_drafts_with_1c_history.py`, `parse_aiqicha_supplier_report.py`, `audit_group14_compliance.py`.
- [codex_kb/00_control/INCIDENTS_LOG.md](file:///C:/Codex/codex_kb/00_control/INCIDENTS_LOG.md) — фиксация инцидента INC-2026-11-27-02 по Группе 14 и сырым КП КНР, INC-2026-11-30 по Битрикс24.
- [projects/HR/alexandra_unanswered_and_missing_faq.md](file:///C:/Codex/projects/HR/alexandra_unanswered_and_missing_faq.md) — вопросник тендерного отдела (19 кейсов).
- [projects/HR/azat_supply_and_erp_faq.md](file:///C:/Codex/projects/HR/azat_supply_and_erp_faq.md) | [.docx](file:///C:/Codex/projects/HR/azat_supply_and_erp_faq.docx) — вопросник снабжения и 1С:УНФ (17 кейсов).
- [projects/1c_odata/scripts/parse_aiqicha_supplier_report.py](file:///C:/Codex/projects/1c_odata/scripts/parse_aiqicha_supplier_report.py) — парсер отчетов Aiqicha/Tianyancha.
- [projects/HR/scripts/audit_group14_compliance.py](file:///C:/Codex/projects/HR/scripts/audit_group14_compliance.py) — скрипт аудита регламентов Группы 14.
- [projects/HR/БОЕВЫЕ_ДОКУМЕНТЫ_И_РЕЕСТР_HR_ПРОЕКТЫ_И_СОТРУДНИКИ.md](file:///C:/Codex/projects/HR/БОЕВЫЕ_ДОКУМЕНТЫ_И_РЕЕСТР_HR_ПРОЕКТЫ_И_СОТРУДНИКИ.md) — мастер-реестр HR и каналов связи (также выложен на Рабочий стол).

---

## 3. Критические ошибки и извлеченные уроки (Lessons Learned)

1. **Ковровое навязывание условий ГОЗ заказчиками:** Предприятия радиоэлектронного комплекса (Ростех / Созвездие) автоматически рассылают типовую «простыню» ДС по ГОЗ всем поставщикам без учета специфики ВЭД. Подписание таких соглашений без оговорок парализует трансграничные расчеты комплаенсом банка.
2. **Разрыв цепочки платежей в КНР:** ПСБ находится под санкциями SDN. Платежи из ПСБ в китайские банки не проходят. Единственный законный механизм исполнения гособоронзаказа — включение в договор оговорки о транзитном переводе через неподсанкционный банк РФ.
3. **Защита твердой цены:** При твердой цене запрещено соглашаться на формы калькуляций фактических затрат по ГОЗ, предназначенные для ориентировочных цен. Для импортных комплектующих единственным надлежащим подтверждением является комплект документов приобретения (ПП РФ № 1465).
4. **Слепота к переписке 1С:УНФ при реанимации лидов:** Конвейер искал переписку только во внешнем ящике IMAP, не проверяя `Document_Событие` в 1С. В результате теплым клиентам с богатой историей торга высылались шаблонные письма «холодного поиска». Перед присвоением `cold_lead` обязателен запрос `OnecEventsService`.
5. **Сетевая стабильность Hostland IMAP:** При массовой записи черновиков открытие множественных независимых SSL-сессий вызывает `TimeoutError`. Пакетная работа требует ретраев с backoff, переиспользования сессии и отказа от фонового сканирования папки `Sent`.
6. **Констрейнты DWH:** В PostgreSQL таблица `email_match_results` содержит жесткий констрейнт `CHECK (matched_level = ANY (ARRAY['contact', 'owner', 'none']))` и внешний ключ на `email_messages.message_id`, требующий явного вызова `db.flush()` перед вставкой связанных записей.
7. **Запрет преждевременного сброса сырого КП:** В российском B2B сброс клиенту первого попавшегося КП с последующим снижением цены задним числом сжигает доверие к компании. КП выдается только после веерного опроса 3–5 фабрик, торга и сведения 2–3 альтернатив в таблицу.
8. **Языковой барьер и гигиена задач Группы 14:** Китайские сотрудницы не воспринимают русский текст; задачи в Группе 14 обязаны иметь двуязычный заголовок RU/CN, четкий дедлайн и прикрепленное ТЗ в файлах задачи.

---

## 4. Открытые вопросы и следующие шаги

1. Направить согласованную редакцию Дополнительного соглашения № 1 КС и пояснительное письмо в адрес АО «Концерн «Созвездие» (Митину В.А.).
2. При поступлении аванса на спецсчет в ПСБ оперативно оформить распоряжение на перевод средств в Банк «Санкт-Петербург» / «Финам» для конвертации и оплаты китайскому партнеру.
3. Мониторинг отправки обновленных 11 черновиков из Roundcube IMAP (`sales@longwang.ru`) и фиксация первых ответов клиентов.
4. Контролировать статус поданных заявок тендерного отдела в стадии `C4:PREPAYMENT_INVOICE` по 48-часовому протокольному регламенту.
5. Проконтролировать сдачу Азатом двуязычного Google Docs по Задаче [#5244](https://b24-g4wfjq.bitrix24.ru/company/personal/user/1/tasks/task/view/5244/) до 31.10.2026.
6. Проконтролировать перенос 19 недостающих ответов Александрой в ее Google Docs FAQ (Задача [#1152](https://b24-g4wfjq.bitrix24.ru/company/personal/user/1/tasks/task/view/1152/)).
7. Встроить парсер `parse_aiqicha_supplier_report.py` в автоматический триггер обработки файлов CRM.

---

## 🚀 Промпт для быстрого старта нового чата (Скопируйте в новый чат)

```text
Продолжаем работу в контуре C:\Codex. Изучи свежую сводку .ai/SESSION_SUMMARY.md. Держи на контроле подписание ДС № 1 КС по АО «Концерн «Созвездие» (docs/legal/), мониторинг черновиков реанимации в sales@longwang.ru, исполнение Азатом задачи #5244 по FAQ снабжения КНР и соблюдение регламентов TENDER_SUPPLY_SLA_POLICY.md и AGENTS.md. Все изменения согласуй в режиме --dry-run.
```
