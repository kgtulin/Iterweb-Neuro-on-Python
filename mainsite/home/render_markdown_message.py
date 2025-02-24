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

# Получение CSS стилей для выбранной темы
def get_pygments_stylesheet(style_name='default'):
    formatter = HtmlFormatter(style=style_name)
    return formatter.get_style_defs('.hljs')

def escape_underscores(text):
    """Экранирование символа '_' в формулах."""
    # Экранирование символа '_' в блоках $
    text = re.sub(r'(\$.+?\$)', lambda m: m.group(0).replace('_', '\\_'), text)
    # Экранирование символа '_' в блоках \(
    text = re.sub(r'(\\(.+?\\))', lambda m: m.group(0).replace('_', '\\_'), text)
    # Экранирование символа '_' в блоках \[
    text = re.sub(r'(\\[.+?\\])', lambda m: m.group(0).replace('_', '\\_'), text)
    return text

def escape_latex_symbols(text):
    # Функция для экранирования текста вне блоков `...`
    def escape_outside_blocks(match):
        # Извлечение текста вне блоков ```
        outside_block_text = match.group(1)
        # Экранирование необходимых символов
        outside_block_text = outside_block_text.replace(r'\[', r'\\[')
        outside_block_text = outside_block_text.replace(r'\]', r'\\]')
        outside_block_text = outside_block_text.replace(r'\(', r'\\(')
        outside_block_text = outside_block_text.replace(r'\)', r'\\)')
        return outside_block_text

    # Регулярное выражение для поиска блока, заключенного в ```
    blocks = re.findall(r'```.+?```', text, re.DOTALL)
    marker = '@@@'
    for i, block in enumerate(blocks):
        text = text.replace(block, f"{marker}{i}{marker}")

    # Выполняем экранирование на текстах вне блоков ```
    text = re.sub(rf"(.*?)(?={marker}|$)", escape_outside_blocks, text, flags=re.DOTALL)

    # Восстанавливаем оригинальные блоки из маркеров
    for i, block in enumerate(blocks):
        text = text.replace(f"{marker}{i}{marker}", block)
    
    return text

# Функция для рендеринга markdown
def render_markdown(text):

    text = escape_latex_symbols(escape_underscores(text))

    # Настраиваем парсер Markdown
    md = MarkdownIt()
    md.options['highlight'] = highlight_code
    result_html =  md.render(text)

    stylesheet = get_pygments_stylesheet('colorful')

    mathjax_script = """
    <script>
        MathJax = {
            tex: {
                inlineMath: [['$', '$'], ['\\\\(', '\\\\)']],
                displayMath: [['$$', '$$'], ['\\\\[', '\\\\]']]
            },
            svg: {
                fontCache: 'global'
            }
        };
    </script>
    <script type="text/javascript" id="MathJax-script" async
      src="https://cdn.jsdelivr.net/npm/mathjax@3/es5/tex-mml-chtml.js"></script>
    """

    return f"<style>{stylesheet}</style>\n{mathjax_script}\n{result_html}"