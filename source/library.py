"""The library of numbers: the special annex at the bottom of the report (section 'library').

    src/sections/library/library.json    the registry: every variable the study rests on, and the formulas made from them

build.py calls this module to
 1. evaluate every variable from the model results, so that text can write {{ v.<id> | format }} (ctx['v']);
 2. find where in the report each variable is used;
 3. write the annex: the variables by group, the formulas with their live results, and every constant of the model files.

Checks (reported as build errors): an expression that does not evaluate, an unknown source key, a model constant that is not found,
a formula whose check no longer holds.
"""
import ast, html, io, json, os, re, tokenize

WORDS = {
    'en': {'name': 'Variable', 'value': 'Value', 'unit': 'Unit', 'what': 'What it is, how it is obtained, and why this figure', 'howto': 'How, and why this figure.', 'reads': 'Model expression:',
           'source': 'Source or calculation', 'used': 'Used in:', 'calc': 'Calculation', 'formula': 'Formula', 'code': 'code',
           'vars': 'Variables:', 'consts': '{n} constants', 'c_name': 'Constant', 'c_value': 'Value in the code', 'c_note': 'Comment in the code',
           'assume': 'assumption', 'filter': 'Find a variable', 'filter_ph': 'name, word or source', 'none': 'not used in the text yet',
           'presentation': 'Presentation', 'summary': 'Summary'},
    'fr': {'name': 'Variable', 'value': 'Valeur', 'unit': 'Unité', 'what': 'Ce que c’est, comment il est obtenu, et pourquoi ce chiffre', 'howto': 'Comment, et pourquoi ce chiffre.', 'reads': 'Expression du modèle :',
           'source': 'Source ou calcul', 'used': 'Utilisé dans\u00a0:', 'calc': 'Calcul', 'formula': 'Formule', 'code': 'code',
           'vars': 'Variables\u00a0:', 'consts': '{n} constantes', 'c_name': 'Constante', 'c_value': 'Valeur dans le code', 'c_note': 'Commentaire dans le code (en anglais)',
           'assume': 'hypothèse', 'filter': 'Chercher une variable', 'filter_ph': 'nom, mot ou source', 'none': 'pas encore utilisé dans le texte',
           'presentation': 'Présentation', 'summary': 'Résumé'},
}
EXPR = re.compile(r'\{\{(.+?)\}\}')
LANGS = re.compile(r'⟨([^|⟩]*)\|([^⟩]*)⟩')      # ⟨English|French⟩ inside a formula


def load(src):
    with open(os.path.join(src, 'sections', 'library', 'library.json'), encoding='utf-8') as f: return json.load(f)


def evaluate(reg, ctx, problems):
    """{id: value} of every variable, read from the model results."""
    out = {}
    env = {'__builtins__': {}, 'abs': abs, 'min': min, 'max': max, 'round': round, 'sum': sum, 'len': len}
    ids = set()
    for v in reg['variables']:
        if v['id'] in ids: problems.append(f"library.json: variable {v['id']} declared twice")
        ids.add(v['id'])
        try:
            x = eval(v['expr'], env, ctx)
            out[v['id']] = getattr(x, '_v', x) if not isinstance(x, (int, float, str)) else x
        except Exception as e:
            problems.append(f"library.json: variable {v['id']}: cannot evaluate {v['expr']}: {e!r}")
    return out


def usage(reg, raws):
    """{variable id: [section ids]}: where each variable is used, by its name (v.id) or by the model expression it stands for."""
    out = {}
    for v in reg['variables']:
        pats = [re.compile(r'(?<![\w.])v\.' + re.escape(v['id']) + r'(?![\w])'),
                re.compile(r'(?<![\w.])' + re.escape(v['expr']) + r'(?![\w.\[(])')]
        out[v['id']] = [sid for sid, exprs in raws if any(p.search(e) for e in exprs for p in pats)]
    return out


def section_exprs(path):
    with open(path, encoding='utf-8') as f: return [m.group(1).rpartition('|')[0] if '|' in m.group(1) else m.group(1) for m in EXPR.finditer(f.read())]


# ---------------------------------------------------------------- the model's constants, read from the code
def _comments(text):
    """{line: comment text} of a Python file, from its tokens (a # inside a string is not a comment)."""
    out = {}
    try:
        for t in tokenize.generate_tokens(io.StringIO(text).readline):
            if t.type == tokenize.COMMENT: out[t.start[0]] = t.string.lstrip('#').strip()
    except (tokenize.TokenError, IndentationError): pass
    return out


