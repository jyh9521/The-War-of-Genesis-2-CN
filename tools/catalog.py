"""Shared access to the translation catalogs (data contract, schema version 1)."""
import hashlib, json


def sha(s):
    return hashlib.sha256(s.encode('utf-8')).hexdigest()


def gb(s):
    """Encode for the game font: GB 2312, with the middle dot at its 0xA1A4 cell."""
    return s.replace('·', '\u30fb').encode('gb2312')


def entry(eid, resource, context, role, source, **kw):
    """A new, untranslated catalog entry."""
    e = dict(id=eid, resource=resource, context=context, text_role=role, source=source,
             source_sha256=sha(source), target=None, disposition='untranslated', review='draft',
             review_source_sha256=None, reason='')
    e.update(kw)
    return e


def load(path):
    return json.load(open(path, encoding='utf-8'))['strings']


def translated(path):
    """id -> entry for everything that replaces the source; checks the source digest."""
    out = {}
    for e in load(path):
        if e['disposition'] not in ('translated', 'intentional_empty'):
            continue
        if sha(e['source']) != e['source_sha256']:
            raise SystemExit(f"{e['id']}: source_sha256 mismatch")
        out[e['id']] = e
    return out


def save(path, strings, revision):
    json.dump(dict(schema_version=1, locale='zh-CN', source_revision=revision, strings=strings),
              open(path, 'w', encoding='utf-8', newline='\n'), ensure_ascii=False, indent=1)
    open(path, 'a', encoding='utf-8', newline='\n').write('\n')


def merge(new, path):
    """Carry existing decisions over to freshly extracted entries with the same id."""
    try:
        old = {e['id']: e for e in load(path)}
    except FileNotFoundError:
        return new
    for e in new:
        o = old.get(e['id'])
        if not o:
            continue
        for k in ('target', 'disposition', 'review', 'review_source_sha256', 'reason', 'text_role', 'context'):
            e[k] = o[k]
        if o['source_sha256'] != e['source_sha256'] and e['disposition'] != 'untranslated':
            e['review'] = 'needs_review'
    return new
