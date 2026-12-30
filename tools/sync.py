#!/usr/bin/env python3
"""مزامنة رابط العميل من منصة DEEP Stage. المنصة هي المرجع دائمًا.

الملفات المدخلة هي نواتج db_list (as_file) لكل مجموعة، والمجموعة الفاضية تنكتب "-".
  python3 -I tools/sync.py site <data.json> <مجلد img> <lists> <inf> <photos> <cres> <cpage> <camp> <del>
      يخلي data.json مطابق للمنصة: CHANGED أو NOCHANGE، أو NEED_PHOTO / NEED_INF / STOP بدون حفظ
  python3 -I tools/sync.py followers <data.json> <readings.json>
      يسجل قراءة جديدة للمتابعين {"tt":{"حساب":عدد},"ig":{"حساب":عدد}}
  python3 -I tools/sync.py platform <data.json> <ملف الناتج>
      يجهّز وثيقة fol/<الحملة> للمنصة
"""
import json, os, re, sys, time

LID = 'l1798024753852'
RKEYS = ['st', 'views', 'reach', 'likes', 'comments', 'shares', 'saves', 'clicks', 'codes', 'link', 'link2', 'link3', 'at', 'vlog']
TT, IG = 'تيك توك', 'إنستقرام'
now = int(time.time() * 1000)
HZ = {"ام": "أم", "ابو": "أبو", "امل": "أمل", "اسماء": "أسماء", "اريج": "أريج", "اثير": "أثير", "احمد": "أحمد", "ابراهيم": "إبراهيم", "اخبار": "أخبار", "اماكن": "أماكن", "افكار": "أفكار", "اروى": "أروى", "امجاد": "أمجاد", "ايمان": "إيمان", "اريام": "أريام", "انس": "أنس", "ارجوان": "أرجوان", "اشواق": "أشواق", "اميرة": "أميرة", "اميره": "أميره", "اسواق": "أسواق", "انمار": "أنمار", "افنان": "أفنان", "ارادة": "إرادة", "افراح": "أفراح", "اسلام": "إسلام", "اكرم": "أكرم", "اماني": "أماني", "اياد": "إياد", "اسامة": "أسامة", "اسامه": "أسامه", "ايمن": "أيمن", "اسيل": "أسيل", "اسراء": "إسراء", "اروي": "أروى", "الاء": "آلاء", "اية": "آية", "ايه": "آية", "امير": "أمير", "امين": "أمين", "اديب": "أديب", "انور": "أنور", "اسعد": "أسعد", "اصيل": "أصيل", "الاخبار": "الأخبار", "الامير": "الأمير", "الاحمد": "الأحمد"}
fixn = lambda n: re.sub('[\u0600-\u06ff]+', lambda m: HZ.get(m[0], m[0]), str(n or ''))
size = lambda f: 'غير معروف' if not f else 'نانو' if f < 1e4 else 'مايكرو' if f < 1e5 else 'ماكرو' if f < 1e6 else 'ميغا'
https = lambda u: u if isinstance(u, str) and u.startswith('https://') else ''
num = lambda v: int(v) if isinstance(v, (int, float)) and v > 0 else 0


def split_views(c):
    """مشاهدات كل منصة: من vp إذا مجموعها يطابق views، أو كلها لمنصة وحدة إذا روابطه من منصة وحدة"""
    v, vp = num(c.get('views')), c.get('vp')
    if not v:
        return None
    if isinstance(vp, dict):
        o = {k: num(vp.get(k)) for k in ('tt', 'ig', 'fb', 'other') if k in vp}
        if o and sum(o.values()) == v:
            return o
    hosts = {'tt' if 'tiktok.com/' in u else 'ig' if 'instagram.com/' in u else 'fb' if 'facebook.com/' in u or 'fb.watch/' in u else 'other'
             for u in (https(c.get(k)) for k in ('link', 'link2', 'link3')) if u}
    return {hosts.pop(): v} if len(hosts) == 1 else None


def load(p):
    o = {}
    if p == '-':
        return o
    for line in open(p, encoding='utf-8'):
        try:
            x = json.loads(line)
        except ValueError:
            continue
        if isinstance(x, dict) and 'id' in x and isinstance(x.get('data'), dict):
            o[x['id']] = x['data']
    return o


def save(d, p):
    json.dump(d, open(p, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))


def base_followers(r, d):
    """أول ما ينشر المؤثر يثبت عدد متابعينه قبل الإعلان"""
    log = r.get('flog') or []
    if r.get('st') == 'done' and not r.get('fol0') and log:
        m = re.search(r'/(?:video|photo)/(\d{15,})', r.get('link') or '')
        t = (int(m[1]) >> 32) * 1000 if m else (r.get('at') or now)
        b = [x for x in log if x[0] <= t]
        r['fol0'], r['fol0At'] = (b[-1] if b else log[0])[::-1]


