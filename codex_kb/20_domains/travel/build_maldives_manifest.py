"""Generate Maldives 2026 travel manifest (.docx) and Google My Maps (.kml)."""

from pathlib import Path
from urllib.parse import quote_plus
import xml.etree.ElementTree as ET

from docx import Document
from docx.shared import Pt, Inches, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import qn, nsdecls


OUT_DIR = Path(r"C:\Users\Артем\Desktop\Мальдивы")
DOCX_PATH = OUT_DIR / "План_Мальдивы_2026_Фулиду_Дигура_Мале.docx"
KML_PATH = OUT_DIR / "maldives_points_2026.kml"


def maps_url(query: str) -> str:
    return f"https://www.google.com/maps/search/?api=1&query={quote_plus(query)}"


def booking_url(hotel_query: str) -> str:
    return f"https://www.booking.com/searchresults.html?ss={quote_plus(hotel_query)}"


def add_hyperlink(paragraph, url: str, text: str, color_hex: str = "1155CC", underline: bool = True):
    part = paragraph.part
    r_id = part.relate_to(
        url,
        "http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink",
        is_external=True,
    )
    hyperlink = OxmlElement("w:hyperlink")
    hyperlink.set(qn("r:id"), r_id)

    new_run = OxmlElement("w:r")
    r_pr = OxmlElement("w:rPr")

    c = OxmlElement("w:color")
    c.set(qn("w:val"), color_hex)
    r_pr.append(c)

    if underline:
        u = OxmlElement("w:u")
        u.set(qn("w:val"), "single")
        r_pr.append(u)

    r_fonts = OxmlElement("w:rFonts")
    r_fonts.set(qn("w:ascii"), "Calibri")
    r_fonts.set(qn("w:hAnsi"), "Calibri")
    r_pr.append(r_fonts)

    sz = OxmlElement("w:sz")
    sz.set(qn("w:val"), "21")
    r_pr.append(sz)

    new_run.append(r_pr)
    t = OxmlElement("w:t")
    t.text = text
    new_run.append(t)
    hyperlink.append(new_run)
    paragraph._p.append(hyperlink)
    return hyperlink


def style_table_header(row, bg_hex: str = "0B5369"):
    for cell in row.cells:
        shading = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{bg_hex}"/>')
        cell._tc.get_or_add_tcPr().append(shading)
        for p in cell.paragraphs:
            for r in p.runs:
                r.font.bold = True
                r.font.color.rgb = RGBColor(255, 255, 255)
                r.font.size = Pt(9.5)


