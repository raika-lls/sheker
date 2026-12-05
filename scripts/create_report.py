from pathlib import Path
import json
from docx import Document
from docx.shared import Inches, Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT
from docx.enum.section import WD_SECTION_START
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.enum.style import WD_STYLE_TYPE

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / 'report_assets'
OUT = ROOT / 'LAB8_Report_Orynbek_Arailym.docx'


def shade(cell, fill):
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = tc_pr.find(qn('w:shd'))
    if shd is None:
        shd = OxmlElement('w:shd')
        tc_pr.append(shd)
    shd.set(qn('w:fill'), fill)


def set_cell_border(cell, color='D9D9D9', size='4'):
    tc = cell._tc
    tcPr = tc.get_or_add_tcPr()
    borders = tcPr.first_child_found_in('w:tcBorders')
    if borders is None:
        borders = OxmlElement('w:tcBorders')
        tcPr.append(borders)
    for edge in ('top', 'left', 'bottom', 'right', 'insideH', 'insideV'):
        tag = 'w:' + edge
        element = borders.find(qn(tag))
        if element is None:
            element = OxmlElement(tag)
            borders.append(element)
        element.set(qn('w:val'), 'single')
        element.set(qn('w:sz'), size)
        element.set(qn('w:space'), '0')
        element.set(qn('w:color'), color)


def set_cell_text(cell, text, bold=False, size=10, color='000000'):
    cell.text = ''
    p = cell.paragraphs[0]
    p.paragraph_format.space_after = Pt(0)
    p.paragraph_format.line_spacing = 1.0
    r = p.add_run(str(text))
    r.bold = bold
    r.font.name = 'Times New Roman'
    r._element.rPr.rFonts.set(qn('w:eastAsia'), 'Times New Roman')
    r.font.size = Pt(size)
    r.font.color.rgb = RGBColor.from_string(color)
    cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER


def make_table(doc, headers, rows, widths=None):
    table = doc.add_table(rows=1, cols=len(headers))
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.style = 'Table Grid'
    table.autofit = False
    for i, h in enumerate(headers):
        set_cell_text(table.rows[0].cells[i], h, True, 10, 'FFFFFF')
        shade(table.rows[0].cells[i], '5C4033')
    for ridx, row in enumerate(rows):
        cells = table.add_row().cells
        for i, value in enumerate(row):
            set_cell_text(cells[i], value, False, 9)
            if ridx % 2 == 1:
                shade(cells[i], 'F5F0EC')
    for row in table.rows:
        for i, cell in enumerate(row.cells):
            set_cell_border(cell)
            if widths:
                cell.width = Inches(widths[i])
    doc.add_paragraph().paragraph_format.space_after = Pt(2)
    return table


def add_caption(doc, number, text):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(2)
    p.paragraph_format.space_after = Pt(8)
    r = p.add_run(f'Сурет {number}. {text}')
    r.italic = True
    r.font.name = 'Times New Roman'
    r._element.rPr.rFonts.set(qn('w:eastAsia'), 'Times New Roman')
    r.font.size = Pt(10)


def add_image(doc, filename, number, caption, width=6.2):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(4)
    p.paragraph_format.space_after = Pt(2)
    p.add_run().add_picture(str(ASSETS / filename), width=Inches(width))
    add_caption(doc, number, caption)


def add_para(doc, text, bold_start=None):
    p = doc.add_paragraph()
    p.paragraph_format.first_line_indent = Cm(1.25)
    p.paragraph_format.line_spacing = 1.15
    p.paragraph_format.space_after = Pt(6)
    if bold_start and text.startswith(bold_start):
        r = p.add_run(bold_start)
        r.bold = True
        r.font.name = 'Times New Roman'
        r._element.rPr.rFonts.set(qn('w:eastAsia'), 'Times New Roman')
        r.font.size = Pt(12)
        r2 = p.add_run(text[len(bold_start):])
        r2.font.name = 'Times New Roman'
        r2._element.rPr.rFonts.set(qn('w:eastAsia'), 'Times New Roman')
        r2.font.size = Pt(12)
    else:
        r = p.add_run(text)
        r.font.name = 'Times New Roman'
        r._element.rPr.rFonts.set(qn('w:eastAsia'), 'Times New Roman')
        r.font.size = Pt(12)
    return p


