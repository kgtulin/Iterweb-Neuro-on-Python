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
        return f'$$ {code.strip()} $$'
    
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

# Функция для рендеринга markdown
def render_markdown(text):
    # Настраиваем парсер Markdown
    md = MarkdownIt()

    def latex_block_plugin(md):
        def latex_block(state, startLine, endLine, silent):
            pos = state.bMarks[startLine] + state.tShift[startLine]
            max_pos = state.eMarks[startLine]

            if state.src[pos:pos + 3] != '```':
                return False

            pos += 3
            if state.src[pos:pos + 5] != 'latex':
                return False

            pos += 5
            if silent:
                return True

            # Match end of block
            nextLine = startLine
            while nextLine < endLine:
                nextLine += 1
                if state.src[state.bMarks[nextLine]:state.eMarks[nextLine]].strip() == '```':
                    break

            state.line = nextLine + 1

            token = state.push('latex_block', 'math', 0)
            token.block = True
            token.content = state.getLines(startLine + 1, nextLine, 0, True)
            token.map = [startLine, state.line]

            return True

        md.block.ruler.before('fence', 'latex_block', latex_block)

    def latex_block_renderer(tokens, idx, options, env):
        token = tokens[idx]
        return f'<div class="latex-block">$$ {token.content.strip()} $$</div>'

    md.use(latex_block_plugin)
    
    md.add_render_rule('latex_block', latex_block_renderer)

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