def constants(root):
    """[(file, [(names, line, value source, comment)])] of every module-level constant (a name in capitals) of model/*.py."""
    res = []
    mdir = os.path.join(root, 'model')
    for fn in sorted(os.listdir(mdir)):
        if not fn.endswith('.py'): continue
        text = open(os.path.join(mdir, fn), encoding='utf-8').read(); lines = text.split('\n')
        tree = ast.parse(text); com = _comments(text); rows = []
        for s in tree.body:
            if not isinstance(s, (ast.Assign, ast.AnnAssign)): continue
            tg = s.targets if isinstance(s, ast.Assign) else [s.target]
            names = [x.id for t in tg for x in ([t] if isinstance(t, ast.Name) else getattr(t, 'elts', [])) if isinstance(x, ast.Name)]
            names = [n for n in names if n.isupper() and len(n) > 1]
            if not names or s.value is None: continue
            val = ast.get_source_segment(text, s.value) or ''
            if re.search(r'os\.path|open\(|json\.load|__file__', val): continue          # paths and files read, not numbers
            z = s.end_lineno
            while z < len(lines) and re.match(r'\s+#', lines[z]): z += 1                    # a comment continued on the lines below
            note = ' '.join(com[i] for i in range(s.lineno, z + 1) if i in com)
            val = re.sub(r'\s+', ' ', val)
            rows.append((names, s.lineno, val if len(val) <= 90 else val[:88] + ' …', note))
        if rows: res.append(('model/' + fn, rows))
    return res


def find_line(root, spec, cache):
    """'model/nordest.py:NAME' -> line number of the assignment of NAME, or None."""
    fn, _, name = spec.partition(':')
    if fn not in cache:
        p = os.path.join(root, fn)
        cache[fn] = ast.parse(open(p, encoding='utf-8').read()) if os.path.exists(p) else None
    tree = cache[fn]
    if tree is None: return None
    for s in tree.body:
        if isinstance(s, (ast.Assign, ast.AnnAssign)):
            tg = s.targets if isinstance(s, ast.Assign) else [s.target]
            if name in [x.id for t in tg for x in ([t] if isinstance(t, ast.Name) else getattr(t, 'elts', [])) if isinstance(x, ast.Name)]: return s.lineno
        elif isinstance(s, (ast.FunctionDef, ast.ClassDef)) and s.name == name: return s.lineno
    return None