def add_bullet(doc, text):
    p = doc.add_paragraph(style='List Bullet')
    p.paragraph_format.left_indent = Cm(1.25)
    p.paragraph_format.space_after = Pt(3)
    r = p.add_run(text)
    r.font.name = 'Times New Roman'
    r._element.rPr.rFonts.set(qn('w:eastAsia'), 'Times New Roman')
    r.font.size = Pt(12)


def heading(doc, text, level=1):
    p = doc.add_heading(text, level=level)
    p.paragraph_format.keep_with_next = True
    p.paragraph_format.space_before = Pt(10 if level == 1 else 6)
    p.paragraph_format.space_after = Pt(6)
    return p


def add_page_number(paragraph):
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = paragraph.add_run()
    fld = OxmlElement('w:fldSimple')
    fld.set(qn('w:instr'), 'PAGE')
    run._r.append(fld)


def make_load_chart(summary):
    existing = ROOT / 'report_assets' / 'load_chart.png'
    if existing.exists():
        return existing
    raise FileNotFoundError('load_chart.png must be generated before the report')
    '''
    rows = summary['scenarios']
    users = [r['users'] for r in rows]
    avg = [r['average_ms'] for r in rows]
    p95 = [r['p95_ms'] for r in rows]
    rps = [r['rps'] for r in rows]
    fig, ax1 = plt.subplots(figsize=(8, 4.2), dpi=180)
    ax1.plot(users, avg, marker='o', color='#5c4033', linewidth=2, label='Орташа жауап')
    ax1.plot(users, p95, marker='s', color='#a66a4d', linewidth=2, label='P95')
    ax1.set_xlabel('Виртуалды пайдаланушылар саны')
    ax1.set_ylabel('Жауап уақыты, мс')
    ax1.set_xticks(users)
    ax1.grid(alpha=.25)
    ax2 = ax1.twinx()
    ax2.plot(users, rps, marker='^', color='#2d6a4f', linewidth=2, label='Throughput')
    ax2.set_ylabel('Сұраныс саны, req/s')
    lines, labels = ax1.get_legend_handles_labels()
    lines2, labels2 = ax2.get_legend_handles_labels()
    ax1.legend(lines + lines2, labels + labels2, loc='upper left', frameon=False)
    fig.tight_layout()
    path = ROOT / 'report_assets' / 'load_chart.png'
    fig.savefig(path, bbox_inches='tight')
    plt.close(fig)
    return path
    '''


