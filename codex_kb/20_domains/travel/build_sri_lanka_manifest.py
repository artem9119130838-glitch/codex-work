"""Generate updated Sri Lanka 2026 travel manifest (.docx) and Google My Maps (.kml)."""

from pathlib import Path
from urllib.parse import quote_plus
import xml.etree.ElementTree as ET

from docx import Document
from docx.shared import Pt, Inches, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import qn, nsdecls


OUT_DIR = Path(r"C:\Users\Артем\Desktop\Шри Ланка")
DOCX_PATH = OUT_DIR / "План_Шри_Ланка_2026_v2_Мале_Коломбо.docx"
KML_PATH = OUT_DIR / "sri_lanka_points_v2.kml"


def add_hyperlink(paragraph, url: str, text: str, color_hex: str = "1155CC", underline: bool = True):
    """Add a clickable hyperlink run to a python-docx paragraph."""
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
    sz.set(qn("w:val"), "21")  # 10.5 pt
    r_pr.append(sz)

    new_run.append(r_pr)
    t = OxmlElement("w:t")
    t.text = text
    new_run.append(t)
    hyperlink.append(new_run)
    paragraph._p.append(hyperlink)
    return hyperlink


def maps_url(query: str) -> str:
    return f"https://www.google.com/maps/search/?api=1&query={quote_plus(query)}"


def style_table_header(row, bg_hex: str = "1F4E78"):
    for cell in row.cells:
        shading = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{bg_hex}"/>')
        cell._tc.get_or_add_tcPr().append(shading)
        for p in cell.paragraphs:
            for r in p.runs:
                r.font.bold = True
                r.font.color.rgb = RGBColor(255, 255, 255)
                r.font.size = Pt(9.5)


