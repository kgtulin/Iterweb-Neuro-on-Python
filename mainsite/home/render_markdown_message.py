from markdown_it import MarkdownIt
from markdown_it.token import Token
from pygments import highlight
from pygments.lexers import get_lexer_by_name
from pygments.formatters import HtmlFormatter
from pygments.util import ClassNotFound

# Функция для подсветки синтаксиса
def highlight_code(code, lang, *args, **kwargs):
    if lang == 'latex':
        # Обработка блоков LaTeX
        return f'\\[ {code.strip()} \\]'
    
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

# Плагин для обработки математических формул
def latex_plugin(md, self):
    def inline_latex(state, silent):
        pos = state.pos
        if state.src[pos:pos + 2] != '\\(':
            return False

        match = state.src.find('\\)', pos + 2)
        if match == -1:
            return False

        if not silent:
            token = state.push('latex_inline', 'math', 0)
            token.content = state.src[pos + 2:match]

        state.pos = match + 2
        return True

    def block_latex(state, startLine, endLine, silent):
        pos = state.bMarks[startLine] + state.tShift[startLine]
        max_pos = state.eMarks[startLine]

        if state.src[pos:pos + 2] != '\\[':
            return False

        nextLine = startLine
        while nextLine < endLine:
            nextLine += 1
            line_pos = state.bMarks[nextLine] + state.tShift[nextLine]
            if state.src[line_pos:line_pos + 2] == '\\]':
                break

        if nextLine == endLine:
            return False

        if silent:
            return True

        state.line = nextLine + 1

        token = state.push('latex_block', 'math', 0)
        token.block = True
        token.content = state.src[pos + 2:state.bMarks[nextLine]].strip()
        token.map = [startLine, state.line]

        return True

    md.inline.ruler.after('escape', 'latex_inline', inline_latex)
    md.block.ruler.before('fence', 'latex_block', block_latex)
    md.renderer.rules['latex_inline'] = lambda tokens, idx, options, env, self: f'\\({tokens[idx].content}\\)'
    md.renderer.rules['latex_block'] = lambda tokens, idx, options, env, self: f'<div class="latex-block">\\[{tokens[idx].content}\\]</div>'

# Функция для рендеринга markdown
def render_markdown(text):
    # Настраиваем парсер Markdown
    md = MarkdownIt().use(latex_plugin)

    md.options['highlight'] = highlight_code
    result_html = md.render(text)

    stylesheet = get_pygments_stylesheet('colorful')
    mathjax_script = """
    <script>
        MathJax = {
            tex: {
                inlineMath: [['$', '$'], ['\\(', '\\)']],
                displayMath: [['$$', '$$'], ['\\[', '\\]']]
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