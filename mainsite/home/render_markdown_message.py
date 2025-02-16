import re
from markdown_it import MarkdownIt
from pygments import highlight
from pygments.lexers import get_lexer_by_name
from pygments.formatters import HtmlFormatter
from pygments.util import ClassNotFound

# Функция для подсветки синтаксиса
def highlight_code(code, lang, *args, **kwargs):
    try:
        # Получаем лексер по имени языка
        lexer = get_lexer_by_name(lang, stripall=True)
    except ClassNotFound:
        # Если язык не распознан, возвращаем текст без подсветки
        lexer = None

    if lexer:
        # Подсвечиваем код с помощью Pygments
        formatter = HtmlFormatter(nowrap=True)
        return f'<pre class="hljs"><code>{highlight(code, lexer, formatter)}</code></pre>'
    else:
        # Экранируем HTML для текстового вывода без подсветки
        escaped_code = escape_html(code)
        return f'<pre class="hljs"><code>{escaped_code}</code></pre>'

def escape_html(text):
    """Экранирование HTML-тэгов."""
    import html
    return html.escape(text)


# Функция для рендеринга математических формул
def render_math(text):
    """
    Заменяет математические выражения в Markdown на MathJax-совместимые.
    """
    # Блоковые формулы ($$...$$)
    text = re.sub(r'\$\$(.*?)\$\$', r'<div class="math">\\[\1\\]</div>', text, flags=re.DOTALL)
    
    # Встроенные формулы ($...$)
    text = re.sub(r'(?<!\\)\$(.+?)\$', r'\\(\1\\)', text)

    return text

# Получение CSS стилей для выбранной темы
def get_pygments_stylesheet(style_name='default'):
    formatter = HtmlFormatter(style=style_name)
    return formatter.get_style_defs('.hljs')

# Функция для рендеринга markdown
def render_markdown(text):
    # Настраиваем парсер Markdown
    md = MarkdownIt()
    md.options['highlight'] = highlight_code
    result_html =  md.render(text)

    stylesheet = get_pygments_stylesheet('colorful')

 # Обрабатываем формулы
    result_html = render_math(result_html)

    # Добавляем стили для подсветки кода
    stylesheet = get_pygments_stylesheet('colorful')

    # Добавляем MathJax для рендеринга формул
    mathjax_script = """
    <script type="text/javascript" async
      src="https://polyfill.io/v3/polyfill.min.js?features=es6">
    </script>
    <script type="text/javascript" async
      src="https://cdn.jsdelivr.net/npm/mathjax@3/es5/tex-mml-chtml.js">
    </script>
    """

    return f"<style>{stylesheet}</style>\n{result_html}\n{mathjax_script}"