# (name_en, maps_query, lat, lon, category, description)
KML_POINTS = [
    # Start
    ("Mattala Rajapaksa Intl. Airport (MRIA)", "Mattala Rajapaksa International Airport", 6.2845, 81.1241, "Transport", "Прилёт 7 дек 12:00"),
    # Kalametiya / Tangalle
    ("Ussangoda National Park", "Ussangoda National Park Sri Lanka", 6.0989, 80.9858, "Nature", "Красные утёсы над океаном"),
    ("Kalametiya Bird Sanctuary", "Kalametiya Bird Sanctuary Sri Lanka", 6.0856, 80.9469, "Nature", "Рассветная лодка по манграм и лотосам"),
    ("Rekawa Turtle Watch", "Rekawa Turtle Watch Sri Lanka", 6.0439, 80.8614, "Nature", "Ночное наблюдение за черепахами"),
    ("Silent Beach (Amanwella)", "Silent Beach Tangalle Sri Lanka", 6.0175, 80.7850, "Beach", "Уединённая бухта для заката"),
    ("Goyambokka Beach", "Goyambokka Beach Tangalle Sri Lanka", 6.0117, 80.7819, "Beach", "Тихая бухта для купания"),
    ("Tangalle Fish Market", "Tangalle Fisheries Harbour Sri Lanka", 6.0253, 80.7994, "Food", "Свежий улов утром"),
    ("Mulkirigala Rock Temple", "Mulkirigala Rock Temple Sri Lanka", 6.1619, 80.7339, "Culture", "Древний скальный храм"),
    ("Hummanaya Blow Hole", "Hummanaya Blow Hole Sri Lanka", 5.9919, 80.7433, "Nature", "Морской гейзер"),
    # Dikwella / Hiriketiya
    ("Wewurukannala Vihara", "Wewurukannala Vihara Dikwella Sri Lanka", 5.9772, 80.6956, "Culture", "Гигантская статуя Будды (~50 м)"),
    ("Hiriketiya Bay", "Hiriketiya Beach Sri Lanka", 5.9636, 80.7064, "Beach", "Сёрф-бухта в форме подковы"),
    ("Dondra Head Lighthouse", "Dondra Head Lighthouse Sri Lanka", 5.9203, 80.5944, "Culture", "Самый южный маяк Шри-Ланки"),
    # Mirissa
    ("Polhena Beach", "Polhena Beach Matara Sri Lanka", 5.9369, 80.5269, "Water", "Снорклинг с черепахами"),
    ("Mirissa Fisheries Harbour", "Mirissa Fisheries Harbour Sri Lanka", 5.9453, 80.4519, "Water", "Выход на синих китов (06:30)"),
    ("Coconut Tree Hill", "Coconut Tree Hill Mirissa Sri Lanka", 5.9417, 80.4644, "Nature", "Пальмовый мыс на закате"),
    ("Parrot Rock", "Parrot Rock Mirissa Sri Lanka", 5.9442, 80.4594, "Nature", "Скала с видом на бухту"),
    ("Secret Beach Mirissa", "Secret Beach Mirissa Sri Lanka", 5.9486, 80.4436, "Beach", "Уединённая бухта"),
    ("Weligama Bay", "Weligama Bay Sri Lanka", 5.9711, 80.4286, "Beach", "Бухта и остров Тапробейн"),
    # Unawatuna / Galle
    ("Koggala Stilt Fishermen", "Koggala Stilt Fishermen Sri Lanka", 5.9875, 80.3264, "Culture", "Рыбаки на шестах"),
    ("Koggala Lake", "Koggala Lake Sri Lanka", 5.9964, 80.3358, "Nature", "Лодка по озеру с островами"),
    ("Handunugoda Tea Estate", "Handunugoda Tea Estate Sri Lanka", 6.0178, 80.3519, "Food", "Дегустация белого чая"),
    ("Unawatuna Beach (Diving)", "Unawatuna Beach Sri Lanka", 6.0103, 80.2478, "Water", "Рэк-дайвинг SS Rangoon / SS Orestes"),
    ("Japanese Peace Pagoda", "Japanese Peace Pagoda Unawatuna Sri Lanka", 6.0172, 80.2367, "Culture", "Белая пагода мира на мысе"),
    ("Jungle Beach", "Jungle Beach Unawatuna Sri Lanka", 6.0189, 80.2389, "Beach", "Бухта в джунглях"),
    ("Galle Dutch Fort", "Galle Dutch Fort Sri Lanka", 6.0267, 80.2175, "Culture", "Голландский форт, маяк и Flag Rock"),
    # Safari transfer
    ("Elephant Transit Home", "Udawalawe Elephant Transit Home Sri Lanka", 6.4408, 80.8925, "Nature", "Кормление слонят"),
    ("Udawalawe National Park", "Udawalawe National Park Sri Lanka", 6.4639, 80.8986, "Nature", "Джип-сафари (слоны)"),
    # Ella
    ("Nine Arch Bridge", "Nine Arch Bridge Ella Sri Lanka", 6.8768, 81.0608, "Culture", "Знаменитый девятиарочный мост"),
    ("Little Adam's Peak", "Little Adam's Peak Ella Sri Lanka", 6.8658, 81.0658, "Nature", "Лёгкий трек с панорамой"),
    ("Ravana Falls", "Ravana Falls Ella Sri Lanka", 6.8411, 81.0544, "Nature", "Водопад Равана"),
    ("Demodara Railway Loop", "Demodara Railway Station Sri Lanka", 6.8992, 81.0628, "Culture", "Железнодорожная петля"),
    ("Lipton's Seat", "Lipton's Seat Haputale Sri Lanka", 6.7808, 81.0156, "Nature", "Панорамная точка Липтона"),
    # Nuwara Eliya
    ("Gregory Lake", "Gregory Lake Nuwara Eliya Sri Lanka", 6.9564, 80.7819, "Nature", "Озеро в центре города"),
    ("Pedro Tea Estate", "Pedro Tea Estate Nuwara Eliya Sri Lanka", 6.9606, 80.7931, "Food", "Чайная фабрика"),
    ("Horton Plains National Park", "Horton Plains National Park Sri Lanka", 6.8094, 80.8022, "Nature", "Плато, World's End и Baker's Falls"),
    ("Damro Labookellie Tea Lounge", "Damro Labookellie Tea Centre Sri Lanka", 7.0281, 80.7069, "Food", "Чайные плантации по пути в Канди"),
    ("Ramboda Falls", "Ramboda Falls Sri Lanka", 7.0542, 80.6975, "Nature", "Высокий каскадный водопад"),
    # Kandy
    ("Sri Dalada Maligawa (Temple of the Tooth)", "Temple of the Sacred Tooth Relic Kandy Sri Lanka", 7.2936, 80.6413, "Culture", "Главный Храм Зуба Будды"),
    ("Royal Botanic Gardens Peradeniya", "Royal Botanic Gardens Peradeniya Sri Lanka", 7.2683, 80.5964, "Nature", "Королевский ботанический сад"),
    ("Bahirawakanda Vihara", "Bahirawakanda Vihara Buddha Statue Kandy", 7.2917, 80.6300, "Culture", "Большой Будда над Канди"),
    # Sigiriya & Dambulla
    ("Dambulla Cave Temple", "Dambulla Royal Cave Temple Sri Lanka", 7.8567, 80.6492, "Culture", "Пещерный храм Будды"),
    ("Sigiriya Lion Rock", "Sigiriya The Ancient Rock Fortress Sri Lanka", 7.9570, 80.7603, "Culture", "Львиная скала (рассвет)"),
    ("Pidurangala Rock", "Pidurangala Rock Sri Lanka", 7.9661, 80.7617, "Nature", "Лучший вид на Сигирию на закате/рассвете"),
    # Airport & Colombo / Bentota (after Male)
    ("Bandaranaike Intl. Airport (CMB)", "Bandaranaike International Airport Sri Lanka", 7.1808, 79.8841, "Transport", "Вылет на Мале и возврат"),
    ("Gangaramaya Temple & Beira Lake", "Gangaramaya Temple Colombo Sri Lanka", 6.9167, 79.8567, "Culture", "Храм и озеро в Коломбо"),
    ("Dutch Hospital Shopping Precinct", "Dutch Hospital Colombo Sri Lanka", 6.9336, 79.8436, "Food", "Ministry of Crab / The Lagoon"),
    ("Pettah Market & Jami Ul-Alfar", "Jami Ul-Alfar Mosque Colombo Sri Lanka", 6.9381, 79.8517, "Culture", "Колоритный рынок и Красная мечеть"),
    ("Galle Face Green", "Galle Face Green Colombo Sri Lanka", 6.9247, 79.8442, "Food", "Закат, Isso Wade и Kottu"),
    ("Bentota Beach & Lunuganga Estate", "Lunuganga Estate Bentota Sri Lanka", 6.4044, 80.0256, "Beach", "Пляжи Бентоты и сады Бавы"),
]