def main():
    summary = json.loads((ROOT / 'reports' / 'load' / 'summary.json').read_text(encoding='utf-8'))
    chart = make_load_chart(summary)
    doc = Document()
    section = doc.sections[0]
    section.top_margin = Cm(2)
    section.bottom_margin = Cm(2)
    section.left_margin = Cm(2.5)
    section.right_margin = Cm(1.5)
    for style_name in ('Normal', 'Body Text', 'List Bullet', 'Caption'):
        style = doc.styles[style_name]
        style.font.name = 'Times New Roman'
        style._element.rPr.rFonts.set(qn('w:eastAsia'), 'Times New Roman')
        style.font.size = Pt(12)
        style.font.color.rgb = RGBColor(0, 0, 0)
    for style_name, size in (('Title', 18), ('Heading 1', 15), ('Heading 2', 13)):
        style = doc.styles[style_name]
        style.font.name = 'Times New Roman'
        style._element.rPr.rFonts.set(qn('w:eastAsia'), 'Times New Roman')
        style.font.size = Pt(size)
        style.font.bold = True
        style.font.color.rgb = RGBColor(0, 0, 0)

    footer = section.footer.paragraphs[0]
    footer.text = 'ASFIS 3259 — Ақпараттық жүйелердің қолданбалы бағдарламалық жасақтамасы'
    footer.runs[0].font.name = 'Times New Roman'
    footer.runs[0].font.size = Pt(9)
    footer.runs[0].font.color.rgb = RGBColor(90, 90, 90)
    add_page_number(section.footer.add_paragraph())

    # Cover
    for _ in range(3):
        doc.add_paragraph()
    p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run('АСТАНА ХАЛЫҚАРАЛЫҚ УНИВЕРСИТЕТІ')
    r.bold = True; r.font.name = 'Times New Roman'; r.font.size = Pt(14)
    p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run('Ақпараттық технологиялар және инженерия жоғары мектебі')
    r.font.name = 'Times New Roman'; r.font.size = Pt(12)
    for _ in range(3): doc.add_paragraph()
    p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run('ЕСЕП')
    r.bold = True; r.font.name = 'Times New Roman'; r.font.size = Pt(18)
    p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run('№8 зертханалық жұмыс')
    r.bold = True; r.font.name = 'Times New Roman'; r.font.size = Pt(15)
    p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run('Кешенді интеграциялық, жүктемелік және қауіпсіздік тестілеуі')
    r.font.name = 'Times New Roman'; r.font.size = Pt(13)
    for _ in range(4): doc.add_paragraph()
    cover = doc.add_table(rows=4, cols=2); cover.alignment = WD_TABLE_ALIGNMENT.RIGHT
    cover.style = 'Table Grid'
    for row, (a, b) in zip(cover.rows, [('Пән оқытушысы:', 'Мусайф Маржан'), ('Студент:', 'Орынбек Арайлым'), ('Тобы:', 'ИС24-А'), ('Пән:', 'ASFIS 3259')]):
        set_cell_text(row.cells[0], a, True, 12); set_cell_text(row.cells[1], b, False, 12)
        for cell in row.cells: set_cell_border(cell, 'FFFFFF', '0')
    for _ in range(4): doc.add_paragraph()
    p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run('Астана, 2026')
    r.font.name = 'Times New Roman'; r.font.size = Pt(12)
    doc.add_page_break()

    heading(doc, 'Мазмұны', 1)
    for item in ['1. Жобаның мақсаты және пәндік саласы', '2. Жобаны әзірлеу кезеңдері', '3. Жүйе архитектурасы', '4. Деректер қоры', '5. Негізгі функциялар және рөлдер', '6. REST API интеграциясы', '7. Тестілеу нәтижелері', '8. Жүктемелік тестілеу', '9. GitHub және CI/CD', '10. Қауіпсіздік және шектеулер', 'Қорытынды', 'Пайдаланылған дереккөздер']:
        add_bullet(doc, item)

    heading(doc, '1. Жобаның мақсаты және пәндік саласы')
    add_para(doc, 'Жобаның мақсаты — «Шекер» кондитерлік дүкеніне арналған интернет-жүйені әзірлеу және оның тұрақтылығын кешенді түрде тексеру. Жүйе торттар мен начинкаларды көрсетуге, қолданушыны тіркеуге, тапсырыс жасауға және әкімшіге тапсырыстар мен қаржы көрсеткіштерін бақылауға мүмкіндік береді.')
    add_para(doc, 'Есеп ASFIS 3259 «Ақпараттық жүйелердің қолданбалы бағдарламалық жасақтамасы» пәнінің силлабусындағы архитектура, деректер қоры, CRUD, аутентификация, REST API, Git, қауіпсіздік және тестілеу тақырыптарына сәйкес дайындалды. Оқытушы: Мусайф Маржан. Студент: Орынбек Арайлым, ИС24-А.')
    make_table(doc, ['Сипаттама', 'Мәні'], [('Пәндік сала', 'Кондитерлік өнімдерге тапсырыс беру'), ('Негізгі пайдаланушы', 'Клиент'), ('Арнайы рөл', 'Әкімші'), ('Негізгі нәтиже', 'Қауіпсіз, тестіленген веб-жүйе')], [2.2, 4.2])

    heading(doc, '2. Жобаны әзірлеу кезеңдері')
    add_para(doc, 'Жоба бірізді кезеңдермен орындалды. Алдымен пәндік сала мен пайдаланушы сценарийлері анықталды. Содан кейін бастапқы интерфейс пен фотосуреттер сақталып, Flask сервері мен SQLite базасы байланыстырылды. Кейін CRUD операциялары, тіркелу, кіру, рөлдер, API валидациясы және әкімшілік бет қосылды. Соңғы кезеңде интеграциялық, қауіпсіздік, визуалды және жүктемелік тесттер жүргізіліп, GitHub Actions арқылы автоматты тексеру бапталды.')
    make_table(doc, ['Кезең', 'Орындалған жұмыс', 'Нәтиже'], [('1', 'Талаптарды және пайдаланушы рөлдерін анықтау', 'Клиент және әкімші сценарийлері'), ('2', 'UI/UX және бейімделгіш беттерді сақтау', 'Дизайн, фотосуреттер, 3D бет сақталды'), ('3', 'Flask backend және SQLite қосу', 'REST маршруттары және деректер моделі'), ('4', 'CRUD, аутентификация және RBAC', 'Қорғалған тапсырыс және админ функциялары'), ('5', 'Тестілеу және CI/CD', '59 тест, жүктеме есебі, GitHub Actions')], [0.5, 3.1, 2.8])
    add_image(doc, '02_dependencies.png', 1, 'Қажетті кітапханаларды виртуалды ортаға орнату кезеңі.', 6.1)

    heading(doc, '3. Жүйе архитектурасы')
    add_para(doc, 'Жүйе клиент-серверлік веб-архитектура бойынша құрылған. Frontend HTML, CSS және JavaScript арқылы жұмыс істейді. Backend Flask маршруттарды, аутентификацияны, валидацияны және тапсырыс логикасын орындайды. SQLite деректерді сақтайды. Әкімшілік бет тек серверлік рөл тексеруінен кейін ашылады.')
    make_table(doc, ['Компонент', 'Технология', 'Міндеті'], [('Frontend', 'HTML, CSS, JavaScript', 'Каталог, профиль, корзина, төлем сценарийі'), ('Backend', 'Python, Flask, Waitress', 'API, сессия, рөлдер, бизнес-логика'), ('Database', 'SQLite, WAL', 'Қолданушылар, өнімдер, тапсырыстар, шығындар'), ('Testing', 'pytest, requests, Locust, Bandit', 'Функционалдық, API, жүктеме, қауіпсіздік'), ('CI/CD', 'GitHub Actions', 'Push және pull request кезінде автоматты тексеру')], [1.2, 1.8, 3.2])
    add_para(doc, 'Деректер алмасу тізбегі: клиент браузері → Flask REST API → валидация және рөл тексеруі → SQLite → JSON немесе HTML жауап. Бұл бөлу frontend пен backend тәуелсіздігін және тестілеудің ыңғайлылығын қамтамасыз етеді.')
    add_image(doc, '08_login.png', 2, 'Клиент пен әкімшіге ортақ кіру терезесі. Рөл сервер жағында анықталады.', 6.1)

    heading(doc, '4. Деректер қоры')
    add_para(doc, 'Деректер қоры реляциялық модельде құрылған. Негізгі кестелер біріншілік кілтпен байланысады. `order_items` кестесі тапсырыс пен начинка арасындағы көпке-көп қатынасты аралық кесте ретінде орындайды. `users` кестесіндегі role өрісі RBAC моделін іске асырады. Тапсырыс қайталанбауы үшін user_id және request_key бойынша бірегей индекс қосылған.')
    make_table(doc, ['Кесте', 'Негізгі өрістер', 'Мақсаты'], [('users', 'id, email, password_hash, role', 'Тіркелу, кіру, рөлдер'), ('cakes', 'id, code, name, image', 'Торттар каталогы'), ('fillings', 'id, code, name, price', 'Начинка және серверлік баға'), ('orders', 'id, user_id, total_price, status', 'Тапсырыс тақырыбы'), ('order_items', 'order_id, filling_code, qty, price', 'Тапсырыс құрамындағы позициялар'), ('expenses', 'id, name, amount', 'Әкімшілік шығындар')], [1.3, 2.4, 2.5])
    add_image(doc, '01_database.png', 3, 'DB Browser for SQLite бағдарламасындағы деректер қорының кестелері мен индекстері.', 6.6)
    add_para(doc, 'Скриншотта cakes, expenses, fillings, order_items, orders және users кестелері, сондай-ақ тапсырысқа арналған екі индекс көрсетілген. Бұл құрылым силлабустың ER-модель, тұтастық шектеулері және индекстер тақырыптарына сәйкес келеді.')

    heading(doc, '5. Негізгі функциялар және рөлдер')
    make_table(doc, ['Рөл', 'Қолжетімді әрекеттер'], [('Клиент', 'Тіркелу, кіру, профильді өзгерту, каталогты көру, тапсырыс беру, өз тапсырыстарын көру'), ('Әкімші', 'Клиент функциялары және барлық тапсырыстарды көру, статус өзгерту, жою, қаржы беті'), ('Жүйе', 'Парольді хештеу, CSRF тексеруі, бағаны серверде есептеу, қате жауаптары')], [1.4, 4.8])
    add_para(doc, 'Клиент «Войти» батырмасы арқылы тіркеледі немесе кіреді. Әкімші де сол терезені пайдаланады, бірақ сервердегі role мәні admin болғанда `/finance` және `/orders.html` беттеріне рұқсат алады. Браузерден жіберілген баға сенімді дерек ретінде қабылданбайды, жалпы сома SQLite каталогы бойынша қайта есептеледі.')

    heading(doc, '6. REST API интеграциясы')
    make_table(doc, ['Әдіс', 'Endpoint', 'Нәтиже'], [('GET', '/api/auth/session', 'Сессия және CSRF токені'), ('POST', '/api/auth/register', 'Клиентті тіркеу'), ('POST', '/api/auth/login', 'Аутентификация'), ('GET', '/api/fillings', 'Начинка каталогы'), ('GET', '/api/orders', 'Рөлге қарай тапсырыстар'), ('POST', '/api/orders', 'Жаңа тапсырыс'), ('PUT', '/api/orders/<id>', 'Әкімші тапсырыс статусын өзгертеді'), ('DELETE', '/api/orders/<id>', 'Әкімші тапсырысты жояды'), ('POST', '/api/orders/<id>/payment', 'Оқу төлемін тіркеу')], [0.7, 2.6, 2.9])
    add_para(doc, 'API қате жағдайларда 400, 401, 403, 404, 409 және 429 кодтарын қайтарады. Барлық өзгерту сұраныстарында CSRF токені тексеріледі. Қайталап басудан қорғау үшін Idempotency-Key қолданылады.')
    add_image(doc, '06_integration.png', 4, 'REST API интеграциялық тесттерінің нәтижесі: 8 тест сәтті орындалды.', 6.5)

    heading(doc, '7. Тестілеу нәтижелері')
    add_para(doc, 'Тестілеу силлабусындағы CRUD, авторизация, валидация, API, қауіпсіздік және UX талаптарын қамтыды. Негізгі толық іске қосуда 59 тесттің барлығы сәтті өтті.')
    make_table(doc, ['Тест бағыты', 'Қамтылған жағдайлар', 'Нәтиже'], [('Core және CRUD', 'Баға, шекаралық qty, SQLite commit және rollback', '29 тест сәтті'), ('Security', 'Қате пароль, рөл, CSRF, SQL injection, XSS, rate limit', '21 тест сәтті'), ('Integration', 'GET, POST, PUT, DELETE, JSON және public pages', '8 тест сәтті'), ('Preservation', 'Фотосурет, CSS, 3D модель және бастапқы стиль', '1 тест сәтті'), ('Барлығы', 'Толық test suite', '59 passed')], [1.5, 3.5, 1.2])
    add_image(doc, '05_tests_passed.png', 5, 'pytest толық іске қосылғаннан кейінгі қорытынды: 59 тест сәтті.', 6.6)
    add_image(doc, '06_integration.png', 6, 'API интеграциялық тесттері: 8 passed.', 6.3)
    add_image(doc, '03_preservation.png', 7, 'Бастапқы фотосуреттер мен дизайн файлдарының өзгермегенін тексеру: 1 passed.', 6.2)
    add_image(doc, '07_bandit.png', 8, 'Bandit статикалық талдауы: No issues identified.', 6.1)

    heading(doc, '8. Жүктемелік тестілеу')
    add_para(doc, 'Locust көмегімен localhost-тағы Waitress серверіне төрт сценарий орындалды. Әр сценарий бөлек тест базасымен іске қосылды. Пайдаланушы каталогты қарайды, өз тапсырыстарын сұрайды, тапсырыс жасайды және оқу төлемін орындайды.')
    load_rows = []
    for x in summary['scenarios']:
        load_rows.append((x['users'], f"{x['duration_s']} с", x['requests'], x['failures'], f"{x['average_ms']:.1f}", f"{x['p95_ms']:.1f}", f"{x['rps']:.1f}"))
    make_table(doc, ['Пайдаланушы', 'Уақыт', 'Сұраныс', 'Қате', 'Орташа мс', 'P95 мс', 'req/s'], load_rows, [0.8, 0.8, 1.0, 0.7, 1.0, 0.8, 0.9])
    add_image(doc, 'load_chart.png', 9, 'Жүктеме артқандағы жауап уақыты және throughput көрсеткіштері.', 6.4)
    add_para(doc, 'Барлық төрт сценарийде қате сұраныстар саны нөл болды. 50 пайдаланушыда жауап уақыты өсті, ал 100 пайдаланушыда P95 97 мс және CPU орташа жүктемесі 113% болды. Келесі кезеңде PostgreSQL, қосылымдар пулы, каталог кэші және кезек жүйесі өнімділікті арттыра алады.')

    heading(doc, '9. GitHub және CI/CD')
    add_para(doc, 'Жоба GitHub репозиторийінде сақталды. `lab8` тармағында код, тесттер, есеп және GitHub Actions конфигурациясы орналастырылды. `.github/workflows/test.yml` push, pull request және қолмен іске қосылған кезде Python ортасын дайындайды, pytest пен Bandit орындайды және нәтижелерді artifact ретінде сақтайды.')
    make_table(doc, ['GitHub бөлігі', 'Қызметі'], [('Repository', 'Жоба коды мен есепті сақтау'), ('Branch lab8', '№8 зертханалық жұмысқа дайын нұсқа'), ('Commit', 'Өзгерістер тарихын сақтау'), ('Actions', 'Тесттерді автоматты іске қосу'), ('Reports', 'JUnit, Bandit және Locust нәтижелерін сақтау')], [1.8, 4.4])
    add_para(doc, 'CI/CD тексеруі жасыл нәтижемен аяқталды. Бұл кодтың әр өзгерістен кейін автоматты түрде тексерілетінін көрсетеді.')
    add_image(doc, '08_github.png', 10, 'GitHub репозиторийіндегі lab8 тармағы, Actions және өзгерістер тарихы.', 6.6)

    heading(doc, '10. Қауіпсіздік және шектеулер')
    make_table(doc, ['Қауіп', 'Қорғану тәсілі'], [('Рұқсатсыз әкімші беті', 'Сервердегі role тексеруі, 403 жауап'), ('Парольдің ашық сақталуы', 'Werkzeug password hash'), ('CSRF сұранысы', 'Сессияға байланысты CSRF токені'), ('SQL injection', 'Параметрленген SQL сұраныстары'), ('XSS', 'Jinja autoescape және HTML экранирлеу'), ('Қайталап тапсырыс жіберу', 'Idempotency-Key және бірегей индекс')], [2.0, 4.2])
    add_para(doc, 'Жоба оқу мақсатында жасалды. Төлем бөлімі нақты ақша алмайды, тек таңдалған банк әдісін сақтайды. Өндірістік ортада HTTPS, тұрақты құпия кілт, резервтік көшіру және PostgreSQL қолдану қажет.')

    heading(doc, 'Қорытынды')
    add_para(doc, '«Шекер» жүйесі пән силлабусындағы қолданбалы ақпараттық жүйенің негізгі кезеңдерін көрсетті: талаптарды анықтау, интерфейсті сақтау, Flask backend әзірлеу, SQLite деректер қорын жобалау, CRUD және RBAC қосу, REST API жасау, қауіпсіздік пен жүктемені тексеру және GitHub Actions арқылы автоматтандыру. Нәтижесінде бастапқы визуалды дизайн сақталған, API және база арқылы жұмыс істейтін, рөлдермен қорғалған және 59 автоматты тесттен өткен веб-жүйе алынды.')

    heading(doc, 'Пайдаланылған дереккөздер')
    sources = [
        '1. Flask Documentation, https://flask.palletsprojects.com/en/stable/',
        '2. Python sqlite3 Documentation, https://docs.python.org/3/library/sqlite3.html',
        '3. pytest Documentation, https://docs.pytest.org/en/stable/',
        '4. Locust Documentation, https://docs.locust.io/en/stable/',
        '5. GitHub Actions Documentation, https://docs.github.com/en/actions',
        '6. SQLite Documentation, https://www.sqlite.org/docs.html',
    ]
    for source in sources: add_bullet(doc, source)

    doc.core_properties.title = '№8 зертханалық жұмыс — Шекер'
    doc.core_properties.author = 'Орынбек Арайлым'
    doc.core_properties.subject = 'ASFIS 3259'
    doc.save(OUT)
    print(OUT)


if __name__ == '__main__':
    main()