KML_POINTS = [
    ("Velana International Airport (MLE)", "Velana International Airport Maldives", 4.1918, 73.5291, "Transport", "Международный аэропорт Мале и причал спидботов"),
    # Fulidhoo
    ("Fulidhoo Island", "Fulidhoo Vaavu Atoll Maldives", 3.6808, 73.4161, "Island", "Жилой остров в атолле Вааву (20–24 дек, один)"),
    ("Fulidhoo Bikini Beach", "Fulidhoo Bikini Beach Maldives", 3.6820, 73.4135, "Beach", "Пляж для купания, скаты и акулки на мелководье"),
    ("Fulidhoo Dive & Water Sports", "Fulidhoo Dive & Water Sports Maldives", 3.6805, 73.4168, "Diving", "Основной PADI 5-Star дайв-центр острова"),
    ("Miyaru Kandu (Vaavu Channel)", "Miyaru Kandu Maldives", 3.6500, 73.4900, "Diving", "Канальный дрифт-дайв: серые рифовые акулы и орляки"),
    ("Alimatha Jetty (Night Dive)", "Alimatha Aquatic Resort Maldives", 3.5936, 73.4978, "Diving", "Знаменитый ночной дайв с десятками акул-нянек"),
    # Dhigurah
    ("Dhigurah Island", "Dhigurah South Ari Atoll Maldives", 3.5289, 72.9258, "Island", "Семейный остров в Южном Ари-атолле (24–29 дек)"),
    ("Dhigurah Sandbank", "Dhigurah Sandbank Maldives", 3.5117, 72.9183, "Beach", "Знаменитая 3-километровая песчаная коса на юге острова"),
    ("Dhigurah Bikini Beach", "Dhigurah Bikini Beach Maldives", 3.5245, 72.9225, "Beach", "Длинный пологий пляж для семьи и ребёнка"),
    ("Maamigili Airport (VAM)", "Maamigili Airport Maldives", 3.4711, 72.8361, "Transport", "Альтернативный местный аэропорт (20 мин от Дигуры)"),
    ("Kudarah Thila", "Kudarah Thila Maldives", 3.5683, 72.9114, "Diving", "Топовая подводная вершина с мягкими кораллами и рыбами"),
    ("South Ari Marine Protected Area (SAMPA)", "South Ari Marine Protected Area Maldives", 3.4650, 72.8800, "Diving", "Зона круглогодичной встречи с китовыми акулами"),
    # Male & Hulhumale
    ("Hulhumalé Beach & Hotels", "Hulhumale Beach Maldives", 4.2167, 73.5439, "Island", "Ночёвка перед вылетом в Москву (10–15 мин до MLE)"),
    ("Malé Fish Market", "Male Fish Market Maldives", 4.1786, 73.5089, "Culture", "Главный рыбный рынок столицы (тунец и махи-махи)"),
    ("Hukuru Miskiy (Old Friday Mosque)", "Hukuru Miskiy Male Maldives", 4.1781, 73.5131, "Culture", "Древняя мечеть XVII века из кораллового камня"),
    ("Sultan Park & Islamic Centre", "Sultan Park Male Maldives", 4.1775, 73.5117, "Culture", "Зелёный парк и главная мечеть столицы"),
    ("Artificial Beach Malé", "Artificial Beach Male Maldives", 4.1753, 73.5194, "Beach", "Городская набережная и закатные кафе в Мале"),
]


