from markdown_it import MarkdownIt
from pygments import highlight
from pygments.lexers import get_lexer_by_name
from pygments.formatters import HtmlFormatter
from pygments.util import ClassNotFound

from home.tools import conlog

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

def math_renderer(tokens, idx, options, env):
    """Рендерер для блочных формул"""
    content = tokens[idx].content.strip()
    return f'<div>\\[{content}\\]</div>'  # MathJax требует \[...\] в <div>



def math_plugin(md):
    """Плагин для обработки LaTeX."""
    def parse_math(state, silent):
        src = state.src[state.pos:]
        if src.startswith("$$"):
            end_marker = src.find("$$", 2)
            if end_marker != -1:
                if not silent:
                    content = src[2:end_marker].strip()
                    token = state.push('math_block', '', 0)
                    token.content = content
                state.pos += end_marker + 2
                return True
        return False

    md.inline.ruler.after('escape', 'math', parse_math)
    md.renderer.rules["math_block"] = math_renderer  # Исправленная привязка рендерера


def inline_math_renderer(tokens, idx, options, env):
    content = tokens[idx].content.strip()
    return f'${content}$'


def render_markdown(text):
    md = MarkdownIt("commonmark")
    md.options['highlight'] = highlight_code
    md.use(math_plugin)  # Подключаем исправленный плагин

    result_html = md.render(text)
    stylesheet = get_pygments_stylesheet('colorful')

    html_output = f"""
        <style>{stylesheet}</style>
        <script type="text/javascript">
            MathJax = {{
                tex: {{ inlineMath: [['$', '$']], displayMath: [['\\[', '\\]']] }},
                svg: {{ fontCache: 'global' }}
            }};
            
            document.addEventListener("DOMContentLoaded", () => {{
                if (window.MathJax) {{
                    MathJax.typesetPromise();
                }}
            }});


        </script>
        <script type="text/javascript" id="MathJax-script" async src="https://cdn.jsdelivr.net/npm/mathjax@3/es5/tex-mml-chtml.js"></script>
        {result_html}
    """
    return html_output