def followers(dp, rp):
    d, R = json.load(open(dp, encoding='utf-8')), json.load(open(rp, encoding='utf-8'))
    low = lambda m: {k.lower().lstrip('@'): v for k, v in (m or {}).items() if isinstance(v, int) and v > 0}
    rd = {TT: (low(R.get('tt')), r'tiktok\.com/@([\w.\-]+)'), IG: (low(R.get('ig')), r'instagram\.com/([\w.\-]+)')}
    links, ok = {x['id']: x['links'] for x in d['inf']}, 0
    for r in d['res']:
        got = {}
        for p, (m, rx) in rd.items():
            h = re.search(rx, links[r['id']].get(p, ''))
            if h and m.get(h[1].lower()):
                got[p] = m[h[1].lower()]
        if not got:
            continue
        old = r.get('fp') or {}
        r['read'] = {**(r.get('read') or {}), **got}
        r['fp'] = {**old, **got}
        r['fol'], r['folAt'] = sum(r['fp'].values()), now
        r['flog'] = ((r.get('flog') or []) + [[now, r['fol']]])[-20:]
        ok += 1
    for r in d['res']:
        base_followers(r, d)
    if ok:
        d['folAt'] = d['built'] = now
    save(d, dp)
    print('readings', ok, 'of', len(d['res']))


def platform(dp, out):
    d = json.load(open(dp, encoding='utf-8'))
    save({'at': d.get('folAt', now), 'v': {r['id']: r['read'] for r in d['res'] if r.get('read')},
          'b': {r['id']: r['fol0'] for r in d['res'] if r.get('fol0')}}, out)
    print('ok', out)


def site(dp, img, *files):
    L, I, P, C, CP, CA, DEL = map(load, files)
    d = json.load(open(dp, encoding='utf-8'))
    snap = lambda: json.dumps({k: d.get(k) for k in ('client', 'cp', 'inf', 'camp', 'res')}, sort_keys=True)
    before = snap()
    if LID not in L or not I or not P:
        sys.exit('STOP: قراءة المنصة ناقصة')
    lst, cp = L[LID], CP.get(LID, {})
    skip = set(DEL) | set(cp.get('hide') or [])
    ids = [i for i in dict.fromkeys(lst.get('ids') or []) if i not in skip]
    miss = [i for i in ids if i not in I]
    if miss:
        sys.exit('NEED_INF ' + ' '.join(miss))
    if len(ids) < len(d['res']) / 2:
        sys.exit('STOP: عدد المؤثرين نزل من %d إلى %d' % (len(d['res']), len(ids)))
    R, inf, res, need = {r['id']: r for r in d['res']}, [], [], []
    for i in ids:
        x, r = I[i], dict(R.get(i, {}))
        a = (P.get(i) or {}).get('a') or ''
        a = a if re.fullmatch(r'[0-9a-f]{32}', a) else ''
        if a and not os.path.exists(os.path.join(img, a + '.jpg')):
            need.append(a)
        plats = [p for p in (x.get('plats') or [x.get('top')]) if p]
        links = {p: u for p, u in (x.get('links') or {}).items() if https(u)}
        r['read'] = {p: v for p, v in (r.get('read') or {}).items() if p in links}
        fp = {p: num(v) for p, v in (x.get('fp') or {}).items() if num(v)}
        fp.update(r['read'])
        f = max(fp.values()) if r['read'] else num(x.get('f'))
        r['fol'] = sum(fp.values()) if fp and max(fp.values()) == f else f
        r['fp'] = fp
        for k in RKEYS + ['vp', 'nat', 'natl', 'date', 'note']:
            r.pop(k, None)
        nat = {k: x[k] for k in ('nat', 'natl') if x.get(k)}
        r.update(id=i, n=fixn(x['n']), a=a, plat=plats[0] if plats else 'منصات أخرى', **nat)
        r.update({k: v for k, v in C.get(LID + '__' + i, {}).items() if k in RKEYS and v is not None})
        vp = split_views(C.get(LID + '__' + i, {}))
        if vp:
            r['vp'] = vp
        if 'link' in r:
            r['link'] = https(r['link'])
        for k in ('link2', 'link3'):
            if k in r and not https(r[k]):
                del r[k]
        if r.get('st') not in ('done', 'no', 'wait'):
            r['st'] = 'wait'
        base_followers(r, d)
        res.append(r)
        cat = x.get('c') or ''
        inf.append({'id': i, 'n': r['n'], 'c': '' if cat == 'غير محدد' else cat, 'city': x.get('city') or '', **nat,
                    'size': size(f), 'plats': plats, 'links': links, 'note': (cp.get('notes') or {}).get(i, '')})
    if need:
        print('NEED_PHOTO', *dict.fromkeys(need))
        sys.exit(3)
    d['client'] = lst.get('client') or d['client']
    d['cp'] = {**d['cp'], 'title': cp.get('title') or lst.get('name') or d['cp']['title'], 'accent': cp.get('accent') or d['cp']['accent'], 'idea': cp.get('idea') or ''}
    d.update(inf=inf, res=res, camp=CA.get(LID, {}))
    if snap() == before:
        return print('NOCHANGE')
    d['built'] = now
    save(d, dp)
    print('CHANGED', len(res))


{'site': site, 'followers': followers, 'platform': platform}[sys.argv[1]](*sys.argv[2:])