SECTIONS = [
    {
        "title": "1. Каламетия и Тангалле (Kalametiya & Tangalle) — 7–9 декабря (2 ночи)",
        "transport_in": "Трансфер из аэропорта Mattala (MRIA): частное такси / трансфер через Klook, 12go.asia или отель (~45–50 мин, $20–28). Идеально для первого дня, чтобы переждать пик горной непогоды в спокойной лагуне.",
        "transport_next": "Далее → Диквелла / Хирикетия: прямой автобус по трассе A2 в сторону Matara/Galle (~25–30 мин, ~150–250 LKR) или PickMe/тук-тук.",
        "points": [
            ("Ussangoda National Park", "Красные латеритовые утёсы над океаном по дороге из аэропорта или в день приезда (1 ч)."),
            ("Kalametiya Bird Sanctuary", "Рассветная прогулка на вёсельной лодке по мангровым каналам и зарослям лотосов — в лагуне не бывает волн (2 ч)."),
            ("Rekawa Turtle Watch", "Вечерний/ночной выход на пляж для наблюдения за откладкой яиц морскими черепахами."),
            ("Silent Beach (Amanwella)", "Одна из самых фотогеничных и малолюдных бухт юга — идеально на закат."),
            ("Goyambokka Beach", "Уютная защищённая бухта для купания."),
            ("Tangalle Fisheries Harbour", "Утренний рыбный рынок с тунцом и креветками."),
            ("Mulkirigala Rock Temple", "Древний скальный храм в 30 мин вглубь от Тангалле (лестница в скале и пещеры с Буддой)."),
            ("Hummanaya Blow Hole", "Природный морской гейзер между Тангалле и Диквеллой (удобно заехать по пути к следующей точке)."),
        ],
        "hotels": "Эко-бунгало у воды в Каламетии (Kalametiya Eco Lodge / Lankavatara Ocean Retreat) или тихие гесты у бухты Goyambokka / Silent Beach в Тангалле.",
        "food": "Свежайший гриль из тунца и барракуды на пляже, традиционный Curd & Treacle (буйволиный йогурт с пальмовым мёдом), карри с кокосовым самболом.",
    },
    {
        "title": "2. Диквелла и Хирикетия (Dikwella & Hiriketiya) — 9 декабря (дневная остановка по пути)",
        "transport_in": "Прямой автобус по A2 от Тангалле до Dikwella (~25–30 мин), далее 5 минут на тук-туке.",
        "transport_next": "Далее → Мирисса: автобус по A2 от Dikwella в сторону Matara/Galle (~45–50 мин) с короткой остановкой у маяка Dondra.",
        "points": [
            ("Wewurukannala Vihara", "Храм с самой высокой сидящей статуей Будды на острове (~50 м) и «туннелем ада» внутри."),
            ("Hiriketiya Bay", "Живописная бухта-подкова, сёрфинг, кофейни и обед у океана (2–3 часа)."),
            ("Dondra Head Lighthouse", "Самая южная точка и маяк Шри-Ланки (по трассе A2 между Диквеллой и Матарой)."),
        ],
        "hotels": "Без ночёвки (транзитная остановка 3–4 часа). При желании можно перенести сюда 1 ночь из Каламетии.",
        "food": "Смузи-боулы, хороший эспрессо и завтраки/обеды в серферских кафе Hiriketiya (Dots Bay House, Smoke & Bitters по соседству на ужин).",
    },
    {
        "title": "3. Мирисса (Mirissa) — 9–11 декабря (2 ночи)",
        "transport_in": "Автобус по A2 от Диквеллы/Дондры (~45 мин) до Matara/Polhena, затем до Mirissa (~15 мин).",
        "transport_next": "Далее → Унаватуна / Галле: прямой автобус по A2 (направление Galle / Colombo, ходят каждые 10–15 мин, ~40–50 мин в пути) или PickMe.",
        "points": [
            ("Polhena Beach", "Риф в Матаре за 15 мин до Мириссы — снорклинг с большими морскими черепахами у берега."),
            ("Mirissa Fisheries Harbour", "Утренний выход в океан (06:30) на поиски синих китов (оператор Raja & the Whales)."),
            ("Coconut Tree Hill", "Знаменитый пальмовый мыс на рассвете или закате."),
            ("Parrot Rock", "Скала в море, куда переходят по отливу ради панорамы бухты."),
            ("Secret Beach Mirissa", "Уединённая мини-бухта за мысом."),
            ("Weligama Bay", "Соседняя бухта с островом Тапробейн и школами сёрфинга."),
        ],
        "hotels": "Тихий гестхаус в зелёной части вдали от шумной трассы или бутик-отель в районе Secret Beach / порта.",
        "food": "Рыба Ambul Thiyal (кислый рыбный карри юга), роти в Dewmini Roti Shop, свежие морепродукты на гриле.",
    },
    {
        "title": "4. Унаватуна и Галле (Unawatuna & Galle) — 11–13 декабря (2 ночи)",
        "transport_in": "Прямой автобус по A2 из Мириссы (~40–50 мин) с остановками в Коггале или PickMe.",
        "transport_next": "Далее → Элла через Удавалаве: ОБЯЗАТЕЛЬНО частный трансфер-такси с сафари (заказать заранее через отель, Klook или местного водителя; старт в 06:30).",
        "points": [
            ("Koggala Stilt Fishermen", "Традиционные рыбаки на шестах по пути из Мириссы."),
            ("Koggala Lake", "Прогулка на лодке по озеру к острову специй и корицы."),
            ("Handunugoda Tea Estate", "Плантация легендарного Virgin White Tea (15 мин от Коггалы)."),
            ("Unawatuna Beach", "1–2 рэк-дайва для сертифицированных дайверов: затонувшие суда SS Rangoon (~32 м) и SS Orestes (~22 м). Дайв-центры: Divinguru, Pearl Divers."),
            ("Japanese Peace Pagoda", "Белая пагода Будды на мысе Румассала с видом на залив Галле на закате."),
            ("Jungle Beach", "Тихая бухта в джунглях прямо под Пагодой мира."),
            ("Galle Dutch Fort", "Колониальный голландский форт XVII века: Galle Lighthouse, Flag Rock, Pedlar Street."),
        ],
        "hotels": "Бутик-отель внутри Форта Галле (The Fort House, Prince of Galle) или зелёная эко-вилла в Унаватуне (Villa Amma Erna, Kaju Green).",
        "food": "Знаменитый голландско-ланкийский Lamprais (рис, карри и самбол, запечённые в банановом листе), кофе и джелато на Pedlar Street.",
    },
    {
        "title": "5. Сафари-трансфер: Унаватуна/Галле → Удавалаве → Элла — 13 декабря (весь день)",
        "transport_in": "Выезд в 06:30 на комфортном авто по скоростной E01 и дороге на Удавалаве (~2–2,5 ч).",
        "transport_next": "После сафари водитель везёт вас вверх в горы в Эллу (~1,5–2 ч, прибытие к ужину).",
        "points": [
            ("Udawalawe Elephant Transit Home", "Кормление слонят (10:30 или 12:00 / 14:30) — реабилитационный центр без катания и шоу."),
            ("Udawalawe National Park", "3–4 часовое джип-сафари: крупнейшая популяция диких азиатских слонов, буйволы, павлины, крокодилы."),
        ],
        "hotels": "Ночёвка не требуется — переезд сразу в Эллу.",
        "food": "Свежий буйволиный курд с пальмовым мёдом на обочине в районе Удавалаве и горячий ланч рис-энд-карри после сафари.",
    },
    {
        "title": "6. Элла (Ella) — 13–15 декабря (2 ночи)",
        "transport_in": "Прибытие вечером 13 дек с сафари в Удавалаве.",
        "transport_next": "Далее → Нувара-Элия: частный трансфер-такси (~2 ч по горному серпантину) ИЛИ переезд на горном поезде от Ella до Nanu Oya (~2,5–3 ч, если ветка открыта без ремонтов — уточнить за 1–2 дня на месте).",
        "points": [
            ("Nine Arch Bridge", "Знаменитый каменный девятиарочный мост в джунглях (приходить к проходу поезда утром)."),
            ("Little Adam's Peak", "Красивый и несложный трек (40–50 мин вверх) с панорамой на долину и Ella Rock."),
            ("Ravana Falls", "Крупный каскадный водопад у дороги к Элле."),
            ("Demodara Railway Station", "Инженерная петля железной дороги (поезд проходит сам под собой)."),
            ("Lipton's Seat", "Смотровая сэра Липтона на высоте среди чайных плантаций (выезд на рассвете в сторону Хапутале, опционально)."),
        ],
        "hotels": "Горный бутик-отель или эко-лодж с видом на ущелье Ella Gap и Nine Arch (98 Acres Resort, EKHO Ella или тихие виллы на склоне).",
        "food": "Горячий Roti / Kottu, ланкийский карри в глиняных горшочках (Matey Hut), масала-чай и имбирный лимонад в прохладном горном воздухе.",
    },
    {
        "title": "7. Нувара-Элия (Nuwara Eliya) — 15–17 декабря (2 ночи)",
        "transport_in": "Автомобильный трансфер (~2 ч) или поезд до станции Nanu Oya + 15 мин на тук-туке.",
        "transport_next": "Далее → Канди: частный трансфер (~2,5 ч через чайные долины и водопад Рамбода) — самый комфортный вариант.",
        "points": [
            ("Horton Plains National Park", "Ранний выезд 05:45 (локальная машина от отеля с ожиданием 4 ч): плато World's End (обрыв 880 м) и водопад Baker's Falls."),
            ("Gregory Lake", "Прогулка на закате вокруг горного озера."),
            ("Pedro Tea Estate", "Историческая чайная фабрика 1885 года с дегустацией высокогорного чая."),
            ("Damro Labookellie Tea Lounge", "Живописные чайные холмы и дегустация по дороге в сторону Канди."),
            ("Ramboda Falls", "Двухуровневый водопад (остановка по дороге в Канди)."),
        ],
        "hotels": "Колониальный отель с камином и историей (The Grand Hotel, Jetwing St. Andrew's или уютные английские коттеджи).",
        "food": "Свежая клубника со сливками, колониальный английский завтрак, шри-ланкийский высокий чай (High Tea), согревающий суп из тыквы.",
    },
    {
        "title": "8. Канди (Kandy) — 17–18 декабря (1 ночь)",
        "transport_in": "Трансфер из Нувара-Элии (~2,5 ч с заездом в Damro и на Ramboda Falls).",
        "transport_next": "Далее → Сигирия / Дамбулла: частный трансфер или прямой комфортный автобус Kandy — Dambulla (~2,5 ч).",
        "points": [
            ("Temple of the Sacred Tooth Relic (Sri Dalada Maligawa)", "Главная буддийская святыня Шри-Ланки — Храм Зуба Будды на берегу озера."),
            ("Royal Botanic Gardens Peradeniya", "Огромный королевский ботанический сад: аллея королевских пальм, орхидеи, бамбук и летучие лисицы."),
            ("Bahirawakanda Vihara", "Большая белая статуя Будды на холме с панорамным видом на весь Канди."),
        ],
        "hotels": "Бутик-отель на холмах над озером Канди (Theva Residency, Kings Pavilion или отель в старом колониальном центре).",
        "food": "Традиционный Kandy Rice & Curry, сладости Kalu Dodol, ужин в стиле кандийской кухни с панорамой на город.",
    },
    {
        "title": "9. Сигирия и Дамбулла (Sigiriya & Dambulla) — 18–20 декабря (2 ночи) → Вылет в Мале",
        "transport_in": "Трансфер из Канди (~2,5 ч) с остановкой в Дамбулле по пути.",
        "transport_next": "20 декабря: прямой частный трансфер из Сигирии в аэропорт Colombo (CMB) (~3–3,5 ч по скоростной E04/Курунегала, $60–80) под вылет на Мале (MLE).",
        "points": [
            ("Dambulla Royal Cave Temple", "Пещерный храмовый комплекс I века до н.э. с сотнями статуй Будды и настенной росписью (по дороге из Канди)."),
            ("Sigiriya The Ancient Rock Fortress", "Львиная скала V века — подниматься лучше к самому открытию (06:30–07:00), пока нет жары и очередей."),
            ("Pidurangala Rock", "Соседняя скала с лучшим в стране панорамным видом на саму Сигирию (идеально на закат или рассвет)."),
        ],
        "hotels": "Эко-лодж в джунглях с видом на скалу или отель у озера (Aliya Resort, Jetwing Vil Uyana или тихие эко-бунгало в Сигирии).",
        "food": "Деревенский обед в стиле Village Safari (свежая рыба из озера, манго-карри, пападам), соки из манго и маракуйи.",
    },
    {
        "title": "10. После Мале: Коломбо и ближайшие пляжи (Colombo & Bentota/Negombo) → Москва",
        "transport_in": "Прилёт из Мале (MLE) в Colombo (CMB). До центра Коломбо — 40–50 мин по скоростной E03 (Uber / PickMe / такси). До Бентоты — ~1,5 ч по скоростной E01.",
        "transport_next": "Выезд в аэропорт CMB перед рейсом в Москву (из Коломбо 40–50 мин по E03; из Негомбо 20 мин).",
        "points": [
            ("Gangaramaya Temple & Beira Lake", "Главный эклектичный храм Коломбо и павильон Seema Malaka на воде."),
            ("Dutch Hospital Shopping Precinct", "Отреставрированный голландский госпиталь — рестораны и лавки в центре Форта."),
            ("Jami Ul-Alfar Mosque & Pettah Market", "Красная мечеть и самый колоритный восточный базар города."),
            ("Galle Face Green", "Океанская набережная для заката и уличной еды."),
            ("Lunuganga Estate (Bentota)", "Загородная усадьба и сады архитектора Джеффри Бавы на озере в Бентоте (если поедете на 1–2 пляжные ночи к югу от Коломбо)."),
        ],
        "hotels": "В Коломбо: Galle Face Hotel или Cinnamon Grand / Tintagel. Для пляжного релакса в сухом сезоне (1,5 ч от города): отели Бентоты (Taj Bentota, Cinnamon Bentota Beach) или Негомбо у самого аэропорта (Jetwing Beach).",
        "food": "Знаменитый краб в Ministry of Crab или The Lagoon (Dutch Hospital), уличные креветочные лепёшки Isso Wade и Kottu на Galle Face Green, элитный чай в Dilmah t-Lounge.",
    },
]


