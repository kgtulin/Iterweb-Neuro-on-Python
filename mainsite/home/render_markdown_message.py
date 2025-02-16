import markdown
from pygments import formatters
from markdown.extensions.codehilite import CodeHiliteExtension
from pygments.formatters import HtmlFormatter


def render_markdown(text):
    # Преобразование Markdown в HTML с подсветкой синтаксиса
    html = markdown.markdown(
        text,
        extensions=[CodeHiliteExtension(linenums=True, css_class='highlight')]
    )

    # Получение CSS стилей для подсветки
    formatter = HtmlFormatter()
    css_string = formatter.get_style_defs('.highlight')

    # Вывод преобразованного HTML
    return f"{html}<style>{css_string}</style>"