SECTIONS = [
    {
        "title": "1. Фулиду (Fulidhoo, Vaavu Atoll) — 20–24 декабря (4 ночи, один, бюджетно)",
        "logistics": (
            "Прилёт в Malé (MLE) 20 дек → прямой регулярный спидбот из аэропорта MLE до Fulidhoo (~1 ч 15 мин, ~$40–50 в одну сторону; "
            "обычно 2 рейса в день: ~10:00 и ~15:30–16:00, в пятницу расписание сдвинуто). "
            "Обратно 24 дек: утренний спидбот Fulidhoo → MLE (~07:30–08:00, ~$40–50), где вы пересаживаетесь на спидбот до Дигуры "
            "(прямых регулярных лодок Фулиду→Дигура нет, а частный чартер стоит $450–600+, поэтому транзит через MLE — самый дешёвый путь)."
        ),
        "points": [
            ("Fulidhoo Bikini Beach", "Чистый белый пляж и лагуна; вечером на мелководье у берега приплывают скаты-хвостоколы и акулы-няньки."),
            ("Miyaru Kandu (Vaavu Channel)", "Знаменитый канальный дрифт-дайв: серые рифовые акулы, белопёрые акулы, орляки и тунцы."),
            ("Alimatha Jetty (Night Dive)", "Легендарное ночное погружение в Вааву в окружении десятков акул-нянек и гигантских каранксов."),
        ],
        "dive_centers": [
            ("Fulidhoo Dive & Water Sports (PADI 5-Star)", "https://www.fulidhoodive.com/", "Главный дайв-центр острова рядом с причалом; прокат ScubaPro, бесплатный Nitrox сертифицированным, 2 дайва утром + ночные выходы."),
        ],
        "hotels_intro": "Бюджетный сегмент ($65–95/ночь уже с налогами; выбирать с запасом на пик декабря):",
        "hotels": [
            ("Huvan Inn", "Fulidhoo Maldives", "Бюджетный гест с хорошим рейтингом, от ~$55–75 без налогов."),
            ("Fulidhoo Ihaa Lodge", "Fulidhoo Ihaa Lodge Maldives", "Недорогие чистые номера в центре острова."),
            ("Atoll Retreat", "Atoll Retreat Fulidhoo Maldives", "Тихий бюджетный вариант с завтраком."),
            ("Cowry Inn", "Cowry Inn Fulidhoo Maldives", "Базовый эконом-гест для дайверов."),
            ("Thundi Guest House", "Thundi Guest House Fulidhoo Maldives", "У пляжной линии, отличный баланс цены и вида на лагуну."),
            ("Galaxy Sunrise Guesthouse", "Galaxy Sunrise Fulidhoo Maldives", "Запасной бюджетный вариант."),
            ("Luau Beach Inn Maldives", "Luau Beach Inn Fulidhoo Maldives", "Уютный отель с хорошими отзывами (чуть дороже базы)."),
            ("Kinan Retreat", "Kinan Retreat Fulidhoo Maldives", "Находится прямо рядом с Fulidhoo Dive, часто есть пакеты «отель + дайвинг»."),
        ],
        "food": "Традиционный завтрак Mas Huni (тунец с кокосом, луком и чили + лепёшки роши), рыбный суп Garudhiya, ужины в локальных кафе на острове (~$10–18 за блюдо).",
    },
    {
        "title": "2. Дигура (Dhigurah, South Ari Atoll) — 24–29 декабря (5 ночей, с женой и дочкой)",
        "logistics": (
            "24 дек встречаете жену с дочкой в аэропорту MLE (или отель организует им Meet & Greet у выхода из терминала) → "
            "дневной спидбот MLE → Dhigurah (~1 ч 45 мин – 2 ч, ~$60–70/чел; стандартные выходы ~11:00 и ~16:00, в пятницу 10:00 и 16:15). "
            "Альтернатива с ребёнком без качки: внутренний перелёт MLE → Maamigili (VAM) 20 мин + 20 мин на катере до Дигуры (бронируется через отель). "
            "Обратно 29 дек: утренний (07:00) или дневной (13:30) спидбот Dhigurah → MLE."
        ),
        "points": [
            ("Dhigurah Sandbank", "3-километровая белоснежная песчаная коса на южном краю острова — главное место для прогулок с семьёй."),
            ("Dhigurah Bikini Beach", "Длинный, пологий и защищённый от волн пляж с тенью пальм — идеален для дочки."),
            ("South Ari Marine Protected Area (SAMPA)", "Заповедник китовых акул — совместный снорклинг с лодки всей семьёй."),
            ("Kudarah Thila", "Топовый дайв-сайт для вас: яркие мягкие кораллы, стаи жёлтых снэпперов и пелагики."),
        ],
        "dive_centers": [
            ("Fari Dive Center Dhigurah (PADI 5-Star)", "https://www.faridivecenterdhigurah.com/", "Проверенный центр с полным сервисом и выездами на китовых/мант."),
            ("Oceanholic Divers Dhigurah (PADI 5-Star)", "https://www.oceanholicmaldives.com/", "Отличные отзывы по организации дайвов и снорклинга."),
            ("Island Divers Dhigurah", "https://www.islanddivers.mv/", "Удобный локальный дайв-центр на острове."),
            ("Dhigurah Divers (PADI)", "https://www.padi.com/", "Один из старейших дайв-центров Дигуры."),
        ],
        "hotels_intro": "Средний комфортный сегмент для семьи ($120–165/ночь с налогами) + бюджетные/топовые запасные на случай распродажи:",
        "hotels": [
            ("TME Retreats Dhigurah", "TME Retreats Dhigurah Maldives", "Средний сегмент: стильный отель, 2 мин до пляжа, помощь с лодками."),
            ("Whaleshark Beach", "Whaleshark Beach Dhigurah Maldives", "Средний сегмент: просторные семейные номера и балконы с видом на океан."),
            ("Dhiguveli Maldives", "Dhiguveli Maldives Dhigurah", "Средний сегмент: современный, комфортный, свой ресторан."),
            ("Dhigurah Dhonveli Boutique", "Dhigurah Dhonveli Boutique Maldives", "Средний сегмент: уютный сад, тёплый семейный сервис."),
            ("Seascape Retreats Dhigurah", "Seascape Retreats Dhigurah Maldives", "Средний сегмент: спокойный пляжный отель."),
            ("Unwind Dhigurah", "Unwind Dhigurah Maldives", "Средний+: выделяется наличием открытого бассейна (редкость на локальном острове!)."),
            ("The Wave Dhigurah", "The Wave Dhigurah Maldives", "Бюджетный запасной ($75–105/ночь)."),
            ("Akiri Dhigurah", "Akiri Dhigurah Maldives", "Бюджетный запасной ($75–105/ночь)."),
            ("Bliss Dhigurah", "Bliss Dhigurah Maldives", "Топовый бутик запасной ($175+/ночь), лучший ресторан на острове."),
            ("White Sand Dhigurah", "White Sand Dhigurah Maldives", "Топовый бутик запасной ($175+/ночь), открытый душ и дайв-прокат."),
        ],
        "food": "Завтраки в отеле (BB — полупансион брать не нужно). Ужины в ресторанах Hermit's (при Bliss Dhigurah) и Absolute Thai ($15–25/блюдо), свежие тропические фреши и рыба на гриле.",
    },
    {
        "title": "3. Столица Мале и Хулхумале (Malé & Hulhumalé) — 29–30 декабря (1 ночь перед вылетом)",
        "logistics": (
            "Прибытие на спидботе с Дигуры в MLE → 10–15 мин на такси через мост в Hulhumalé (или паром в центр Мале за $1–2). "
            "Эта ночь закрывает обязательное 24-часовое окно без дайвинга до рейса и страхует от отмены утренней лодки. "
            "30 дек: 10–15 мин на такси до терминала MLE → вылет в Москву."
        ),
        "points": [
            ("Malé Fish Market", "Колоритный рыбный рынок столицы: гигантские желтопёрые тунцы и разделка улова вживую."),
            ("Hukuru Miskiy (Old Friday Mosque)", "Уникальная мечеть XVII века, сложенная из резного кораллового камня."),
            ("Sultan Park & Islamic Centre", "Главный городской парк в тени баньянов и знаменитый золотой купол Исламского центра."),
            ("Artificial Beach Malé", "Городская набережная с видом на пролив и вечерними кафе."),
            ("Hulhumalé Beach", "Длинный пляж в 10 минутах от аэропорта для утренней прогулки перед вылетом."),
        ],
        "dive_centers": [],
        "hotels_intro": "Отели в Хулхумале рядом с аэропортом (на 1 ночь, $70–140/ночь):",
        "hotels": [
            ("H78 Maldives", "H78 Maldives Hulhumale", "Надёжный бутик на первой линии с бесплатным трансфером в аэропорт."),
            ("H78 Iru", "H78 Iru Hulhumale", "Современный филиал H78 с хорошим рестораном и быстрым трансфером."),
            ("Amber Beach / Amber Seaside Hotel", "Amber Beach Hotel Hulhumale", "Свежий пляжный отель в Phase I с видом на океан."),
            ("Hathaa Beach Maldives", "Hathaa Beach Maldives Hulhumale", "Бюджетный пляжный вариант с круглосуточным шаттлом в MLE."),
            ("Three Inn", "Three Inn Hulhumale", "Чистый бюджетный отель только для ночёвки перед рейсом."),
            ("Contento Retreat", "Contento Retreat Hulhumale", "Эконом-вариант в пешей доступности от пляжа и кафе."),
        ],
        "food": "Короткие закуски «Hedhikaa» (пирожки с тунцом Bajiyaa, Gulha), свежевыжатый сок из манго/папайи, ужин в SeaHouse Maldives (у паромного терминала) или кафе в Хулхумале.",
    },
]


