import os


def generate_markdown_tree(path, exclude=None, comments=None, indent=0):
    """
    Gera uma visualização hierárquica de diretórios em formato Markdown, com exclusão de itens específicos.
    
    Args:
        path (str): Caminho base do diretório.
        exclude (list): Lista de nomes de arquivos ou diretórios a excluir.
        comments (dict): Comentários associados a arquivos ou diretórios.
        indent (int): Nível atual de indentação.
    """
    if exclude is None:
        exclude = []
    if comments is None:
        comments = {}
    spacer = "    " * indent
    output = []
    for item in os.listdir(path):
        if any(exclude in item for exclude in excludes):
            continue  # Ignora itens na lista de exclusão
        item_path = os.path.join(path, item)
        if os.path.isdir(item_path):
            output.append(f"{spacer}- {item}")
            if item in comments:
                output.append(f"{spacer}    - {comments[item]}")
            output.extend(generate_markdown_tree(item_path, exclude, comments, indent + 1))
    return output

# Diretório e exclusões
base_path = "./"
excludes = [".conda", "archive", "__pycache__", "cmake", "build", "dist", "venv", ".git", ".idea", ".vscode", ".git", "hdf5-", ".local", ".ipynb_checkpoints", "node_modules", ".cache", "scratchbook", ".mypy", "logs", "tests", "docs", ]
comments = {}

# Gera e salva a saída
markdown_tree = generate_markdown_tree(base_path, exclude=excludes, comments=comments)
with open("estrutura.md", "w") as md_file:
    md_file.write("\n".join(markdown_tree))
