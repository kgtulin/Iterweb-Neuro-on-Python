import re
from markdown_it import MarkdownIt
from pygments import highlight
from pygments.lexers import get_lexer_by_name
from pygments.formatters import HtmlFormatter
from pygments.util import ClassNotFound


def highlight_code(code, lang, *args, **kwargs):
    if lang == 'latex':
        return f'$$ {code.strip()} $$'
    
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


def escape_underscores_in_math(text):
    def replacer(match):
        return match.group(0).replace('_', '\\_')

    # Escape underscores in each type of math block
    text = re.sub(r'(?<=\$\$)(.*?)(?=\$\$)', replacer, text)  # $$...$$
    text = re.sub(r'(?<=\\\[)(.*?)(?=\\\])', replacer, text)  # \[...\]
    text = re.sub(r'(?<=\$)(.*?)(?=\$)', replacer, text)      # $...$
    text = re.sub(r'(?<=\\\()(.*?)(?=\\\))', replacer, text)  # \(...\)
    return text


def render_markdown(text):
    text = escape_underscores_in_math(text)  # Escape '_' in math first
    md = MarkdownIt()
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