from markdown_it import MarkdownIt

def tokens_to_markdown(tokens):
    output = []
    
    # Полный набор возможных токенов из markdown-it
    token_map = {
        'heading_open': lambda t: "#" * t.level + " ",
        'heading_close': lambda t: "\n",
        'paragraph_open': lambda t: "",
        'paragraph_close': lambda t: "\n\n",
        'list_item_open': lambda t: "- ",
        'list_item_close': lambda t: "\n",
        'bullet_list_open': lambda t: "",
        'bullet_list_close': lambda t: "\n",
        'ordered_list_open': lambda t: "",
        'ordered_list_close': lambda t: "\n",
        'blockquote_open': lambda t: "> ",
        'blockquote_close': lambda t: "\n",
        'code_block': lambda t: f"\n{t.content}\n",
        'fence': lambda t: f"{t.info}\n{t.content}",
        'code_inline': lambda t: f"`{t.content}`",
        'em_open': lambda t: "_",
        'em_close': lambda t: "_",
        'strong_open': lambda t: "**",
        'strong_close': lambda t: "**",
        'link_open': lambda t: "[",
        'link_close': lambda t: f"]({t.attrs.get('href', '')})",
        'image': lambda t: f"![{t.content}]({dict(t.attrs).get('src', '')})",
        'hr': lambda t: "---\n",
        'text': lambda t: t.content,
        'softbreak': lambda t: "\n",
        'hardbreak': lambda t: "  \n"
    }
    
    for token in tokens:
        handler = token_map.get(token.type, lambda t: "")
        output.append(handler(token))
    
    return ''.join(output)

def balance_tokens(tokens):
    stack = []
    
    # Сопоставление открывающих и закрывающих токенов
    pair_map = {
        'heading_open': 'heading_close',
        'paragraph_open': 'paragraph_close',
        'list_item_open': 'list_item_close',
        'bullet_list_open': 'bullet_list_close',
        'ordered_list_open': 'ordered_list_close',
        'blockquote_open': 'blockquote_close',
        'em_open': 'em_close',
        'strong_open': 'strong_close',
        'link_open': 'link_close'
    }
    
    balanced_tokens = []

    for token in tokens:
        balanced_tokens.append(token)
        if token.type in pair_map:
            stack.append(pair_map[token.type])
        elif token.type in pair_map.values():
            if stack and stack[-1] == token.type:
                stack.pop()
            else:
                # Недостающий открывающий токен: пропуск закрывающего
                continue
    
    # Добавление пропущенных закрывающих токенов
    while stack:
        close_token_type = stack.pop()
        balanced_tokens.append({'type': close_token_type})
    
    return balanced_tokens

def validate_markdown(markdown_text):
    # Инициализация и парсинг
    md = MarkdownIt()
    tokens = md.parse(markdown_text)

    # Балансировка структуры токенов
    balanced_tokens = balance_tokens(tokens)

    # Преобразование токенов обратно в Markdown
    markdown_converted = tokens_to_markdown(balanced_tokens)
    return markdown_converted