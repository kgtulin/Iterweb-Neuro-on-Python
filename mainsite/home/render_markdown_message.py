from markdown_it import MarkdownIt
from pygments import highlight
from pygments.lexers import get_lexer_by_name
from pygments.formatters import HtmlFormatter
from pygments.util import ClassNotFound
import re

# Функция для подсветки синтаксиса
def highlight_code(code, lang, *args, **kwargs):
    if lang == 'latex':
        return render_latex(code)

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

def render_latex(code):
    """Рендеринг LaTeX кода с использованием MathJax."""
    # Удаляем начальные и конечные символы $$ и оборачиваем в div для MathJax
    latex_code = re.sub(r'^\$\$', '', code.strip())
    latex_code = re.sub(r'\$\$$', '', latex_code)
    return f'<div class="mathjax-latex">$$ {latex_code} $$</div>'

def escape_html(text):
    """Экранирование HTML-тэгов."""
    import html
    return html.escape(text)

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

    # Добавляем скрипт MathJax для рендеринга LaTeX
    mathjax_script = """
    <script type="text/javascript" async
        src="https://cdnjs.cloudflare.com/ajax/libs/mathjax/3.2.0/es5/tex-mml-chtml.js">
    </script>
    """

    return f"<style>{stylesheet}</style>\n{mathjax_script}\n{result_html}"