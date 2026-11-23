"""Falha se uma mensagem em ingles que chega a tela ficar fora do mapa de traducoes (internal_work).

Varredura estatica por AST: literais em `raise <Erro>("...")` e `flash("...")` dentro de app/.
O teste NAO substitui a varredura em execucao (frases montadas em tempo de execucao escapam).
Para um literal ingles novo: acrescentar a traducao em app/controllers/internal_work.py (ou, se nunca chega a tela,
registrar em ALLOWED_INTERNAL abaixo, com o motivo).
"""
import ast, re, unittest
from pathlib import Path
from app.controllers import internal_work as iw

ROOT = Path(__file__).resolve().parents[1] / 'app'
# Excecoes: literais que nunca chegam a tela (erro de programacao, nome de campo, log).
# collection_contract: o validador captura estes ValueError e mostra a mensagem codificada em portugues
# (ex.: "$.coletado_em · INSTANT. Era esperado um fuso explicito..."); verificado em execucao.
ALLOWED_INTERNAL = {'Invalid instant', 'Missing timezone'}
# Erros de configuracao de subida (log do operador, nunca tela): app/config/. Revisar se isso mudar.
SKIP_DIRS = ('config',)
EN_WORDS = re.compile(r"\b(the|is|are|not|must|cannot|can't|required|belongs|invalid|already|exists?|selected|should|was|were|does not|has no|have|only|requires?|expected|unknown|no longer|failed|cannot be|must be|too long|missing|duplicate)\b", re.I)
PT_MARKS = re.compile(r"[ãõçáéíóúâêôà]|\b(não|deve|inválid|obrigat|informe|selecione|escolha|somente|apenas)\b", re.I)

def mapped(text):
    keys = list(iw._WORK_MESSAGES) + list(iw._CONTINUITY_REASONS)
    prefixes = [p.strip() for p, _ in iw._PREFIXED_MESSAGES]
    return text in keys or any(text.startswith(p) for p in prefixes) or any(text.startswith(k) for k in keys if len(k) > 25)

def literals():
    for path in ROOT.rglob('*.py'):
        if any(part in SKIP_DIRS for part in path.relative_to(ROOT).parts):
            continue
        tree = ast.parse(path.read_text(encoding='utf-8-sig'))
        for node in ast.walk(tree):
            call = None
            if isinstance(node, ast.Raise) and isinstance(node.exc, ast.Call) and node.exc.args:
                call = node.exc
            elif isinstance(node, ast.Call) and getattr(node.func, 'id', getattr(node.func, 'attr', '')) == 'flash' and node.args:
                call = node
            if call is None:
                continue
            arg = call.args[0]
            parts = []
            if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
                parts = [arg.value]
            elif isinstance(arg, ast.JoinedStr):
                # f-string: so avalia se nao tiver valores montados em tempo de execucao (esses ficam para a varredura em execucao)
                if all(isinstance(v, ast.Constant) for v in arg.values):
                    parts = [v.value for v in arg.values]
            elif isinstance(arg, ast.BinOp) and isinstance(arg.left, ast.Constant) and isinstance(arg.left.value, str):
                parts = [arg.left.value]
            if parts:
                yield path.relative_to(ROOT.parent), node.lineno, ''.join(parts).strip()

class NoUnmappedEnglishMessagesTest(unittest.TestCase):
    def test_english_literals_are_in_the_translation_map(self):
        missing = []
        for path, line, text in literals():
            if len(text) < 8 or text in ALLOWED_INTERNAL or PT_MARKS.search(text) or not EN_WORDS.search(text):
                continue
            if not mapped(text):
                missing.append(f'{path}:{line}: {text[:100]!r}')
        self.assertEqual([], missing, 'Mensagens em ingles fora do mapa de traducoes:\n' + '\n'.join(missing[:60]))

if __name__ == '__main__':
    unittest.main()
