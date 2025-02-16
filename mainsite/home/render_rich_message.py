from rich.console import Console
from rich.markdown import Markdown
from rich.text import Text

# Создаем объект консоли для вывода
console = Console()

# Функция для подсветки кода, используя Rich
def highlight_code_with_rich(code: str, lang: str):
    # Создаем текст с подсветкой синтаксиса
    text = Text.from_markup(f"[syntax({lang})]{code}[/syntax]")
    return text

# Функция для рендеринга markdown
def render_markdown_with_rich(text: str):
    # Создаем Markdown объект
    md = Markdown(text)