def build_docx():
    doc = Document()
    for section in doc.sections:
        section.top_margin = Inches(0.65)
        section.bottom_margin = Inches(0.65)
        section.left_margin = Inches(0.7)
        section.right_margin = Inches(0.7)

    normal = doc.styles["Normal"]
    normal.font.name = "Calibri"
    normal.font.size = Pt(10.5)

    h = doc.add_heading("МАЛЬДИВЫ 2026: ПЛАН ПОЕЗДКИ (ФУЛИДУ + ДИГУРА + МАЛЕ)", level=0)
    h.alignment = WD_ALIGN_PARAGRAPH.CENTER

    sub = doc.add_paragraph()
    sub.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = sub.add_run("20–30 декабря 2026 (10 ночей): Фулиду (один, 4н) → Дигура (с семьёй, 5н) → Мале / Хулхумале (1н) → Москва")
    r.italic = True
    r.font.size = Pt(10.5)
    r.font.color.rgb = RGBColor(11, 83, 105)

    # 1. Brief Summary Table
    doc.add_heading("Краткое оглавление по островам и датам", level=1)
    table = doc.add_table(rows=1, cols=5)
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, text in enumerate(["Даты", "Ночи", "Локация", "Трансфер", "Формат и цель"]):
        table.rows[0].cells[i].text = text
    style_table_header(table.rows[0])

    toc_rows = [
        ("20–24 дек", "4", "Фулиду (Vaavu)", "Спидбот из MLE (~1ч 15м, $40–50)", "Один, бюджетный гест, каналы и акулы-няньки"),
        ("24 дек", "—", "Встреча в MLE", "Спидбот Fulidhoo→MLE (~07:30)", "Встреча жены и дочки в аэропорту → пересадка"),
        ("24–29 дек", "5", "Дигура (South Ari)", "Спидбот MLE→Dhigurah (~2ч, $60–70)", "С семьёй, средний отель, коса, китовые акулы, манты"),
        ("29–30 дек", "1", "Мале + Хулхумале", "Спидбот → MLE + такси 15 мин", "24 ч без дайвинга, столица Мале, вылет в Москву"),
    ]
    for row_data in toc_rows:
        row = table.add_row().cells
        for i, val in enumerate(row_data):
            row[i].text = val
            for p in row[i].paragraphs:
                for run in p.runs:
                    run.font.size = Pt(9.5)

    # 2. Rules & Entry Requirements
    doc.add_heading("Правила въезда, погода, налоги и дайвинг-ограничения", level=1)
    rules = [
        ("Въезд (РФ): ", "Бесплатная электронная виза по прилёту на 30 дней. Нужны: загранпаспорт (рекомендуется от 6 мес. запаса), оплаченные брони отелей и обратный билет в Москву."),
        ("IMUGA декларация: ", "Обязательная бесплатная онлайн-форма на сайте imuga.immigration.gov.mv — заполняется не ранее чем за 96 часов (4 дня) до прилёта (подтверждение по email). На выезд отменена."),
        ("Строгий запрет на таможне: ", "Ввоз любого алкоголя (включая Duty Free), свинины и несертифицированных дронов запрещён (багаж просвечивают на прилёте)."),
        ("Налоги на жильё: ", "К базовой цене на агрегаторах прибавляется ~28–30% (17% T-GST + 10% Service Charge + $6/ночь Green Tax на локальных островах)."),
        ("Погода и видимость (декабрь): ", "Старт сухого сезона: +30–31°C, вода +27–29°C, видимость 20–30+ м. Обязательны дайв-компьютер, буй (DSMB) и рифовый крюк (reef hook)."),
        ("Законы дайвинга: ", "Максимальная глубина на Мальдивах — строго 30 метров (декомпрессия запрещена). Минимум 24 часа без погружений до вылета в Москву."),
        ("Пятница и дресс-код: ", "По пятницам спидботы ходят по сдвинутому графику, госпаромы не работают. Купание в купальниках — только на Bikini Beach."),
    ]
    for bold_prefix, text in rules:
        p = doc.add_paragraph(style="List Bullet")
        r_b = p.add_run(bold_prefix)
        r_b.bold = True
        p.add_run(text)

    # 3. Island Sections
    doc.add_heading("Подробный план по островам, дайв-центрам и отелям", level=1)
    for sec in SECTIONS:
        doc.add_heading(sec["title"], level=2)

        p_log = doc.add_paragraph()
        r_l = p_log.add_run("Трансферы и логистика: ")
        r_l.bold = True
        p_log.add_run(sec["logistics"])

        p_pts = doc.add_paragraph()
        p_pts.add_run("Ключевые точки и дайв-сайты (Google Карты):").bold = True
        for name_en, desc in sec["points"]:
            p = doc.add_paragraph(style="List Bullet")
            add_hyperlink(p, maps_url(f"{name_en} Maldives"), name_en)
            p.add_run(f" — {desc}")

        if sec["dive_centers"]:
            p_dc = doc.add_paragraph()
            p_dc.add_run("Дайв-центры (официальные сайты):").bold = True
            for title, url, desc in sec["dive_centers"]:
                p = doc.add_paragraph(style="List Bullet")
                add_hyperlink(p, url, title)
                p.add_run(f" — {desc}")

        p_hot = doc.add_paragraph()
        p_hot.add_run(sec["hotels_intro"]).bold = True
        for h_name, h_query, h_desc in sec["hotels"]:
            p = doc.add_paragraph(style="List Bullet")
            add_hyperlink(p, booking_url(h_query), h_name)
            p.add_run(" (")
            add_hyperlink(p, maps_url(h_query), "Карта")
            p.add_run(f") — {h_desc}")

        p_food = doc.add_paragraph()
        p_food.add_run("Еда и гастро-ориентиры: ").bold = True
        p_food.add_run(sec["food"])

    # 4. Budget
    doc.add_heading("Ориентир бюджета (10 ночей: 4н один + 6н семьёй, с буфером +15%)", level=1)
    budget_lines = [
        "• Жильё с налогами (4н Фулиду бюджет ~$300–380 + 5н Дигура средний ~$650–825 + 1н Хулхумале ~$80–120): ~$1 030 – $1 325.",
        "• Спидботы (вы один на Фулиду туда-обратно ~$90–100 + 3 чел. на Дигуру туда-обратно ~$360–420 + такси в Мале ~$20): ~$470 – $540.",
        "• Дайвинг (6–8 дайвов на Фулиду + 2–3 дайва на Дигуре, ~$65–85/дайв с арендой) + семейный снорклинг на китовых: ~$650 – $950.",
        "• Питание (ужины на островах и в Мале, 10 дней): ~$450 – $650.",
        "• Подытог: ~$2 600 – $3 465 + обязательный буфер +15% (+$390 – $520) = потолок ~$2 990 – $3 985 (без учёта авиабилетов).",
        "• Наличные: ~$150–250 USD мелкими новыми купюрами (на паромы, мелкие лавки и чаевые), остальное — картой онлайн и на месте.",
    ]
    for line in budget_lines:
        doc.add_paragraph(line)

    # 5. KML & Points Table
    doc.add_heading("Список точек для Google Карт и KML-импорта", level=1)
    doc.add_paragraph(
        "Все точки маршрута сохранены в файл maldives_points_2026.kml в этой же папке. "
        "Откройте google.com/maps/d → «Создать карту» → «Импорт» → выберите maldives_points_2026.kml."
    )

    pts_table = doc.add_table(rows=1, cols=4)
    pts_table.style = "Table Grid"
    for i, txt in enumerate(["Точка (EN)", "Категория", "Координаты", "Описание"]):
        pts_table.rows[0].cells[i].text = txt
    style_table_header(pts_table.rows[0], "0E6B85")

    for name_en, query, lat, lon, cat, desc in KML_POINTS:
        row = pts_table.add_row().cells
        add_hyperlink(row[0].paragraphs[0], maps_url(query), name_en)
        row[1].text = cat
        row[2].text = f"{lat:.4f}, {lon:.4f}"
        row[3].text = desc
        for idx in (1, 2, 3):
            for p in row[idx].paragraphs:
                for run in p.runs:
                    run.font.size = Pt(8.5)

    # 6. Detailed Pre-Departure Checklist & IMUGA Guide
    doc.add_heading("Памятка перед вылетом: документы, IMUGA и сборы (для вас, жены и ребёнка)", level=1)

    p_imuga_link = doc.add_paragraph()
    p_imuga_link.add_run("Официальный портал декларации IMUGA (бесплатно!): ").bold = True
    add_hyperlink(p_imuga_link, "https://imuga.immigration.gov.mv/", "https://imuga.immigration.gov.mv/")
    p_imuga_link.add_run(" (остерегайтесь платных сайтов-посредников — официальная форма полностью бесплатна!).")

    checklist_sections = [
        ("1. Заполнение декларации IMUGA (отдельно на каждого человека: на вас, жену и дочку):", [
            "Срок подачи: строго не ранее чем за 96 часов (4 суток) до времени вылета вашего рейса на Мальдивы (для вас — за 4 дня до прилёта из Коломбо 20 дек; для жены с ребёнком — за 4 дня до их вылета 23/24 дек).",
            "Как заполнять: зайти на imuga.immigration.gov.mv → выбрать «Traveller Declaration» → ввести свой email и подтвердить его одноразовым кодом из письма → загрузить фото разворота загранпаспорта и ваше фото/селфи → указать номер рейса, дату прилёта и название первого отеля (для вас — отель на Фулиду, для жены с дочкой — отель на Дигуре).",
            "Результат: после отправки вы получите QR-код. Сделайте скриншот или сохраните PDF на телефон (и распечатайте на всякий случай). На вылет с Мальдив декларация IMUGA больше не требуется.",
        ]),
        ("2. Документы для въезда на Мальдивы и выезда жены с ребёнком из РФ:", [
            "Загранпаспорта: для въезда на Мальдивы формально нужен запас 1 месяц, но авиакомпании требуют минимум 6 месяцев до окончания срока действия паспорта.",
            "Ребёнку при выезде из РФ: свой загранпаспорт и оригинал свидетельства о рождении (подтверждает родство с мамой; при выезде из РФ с одним из родителей нотариальное согласие второго по ФЗ-114 не требуется, если нет запрета).",
            "Обязательные распечатки / PDF на телефоне: оплаченные ваучеры/брони всех отелей (Фулиду, Дигура, Хулхумале) + подтверждённые обратные авиабилеты в Москву (их могут спросить на регистрации и при прохождении границы).",
            "Медстраховка: полис для всей семьи на всё время поездки; для вас — обязательно с опцией «Дайвинг» (покрытие до 30 м) и проверкой отсутствия франшизы.",
        ]),
        ("3. Что ещё взять с собой и не забыть на таможне:", [
            "Снаряжение для дайвинга: пластиковая карточка/приложение сертификата дайвера, дайв-компьютер, буй (DSMB), рифовый крюк (reef hook) для каналов Фулиду.",
            "Деньги: банковские карты зарубежного банка (Visa/Mastercard) + $150–250 USD наличными мелкими купюрами нового образца (после 2013 года, без надрывов и печатей — старые доллары могут не принять).",
            "Электрика и аптечка: переходник на британскую розетку (Type G, три плоских штыря — в отелях часто есть, но лучше иметь свой), крем SPF 50+ (на островах дорогой), маска/трубка для ребёнка, таблетки от укачивания на спидботе (Драмина) и базовые лекарства.",
            "Таможенный контроль: НЕ кладите в багаж и ручную кладь никакой алкоголь (даже запечатанный из Duty Free Коломбо/Москвы), свинину и незарегистрированные дроны — на прилёте в Мале весь багаж просвечивают.",
        ]),
    ]
    for sec_title, bullets in checklist_sections:
        p_h = doc.add_paragraph()
        r_t = p_h.add_run(sec_title)
        r_t.bold = True
        for b in bullets:
            doc.add_paragraph(b, style="List Bullet")

    doc.save(DOCX_PATH)
    print(f"DOCX saved: {DOCX_PATH}")


def build_kml():
    kml = ET.Element("kml", xmlns="http://www.opengis.net/kml/2.2")
    document = ET.SubElement(kml, "Document")
    ET.SubElement(document, "name").text = "Maldives 2026 Route (Fulidhoo - Dhigurah - Male)"

    folders = {}
    for name_en, _query, lat, lon, cat, desc in KML_POINTS:
        if cat not in folders:
            folder = ET.SubElement(document, "Folder")
            ET.SubElement(folder, "name").text = cat
            folders[cat] = folder
        pm = ET.SubElement(folders[cat], "Placemark")
        ET.SubElement(pm, "name").text = name_en
        ET.SubElement(pm, "description").text = desc
        pt = ET.SubElement(pm, "Point")
        ET.SubElement(pt, "coordinates").text = f"{lon},{lat},0"

    tree = ET.ElementTree(kml)
    ET.indent(tree, space="  ")
    tree.write(KML_PATH, encoding="utf-8", xml_declaration=True)
    print(f"KML saved: {KML_PATH}")


if __name__ == "__main__":
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    build_docx()
    build_kml()