# ---------------------------------------------------------------- the annex
def render(reg, lang, ctx, vals, used, secs, sources, cat, algo_of, substitute, FORMATS, root, problems):
    """{'vars': html, 'formulas': html, 'consts': html}: the three blocks of the annex."""
    W = WORDS[lang]; esc = lambda s: html.escape(str(s), quote=False); attr = lambda s: html.escape(str(s), quote=True)
    code_url = reg['code_url']; cache = {}
    label = {s['id']: (s.get('label') or '', s['nav']) for s in secs}
    def code_link(spec):
        line = find_line(root, spec, cache)
        if line is None: problems.append(f'library.json: {spec} not found in the model'); return ''
        fn, _, name = spec.partition(':')
        return f'<a class="lib-btn code" href="{attr(code_url + fn + "#L" + str(line))}" target="_blank" rel="noopener" title="{attr(fn)}, line {line}"><code>{esc(name)}</code></a>'
    formulas = {f['id']: f for f in reg['formulas']}

    # 1. variables, one table per group
    vars_html = [f'<div class="lib-find"><label>{W["filter"]} <input type="search" class="lib-q" placeholder="{attr(W["filter_ph"])}"></label></div>']
    for g in reg['groups']:
        rows = [v for v in reg['variables'] if v['group'] == g['id']]
        if not rows: continue
        trs = []
        for v in rows:
            t = v[lang]; k = reg['kinds'][v['kind']]
            val = FORMATS[v['fmt']](vals[v['id']]) if v['id'] in vals else '??'
            unit = reg['units'][v['unit']][lang]
            srcs = []
            for key in v.get('src', []):
                if key not in sources: problems.append(f"library.json: {v['id']}: unknown source key {key}"); continue
                host = re.sub(r'^https?://(www\.)?', '', sources[key]['url']).split('/')[0]
                srcs.append(f'<span class="lib-ref"><a class="lib-btn src" href="{attr(sources[key]["url"])}" target="_blank" rel="noopener" title="{attr(sources[key]["publisher"])}">{esc(host)}</a>[[{key}]]</span>')
            calc = []
            al = algo_of(cat, v['expr'])
            if al: calc.append(f'<button type="button" class="algo-btn lib-btn calc" data-block="library" data-algos="{al}">{W["calc"]}</button>')
            if v.get('formula'): calc.append(f'<a class="lib-btn fx" href="#lib-f-{v["formula"]}">{W["formula"]}</a>')
            if v.get('def'): calc.append(code_link(v['def']))
            where = used.get(v['id'], [])
            places = ', '.join(f'<a href="#{s}">{esc((label[s][0] + " " if label[s][0] else "") + label[s][1])}</a>' for s in where if s in label)
            trs.append(
                f'<tr id="lib-{v["id"]}" class="lib-row">'
                f'<th><span class="lib-name">{esc(t["name"])}</span><code class="lib-id">v.{esc(v["id"])}</code><span class="tag lib-kind {v["kind"]}" title="{attr(k["tip_" + lang])}">{esc(k[lang])}</span></th>'
                f'<td class="num lib-val">{esc(val)}</td><td class="lib-unit">{esc(unit)}</td>'
                f'<td><span class="lib-what">{esc(t["what"])}</span><span class="lib-how"><b>{W["howto"]}</b> {esc(t["how"])}</span>'
                f'<span class="lib-used">{W["used"]} {places or W["none"]}</span><span class="lib-expr">{W["reads"]} <code>{esc(v["expr"])}</code></span></td>'
                f'<td class="lib-links">{"".join(srcs)}{"".join(calc)}</td></tr>')
        vars_html.append(f'<h3>{esc(g[lang])}</h3>\n<div class="tbl-wrap"><table class="tbl lib-tbl"><colgroup><col class="c-name"><col class="c-val"><col class="c-unit"><col><col class="c-links"></colgroup><thead><tr><th>{W["name"]}</th><th class="num">{W["value"]}</th>'
                         f'<th>{W["unit"]}</th><th>{W["what"]}</th><th>{W["source"]}</th></tr></thead><tbody>\n' + '\n'.join(trs) + '</tbody></table></div>')

    # 2. formulas, each with its live result
    env = {'__builtins__': {}, 'abs': abs, 'min': min, 'max': max, 'round': round}
    names = {v['id']: v[lang]['name'] for v in reg['variables']}
    fx = []
    for f in reg['formulas']:
        t = f[lang]
        math = substitute(LANGS.sub(lambda m: m.group(1) if lang == 'en' else m.group(2), f['math']), ctx, 'library/' + f['id'], problems)
        try:
            if not eval(f['check'], env, ctx): problems.append(f"library.json: formula {f['id']} no longer matches the model ({f['check']})")
        except Exception as e: problems.append(f"library.json: formula {f['id']}: cannot evaluate its check: {e!r}")
        links = ', '.join(f'<a href="#lib-{x}">{esc(names[x])}</a>' for x in f['vars'] if x in names)
        btn = f'<button type="button" class="algo-btn lib-btn calc" data-block="library" data-algos="{f["algo"]}">{W["calc"]}</button>' if f.get('algo') else ''
        fx.append(f'<div class="formula" id="lib-f-{f["id"]}"><span class="f-label">{esc(t["title"])}</span><div class="f-math">{math}</div>'
                  f'<p class="f-note">{esc(t["note"])} {W["vars"]} {links}. {btn}</p></div>')

    # 3. every constant of the model files
    cs = []
    for fn, rows in constants(root):
        tag = '<span class="tag assume">' + W['assume'] + '</span> '
        trs = ''.join(f'<tr><th><a href="{attr(code_url + fn + "#L" + str(line))}" target="_blank" rel="noopener"><code>{esc(", ".join(n))}</code></a></th>'
                      f'<td><code>{esc(val)}</code></td><td>{tag if "ASSUMPTION" in note else ""}{esc(note)}</td></tr>'
                      for n, line, val, note in rows)
        cs.append(f'<details class="lib-consts"><summary><code>{esc(fn)}</code> · {W["consts"].format(n=len(rows))}</summary>'
                  f'<div class="tbl-wrap"><table class="tbl no-stack"><thead><tr><th>{W["c_name"]}</th><th>{W["c_value"]}</th><th>{W["c_note"]}</th></tr></thead><tbody>{trs}</tbody></table></div></details>')
    return {'vars': '\n'.join(vars_html), 'formulas': '\n'.join(fx), 'consts': '\n'.join(cs)}
