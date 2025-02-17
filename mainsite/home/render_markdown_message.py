from markdown_it import MarkdownIt
from markdown_it.token import Token
from pygments import highlight
from pygments.lexers import get_lexer_by_name
from pygments.formatters import HtmlFormatter
from pygments.util import ClassNotFound

def highlight_code(code, lang, *args, **kwargs):
    try:
        lexer = get_lexer_by_name(lang, stripall=True)
    except ClassNotFound:
        lexer = None

    if lexer:
        formatter = HtmlFormatter(nowrap=True)
        return f'<pre class="hljs"><code>{highlight(code, lexer, formatter)}</code></pre>'
    else:
        escaped_code = escape_html(code)
        return f'<pre class="hljs"><code>{escaped_code}</code></pre>'

def escape_html(text):
    import html
    return html.escape(text)

def get_pygments_stylesheet(style_name='default'):
    formatter = HtmlFormatter(style=style_name)
    return formatter.get_style_defs('.hljs')

def render_markdown(text):
    md = MarkdownIt("commonmark")
    md.options['highlight'] = highlight_code

    # Добавление поддержки MathJax (LaTeX)
    md.use(lambda md: md.inline.ruler.after('escape', 'math', lambda state, silent: parse_math(state, silent)))

    result_html = md.render(text)
    stylesheet = get_pygments_stylesheet('colorful')

    mathjax_script = """
    <script type="text/javascript" id="MathJax-script" async
      src="https://cdn.jsdelivr.net/npm/mathjax@3/es5/tex-mml-chtml.js"></script>
    """

    return f"<style>{stylesheet}</style>\n{mathjax_script}\n{result_html}"

def parse_math(state, silent):
    src = state.src[state.pos:]
    if src.startswith("$$"):
        end_marker = src.find("$$", 2)
        if end_marker != -1:
            if not silent:
                content = src[2:end_marker]
                token = state.push('math_block', 'math', 0)
                token.content = content
            state.pos += end_marker + 2
            return True
        return False
    return False