def build_docx():
    doc = Document()

    # Margins
    for section in doc.sections:
        section.top_margin = Inches(0.65)
        section.bottom_margin = Inches(0.65)
        section.left_margin = Inches(0.7)
        section.right_margin = Inches(0.7)

    # Default style
    normal = doc.styles["Normal"]
    normal.font.name = "Calibri"
    normal.font.size = Pt(10.5)

    # Title
    h = doc.add_heading("ШРИ-ЛАНКА 2026: ОБНОВЛЁННЫЙ МАНИФЕСТ МАРШРУТА", level=0)
    h.alignment = WD_ALIGN_PARAGRAPH.CENTER

    sub = doc.add_paragraph()
    sub.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = sub.add_run(
        "7–20 декабря 2026 (MRIA → Побережье → Сафари → Горы → Треугольник → CMB) → Мале → Коломбо → Москва"
    )
    r.italic = True
    r.font.size = Pt(10.5)
    r.font.color.rgb = RGBColor(60, 80, 110)

    # Context / Weather Note
    p_note = doc.add_paragraph()
    r_b = p_note.add_run("Логика маршрута и погода (декабрь 2026): ")
    r_b.bold = True
    p_note.add_run(
        "В начале декабря в горах (Элла, Нувара-Элия) и Уве действуют погодные предупреждения о ливнях и оползнях, "
        "а на море возможна зыбь. Поэтому маршрут стартует на юге (спокойная лагуна Каламетии), затем идёт вдоль побережья "
        "на автобусах A2 и PickMe (Мирисса, Унаватуна/Галле — киты и 1–2 рэк-дайва). К 13 декабря погода в горах стабилизируется, "
        "и мы поднимаемся через сафари в Удавалаве в Эллу, Нувара-Элию, Канди и Сигирию, откуда улетаем из CMB на Мале (основной дайвинг и пляжи). "
        "Коломбо и ближайшие пляжи (Бентота/Негомбо) закрываются на обратном пути перед Москвой."
    )

    # 1. Brief Table of Contents
    doc.add_heading("Краткое оглавление по городам и датам", level=1)
    table = doc.add_table(rows=1, cols=5)
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    headers = ["Даты", "Ночи", "Город / Локация", "Транспорт", "Главная суть"]
    for i, text in enumerate(headers):
        table.rows[0].cells[i].text = text
    style_table_header(table.rows[0])

    toc_rows = [
        ("7–9 дек", "2", "Каламетия / Тангалле", "Трансфер из MRIA (45 мин)", "Лагуна, мангры, черепахи, утёсы"),
        ("9 дек", "—", "Диквелла / Хирикетия", "Автобус по A2 (30 мин)", "Гигантский Будда, сёрф-бухта, маяк"),
        ("9–11 дек", "2", "Мирисса", "Автобус по A2 (45 мин)", "Синие киты, снорклинг с черепахами"),
        ("11–13 дек", "2", "Унаватуна / Галле", "Автобус по A2 (45 мин)", "1–2 рэк-дайва, Форт Галле, Пагода"),
        ("13 дек", "—", "Удавалаве (транзит)", "Частный сафари-трансфер", "Слонята + джип-сафари → подъём в Эллу"),
        ("13–15 дек", "2", "Элла", "Сафари-трансфер из Галле", "Мост 9 арок, Little Adam's Peak, водопады"),
        ("15–17 дек", "2", "Нувара-Элия", "Авто (~2 ч) / поезд (если открыт)", "Хортон-Плейнс, чайные плантации, озеро"),
        ("17–18 дек", "1", "Канди", "Трансфер (~2,5 ч)", "Храм Зуба Будды, ботанический сад"),
        ("18–20 дек", "2", "Сигирия и Дамбулла", "Трансфер (~2,5 ч) → CMB (3,5 ч)", "Пещерный храм, скала Сигирия → Мале"),
        ("После Мале", "1–3", "Коломбо + Бентота/Негомбо", "E03 / E01 / PickMe", "Шопинг, крабы, пляжи и вылет в Москву"),
    ]
    for row_data in toc_rows:
        row = table.add_row().cells
        for i, val in enumerate(row_data):
            row[i].text = val
            for p in row[i].paragraphs:
                for run in p.runs:
                    run.font.size = Pt(9.5)

    doc.add_paragraph()

    # 2. Detailed city sections
    doc.add_heading("Подробный гид по этапам, точкам, транспорту и еде", level=1)
    for sec in SECTIONS:
        doc.add_heading(sec["title"], level=2)

        p_tr1 = doc.add_paragraph()
        r1 = p_tr1.add_run("Как добраться: ")
        r1.bold = True
        p_tr1.add_run(sec["transport_in"])

        p_tr2 = doc.add_paragraph()
        r2 = p_tr2.add_run("Перемещение дальше: ")
        r2.bold = True
        p_tr2.add_run(sec["transport_next"])

        p_pts_hdr = doc.add_paragraph()
        r_pts = p_pts_hdr.add_run("Точки (кликабельные ссылки на Google Карты):")
        r_pts.bold = True

        for name_en, desc in sec["points"]:
            p_pt = doc.add_paragraph(style="List Bullet")
            add_hyperlink(p_pt, maps_url(f"{name_en} Sri Lanka"), name_en)
            p_pt.add_run(f" — {desc}")

        p_hot = doc.add_paragraph()
        r_h = p_hot.add_run("Отели: ")
        r_h.bold = True
        p_hot.add_run(sec["hotels"])

        p_food = doc.add_paragraph()
        r_f = p_food.add_run("Еда и гастро-ориентиры: ")
        r_f.bold = True
        p_food.add_run(sec["food"])

    # 3. Budget summary
    doc.add_heading("Ориентир бюджета (13 ночей на Шри-Ланке, с буфером +15%)", level=1)
    b_lines = [
        "• Жильё (13 ночей, декабрь): $715 – $910 ($55–70/ночь), оплата картой онлайн.",
        "• Трансферы (MRIA→Каламетия, автобусы A2, сафари-трансфер в Эллу, горные переезды и Сигирия→CMB): $340 – $430.",
        "• Активности (киты, 1–2 дайва, сафари Удавалаве, Хортон-Плейнс, Сигирия, Канди, храмы): $360 – $450.",
        "• Еда и прочее (14 дней): $450 – $560.",
        "• Подытог: ~$1 865 – $2 350 + буфер +15% (+$280 – $350) = потолок ~$2 145 – $2 700 (наличные на автобусы и кассы: ~$300–350 в LKR).",
    ]
    for line in b_lines:
        doc.add_paragraph(line)

    # 4. Google Maps & KML section
    doc.add_heading("Список точек для Google Карт и KML-импорта", level=1)
    p_kml_info = doc.add_paragraph(
        "Все точки маршрута сохранены в файл sri_lanka_points_v2.kml в этой же папке. "
        "Чтобы загрузить их на телефон: откройте google.com/maps/d → «Создать карту» → «Импорт» → выберите sri_lanka_points_v2.kml. "
        "В приложении Google Карты на телефоне они появятся в разделе «Сохранённые» → «Карты»."
    )

    pts_table = doc.add_table(rows=1, cols=4)
    pts_table.style = "Table Grid"
    for i, txt in enumerate(["Точка (EN)", "Категория", "Координаты", "Описание"]):
        pts_table.rows[0].cells[i].text = txt
    style_table_header(pts_table.rows[0], "2E5B88")

    for name_en, query, lat, lon, cat, desc in KML_POINTS:
        row = pts_table.add_row().cells
        p_link = row[0].paragraphs[0]
        add_hyperlink(p_link, maps_url(query), name_en)
        row[1].text = cat
        row[2].text = f"{lat:.4f}, {lon:.4f}"
        row[3].text = desc
        for idx in (1, 2, 3):
            for p in row[idx].paragraphs:
                for run in p.runs:
                    run.font.size = Pt(8.5)

    doc.save(DOCX_PATH)
    print(f"DOCX saved: {DOCX_PATH}")


def build_kml():
    kml = ET.Element("kml", xmlns="http://www.opengis.net/kml/2.2")
    document = ET.SubElement(kml, "Document")
    ET.SubElement(document, "name").text = "Sri Lanka 2026 Route v2 (Kalametiya - Sigiriya - Colombo)"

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
