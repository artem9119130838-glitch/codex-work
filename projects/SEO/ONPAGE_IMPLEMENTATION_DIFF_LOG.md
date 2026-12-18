# Детальный лог On-Page изменений Спринта 1 в WordPress (WP REST API)

> **Дата генерации:** 2026-10-12 21:07:49  
> **Статус исполнения:** `Боевое внедрение (Live Applied)`  
> **Метод внедрения:** Автоматизированный через WP REST API (`/wp/v2/posts`, `/wp/v2/pages`, `/yoast/v1/bulk_editor/update_search`)  
> **Политика безопасности:** Нулевое вмешательство в PHP-файлы темы и верстку (`Design and Code Invariant`). Модифицирован строго текстовый контент и метаданные.  

---

## 1. Сводная таблица изменений

| № | ID | Тип сущности | URL страницы | Внесенное изменение | Статус внедрения |
|---|---|---|---|---|---|
| 1 | `1637` | Статья блога | [bayer-v-kitae-plyusy-i-minusy](https://longwang.ru/useful-articles/bayer-v-kitae-plyusy-i-minusy/) | Вставка B2B Callout-блока со ссылкой на `/supplies-services-china/proverka-postavshhika-v-kitae/` | `APPLIED_SUCCESS` |
| 2 | `1652` | Статья блога | [cargo-dostavka-iz-kitaya-v-rossiyu](https://longwang.ru/useful-articles/cargo-dostavka-iz-kitaya-v-rossiyu/) | Вставка B2B Callout-блока со ссылкой на `/supplies-services-china/belaya-dostavka-iz-kitaya/` | `APPLIED_SUCCESS` |
| 3 | `3967` | Статья блога | [biznes-s-kitaem-s-nulya-chto-nuzhno-znat-nachinayushhemu-predprinimatelyu](https://longwang.ru/useful-articles/biznes-s-kitaem-s-nulya-chto-nuzhno-znat-nachinayushhemu-predprinimatelyu/) | Вставка B2B Callout-блока со ссылкой на `/supplies-services-china/equipment-from-china/` | `APPLIED_SUCCESS` |
| 4 | `1559` | Статья блога | [kupit-elektroniku-nesmotrya-na-sankczii](https://longwang.ru/useful-articles/kupit-elektroniku-nesmotrya-na-sankczii/) | Вставка B2B Callout-блока со ссылкой на `/supplies-services-china/parallelnyj-import-is-kitaya/` | `APPLIED_SUCCESS` |
| 5 | `1351` | Коммерческий хаб | [equipment-from-china](https://longwang.ru/supplies-services-china/equipment-from-china/) | Обновление WP Title, Yoast SEO Title, Meta Description | `APPLIED_SUCCESS` |
| 6 | `1083` | Коммерческий хаб | [proverka-postavshhika-v-kitae](https://longwang.ru/supplies-services-china/proverka-postavshhika-v-kitae/) | Обновление WP Title, Yoast SEO Title, Meta Description | `APPLIED_SUCCESS` |

---

## 2. Детальный дифференциал: Статьи блога (Callout-блоки)

### 2.1637. Байер в Китае - плюсы и минусы (ID: 1637)
* **URL:** `https://longwang.ru/useful-articles/bayer-v-kitae-plyusy-i-minusy/`
* **Slug:** `bayer-v-kitae-plyusy-i-minusy`
* **Место врезки в тексте:** После вводной части (абзац 2), перед вводным изображением статьи
* **Целевой хаб лидогенерации:** `/supplies-services-china/proverka-postavshhika-v-kitae/`
* **Статус:** `APPLIED_SUCCESS`

#### Было (Фрагмент текста до вставки):
```html
ют собой байеры для российского бизнеса. Ведь закупать товар в Китае, а затем продавать в РФ – это один из самых выгодных путей бизнеса в продажах. 

<img src="/wp-content/uploads/2024/02/bayer-in-china.webp" alt="Байер в Китае" title="Байер в Китае: плюсы и минусы">

<h2>Что такое байер простыми словами</h
```

#### Стало (Фрагмент текста после внедрения блока):
```html
ют собой байеры для российского бизнеса. Ведь закупать товар в Китае, а затем продавать в РФ – это один из самых выгодных путей бизнеса в продажах. 



<!-- [START B2B CALLOUT] -->
<div class="b2b-callout" style="background:#f8fafc; border-left:4px solid #dc2626; padding:18px 22px; margin:28px 0; border-radius:6px; box-shadow: 0 1px 3px rgba(0,0,0,0.05);">
  <h4 style="margin:0 0 8px 0; color:#0f172a; font-size:17px; font-weight:700;">⚠️ Риски работы через частных байеров для B2B-компаний</h4>
  <p style="margin:0 0 12px 0; color:#475569; font-size:14px; line-height:1.6;">
    Перевод денег физлицам в Китае и закупка без прямого контракта создают угрозу блокировки счетов по 115-ФЗ и отсутствия юридических гарантий при поставке брака. Для закупки производственных партий и оборудования необходим официальный выездной аудит фабрики со сюрвейерским отчетом.
  </p>
  <a href="/supplies-services-china/proverka-postavshhika-v-kitae/" style="display:inline-block; background:#dc2626; color:#ffffff; padding:10px 20px; border-radius:4px; text-decoration:none; font-weight:600; font-size:14px;">
    Заказать аудит завода в Китае с выездом за 48 часов →
  </a>
</div>
<!-- [END B2B CALLOUT] -->

<img src="/wp-content/uploads/2024/02/bayer-in-china.webp" alt="Байер в Китае" title="Байер в Китае: плюсы и минусы">

<h2>Что такое байер простыми словами</h
```

---

### 2.1652. Карго из Китая в 2026 году: как работает схема, сроки и реальные риски (ID: 1652)
* **URL:** `https://longwang.ru/useful-articles/cargo-dostavka-iz-kitaya-v-rossiyu/`
* **Slug:** `cargo-dostavka-iz-kitaya-v-rossiyu`
* **Место врезки в тексте:** После вводной части (3-й абзац), перед заголовком H2 «Что такое карго доставка из Китая на самом деле»
* **Целевой хаб лидогенерации:** `/supplies-services-china/belaya-dostavka-iz-kitaya/`
* **Статус:** `APPLIED_SUCCESS`

#### Было (Фрагмент текста до вставки):
```html
ограничениями, выросшими сроками и новыми рисками. Разбираем, как оно работает на самом деле, сколько реально стоит и когда лучше не рисковать.</p>

<h2>Что такое карго доставка из Китая на самом деле</h2>

<p>Карго — это сборные грузы, которые везут не по прямому договору с перевозчиком, а через посредн
```

#### Стало (Фрагмент текста после внедрения блока):
```html
ограничениями, выросшими сроками и новыми рисками. Разбираем, как оно работает на самом деле, сколько реально стоит и когда лучше не рисковать.</p>



<!-- [START B2B CALLOUT] -->
<div class="b2b-callout" style="background:#f8fafc; border-left:4px solid #16a34a; padding:18px 22px; margin:28px 0; border-radius:6px; box-shadow: 0 1px 3px rgba(0,0,0,0.05);">
  <h4 style="margin:0 0 8px 0; color:#0f172a; font-size:17px; font-weight:700;">📦 Белая доставка под контракт ВЭД вместо «серого» карго</h4>
  <p style="margin:0 0 12px 0; color:#475569; font-size:14px; line-height:1.6;">
    С 2026 года налоговый контроль цепочек поставок исключает возможность безопасной реализации товаров без ГТД и закрывающих документов с НДС. Long Wang организует прямую белую логистику оборудования и сборных грузов с официальной таможенной очисткой.
  </p>
  <a href="/supplies-services-china/belaya-dostavka-iz-kitaya/" style="display:inline-block; background:#16a34a; color:#ffffff; padding:10px 20px; border-radius:4px; text-decoration:none; font-weight:600; font-size:14px;">
    Рассчитать белую доставку с ГТД и закрывающими документами →
  </a>
</div>
<!-- [END B2B CALLOUT] -->

<h2>Что такое карго доставка из Китая на самом деле</h2>

<p>Карго — это сборные грузы, которые везут не по прямому договору с перевозчиком, а через посредн
```

---

### 2.3967. Бизнес с Китаем с нуля: что нужно знать начинающему предпринимателю в 2026 году (ID: 3967)
* **URL:** `https://longwang.ru/useful-articles/biznes-s-kitaem-s-nulya-chto-nuzhno-znat-nachinayushhemu-predprinimatelyu/`
* **Slug:** `biznes-s-kitaem-s-nulya-chto-nuzhno-znat-nachinayushhemu-predprinimatelyu`
* **Место врезки в тексте:** После вступительной части (абзац 2), перед первым разделом H2 «Почему именно Китай: цифры 2026 года»
* **Целевой хаб лидогенерации:** `/supplies-services-china/equipment-from-china/`
* **Статус:** `APPLIED_SUCCESS`

#### Было (Фрагмент текста до вставки):
```html
оими законами, рисками и правилами. Разбираем на конкретных примерах, как новичку зайти в эту тему и не потерять деньги на первом же контейнере.</p>

<h2>Почему именно Китай: цифры 2026 года</h2>
<p>Китай остаётся мировым лидером по производству. ВВП страны в 2025 году превысил $19 трлн, рост —
```

#### Стало (Фрагмент текста после внедрения блока):
```html
оими законами, рисками и правилами. Разбираем на конкретных примерах, как новичку зайти в эту тему и не потерять деньги на первом же контейнере.</p>



<!-- [START B2B CALLOUT] -->
<div class="b2b-callout" style="background:#f8fafc; border-left:4px solid #2563eb; padding:18px 22px; margin:28px 0; border-radius:6px; box-shadow: 0 1px 3px rgba(0,0,0,0.05);">
  <h4 style="margin:0 0 8px 0; color:#0f172a; font-size:17px; font-weight:700;">🏭 Подбор и поставка производственного оборудования под ключ</h4>
  <p style="margin:0 0 12px 0; color:#475569; font-size:14px; line-height:1.6;">
    Запуск производства требует точного согласования ТЗ, проверки реальных мощностей завода в КНР и гарантий пусконаладки. Мы берем на себя прямые переговоры, оплату в юанях, таможню и доставку оборудования до вашего цеха.
  </p>
  <a href="/supplies-services-china/equipment-from-china/" style="display:inline-block; background:#2563eb; color:#ffffff; padding:10px 20px; border-radius:4px; text-decoration:none; font-weight:600; font-size:14px;">
    Каталог решений и условия поставки оборудования →
  </a>
</div>
<!-- [END B2B CALLOUT] -->

<h2>Почему именно Китай: цифры 2026 года</h2>
<p>Китай остаётся мировым лидером по производству. ВВП страны в 2025 году превысил $19 трлн, рост —
```

---

### 2.1559. Как купить электронику в Китае в 2026: новые правила и пути решения (ID: 1559)
* **URL:** `https://longwang.ru/useful-articles/kupit-elektroniku-nesmotrya-na-sankczii/`
* **Slug:** `kupit-elektroniku-nesmotrya-na-sankczii`
* **Место врезки в тексте:** После вводной части и цитаты-предупреждения, перед разделом H2 «Что изменилось и изменится в 2026 году для импорта электроники»
* **Целевой хаб лидогенерации:** `/supplies-services-china/parallelnyj-import-is-kitaya/`
* **Статус:** `APPLIED_SUCCESS`

#### Было (Фрагмент текста до вставки):
```html
года — к лету 2026 вы либо потеряете груз, либо столкнётесь с блокировкой на маркетплейсе. Рынок изменился жёстко и бесповоротно.</p>
</blockquote>

<h2>Что изменилось и изменится в 2026 году для импорта электроники</h2>

<p>Чтобы понимать, как строить работу, нужно разобраться с новыми правилами. Их много, и они бьют
```

#### Стало (Фрагмент текста после внедрения блока):
```html
года — к лету 2026 вы либо потеряете груз, либо столкнётесь с блокировкой на маркетплейсе. Рынок изменился жёстко и бесповоротно.</p>
</blockquote>



<!-- [START B2B CALLOUT] -->
<div class="b2b-callout" style="background:#f8fafc; border-left:4px solid #0284c7; padding:18px 22px; margin:28px 0; border-radius:6px; box-shadow: 0 1px 3px rgba(0,0,0,0.05);">
  <h4 style="margin:0 0 8px 0; color:#0f172a; font-size:17px; font-weight:700;">🛡️ Белый параллельный импорт электроники и компонентов (ПП РФ № 506)</h4>
  <p style="margin:0 0 12px 0; color:#475569; font-size:14px; line-height:1.6;">
    Поставляем оригинальные микроконтроллеры, серверное оборудование и компоненты через торговые хабы в КНР с соблюдением требований законодательства РФ, нотификациями ФСБ и декларациями соответствия.
  </p>
  <a href="/supplies-services-china/parallelnyj-import-is-kitaya/" style="display:inline-block; background:#0284c7; color:#ffffff; padding:10px 20px; border-radius:4px; text-decoration:none; font-weight:600; font-size:14px;">
    Условия параллельного импорта для юридических лиц →
  </a>
</div>
<!-- [END B2B CALLOUT] -->

<h2>Что изменилось и изменится в 2026 году для импорта электроники</h2>

<p>Чтобы понимать, как строить работу, нужно разобраться с новыми правилами. Их много, и они бьют
```

---

## 3. Детальный дифференциал: Коммерческие хабы (Title & Metadata)

### 3.1351. Хаб услуг (ID: 1351)
* **URL:** `https://longwang.ru/supplies-services-china/equipment-from-china/`
* **Slug:** `equipment-from-china`

#### Заголовок страницы WordPress (WP Title):
* **Было:** `Оборудование из Китая`
* **Стало:** `Поставка промышленного оборудования и производственных линий из Китая`

#### Поисковый заголовок (Yoast SEO Title):
* **Было:** `Оборудование из Китая — поставка оборудования для бизнеса`
* **Стало:** `Промышленное оборудование из Китая под ключ — подбор, доставка и ВЭД | Long Wang`

#### Мета-описание (Yoast Meta Description):
* **Было:** `Поставка оборудования из Китая: выбор производителя, проработка ТЗ, переговоры, подготовка контракта, оплата, доставка, таможенное оформление`
* **Стало:** `Прямые поставки станков, производственных линий и термооборудования из Китая для юридических лиц. Проверка завода, контракт ВЭД, оплата в юанях, белая таможня и шеф-монтаж под ключ.`

#### Особое примечание по видимому H1:
> [!IMPORTANT]
> **Статус H1:** Видимый заголовок H1 вшит напрямую в PHP-шаблон темы (template-equipment.php). Код шаблона и верстка оставлены неизменными в соответствии с регламентом сохранения дизайна сайта.

---

### 3.1083. Хаб услуг (ID: 1083)
* **URL:** `https://longwang.ru/supplies-services-china/proverka-postavshhika-v-kitae/`
* **Slug:** `proverka-postavshhika-v-kitae`

#### Заголовок страницы WordPress (WP Title):
* **Было:** `Проверка поставщика в Китае`
* **Стало:** `Комплексный аудит фабрик и проверка надежности поставщиков в КНР`

#### Поисковый заголовок (Yoast SEO Title):
* **Было:** `[Автоматический fallback %%title%% %%sep%% %%sitename%%]`
* **Стало:** `Проверка поставщика и аудит фабрик в Китае с выездом инспектора за 48 часов | Long Wang`

#### Мета-описание (Yoast Meta Description):
* **Было:** `Проверка производителя в Китае до закупки. Аудит поставщика, инспекция фабрики и расчетов - гарантия Вашей безопасности – Long Wang.`
* **Стало:** `Профессиональный аудит китайских производителей: юридическая чистота, выезд инспектора на производство, аудит оборудования и финансовой устойчивости. Официальный отчет с фото и видео за 48 часов.`

#### Особое примечание по видимому H1:
> [!IMPORTANT]
> **Статус H1:** Видимый заголовок H1 вшит напрямую в PHP-шаблон темы (template-check.php). Код шаблона и верстка оставлены неизменными в соответствии с регламентом сохранения дизайна сайта.

---

<!-- SPRINT_2_SECTION_START -->

---

# Спринт 2 On-Page оптимизации и перелинковки в WordPress (WP REST API)

> **Дата генерации:** 2026-10-12 22:11:31  
> **Статус исполнения:** `Боевое внедрение (Live Applied)`  
> **Метод внедрения:** Автоматизированный через WP REST API (`/wp/v2/posts`, `/wp/v2/projects`)  
> **Политика безопасности:** Нулевое вмешательство в PHP-файлы темы и верстку (`Design and Code Invariant`). Модифицирован строго текстовый контент записей.  

---

## 4. Сводная таблица изменений Спринта 2

| № | ID | Тип | URL страницы | Категория оптимизации | Описание изменения | Статус внедрения |
|---|---|---|---|---|---|---|
| 1 | `1578` | posts | [import-v-kitaj](https://longwang.ru/international/import-v-kitaj/) | 301 Redirect Liquidation | Замена 301-ссылки кейса консолидации на прямой каноничный URL кейса Ozon (/projects/ozon-supply-china/) | `APPLIED_SUCCESS` |
| 2 | `1576` | posts | [exhibitions-in-china](https://longwang.ru/useful-articles/exhibitions-in-china/) | 301 Redirect Liquidation | Замена 301-ссылки кейса консолидации на прямой каноничный URL кейса Ozon (/projects/ozon-supply-china/) | `APPLIED_SUCCESS` |
| 3 | `9826` | projects | [manufacturer-search-audit-china](https://longwang.ru/projects/manufacturer-search-audit-china/) | 301 Redirect Liquidation | Ликвидация 301-редиректа ссылки кейса кухонной техники на каноничный URL (/projects/kitchen-appliances-white-ved/) | `APPLIED_SUCCESS` |
| 4 | `7465` | posts | [worlds-brend-equipment](https://longwang.ru/useful-articles/worlds-brend-equipment/) | Equipment Hub Semantic Link | Внедрение коммерческого анкора 'поставка промышленного оборудования из Китая под ключ' со ссылкой на хаб оборудования | `APPLIED_SUCCESS` |
| 5 | `7465` | posts | [worlds-brend-equipment](https://longwang.ru/useful-articles/worlds-brend-equipment/) | Supplier Check Hub Isolation Fix | Внедрение контекстной ссылки на хаб проверки поставщиков с анкором 'инспекция и аудит оборудования на заводе в КНР' | `APPLIED_SUCCESS` |
| 6 | `1647` | posts | [pryamye-postavki-iz-kitaya](https://longwang.ru/useful-articles/pryamye-postavki-iz-kitaya/) | Equipment Hub Semantic Link | Внедрение контекстной ссылки на хаб оборудования с анкором 'поставки оборудования из Китая для бизнеса' | `APPLIED_SUCCESS` |
| 7 | `1689` | posts | [purchases-without-intermediaries](https://longwang.ru/useful-articles/purchases-without-intermediaries/) | Supplier Check Hub Isolation Fix | Внедрение контекстной ссылки на хаб проверки поставщиков с анкором 'выездная проверка поставщика в Китае' | `APPLIED_SUCCESS` |
| 8 | `3535` | posts | [dokumentalnoe-oformlenie-importa-cherez-agenta](https://longwang.ru/useful-articles/dokumentalnoe-oformlenie-importa-cherez-agenta/) | Supplier Check Hub Isolation Fix | Внедрение контекстной ссылки на хаб проверки поставщиков с анкором 'проверка надежности китайского поставщика' | `APPLIED_SUCCESS` |

---

## 5. Детальный дифференциал Спринта 2: Было / Стало

### 5.1. [POSTS ID 1578] Импорт и экспорт Китая в отношении России впервые упал на 10,4%
* **URL:** `https://longwang.ru/international/import-v-kitaj/`
* **Slug:** `import-v-kitaj`
* **Категория:** `301 Redirect Liquidation`
* **Суть правки:** Замена 301-ссылки кейса консолидации на прямой каноничный URL кейса Ozon (/projects/ozon-supply-china/)
* **Статус:** `APPLIED_SUCCESS`

#### Было (Фрагмент контента до изменения):
```html
<li><strong>Сборная поставка для Wildberries и Ozon</strong> — как объединить 7 поставщиков за месяц. <a href="/projects/consolidation-7-suppliers/" title="консолидация поставок для маркетплейсов">Подробнее</a>.</li>
```

#### Стало (Фрагмент контента после внедрения):
```html
<li><strong>Сборная поставка для Wildberries и Ozon</strong> — как объединить 7 поставщиков за месяц. <a href="/projects/ozon-supply-china/" title="консолидация поставок для маркетплейсов">Подробнее</a>.</li>
```

---

### 5.2. [POSTS ID 1576] Выставки в Китае 2026: как бизнесу найти поставщиков и технологии
* **URL:** `https://longwang.ru/useful-articles/exhibitions-in-china/`
* **Slug:** `exhibitions-in-china`
* **Категория:** `301 Redirect Liquidation`
* **Суть правки:** Замена 301-ссылки кейса консолидации на прямой каноничный URL кейса Ozon (/projects/ozon-supply-china/)
* **Статус:** `APPLIED_SUCCESS`

#### Было (Фрагмент контента до изменения):
```html
<li><strong>Сборная поставка для Wildberries и Ozon</strong> — как объединить 7 поставщиков за месяц. <a href="/projects/consolidation-7-suppliers/" title="консолидация поставок для маркетплейсов">Подробнее</a>.</li>
```

#### Стало (Фрагмент контента после внедрения):
```html
<li><strong>Сборная поставка для Wildberries и Ozon</strong> — как объединить 7 поставщиков за месяц. <a href="/projects/ozon-supply-china/" title="консолидация поставок для маркетплейсов">Подробнее</a>.</li>
```

---

### 5.3. [PROJECTS ID 9826] Замена «фабрики-перекупщика» на прямого производителя в Китае: кейс аудита и снижения себестоимости на 22%
* **URL:** `https://longwang.ru/projects/manufacturer-search-audit-china/`
* **Slug:** `manufacturer-search-audit-china`
* **Категория:** `301 Redirect Liquidation`
* **Суть правки:** Ликвидация 301-редиректа ссылки кейса кухонной техники на каноничный URL (/projects/kitchen-appliances-white-ved/)
* **Статус:** `APPLIED_SUCCESS`

#### Было (Фрагмент контента до изменения):
```html
<a href="/kitchen-appliances-white-ved" title="Легализация импорта кухонной техники из Китая">Перевод импорта бытовой техники с карго на белый ВЭД и маркировка Честный Знак</a>
```

#### Стало (Фрагмент контента после внедрения):
```html
<a href="/projects/kitchen-appliances-white-ved/" title="Легализация импорта кухонной техники из Китая">Перевод импорта бытовой техники с карго на белый ВЭД и маркировка Честный Знак</a>
```

---

### 5.4. [POSTS ID 7465] Как не купить подделку или б/у санкционное оборудование в Китае через посредника
* **URL:** `https://longwang.ru/useful-articles/worlds-brend-equipment/`
* **Slug:** `worlds-brend-equipment`
* **Категория:** `Equipment Hub Semantic Link`
* **Суть правки:** Внедрение коммерческого анкора 'поставка промышленного оборудования из Китая под ключ' со ссылкой на хаб оборудования
* **Статус:** `APPLIED_SUCCESS`

#### Было (Фрагмент контента до изменения):
```html
<p>Теперь давайте разберем еще несколько распространенных примеров из-за которых наши клиенты в прошлом сталкивались с проблемами при <a title="Оборудование из Китая" href="/supplies-services-china/equipment-from-china/">импорте оборудования</a> санкционных брендов у посредников в Китае или через Китай. В том числе и у русских, якобы "дистрибьютеров"</p>
```

#### Стало (Фрагмент контента после внедрения):
```html
<p>Теперь давайте разберем еще несколько распространенных примеров из-за которых наши клиенты в прошлом сталкивались с проблемами, когда ими организовывалась <a title="Поставка промышленного оборудования из Китая под ключ" href="/supplies-services-china/equipment-from-china/">поставка промышленного оборудования из Китая под ключ</a> или закупка станков санкционных брендов у посредников в Китае или через третьи страны. В том числе и у русских, якобы "дистрибьютеров"</p>
```

---

### 5.5. [POSTS ID 7465] Как не купить подделку или б/у санкционное оборудование в Китае через посредника
* **URL:** `https://longwang.ru/useful-articles/worlds-brend-equipment/`
* **Slug:** `worlds-brend-equipment`
* **Категория:** `Supplier Check Hub Isolation Fix`
* **Суть правки:** Внедрение контекстной ссылки на хаб проверки поставщиков с анкором 'инспекция и аудит оборудования на заводе в КНР'
* **Статус:** `APPLIED_SUCCESS`

#### Было (Фрагмент контента до изменения):
```html
<p>В итоге, после того как с ним связался наш китайский юрист и начал обсуждать контракт на покупку, в котором были пункты о новизне и оригинальности товара, продавец отказался подписывать контракт и признался, что это восстановленный им же самим контроллер, который он очень хотел продать. На самом деле контроллер оказался вполне рабочим и оригинальным, но это просто показывает, что продавец хорошо умел ремонтировать электронику, но это не помогло бы нашему клиенту избежать рекламаций при поставке этого контроллера своему конечному клиенту по гос. контракту.</p>
```

#### Стало (Фрагмент контента после внедрения):
```html
<p>В итоге, после того как с ним связался наш китайский юрист и начал обсуждать контракт на покупку, в котором были пункты о новизне и оригинальности товара, продавец отказался подписывать контракт и признался, что это восстановленный им же самим контроллер, который он очень хотел продать. На самом деле контроллер оказался вполне рабочим и оригинальным, но это просто показывает, что продавец хорошо умел ремонтировать электронику, но это не помогло бы нашему клиенту избежать рекламаций при поставке этого контроллера своему конечному клиенту по гос. контракту. Чтобы полностью исключить подобные риски при покупке дорогостоящих агрегатов, перед оплатой необходима профессиональная <a title="Инспекция и аудит оборудования на заводе в КНР" href="/supplies-services-china/proverka-postavshhika-v-kitae/">инспекция и аудит оборудования на заводе в КНР</a> с выездом технического эксперта непосредственно на производственную площадку.</p>
```

---

### 5.6. [POSTS ID 1647] ПРЯМЫЕ ПОСТАВКИ ИЗ КИТАЯ
* **URL:** `https://longwang.ru/useful-articles/pryamye-postavki-iz-kitaya/`
* **Slug:** `pryamye-postavki-iz-kitaya`
* **Категория:** `Equipment Hub Semantic Link`
* **Суть правки:** Внедрение контекстной ссылки на хаб оборудования с анкором 'поставки оборудования из Китая для бизнеса'
* **Статус:** `APPLIED_SUCCESS`

#### Было (Фрагмент контента до изменения):
```html
<p>Как вы видите, прямые поставки из Китая — это отличный способ развить свой бизнес и увеличить свою прибыль. Но как начать? Где найти надежных партнеров? Как избежать подводных камней? На эти и другие вопросы вам поможет ответить наша команда. Мы специализируемся на организации прямых поставок из Китая для наших клиентов. Мы помогаем вам выбрать изделия и производителей, проводим проверку качества и сертификацию, оформляем все необходимые документы и таможенные процедуры, обеспечиваем безопасную и быструю доставку. Мы работаем с вами на всех этапах процесса, от первого контакта до получения груза. Мы гарантируем вам высокий уровень сервиса и полную поддержку.</p>
```

#### Стало (Фрагмент контента после внедрения):
```html
<p>Как вы видите, прямые поставки из Китая — это отличный способ развить свой бизнес и увеличить свою прибыль. Но как начать? Где найти надежных партнеров? Как избежать подводных камней? На эти и другие вопросы вам поможет ответить наша команда. Мы специализируемся на комплексных проектах для юридических лиц: организуем прямые <a title="Поставки оборудования из Китая для бизнеса" href="/supplies-services-china/equipment-from-china/">поставки оборудования из Китая для бизнеса</a>, производственных линий и компонентов, помогаем выбрать надежных производителей, проводим проверку качества и сертификацию, оформляем белую таможню и обеспечиваем безопасную доставку под ключ. Мы работаем с вами на всех этапах процесса, от первого контакта до получения груза. Мы гарантируем вам высокий уровень сервиса и полную поддержку.</p>
```

---

### 5.7. [POSTS ID 1689] Как закупать товары оптом в Китае без посредников: советы и риски
* **URL:** `https://longwang.ru/useful-articles/purchases-without-intermediaries/`
* **Slug:** `purchases-without-intermediaries`
* **Категория:** `Supplier Check Hub Isolation Fix`
* **Суть правки:** Внедрение контекстной ссылки на хаб проверки поставщиков с анкором 'выездная проверка поставщика в Китае'
* **Статус:** `APPLIED_SUCCESS`

#### Было (Фрагмент контента до изменения):
```html
<li>Проверяйте поставщиков. Используйте услуги проверенных платформ и организаций для проверки репутации производителей.</li>
```

#### Стало (Фрагмент контента после внедрения):
```html
<li>Проверяйте поставщиков. До перевода аванса необходима комплексная <a title="Выездная проверка поставщика в Китае" href="/supplies-services-china/proverka-postavshhika-v-kitae/">выездная проверка поставщика в Китае</a> с аудитом производственных цехов, оценкой оборудования и юридическим скорингом регистрационных документов.</li>
```

---

### 5.8. [POSTS ID 3535] Документальное оформление импорта через агента: какие документы получает импортёр
* **URL:** `https://longwang.ru/useful-articles/dokumentalnoe-oformlenie-importa-cherez-agenta/`
* **Slug:** `dokumentalnoe-oformlenie-importa-cherez-agenta`
* **Категория:** `Supplier Check Hub Isolation Fix`
* **Суть правки:** Внедрение контекстной ссылки на хаб проверки поставщиков с анкором 'проверка надежности китайского поставщика'
* **Статус:** `APPLIED_SUCCESS`

#### Было (Фрагмент контента до изменения):
```html
<p>Чтобы избежать проблем с документами, ещё на старте стоит уточнить несколько ключевых моментов:</p>
<ul>
<li>кто именно заключает контракт с китайским поставщиком — вы напрямую или агент от своего имени;</li>
```

#### Стало (Фрагмент контента после внедрения):
```html
<p>Чтобы избежать проблем с документами, ещё на старте стоит уточнить несколько ключевых моментов:</p>
<ul>
<li>проведена ли предварительная <a title="Проверка надежности китайского поставщика" href="/supplies-services-china/proverka-postavshhika-v-kitae/">проверка надежности китайского поставщика</a> (юридический статус фабрики, отсутствие судебных исков и лицензия на экспорт);</li>
<li>кто именно заключает контракт с китайским поставщиком — вы напрямую или агент от своего имени;</li>
```

---

## 6. Сводный список URL для отправки в Яндекс Вебмастер и Google Search Console

Данные страницы получили обновленную внутреннюю перелинковку или ликвидировали внутренние редиректы. Рекомендуется отправить их на принудительную переиндексацию (переобход страниц в Вебмастере и URL Inspection в GSC):

| № | URL страницы для переиндексации | Роль в структуре сайта |
|---|---|---|
| 1 | `https://longwang.ru/international/import-v-kitaj/` | Статья блога (внедрены новые контекстные анкоры) |
| 2 | `https://longwang.ru/useful-articles/exhibitions-in-china/` | Статья блога (внедрены новые контекстные анкоры) |
| 3 | `https://longwang.ru/projects/manufacturer-search-audit-china/` | Страница кейса (исправлена исходящая ссылка) |
| 4 | `https://longwang.ru/useful-articles/worlds-brend-equipment/` | Статья блога (внедрены новые контекстные анкоры) |
| 5 | `https://longwang.ru/useful-articles/pryamye-postavki-iz-kitaya/` | Статья блога (внедрены новые контекстные анкоры) |
| 6 | `https://longwang.ru/useful-articles/purchases-without-intermediaries/` | Статья блога (внедрены новые контекстные анкоры) |
| 7 | `https://longwang.ru/useful-articles/dokumentalnoe-oformlenie-importa-cherez-agenta/` | Статья блога (внедрены новые контекстные анкоры) |
| 8 | `https://longwang.ru/supplies-services-china/equipment-from-china/` | Целевой коммерческий Хаб оборудования (прием входящего ссылочного веса) |
| 9 | `https://longwang.ru/supplies-services-china/proverka-postavshhika-v-kitae/` | Целевой коммерческий Хаб проверки поставщиков (прием входящего ссылочного веса) |
| 10 | `https://longwang.ru/projects/ozon-supply-china/` | Каноничный кейс 200 OK (замена устаревшего 301-редиректа) |
| 11 | `https://longwang.ru/projects/kitchen-appliances-white-ved/` | Каноничный кейс 200 OK (замена устаревшего 301-редиректа) |
| 12 | `https://longwang.ru/useful-articles/aviadostavka-gruzov-iz-kitaya/` | Каноничная статья 200 OK по авиадоставке |


---

## 3. Спринт 2: Ликвидация каннибализации и B2B перелинковка (24.11.2026)

| № | ID | Тип сущности | URL страницы | Внесенное изменение | Статус внедрения |
|---|---|---|---|---|---|
| 7 | `8707` | Статья блога | [kak-kupit-oborudovanie-kitay](https://longwang.ru/useful-articles/kak-kupit-oborudovanie-kitay/) | Врезка B2B Callout-виджета калькулятора, анкорная перелинковка на `/equipment-from-china/` и `#calculator` | `APPLIED_SUCCESS` |
| 8 | `7704` | Статья блога | [aviadostavka-gruzov-iz-kitaya](https://longwang.ru/useful-articles/aviadostavka-gruzov-iz-kitaya/) | Врезка B2B Callout-виджета, исправление H2 'Структура тарифов...', прямая ссылка на `/aviadostavka-iz-kitaya/` | `APPLIED_SUCCESS` |
| 9 | `4772` | Статья блога | [payment-methods-china](https://longwang.ru/useful-articles/payment-methods-china/) | Врезка B2B Callout-виджета, анкоры 'перевести деньги в Китай поставщику' на `/platezhi-v-kitai/` | `APPLIED_SUCCESS` |


---

## 4. Спринт 3 (Топ-4 статьи): B2B Callout, каннибализация и НДС 22% (17.12.2026)

| № | ID | Тип сущности | URL страницы | Внесенное изменение | Статус внедрения |
|---|---|---|---|---|---|
| 10 | `1655` | Статья блога | [torgovye-ploshadki-kitaya](https://longwang.ru/useful-articles/torgovye-ploshadki-kitaya/) | Врезка B2B Callout-виджета со ссылкой на `/poisk-i-podbor-postavshika/` | `APPLIED_SUCCESS` |
| 11 | `1722` | Статья блога | [rasschitat-dostavku-iz-kitaya](https://longwang.ru/useful-articles/rasschitat-dostavku-iz-kitaya/) | Врезка B2B Callout-виджета на `/dostavka-is-kitaya/` и `#calculator`, актуализация НДС `20% -> 22%`, исправление расчёта примера | `APPLIED_SUCCESS` |
| 12 | `2504` | Статья блога | [belaya-dostavka-iz-kitaya](https://longwang.ru/useful-articles/belaya-dostavka-iz-kitaya/) | Врезка B2B Callout-виджета на `/belaya-dostavka-iz-kitaya/`, анкор `белая доставка из Китая под ключ` (снятие каннибализации с хабом), НДС `20% -> 22%` | `APPLIED_SUCCESS` |
| 13 | `1585` | Статья блога | [vat-refund-china](https://longwang.ru/useful-articles/vat-refund-china/) | Врезка B2B Callout-виджета со ссылкой на `/autsorsing-ved/` | `APPLIED_SUCCESS` |
