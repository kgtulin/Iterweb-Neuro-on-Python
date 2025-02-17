from markdown_it import MarkdownIt
from pygments import highlight
from pygments.lexers import get_lexer_by_name
from pygments.formatters import HtmlFormatter
from pygments.util import ClassNotFound

def highlight_code(code, lang, *args, **kwargs):
    """Подсветка кода с помощью Pygments."""
    try:
        lexer = get_lexer_by_name(lang, stripall=True)
    except ClassNotFound:
        lexer = None

    if lexer:
        formatter = HtmlFormatter(nowrap=True)
        return f'<pre class="hljs"><code>{highlight(code, lexer, formatter)}</code></pre>'
    else:
        return f'<pre class="hljs"><code>{escape_html(code)}</code></pre>'

def escape_html(text):
    """Экранирование HTML."""
    import html
    return html.escape(text)

def get_pygments_stylesheet(style_name='default'):
    """Получение CSS-стилей Pygments."""
    formatter = HtmlFormatter(style=style_name)
    return formatter.get_style_defs('.hljs')

def math_renderer(tokens, idx, options, env):
    """Рендер блочных формул MathJax."""
    # Временно добавим отладочный вывод
    print(f"Type of tokens: {type(tokens)}")
    print(f"Tokens content: {tokens}")

    # Предполагая, что tokens - это список и idx - допустимый индекс:
    if isinstance(tokens, list) and isinstance(idx, int) and idx < len(tokens):
        content = tokens[idx].content.strip()
        return f'<div>\\[{content}\\]</div>'  # MathJax требует \[...\] в <div>
    else:
        raise TypeError("tokens не является списком или idx недействителен")


def inline_math_renderer(tokens, idx, options, env):
    """Рендер inline-формул MathJax."""
    # Аналогично для отладки этой функции
    if isinstance(tokens, list) and isinstance(idx, int) and idx < len(tokens):
        content = tokens[idx].content.strip()
        return f'${content}$'
    else:
        raise TypeError("tokens не является списком или idx недействителен")
    

def math_plugin(md):
    """Плагин обработки LaTeX-формул."""
    def parse_math(state, silent):
        """Обработка блочных формул $$ ... $$."""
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

    def parse_inline_math(state, silent):
        """Обработка inline-формул $ ... $."""
        if state.src[state.pos] == "$":
            end_marker = state.src.find("$", state.pos + 1)
            if end_marker != -1 and (end_marker - state.pos) > 1:
                if not silent:
                    content = state.src[state.pos + 1:end_marker].strip()
                    token = state.push("math_inline", "", 0)
                    token.content = content
                state.pos = end_marker + 1
                return True
        return False

    md.inline.ruler.after("escape", "math_inline", parse_inline_math)
    md.inline.ruler.after("escape", "math_block", parse_math)

    md.renderer.rules["math_block"] = math_renderer
    md.renderer.rules["math_inline"] = inline_math_renderer


def render_markdown(text):
    """Рендеринг Markdown с MathJax и Pygments."""
    md = MarkdownIt("commonmark")
    md.options["highlight"] = highlight_code
    md.use(math_plugin)

    result_html = md.render(text)
    stylesheet = get_pygments_stylesheet("colorful")

    html_output = f"""
        <style>{stylesheet}</style>
        <script type="text/javascript">
            MathJax = {{
                tex: {{ inlineMath: [['$', '$']], displayMath: [['\\[', '\\]']] }},
                svg: {{ fontCache: 'global' }}
            }};
        </script>
        <script id="MathJax-script" async src="https://cdn.jsdelivr.net/npm/mathjax@3/es5/tex-mml-chtml.js"></script>
        {result_html}
        <script type="text/javascript">
            document.addEventListener("DOMContentLoaded", function() {{
            if (window.MathJax) {{
               MathJax.startup.promise.then(() => {{
                   MathJax.typeset();
               }}).catch((err) => console.log('MathJax error: ', err));
           }}
           }});
        </script>
        """

    return html_output