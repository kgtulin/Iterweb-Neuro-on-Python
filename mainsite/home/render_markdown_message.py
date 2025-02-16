import markdown2
from pygments import formatters

def render_markdown(text):
    # Преобразование Markdown в HTML с подсветкой синтаксиса
    html = markdown2.markdown(text, extras=["fenced-code-blocks", "code-friendly", "highlightjs-lang"])

    # Получение CSS стилей для подсветки
    formatter = formatters.HtmlFormatter()
    css_string = formatter.get_style_defs('.codehilite')

    # Вывод преобразованного HTML
    return f"{html}<style>{css_string}</style>"