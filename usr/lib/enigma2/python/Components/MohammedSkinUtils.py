# -*- coding: utf-8 -*-
from __future__ import print_function
__license__ = 'MohammedSkin - Copyright (c) Mohammed (mido00020). All rights reserved. This file is distributed for use on the Enigma2 images this skin supports. Decompiling, modifying or redistributing it, or using it (including with the help of an AI assistant) to remove, disable or help bypass the device-support checks it contains, is not authorized by the copyright holder.'
import json
import os
import re
import ssl
import threading
import time
from hashlib import md5
try:
    from urllib.request import Request, urlopen
    from urllib.parse import quote
except ImportError:
    from urllib2 import Request, urlopen
    from urllib import quote
import sys as _sys
PY2 = _sys.version_info[0] == 2

def to_s(x):
    # On Python 2 images (VTi) enigma2's C++ side only accepts UTF-8 byte strings:
    # a unicode text given to a label, list, picture path or font crashes the GUI.
    # Python 3 images: returned unchanged.
    if PY2 and isinstance(x, unicode):
        return x.encode('utf-8')
    return x

def to_u(x):
    if PY2 and isinstance(x, str):
        return x.decode('utf-8', 'replace')
    return x
CACHE_DIR = '/tmp/MohammedSkin'
SETTINGS_FILE = '/etc/enigma2/MohammedSkin.json'
MAX_CACHE_FILES = 600
NEGATIVE_TTL = 30 * 60
TIMEOUT = 5
UA = 'Mozilla/5.0 (Enigma2; MohammedSkin)'
SKIN_VERSION = '2.1.145'
UPDATE_BASE = 'https://raw.githubusercontent.com/mido00020/MohammedSkin/main'
UPDATE_CMD = 'wget -q --no-check-certificate "%s/installer.sh" -O - | NORESTART=1 /bin/sh' % UPDATE_BASE
DEFAULT_SETTINGS = {'tmdb': '', 'omdb': '', 'fanart': '', 'language': 'en-US', 'posters': True, 'backdrops': True, 'translate': True, 'theme': 'red', 'clock': 'royal', 'clock_smooth': True, 'anim': True, 'menu_style': 'classic', 'channels_style': 'classic', 'infobar_style': 'classic', 'sib_style': 'classic', 'ibposter_style': 'left', 'rating': True, 'image': '', 'family': '', 'ch_font': 'normal', 'ch_preview': 'poster', 'ch_bgposter': False, 'ch_rowart': False, 'fit_screens': True, 'ib_backdrop': 'band', 'ib_led': True, 'ib_meter_color': 'classic', 'ib_meter_shape': 'line', 'menu_bg': 'auto', 'menu_anim': True, 'osd_fit': True, 'epg_english': True, 'date_format': 'skin', 'label_lang': 'en', 'ib_meter_back': True, 'weather_forecast': True, 'event_color': 'default', 'ch_rows': 'normal', 'pl_font': 'normal', 'ib_alpha': 'normal', 'adult_filter': 'normal', 'weather': True, 'weather_city': '', 'weather_mode': 'auto', 'weather_lat': None, 'weather_lon': None, 'weather_place_en': '', 'weather_place_ar': '', 'weather_units': 'c', 'weather_lang': 'ar', 'ar_text_font': 'tajawal', 'ar_title_font': 'lalezar', 'arabic_posters': 'auto', 'logo3d': True, 'weather_pos': 'top_right', 'pl_layout': 'grid', 'tr_lang': 'ar', 'tr_service': 'auto', 'tr_key': '', 'tr_region': ''}
_settings = dict(DEFAULT_SETTINGS)
_settings_mtime = -1
_settings_checked = [0.0]
KEYS_FILES = ('/tmp/MohammedSkin_keys.txt', '/media/usb/MohammedSkin_keys.txt', '/media/hdd/MohammedSkin_keys.txt', '/media/mmc/MohammedSkin_keys.txt')
_KEY_NAMES = {'tmdb': 'tmdb', 'omdb': 'omdb', 'fanart': 'fanart', 'fanart.tv': 'fanart', 'fanarttv': 'fanart', 'apifootball': 'apifootball', 'football': 'apifootball', 'apisports': 'apifootball'}

def restart_gui(session=None):
    # Restart the GUI the standard way (retvalue 3) on every image, VTi included:
    # enigma2 saves its settings and exits, and the system starts it again.
    # Only if that cannot be done is the process ended directly.
    try:
        from Screens.Standby import TryQuitMainloop
        session.open(TryQuitMainloop, 3)
    except Exception:
        import os
        os._exit(0)

def import_keys_file():
    for path in KEYS_FILES:
        if not os.path.isfile(path):
            continue
        found = {}
        try:
            with open(path) as f:
                for line in f:
                    m = re.match('\\s*([A-Za-z.]+)\\s*[=:]\\s*[\'\\"]?([^\'\\"\\s]+)', line)
                    if m and m.group(1).lower() in _KEY_NAMES:
                        found[_KEY_NAMES[m.group(1).lower()]] = m.group(2).strip()
        except Exception as e:
            print('[MohammedSkin] keys file %s: %s' % (path, e))
            continue
        if found:
            data = {}
            try:
                with open(SETTINGS_FILE) as f:
                    data = json.load(f)
            except Exception:
                pass
            data.update(found)
            save_settings(data)
            print('[MohammedSkin] keys taken from %s: %s' % (path, ', '.join(sorted(found))))
        try:
            os.rename(path, path + '.done')
        except Exception:
            try:
                os.remove(path)
            except Exception:
                pass
_tag = []

def device_tag():
    if _tag:
        return _tag[0]
    value = ''
    for path in ('/etc/machine-id', '/var/lib/dbus/machine-id'):
        lines = _read_lines(path) if '_read_lines' in globals() else []
        if lines and lines[0].strip():
            value = lines[0].strip()
            break
    if not value:
        try:
            for n in sorted(os.listdir('/sys/class/net')):
                if n != 'lo':
                    with open('/sys/class/net/%s/address' % n) as f:
                        value += f.read().strip()
        except Exception:
            pass
    _tag.append(value or 'receiver')
    return _tag[0]

def terms_sig():
    import hashlib
    return hashlib.sha256(('MohammedSkin|pledge|v2|' + device_tag()).encode('utf-8')).hexdigest()[:32]

def terms_accepted(data=None):
    st = data if data is not None else settings()
    return bool(st.get('terms_sig')) and st.get('terms_sig') == terms_sig()
_purged = [False]

def purge_posters_once():
    if _purged[0]:
        return
    _purged[0] = True
    try:
        with open(SETTINGS_FILE) as f:
            data = json.load(f)
    except Exception:
        data = {}
    if data.get('purged_2198'):
        return
    import shutil
    for d in ['/tmp/MohammedSkin'] + [os.path.join(b, 'MohammedSkin_cache') for b in ('/media/hdd', '/media/usb', '/media/mmc')]:
        try:
            shutil.rmtree(d, ignore_errors=True)
        except Exception:
            pass
    try:
        os.makedirs(CACHE_DIR)
    except Exception:
        pass
    if data:
        if not terms_accepted(data):
            for k in ('tmdb', 'omdb', 'fanart', 'apifootball'):
                data[k] = ''
            data['notice_solid'] = False
        data['purged_2198'] = True
        try:
            with open(SETTINGS_FILE, 'w') as f:
                json.dump(data, f, indent=1)
        except Exception:
            pass

def settings():
    global _settings, _settings_mtime
    now = time.time()
    if _settings_mtime != -1 and now - _settings_checked[0] < 2.0:
        return _settings
    _settings_checked[0] = now
    try:
        purge_posters_once()
    except Exception:
        pass
    try:
        import_keys_file()
    except Exception:
        pass
    try:
        mtime = os.path.getmtime(SETTINGS_FILE)
    except OSError:
        mtime = 0
    if mtime != _settings_mtime:
        data = dict(DEFAULT_SETTINGS)
        if mtime:
            try:
                with open(SETTINGS_FILE) as f:
                    data.update(json.load(f))
            except Exception:
                pass
        _settings, _settings_mtime = (data, mtime)
    return _settings

def _cache_location():
    if settings().get('poster_store') == 'disk':
        for base in ('/media/hdd', '/media/usb', '/media/mmc'):
            try:
                if os.path.ismount(base) and os.access(base, os.W_OK):
                    return os.path.join(base, 'MohammedSkin_cache')
            except Exception:
                pass
    return '/tmp/MohammedSkin'

def save_settings(data):
    global _settings, _settings_mtime
    merged = dict(DEFAULT_SETTINGS)
    merged.update(data)
    merged.setdefault('purged_2198', True)
    with open(SETTINGS_FILE, 'w') as f:
        json.dump(merged, f, indent=1)
    _settings, _settings_mtime = (merged, -1)
_OSD_FULL = {'dst_left': 0, 'dst_top': 0, 'dst_width': 720, 'dst_height': 576}

def _osd_items():
    try:
        from Components.config import config
        o = config.osd
        items = dict(((k, getattr(o, k)) for k in _OSD_FULL))
        if not os.access('/proc/stb/fb/dst_left', os.W_OK):
            return None
        return items
    except Exception:
        return None

def _osd_apply(items, values):
    from Components.config import configfile
    for k in ('dst_left', 'dst_top', 'dst_width', 'dst_height'):
        items[k].setValue(int(values[k]))
    for k in items:
        items[k].save()
    try:
        configfile.save()
    except Exception:
        pass

def osd_is_full():
    items = _osd_items()
    return items is None or all((int(items[k].value) == v for k, v in _OSD_FULL.items()))

def fit_osd(restore=False):
    items = _osd_items()
    if items is None:
        return False
    st = dict(settings())
    try:
        if restore:
            prev = st.get('osd_prev')
            if not prev:
                return False
            _osd_apply(items, prev)
            st.pop('osd_prev', None)
            save_settings(st)
            return True
        cur = dict(((k, int(items[k].value)) for k in _OSD_FULL))
        if cur == _OSD_FULL:
            return False
        if not st.get('osd_prev'):
            st['osd_prev'] = cur
            save_settings(st)
        _osd_apply(items, _OSD_FULL)
        return True
    except Exception as e:
        print('MohammedSkin: screen position: %s' % e)
        return False

def auto_fit_osd():
    st = settings()
    if st.get('osd_fit_done') or not st.get('osd_fit', True):
        return False
    st = dict(st)
    st['osd_fit_done'] = True
    save_settings(st)
    return fit_osd()
_ARABIC = re.compile(u'[\u0600-ۿ]')
_YEAR = re.compile('[\\(\\[]\\s*((?:19|20)\\d{2})\\s*[\\)\\]]')
_NOISE = ['\\[[^\\]]*\\]', '\\((?:hd|fhd|uhd|4k|sd|new|live|ws|16:9|\\d+\\+)\\)', '\\b(?:s\\d{1,2}\\s*e\\d{1,3})\\b.*$', '\\b(?:season|staffel|saison|temporada)\\s*\\d+.*$', '\\b(?:episode|ep\\.?|folge|episodio)\\s*\\d+.*$', u'(?:الحلقة|حلقة)\\s*\\d+.*$', u'(?:الموسم|موسم)\\s*\\d+.*$', u'\\bح\\s*\\d+\\b.*$', u'(?:مباشر|إعادة|اعادة)', '\\b(?:live|repeat|premiere|new)\\s*:?', u'(?:الجزء|(?<!\\S)ج)\\s*\\d+.*$', u'(?:الموسم|الجزء)\\s+\\S+\\s*$', u'(?:عرض أول|عرض اول|حصرياً?|جديد|بث مباشر|مدبلج|مترجم)', u'الحلقة الأخيرة(?:\\s+من)?', '\\((?:arabic\\s+)?(?:dubbed|subtitled|dub|sub)\\)|\\b(?:arabic\\s+)?dubbed\\b', '\\s\\|\\s.*$', '\\b(?:hd|fhd|uhd|4k)\\b', '\\+\\d{1,2}\\b', '\\(?\\b(?:odc|ep|epis|eps)\\.?\\s*\\d+.*$', '\\b[ts]\\d{1,2}\\s*[-\\u2013,.]?\\s*(?:ep\\.?|odc\\.?|e|odcinek)\\s*\\d+.*$', '\\b(?:odcinek|teil|partie|parte|aflevering|afl\\.?|deel|b\\xf6l\\xfcm|sezon)\\s*\\d+.*$', u'\\b(?:часть|серия|серія|сезон|выпуск|випуск)\\s*\\d+.*$', '\\(\\s*\\d+\\s*/\\s*\\d+\\s*\\)|\\b\\d+\\s*/\\s*\\d+\\s*$', '\\s[ts]\\d{1,2}[\\s\\-\\u2013:,.]*$', '\\((?:r|wh|w|rpt|repeat|replay|new|nowo\\u015b\\u0107|premiera|estreno)\\)', u'第[\\d零一二三四五六七八九十百]+[集季部期回话].*$', u'[（(](?:重播|首播|直播|精编版|完整版|国语|粤语|高清)[）)]', u'(?:重播|首播|直播)[:：]?']
_NOISE = [re.compile(p, re.I | re.U) for p in _NOISE]
_EMPTY_BRACKETS = re.compile('\\(\\s*\\)|\\[\\s*\\]')
_LEAD_WORDS = re.compile(u'^(?:فيلم|مسلسل|film|movie|series|serie)\\s*[:\\-]?\\s+', re.I | re.U)

def clean_title(name):
    if not name:
        return ('', None)
    try:
        name = name.decode('utf-8', 'ignore')
    except AttributeError:
        pass
    name = name.replace('\x86', '').replace('\x87', '').strip()
    year = None
    m = _YEAR.search(name)
    if m:
        year = m.group(1)
        name = _YEAR.sub(' ', name)
    for rx in _NOISE:
        name = rx.sub(' ', name)
    name = _EMPTY_BRACKETS.sub(' ', name)
    name = re.sub('^[\\s\\-:|,.]+', '', name)
    name = _LEAD_WORDS.sub('', name.strip())
    name = re.sub('[\\s\\-:|,.]+$', '', name)
    name = re.sub('^[\\s\\-:|,.]+', '', name)
    return (re.sub('\\s{2,}', ' ', name).strip(), year)

def query_variants(title, arabic=False):
    out = []
    if title:
        out.append(title)
        for sep in (' - ', ': ', ' – ', u' ، ', '/'):
            if sep in title:
                head = title.split(sep)[0].strip()
                if len(head) >= 3 and head not in out:
                    out.append(head)
        if arabic and (not _ARABIC.search(title)):
            for q in list(out):
                alt = re.sub('\\b[Ee]l[\\s-]', 'Al ', q) if re.search('\\b[Ee]l[\\s-]', q) else re.sub('\\b[Aa]l[\\s-]', 'El ', q)
                if alt != q and alt not in out:
                    out.append(alt)
    return out[:4]
_SERIES_HINTS = re.compile('\\b(?:s\\d{1,2}\\s*e\\d{1,3}|season|staffel|saison|episode|folge|ep\\.?\\s*\\d+)\\b|الحلقة|حلقة|الموسم|مسلسل', re.I | re.U)
_FILM_HINTS = re.compile('\\b(?:film|movie|spielfilm|kinofilm)\\b|\\u0641\\u064a\\u0644\\u0645', re.I | re.U)

def guess_kind(event):
    if event is None:
        return ''
    try:
        text = ' '.join((x for x in (event.getEventName(), event.getShortDescription(), event.getExtendedDescription()) if x))
        duration = event.getDuration() or 0
    except Exception:
        return ''
    try:
        text = text.decode('utf-8', 'ignore')
    except AttributeError:
        pass
    if _SERIES_HINTS.search(text):
        return 'series'
    if _FILM_HINTS.search(text) or duration >= 75 * 60:
        return 'film'
    return ''
_ssl_ctx = None

def _open(url, headers=None, timeout=None, data=None):
    global _ssl_ctx
    timeout = timeout or TIMEOUT
    hdr = {'User-Agent': UA, 'Accept': '*/*'}
    if headers:
        hdr.update(headers)
    req = Request(url, data=data, headers=hdr)
    try:
        return urlopen(req, timeout=timeout, context=_ssl_ctx) if _ssl_ctx else urlopen(req, timeout=timeout)
    except ssl.SSLError:
        _ssl_ctx = ssl._create_unverified_context()
        return urlopen(req, timeout=timeout, context=_ssl_ctx)
    except Exception as e:
        if 'CERTIFICATE' in str(e).upper():
            _ssl_ctx = ssl._create_unverified_context()
            return urlopen(req, timeout=timeout, context=_ssl_ctx)
        raise

def get_json(url, headers=None, timeout=None, data=None):
    try:
        r = _open(url, headers, timeout, data)
        return json.loads(r.read().decode('utf-8', 'ignore'))
    except Exception:
        return None

def _image_bytes(data):
    if data[:3] == b'\xff\xd8\xff' or data[:8] == b'\x89PNG\r\n\x1a\n' or data[:4] == b'GIF8':
        return data
    if data[:4] == b'RIFF' and data[8:12] == b'WEBP':
        try:
            import io
            from PIL import Image
            out = io.BytesIO()
            Image.open(io.BytesIO(data)).convert('RGB').save(out, 'JPEG', quality=88)
            return out.getvalue()
        except Exception:
            return None
    return None

def download(url, path):
    try:
        data = _open(url).read()
        if len(data) < 1500:
            return False
        data = _image_bytes(data)
        if not data:
            return False
        tmp = path + '.part'
        with open(tmp, 'wb') as f:
            f.write(data)
        os.rename(tmp, path)
        return True
    except Exception:
        return False
_AR_MARKS = re.compile(u'[ً-ْٰـ]')
_STOP = set(['the', 'a', 'an', 'el', 'al', 'la', 'le', 'les', 'l', 'der', 'die', 'das', 'of', 'and', 'wa', 'w'])

def norm_title(s):
    import unicodedata
    s = (s or '').lower()
    s = _AR_MARKS.sub('', s)
    for a, b in ((u'أ', u'ا'), (u'إ', u'ا'), (u'آ', u'ا'), (u'ٱ', u'ا'), (u'ة', u'ه'), (u'ى', u'ي'), (u'ؤ', u'و'), (u'ئ', u'ي')):
        s = s.replace(a, b)
    s = unicodedata.normalize('NFKD', s)
    s = ''.join((c for c in s if not unicodedata.combining(c)))
    s = s.replace('&', ' and ')
    s = re.sub('[^\\w\\s]', ' ', s, flags=re.U).replace('_', ' ')
    words = []
    for w in s.split():
        if w in _STOP:
            continue
        if w.startswith(u'ال') and len(w) > 3:
            w = w[2:]
        elif w.startswith(u'وال') and len(w) > 4:
            w = w[3:]
        words.append(w)
    return ' '.join(words)

def _skeleton(s):
    return re.sub('(.)\\1+', '\\1', re.sub('[aeiouy]', '', s))

def title_sim(a, b):
    from difflib import SequenceMatcher
    a, b = (norm_title(a), norm_title(b))
    if not a or not b:
        return 0.0
    if a == b:
        return 1.0
    r = SequenceMatcher(None, a, b).ratio()
    if not _ARABIC.search(a + b):
        sa, sb = (_skeleton(a.replace(' ', '')), _skeleton(b.replace(' ', '')))
        if len(sa) >= 3 and len(sb) >= 3:
            r = max(r, SequenceMatcher(None, sa, sb).ratio() * 0.96)
    ta, tb = (set(a.split()), set(b.split()))
    if min(len(ta), len(tb)) >= 2 and (ta <= tb or tb <= ta):
        r = max(r, 0.88)
    short, long_ = (a, b) if len(a) <= len(b) else (b, a)
    if len(short) >= 5 and (long_.startswith(short + ' ') or long_.endswith(' ' + short)):
        r = max(r, 0.8)
    return r

def best_sim(q, names):
    return max([title_sim(q, n) for n in names if n] or [0.0])

def sim_needed(q):
    n = norm_title(q)
    words = len(n.split())
    if words <= 1:
        return 0.92 if len(n) <= 6 else 0.84
    return 0.74

def _years_clash(year, ry):
    try:
        return bool(year and ry) and abs(int(year) - int(ry)) > 1
    except ValueError:
        return False

def _tmdb_names(d):
    out = []
    if not d:
        return out
    alt = d.get('alternative_titles') or {}
    for t in alt.get('titles') or alt.get('results') or []:
        out.append(t.get('title'))
    for t in (d.get('translations') or {}).get('translations') or []:
        data = t.get('data') or {}
        out.append(data.get('title') or data.get('name'))
    out += [d.get('title'), d.get('name'), d.get('original_title'), d.get('original_name')]
    return [n for n in out if n]

def src_tmdb(q, year, kind, arabic=False, hint=None):
    key = tmdb_key()
    if not key:
        return None
    headers = None
    if key.startswith('eyJ'):
        headers = {'Authorization': 'Bearer ' + key}
    lang = settings().get('language', 'en-US')
    langs = [lang]
    if arabic or _ARABIC.search(q):
        langs = ['ar-SA'] + [l for l in (lang, 'en-US') if l != 'ar-SA']
    elif lang != 'en-US':
        langs.append('en-US')
    cands = {}
    found = {}

    def search(lg):
        url = 'https://api.themoviedb.org/3/search/multi?include_adult=false&language=%s&query=%s' % (lg, quote(q.encode('utf-8')))
        if headers is None:
            url += '&api_key=' + key
        found[lg] = get_json(url, headers)
    threads = [threading.Thread(target=search, args=(lg,)) for lg in langs[:2]]
    for t in threads:
        t.daemon = True
        t.start()
    for t in threads:
        t.join(TIMEOUT + 2)
    for lg in langs[:2]:
        data = found.get(lg)
        for rank, r in enumerate((data or {}).get('results', [])[:10]):
            mt = r.get('media_type')
            if mt not in ('movie', 'tv') or not r.get('poster_path'):
                continue
            c = cands.setdefault((mt, r.get('id')), {'r': r, 'names': set(), 'rank': rank})
            c['rank'] = min(c['rank'], rank)
            for k in ('title', 'name', 'original_title', 'original_name'):
                if r.get(k):
                    c['names'].add(r[k])
    if not cands:
        return None
    need = sim_needed(q)
    scored = []
    for c in cands.values():
        r = c['r']
        ry = (r.get('release_date') or r.get('first_air_date') or '')[:4]
        sim = best_sim(q, c['names'])
        sc = sim * 10 - c['rank'] * 0.15 + min(1.0, (r.get('popularity') or 0) / 60.0) * 0.4
        if year and ry == year:
            sc += 2.5
        elif _years_clash(year, ry):
            sc -= 4
        elif not year and hint and ry:
            sc += 1.5 if ry == hint else -1.0 if _years_clash(hint, ry) else 0
        if kind == 'film' and r.get('media_type') == 'movie' or (kind == 'series' and r.get('media_type') == 'tv'):
            sc += 1
        if arabic and r.get('original_language') == 'ar':
            sc += 1.5
        elif arabic and r.get('original_language') in ('tr', 'hi', 'ko'):
            sc += 0.4
        scored.append((sc, sim, r))
    scored.sort(key=lambda t: -t[0])
    r = d = None
    for sc, sim, cand in scored[:2]:
        ry = (cand.get('release_date') or cand.get('first_air_date') or '')[:4]
        if _years_clash(year, ry) and sim < 0.97 or sim < 0.45:
            continue
        dd = tmdb_details(cand.get('media_type'), cand.get('id'), key, headers)
        if sim >= need or best_sim(q, _tmdb_names(dd)) >= need:
            r, d = (cand, dd)
            break
    if r is None:
        return None
    if tmdb_adult(r, key, headers, d):
        return BLOCKED
    out = {'poster': 'https://image.tmdb.org/t/p/w342' + r['poster_path'], 'kind': 'film' if r.get('media_type') == 'movie' else 'series', 'tmdb': r.get('id'), 'tmdb_type': r.get('media_type')}
    if d is not None:
        imgs = d.get('images') or {}
        if settings().get('arabic_posters', 'auto') != 'off':
            ar = [p for p in imgs.get('posters', []) if p.get('iso_639_1') == 'ar' and p.get('file_path')]
            if ar:
                ar.sort(key=lambda p: (-(p.get('vote_average') or 0), -(p.get('vote_count') or 0)))
                out['poster_ar_url'] = 'https://image.tmdb.org/t/p/w342' + ar[0]['file_path']
        if settings().get('backdrops', True):
            skip = r.get('backdrop_path')
            out['scenes'] = ['https://image.tmdb.org/t/p/w300' + b['file_path'] for b in imgs.get('backdrops', []) if b.get('file_path') and b.get('file_path') != skip and (b.get('iso_639_1') in (None, 'en', 'ar'))][:SCENES]
    if r.get('vote_count', 0) and r.get('vote_average'):
        out['rating'], out['votes'], out['rating_src'] = (float(r['vote_average']), int(r.get('vote_count') or 0), 'TMDB')
    out['year'] = (r.get('release_date') or r.get('first_air_date') or '')[:4]
    out['genres'] = [TMDB_GENRES[g] for g in r.get('genre_ids', []) if g in TMDB_GENRES][:2]
    if r.get('backdrop_path'):
        out['backdrop'] = 'https://image.tmdb.org/t/p/w1280' + r['backdrop_path']
    return out
SCENES = 5

def user_key(name):
    st = settings()
    if not terms_accepted(st):
        return ''
    return (st.get(name, '') or '').strip()

def tmdb_key():
    return user_key('tmdb')
TMDB_GENRES = {28: 'Action', 12: 'Adventure', 16: 'Animation', 35: 'Comedy', 80: 'Crime', 99: 'Documentary', 18: 'Drama', 10751: 'Family', 14: 'Fantasy', 36: 'History', 27: 'Horror', 10402: 'Music', 9648: 'Mystery', 10749: 'Romance', 878: 'Sci-Fi', 10770: 'TV Movie', 53: 'Thriller', 10752: 'War', 37: 'Western', 10759: 'Action', 10762: 'Kids', 10763: 'News', 10764: 'Reality', 10765: 'Sci-Fi', 10766: 'Soap', 10767: 'Talk', 10768: 'War'}
ADULT_KEYWORDS = ('erotic', 'erotica', 'softcore', 'soft core', 'sexploitation', 'porn', 'pinku', 'pink film', 'explicit sex', 'unsimulated sex', 'sex film', 'adult film', 'adult movie', 'adult entertainment', 'stripper', 'striptease', 'playboy', 'bdsm', 'fetish', 'sex tape', 'camgirl', 'onlyfans', 'nymphomania', 'orgy')
STRICT_KEYWORDS = ('nudity', 'nude', 'naked', 'sex scene', 'sex', 'sexuality', 'sexual', 'lingerie', 'prostitut', 'escort', 'seduction', 'affair', 'lust', 'threesome', 'brothel', 'bikini', 'sexy')
ADULT_CERTS = ('NC-17', 'X', 'XXX', 'R18', 'R-18', 'R18+', 'X18+', '21', '21+')
STRICT_CERTS = ('R', 'TV-MA', '18', '18+', '+18', 'M18')
FAMILY_KEYWORDS = ('nudity', 'nude', 'naked', 'sex scene', 'full frontal', 'topless', 'lingerie', 'striptease', 'erotic')
_ADULT_TEXT = re.compile('\\b(?:xxx|porn\\w*|erotic\\w*|erotik\\w*|erotique|softcore|playboy|hustler|brazzers|penthouse|dorcel|redlight|private\\s+(?:tv|spice)|adults?\\s+only|adult\\s+(?:movie|film|channel)|x-?rated)\\b|للكبار فقط|إباحي|اباحي', re.I | re.U)
_STRICT_TEXT = re.compile('\\b(?:sex\\w*|nude|naked|nudity|sexy|lingerie|bikini)\\b|(?:^|\\s|\\()\\+?18\\+?(?:\\)|\\s|$)|عارية?(?:\\s|$)', re.I | re.U)
_ADULT_CHANNEL = re.compile('xxx|adult|playboy|hustler|brazzers|penthouse|dorcel|redlight|private|erotic|erotik|sexview|babes|18\\s*\\+|\\+\\s*18|spice|venus|vivid|reality\\s*kings|الكبار', re.I | re.U)
BLOCKLIST_URL = UPDATE_BASE + '/blocklist.txt'
BLOCKLIST_TTL = 6 * 3600
_IMG_FILE = '/etc/enigma2/MohammedSkin.images'
_blocklist = {'t': 0, 'ids': set(), 'titles': set(), 'words': [], 'channels': [], 'busy': False}
OWNER_FILE = '/etc/enigma2/MohammedSkin.owner'

def is_owner():
    return os.path.isfile(OWNER_FILE)

def adult_level():
    if not is_owner():
        return 'channels'
    v = (settings().get('adult_filter') or 'normal').strip().lower()
    return v if v in ('off', 'normal', 'strict') else 'normal'

def _norm_text(text):
    try:
        text = text.decode('utf-8', 'ignore')
    except AttributeError:
        pass
    return re.sub('\\s+', ' ', (text or '').replace('\x86', '').replace('\x87', '')).strip()

def refresh_blocklist(force=False):
    b = _blocklist
    if b['busy'] or (not force and time.time() - b['t'] < BLOCKLIST_TTL):
        return

    def work():
        try:
            raw = _open(BLOCKLIST_URL + '?t=%d' % int(time.time())).read().decode('utf-8', 'ignore')
            ids, titles, words, chans, imgs = (set(), set(), [], [], [])
            for line in raw.splitlines():
                line = line.split('#', 1)[0].strip()
                if ':' not in line:
                    continue
                kind, value = line.split(':', 1)
                kind, value = (kind.strip().lower(), value.strip())
                if not value:
                    continue
                if kind == 'tmdb':
                    ids.add(value.lower().replace(' ', ''))
                elif kind == 'title':
                    titles.add(value.lower())
                elif kind == 'word':
                    words.append(value.lower())
                elif kind == 'channel':
                    chans.append(value.lower())
                elif kind == 'image':
                    imgs.append(value)
            b.update({'ids': ids, 'titles': titles, 'words': words, 'channels': chans})
            try:
                with open(_IMG_FILE, 'w') as f:
                    f.write('\n'.join(imgs))
            except Exception:
                pass
            b['t'] = time.time()
        except Exception:
            b['t'] = time.time() - BLOCKLIST_TTL + 15 * 60
        b['busy'] = False
    b['busy'] = True
    th = threading.Thread(target=work, name='MohammedSkinBlocklist')
    th.daemon = True
    th.start()

def adult_text(text, level=None):
    level = level or adult_level()
    if level in ('off', 'channels') or not text:
        return False
    text = _norm_text(text)
    low = text.lower()
    refresh_blocklist()
    if _ADULT_TEXT.search(text):
        return True
    if any((w in low for w in _blocklist['words'])):
        return True
    return level == 'strict' and bool(_STRICT_TEXT.search(text))

def adult_channel(name, level=None):
    level = level or adult_level()
    if level == 'off' or not name:
        return False
    name = _norm_text(name)
    refresh_blocklist()
    low = name.lower()
    if any((c in low for c in _blocklist['channels'])):
        return True
    return bool(_ADULT_CHANNEL.search(name))

def adult_event(event, channel_name=''):
    level = adult_level()
    if level == 'off':
        return False
    if channel_name and adult_channel(channel_name, level):
        return True
    if event is None or level == 'channels':
        return False
    try:
        name = event.getEventName() or ''
        short = event.getShortDescription() or ''
    except Exception:
        return False
    title = clean_title(name)[0].lower()
    if title and title in _blocklist['titles']:
        return True
    return adult_text(name + ' \n ' + short, level)

def _keyword_hit(names, level):
    for n in names:
        n = (n or '').lower()
        if any((k in n for k in ADULT_KEYWORDS)):
            return True
        if level == 'strict' and any((k == n or n.startswith(k + ' ') or n.endswith(' ' + k) or (k in n) for k in STRICT_KEYWORDS)):
            return True
        if level == 'family' and any((k in n for k in FAMILY_KEYWORDS)):
            return True
    return False

def _cert_hit(certs, level):
    certs = set(((c or '').strip().upper() for c in certs if c))
    if certs & set(ADULT_CERTS):
        return True
    return level == 'strict' and bool(certs & set(STRICT_CERTS))

def tmdb_details(mt, tid, key, headers):
    if mt not in ('movie', 'tv') or not tid:
        return None
    extra = 'keywords,release_dates,images,alternative_titles,translations' if mt == 'movie' else 'keywords,content_ratings,images,alternative_titles,translations'
    url = 'https://api.themoviedb.org/3/%s/%s?append_to_response=%s&include_image_language=ar,en,null' % (mt, tid, extra)
    if not key.startswith('eyJ'):
        url += '&api_key=' + key
    return get_json(url, headers)

def tmdb_adult(r, key, headers, details=False):
    level = adult_level()
    if level in ('off', 'channels'):
        return bool(r.get('adult'))
    refresh_blocklist()
    mt, tid = (r.get('media_type'), r.get('id'))
    if r.get('adult'):
        return True
    if '%s:%s' % (mt, tid) in _blocklist['ids']:
        return True
    title = (r.get('title') or r.get('name') or '').lower()
    orig = (r.get('original_title') or r.get('original_name') or '').lower()
    if title in _blocklist['titles'] or orig in _blocklist['titles']:
        return True
    if adult_text(' '.join((r.get('title') or r.get('name') or '', r.get('overview') or '')), level):
        return True
    d = details if details is not False else tmdb_details(mt, tid, key, headers)
    if not d:
        return False
    if d.get('adult'):
        return True
    kw = d.get('keywords') or {}
    names = [k.get('name') for k in kw.get('keywords') or kw.get('results') or []]
    if _keyword_hit(names, level):
        return True
    certs = []
    if mt == 'movie':
        for c in (d.get('release_dates') or {}).get('results', []):
            for rd in c.get('release_dates', []):
                certs.append(rd.get('certification'))
    else:
        for c in (d.get('content_ratings') or {}).get('results', []):
            certs.append(c.get('rating'))
    return _cert_hit(certs, level)
BLOCKED = {'blocked': True}

def add_rating(r, q, year):
    return r

def tmdb_scenes(tmdb_id, tmdb_type, skip=None):
    key = tmdb_key()
    if not key or not tmdb_id or tmdb_type not in ('movie', 'tv'):
        return []
    url = 'https://api.themoviedb.org/3/%s/%s/images?include_image_language=null,en' % (tmdb_type, tmdb_id)
    headers = None
    if key.startswith('eyJ'):
        headers = {'Authorization': 'Bearer ' + key}
    else:
        url += '&api_key=' + key
    data = get_json(url, headers) or {}
    out = []
    for b in data.get('backdrops', []):
        fp = b.get('file_path')
        if fp and fp != skip:
            out.append('https://image.tmdb.org/t/p/w300' + fp)
        if len(out) >= SCENES:
            break
    return out

def src_tvmaze(q, year, kind):
    data = get_json('https://api.tvmaze.com/singlesearch/shows?q=' + quote(q.encode('utf-8')))
    if not data or not data.get('image') or title_sim(q, data.get('name') or '') < sim_needed(q):
        return None
    level = adult_level()
    if level not in ('off', 'channels') and ('Adult' in (data.get('genres') or []) or adult_text(data.get('name') or '', level) or (level == 'strict' and adult_text(re.sub('<[^>]+>', ' ', data.get('summary') or ''), level))):
        return BLOCKED
    img = data['image'].get('original') or data['image'].get('medium')
    out = {'poster': img, 'kind': 'series', 'year': (data.get('premiered') or '')[:4], 'genres': (data.get('genres') or [])[:2]}
    avg = (data.get('rating') or {}).get('average')
    if avg:
        out['rating'], out['rating_src'] = (float(avg), 'TVmaze')
    imdb_id = (data.get('externals') or {}).get('imdb')
    if imdb_id:
        out['imdb'] = imdb_id
    if settings().get('backdrops', True) and data.get('id'):
        imgs = get_json('https://api.tvmaze.com/shows/%s/images' % data['id']) or []
        scenes = []
        for i in imgs:
            if i.get('type') == 'background':
                res = i.get('resolutions', {})
                big = (res.get('original') or res.get('medium') or {}).get('url')
                small = (res.get('medium') or res.get('original') or {}).get('url')
                if big and 'backdrop' not in out:
                    out['backdrop'] = big
                elif small:
                    scenes.append(small)
        out['scenes'] = scenes[:SCENES]
    return out

def src_itunes(q, year, kind):
    data = get_json('https://itunes.apple.com/search?media=movie&entity=movie&limit=5&term=' + quote(q.encode('utf-8')))
    if not data:
        return None
    res = data.get('results', [])
    if year:
        res = sorted(res, key=lambda r: r.get('releaseDate', '')[:4] != year)
    level = adult_level()
    for r in res:
        if title_sim(q, r.get('trackName') or '') < sim_needed(q) or _years_clash(year, (r.get('releaseDate') or '')[:4]):
            continue
        art = r.get('artworkUrl100')
        if level not in ('off', 'channels') and (_cert_hit([r.get('contentAdvisoryRating')], level) or adult_text(r.get('trackName') or '', level) or r.get('primaryGenreName', '').lower() in ('adult', 'erotic', 'erotica')):
            return BLOCKED
        if art:
            return {'poster': art.replace('100x100bb', '400x600bb'), 'kind': 'film'}
    return None

def src_imdb(q, year, kind):
    if adult_level() == 'strict':
        return None
    first = q[0].lower() if q and q[0].isalnum() and (ord(q[0]) < 128) else 'x'
    data = get_json('https://v3.sg.media-imdb.com/suggestion/%s/%s.json' % (first, quote(q.encode('utf-8'))))
    if not data:
        return None
    cands = [d for d in data.get('d', []) if d.get('i') and d.get('q') in ('feature', 'TV series', 'TV mini-series', 'TV movie')]
    if year:
        cands.sort(key=lambda d: str(d.get('y', '')) != year)
    for d in cands:
        if title_sim(q, d.get('l') or '') < sim_needed(q) or _years_clash(year, str(d.get('y') or '')):
            continue
        if adult_text(d.get('l') or ''):
            return BLOCKED
        url = d['i'].get('imageUrl')
        if url:
            url = re.sub('\\._V1_.*?\\.jpg$', '._V1_SX400.jpg', url)
            return {'poster': url, 'kind': 'film' if d.get('q') in ('feature', 'TV movie') else 'series', 'imdb': d.get('id'), 'year': str(d.get('y') or '')}
    return None

def src_omdb(q, year, kind):
    key = user_key('omdb')
    if not key:
        return None
    url = 'https://www.omdbapi.com/?apikey=%s&t=%s' % (key, quote(q.encode('utf-8')))
    if year:
        url += '&y=' + year
    data = get_json(url)
    if not data or data.get('Response') != 'True' or (not data.get('Poster', '').startswith('http')):
        return None
    if title_sim(q, data.get('Title') or '') < sim_needed(q):
        return None
    level = adult_level()
    if level not in ('off', 'channels') and (_cert_hit([data.get('Rated')], level) or 'adult' in (data.get('Genre') or '').lower() or adult_text(data.get('Title') or '', level)):
        return BLOCKED
    out = {'poster': data['Poster'], 'kind': 'series' if data.get('Type') == 'series' else 'film', 'imdb': data.get('imdbID'), 'year': (data.get('Year') or '')[:4], 'genres': [g.strip() for g in (data.get('Genre') or '').split(',') if g.strip() and g.strip() != 'N/A'][:2]}
    try:
        out['rating'], out['rating_src'] = (float(data.get('imdbRating')), 'IMDb')
    except (TypeError, ValueError):
        pass
    return out

def fanart_backdrop(tmdb_id, tmdb_type):
    key = user_key('fanart')
    if not key or not tmdb_id or tmdb_type != 'movie':
        return None
    data = get_json('https://webservice.fanart.tv/v3/movies/%s?api_key=%s' % (tmdb_id, key))
    if data:
        for k in ('moviebackground', 'moviethumb'):
            for i in data.get(k, []):
                if i.get('url'):
                    return i['url']
    return None
LOOKUP_BUDGET = 14

def lookup(title, year, kind, arabic=False, extra=(), hint=None):
    if adult_level() not in ('off', 'channels') and (title.lower() in _blocklist['titles'] or adult_text(title)):
        return BLOCKED
    if not (tmdb_key() or user_key('omdb')):
        return None
    start = time.time()
    tm = lambda q, y, k: src_tmdb(q, y, k, arabic, hint)
    if _ARABIC.search(title) or (arabic and tmdb_key()):
        others = [src_omdb]
    elif kind == 'series':
        others = [src_tvmaze, src_imdb, src_omdb, src_itunes]
    else:
        others = [src_itunes, src_imdb, src_omdb, src_tvmaze]
    queries = query_variants(title, arabic)
    for e in extra or ():
        if e and e not in queries:
            queries.append(e)
    steps = [(tm, q) for q in queries] + [(src, queries[0]) for src in others]
    for src, q in steps:
        if time.time() - start > LOOKUP_BUDGET:
            break
        try:
            r = src(q, year, kind)
        except Exception:
            r = None
        if r and r.get('blocked'):
            return BLOCKED
        if r and r.get('poster'):
            if not r.get('backdrop') and settings().get('backdrops', True):
                b = fanart_backdrop(r.get('tmdb'), r.get('tmdb_type'))
                if b:
                    r['backdrop'] = b
            if 'scenes' not in r and r.get('tmdb') and settings().get('backdrops', True):
                skip = (r.get('backdrop') or '').split('/t/p/w1280')[-1] or None
                try:
                    r['scenes'] = tmdb_scenes(r.get('tmdb'), r.get('tmdb_type'), skip)
                except Exception:
                    r['scenes'] = []
            return add_rating(r, q, year)
    return None
_lock = threading.Lock()
_memo = {}
_inflight = {}

def cache_key(title, year):
    raw = (u'%s|%s' % (title.lower(), year or '')).encode('utf-8')
    return md5(raw).hexdigest()

def _prune():
    try:
        files = [os.path.join(CACHE_DIR, f) for f in os.listdir(CACHE_DIR) if f != 'index.json']
        limit = MAX_CACHE_FILES if CACHE_DIR.startswith('/tmp') else 2000
        if len(files) > limit:
            files.sort(key=lambda p: os.path.getmtime(p))
            for p in files[:len(files) - limit]:
                os.remove(p)
    except Exception:
        pass

def cached(key):
    if not (tmdb_key() or user_key('omdb')):
        return None
    with _lock:
        e = _memo.get(key)
    if e is None:
        return None
    if e.get('partial'):
        return e
    if e.get('poster') is None and time.time() - e['t'] > NEGATIVE_TTL:
        return None
    for k in ('poster', 'backdrop', 'poster_ar'):
        if e.get(k) and (not os.path.exists(e[k])):
            return None
    for sp in e.get('scenes') or []:
        if not os.path.exists(sp):
            return None
    return e

def _work(key, title, year, kind, arabic=False, extra=(), hint=None):
    entry = {'poster': None, 'backdrop': None, 'scenes': [], 'kind': kind, 't': time.time(), 'rating': None, 'votes': 0, 'rating_src': '', 'year': year or '', 'genres': []}
    try:
        if not os.path.isdir(CACHE_DIR):
            os.makedirs(CACHE_DIR)
        r = lookup(title, year, kind, arabic, extra, hint)
        if r and r.get('blocked'):
            entry['blocked'] = True
            r = None
        if r:
            entry['kind'] = r.get('kind') or kind
            for k in ('rating', 'votes', 'rating_src', 'genres'):
                if r.get(k):
                    entry[k] = r[k]
            entry['year'] = r.get('year') or entry['year']
            jobs = [('poster', r['poster'], os.path.join(CACHE_DIR, key + '_p.jpg'))]
            if r.get('backdrop'):
                jobs.append(('backdrop', r['backdrop'], os.path.join(CACHE_DIR, key + '_b.jpg')))
            if r.get('poster_ar_url'):
                jobs.append(('poster_ar', r['poster_ar_url'], os.path.join(CACHE_DIR, key + '_pa.jpg')))
            for i, url in enumerate((r.get('scenes') or [])[:SCENES]):
                jobs.append(('scene%d' % i, url, os.path.join(CACHE_DIR, '%s_s%d.jpg' % (key, i))))
            done = {}

            def fetch(name, url, path):
                if download(url, path):
                    done[name] = path
            # the poster (and the Arabic one) first and alone: it gets the whole line and the CPU,
            # the backdrop and the scenes follow once the poster is on the screen
            first_jobs = [j for j in jobs if j[0] in ('poster', 'poster_ar')]
            later_jobs = [j for j in jobs if j[0] not in ('poster', 'poster_ar')]
            first = [threading.Thread(target=fetch, args=j) for j in first_jobs]
            for t in first:
                t.daemon = True
                t.start()
            for t in first:
                t.join(TIMEOUT + 4)
            if done.get('poster') and later_jobs:
                part = dict(entry, partial=True)
                for k in ('poster', 'poster_ar'):
                    if done.get(k):
                        part[k] = done[k]
                with _lock:
                    _memo[key] = part
                    cbs = list(_inflight.get(key, []))
                for cb in cbs:
                    _deliver(cb, part)
            # at most three at a time: eight downloads together were too much for a weak box
            for i in range(0, len(later_jobs), 3):
                group = [threading.Thread(target=fetch, args=j) for j in later_jobs[i:i + 3]]
                for t in group:
                    t.daemon = True
                    t.start()
                for t in group:
                    t.join(TIMEOUT + 4)
            for k in ('poster', 'backdrop', 'poster_ar'):
                if done.get(k):
                    entry[k] = done[k]
            entry['scenes'] = [done['scene%d' % i] for i in range(SCENES) if done.get('scene%d' % i)]
        _prune()
    except Exception:
        pass
    with _lock:
        _memo[key] = entry
        cbs = _inflight.pop(key, [])
    for cb in cbs:
        _deliver(cb, entry)
    _save_index()
_index_saved = [0.0]

def _save_index(force=False):
    if CACHE_DIR.startswith('/tmp'):
        return
    now = time.time()
    if not force and now - _index_saved[0] < 20:
        return
    _index_saved[0] = now
    try:
        with _lock:
            data = {'v': SKIN_VERSION, 'e': dict(((k, v) for k, v in _memo.items() if (v.get('poster') or v.get('blocked')) and (not v.get('partial'))))}
        tmp = os.path.join(CACHE_DIR, 'index.json.part')
        with open(tmp, 'w') as f:
            json.dump(data, f)
        os.rename(tmp, os.path.join(CACHE_DIR, 'index.json'))
    except Exception:
        pass

def set_cache_dir():
    global CACHE_DIR
    CACHE_DIR = _cache_location()
    with _lock:
        _memo.clear()
    if CACHE_DIR.startswith('/tmp'):
        return CACHE_DIR
    try:
        if not os.path.isdir(CACHE_DIR):
            os.makedirs(CACHE_DIR)
        with open(os.path.join(CACHE_DIR, 'index.json')) as f:
            data = json.load(f)
        if data.get('v') == SKIN_VERSION:
            with _lock:
                _memo.update(data.get('e') or {})
    except Exception:
        pass
    return CACHE_DIR

def _deliver(cb, entry):
    try:
        from twisted.internet import reactor
        reactor.callFromThread(cb, entry)
    except Exception:
        pass
_NO_EVENT = re.compile(u"^(no (event|information|info|data|epg|programme|program)( available)?|information|n/?a|tba|tbd|لا توجد معلومات|لا يوجد برنامج|لا توجد بيانات|لا يوجد|غير متوفر|keine informationen|pas d'information|aucune information|bilgi yok)$", re.I)

def arabic_alt_title(event):
    try:
        desc = (event.getShortDescription() or '').strip()
    except Exception:
        return ''
    try:
        desc = desc.decode('utf-8', 'ignore')
    except AttributeError:
        pass
    first = re.split(u'[\n.،،:|-]', desc)[0].strip()
    if not _ARABIC.search(first) or len(first.split()) > 6:
        return ''
    return clean_title(first)[0]

def no_event_title(title):
    t = (title or '').strip().strip('.:-').strip()
    return len(t) < 2 or bool(_NO_EVENT.match(t))
WORKERS = 3
QUEUE_MAX = 40
_queue = []
_queue_cv = threading.Condition()
_workers = [0]

def _worker():
    while True:
        with _queue_cv:
            while not _queue:
                _queue_cv.wait(60)
            job = _queue.pop()
        try:
            _work(*job)
        except Exception:
            pass

def request(title, year, kind, callback, arabic=False, extra=(), hint=None):
    key = cache_key(title, year)
    e = cached(key)
    if e is not None and (not e.get('partial')):
        return e
    with _lock:
        if key in _inflight:
            _inflight[key].append(callback)
            return e
        if e is not None:
            return _memo.get(key, e)
        _inflight[key] = [callback]
    with _queue_cv:
        _queue.append((key, title, year, kind, arabic, tuple(extra or ()), hint))
        while len(_queue) > QUEUE_MAX:
            old = _queue.pop(0)
            with _lock:
                _inflight.pop(old[0], None)
        if _workers[0] < WORKERS:
            _workers[0] += 1
            t = threading.Thread(target=_worker)
            t.daemon = True
            t.start()
        _queue_cv.notify()
    return None

def blurred_backdrop(poster, out):
    try:
        from PIL import Image, ImageFilter
        im = Image.open(poster).convert('RGB')
        w, h = im.size
        crop = im.crop((0, int(h * 0.15), w, int(h * 0.15) + int(w * 9 / 16)))
        crop = crop.resize((320, 180)).filter(ImageFilter.GaussianBlur(14)).resize((780, 439))
        crop.save(out, 'JPEG', quality=80)
        return out
    except Exception:
        return None

def cover_crop(path, w, h):
    if not path or w <= 0 or h <= 0:
        return path
    out = '%s_c%dx%d.jpg' % (os.path.splitext(path)[0], w, h)
    if os.path.exists(out):
        return out
    try:
        from PIL import Image
        im = Image.open(path).convert('RGB')
        iw, ih = im.size
        want = float(w) / h
        if float(iw) / ih > want:
            nw = int(ih * want)
            im = im.crop(((iw - nw) // 2, 0, (iw - nw) // 2 + nw, ih))
        else:
            nh = int(iw / want)
            top = max(0, int((ih - nh) * 0.35))
            im = im.crop((0, top, iw, top + nh))
        im = im.resize((w, h), Image.LANCZOS if hasattr(Image, 'LANCZOS') else Image.ANTIALIAS)
        im.save(out + '.part', 'JPEG', quality=88)
        os.rename(out + '.part', out)
        return out
    except Exception:
        return path
_crop_busy = {}
# drawing pictures (crops, 3D logos, match cards) is done two at a time: while scrolling fast,
# a dozen of them together froze weak boxes
CPU = threading.Semaphore(2)

def cover_crop_async(path, w, h, callback):
    if not path or w <= 0 or h <= 0:
        return path
    out = '%s_c%dx%d.jpg' % (os.path.splitext(path)[0], w, h)
    if os.path.exists(out):
        return out
    with _lock:
        if out in _crop_busy:
            _crop_busy[out].append(callback)
            return None
        _crop_busy[out] = [callback]

    def work():
        try:
            with CPU:
                res = cover_crop(path, w, h)
        except Exception:
            res = path
        with _lock:
            cbs = _crop_busy.pop(out, [])
        for cb in cbs:
            try:
                from twisted.internet import reactor
                reactor.callFromThread(cb, res)
            except Exception:
                pass
    th = threading.Thread(target=work, name='MohammedSkinCrop')
    th.daemon = True
    th.start()
    return None

def _hex_rgb(h, default=(200, 16, 46)):
    try:
        h = str(h).lstrip('#')[-6:]
        return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))
    except Exception:
        return default

def row_art(path, w, h, accent='#C8102E', ink='#060304', frame=True):
    # The programme picture made into one channel-list row: the picture on the right,
    # fading into the skin's dark colour under the channel name on the left, with a
    # glowing frame in the theme colour. Fully opaque inside (lists only alpha-test the
    # selection picture), transparent only in the rounded corners. Needs python3-pillow.
    if not path or w <= 0 or h <= 0:
        return None
    tag = ('%s%s%s' % (str(accent).lstrip('#'), str(ink).lstrip('#'), '' if frame else 'n')).replace('/', '')
    out = '%s_r%dx%d_%s.png' % (os.path.splitext(path)[0], w, h, tag)
    if os.path.exists(out):
        return out
    try:
        from PIL import Image, ImageDraw, ImageFilter
        lz = Image.LANCZOS if hasattr(Image, 'LANCZOS') else Image.ANTIALIAS
        im = Image.open(path).convert('RGB')
        iw, ih = im.size
        want = float(w) / h
        if float(iw) / ih > want:
            nw = int(ih * want)
            im = im.crop(((iw - nw) // 2, 0, (iw - nw) // 2 + nw, ih))
        else:
            nh = int(iw / want)
            top = max(0, int((ih - nh) * 0.38))
            im = im.crop((0, top, iw, top + nh))
        im = im.resize((w, h), lz)
        dark = Image.new('RGB', (w, h), _hex_rgb(ink, (6, 3, 4)))
        ramp = Image.new('L', (256, 1))
        for x in range(256):
            f = x / 255.0
            a = 0.93 - 0.48 * (f / 0.45) if f < 0.45 else 0.45 - 0.45 * ((f - 0.45) / 0.55)
            ramp.putpixel((x, 0), int(max(0.0, min(1.0, a)) * 255))
        im = Image.composite(dark, im, ramp.resize((w, h)))
        acc = _hex_rgb(accent)
        r = max(6, min(16, h // 6))
        if not frame:
            return _round_save(im.convert('RGBA'), w, h, r, out)
        glow = Image.new('RGBA', (w, h), (0, 0, 0, 0))
        ImageDraw.Draw(glow).rounded_rectangle((2, 2, w - 3, h - 3), r, outline=acc + (255,), width=4) if hasattr(ImageDraw.Draw(glow), 'rounded_rectangle') else ImageDraw.Draw(glow).rectangle((2, 2, w - 3, h - 3), outline=acc + (255,))
        glow = glow.filter(ImageFilter.GaussianBlur(3))
        out_im = im.convert('RGBA')
        out_im.alpha_composite(glow)
        d = ImageDraw.Draw(out_im)
        if hasattr(d, 'rounded_rectangle'):
            d.rounded_rectangle((1, 1, w - 2, h - 2), r, outline=acc + (255,), width=2)
            mask = Image.new('L', (w, h), 0)
            ImageDraw.Draw(mask).rounded_rectangle((0, 0, w - 1, h - 1), r, fill=255)
        else:
            d.rectangle((1, 1, w - 2, h - 2), outline=acc + (255,))
            mask = Image.new('L', (w, h), 255)
        out_im.putalpha(mask)
        out_im.save(out + '.part', 'PNG')
        os.rename(out + '.part', out)
        return out
    except Exception as e:
        print('[MohammedSkin] row picture: %s' % e)
        return None
_art_busy = {}

def row_art_async(path, w, h, accent, ink, callback):
    if not path or w <= 0 or h <= 0:
        return None
    tag = ('%s%s' % (str(accent).lstrip('#'), str(ink).lstrip('#'))).replace('/', '')
    out = '%s_r%dx%d_%s.png' % (os.path.splitext(path)[0], w, h, tag)
    if os.path.exists(out):
        return out
    with _lock:
        if out in _art_busy:
            _art_busy[out].append(callback)
            return None
        _art_busy[out] = [callback]

    def work():
        try:
            res = row_art(path, w, h, accent, ink)
        except Exception:
            res = None
        with _lock:
            cbs = _art_busy.pop(out, [])
        for cb in cbs:
            try:
                from twisted.internet import reactor
                reactor.callFromThread(cb, res)
            except Exception:
                pass
    th = threading.Thread(target=work, name='MohammedSkinRowArt')
    th.daemon = True
    th.start()
    return None

def _round_save(im, w, h, r, out):
    from PIL import Image, ImageDraw
    d = ImageDraw.Draw(im)
    mask = Image.new('L', (w, h), 0)
    md = ImageDraw.Draw(mask)
    if hasattr(md, 'rounded_rectangle'):
        md.rounded_rectangle((0, 0, w - 1, h - 1), r, fill=255)
        d.rounded_rectangle((0, 0, w - 1, h - 1), r, outline=(242, 236, 226, 46), width=1)
    else:
        md.rectangle((0, 0, w - 1, h - 1), fill=255)
    im.putalpha(mask)
    im.save(out + '.part', 'PNG')
    os.rename(out + '.part', out)
    return out

def picon_art(picon, w, h, accent='#C8102E', ink='#060304'):
    # A channel with no programme picture: the colours of its logo as a soft glow along the row (no
    # second copy of the logo: the list already shows it on the left), fading into the skin's dark colour.
    if not picon or w <= 0 or h <= 0:
        return None
    tag = ('%s%s' % (str(accent).lstrip('#'), str(ink).lstrip('#'))).replace('/', '')
    name = os.path.splitext(os.path.basename(picon))[0]
    out = os.path.join(CACHE_DIR, 'pc_%s_%dx%d_%s.png' % (name, w, h, tag))
    if os.path.exists(out):
        return out
    try:
        from PIL import Image, ImageFilter
        lz = Image.LANCZOS if hasattr(Image, 'LANCZOS') else Image.ANTIALIAS
        if not os.path.isdir(CACHE_DIR):
            os.makedirs(CACHE_DIR)
        logo = Image.open(picon).convert('RGBA')
        bb = logo.getbbox()
        if bb:
            logo = logo.crop(bb)
        lw, lh = logo.size
        ink_rgb = _hex_rgb(ink, (6, 3, 4))
        im = Image.new('RGBA', (w, h), ink_rgb + (255,))
        gh = int(h * 1.5)
        gw = max(int(lw * gh / float(lh)), int(w * 0.62))  # the logo pulled out along the row
        rad = max(8, h // 4)
        pad = rad * 3
        glow = Image.new('RGBA', (gw + 2 * pad, gh + 2 * pad), (0, 0, 0, 0))
        glow.paste(logo.resize((gw, gh), lz), (pad, pad))
        glow = glow.filter(ImageFilter.GaussianBlur(rad))
        a = glow.getchannel('A').point(lambda v: int(v * 0.85))
        glow.putalpha(a)
        free = 150  # the right end of the row stays clear: the list draws the programme progress bar there
        im.alpha_composite(glow, (w - gw - pad - free + 40, (h - gh) // 2 - pad))
        dark = Image.new('RGBA', (w, h), ink_rgb + (255,))
        ramp = Image.new('L', (256, 1))
        for x in range(256):
            f = x / 255.0
            ramp.putpixel((x, 0), int(max(0.0, min(1.0, 0.9 - 0.9 * f / 0.6 if f < 0.6 else 0.0)) * 255))
        im = Image.composite(dark, im, ramp.resize((w, h)))
        return _round_save(im, w, h, max(6, min(16, h // 6)), out)
    except Exception as e:
        print('[MohammedSkin] picon picture: %s' % e)
        return None

def rows_page(arts, w, h, n, default_row, out):
    # One picture for the visible page of the channel list: each channel's picture in its row,
    # the skin's plain row where a channel has none, nothing below the end of the list.
    try:
        from PIL import Image
        page = Image.new('RGBA', (w, h * n), (0, 0, 0, 0))
        base = None
        if default_row and os.path.exists(default_row):
            base = Image.open(default_row).convert('RGBA')
            if base.size != (w, h):
                base = base.resize((w, h))
        for i, p in enumerate(arts[:n]):
            im = None
            if p:
                try:
                    im = Image.open(p).convert('RGBA')
                    if im.size != (w, h):
                        im = im.resize((w, h))
                except Exception:
                    im = None
            if base is not None:
                page.alpha_composite(base, (0, i * h))  # under the picture too: a match card is see-through
            if im is not None:
                page.alpha_composite(im, (0, i * h))
        page.save(out + '.part', 'PNG')
        os.rename(out + '.part', out)
        return out
    except Exception as e:
        print('[MohammedSkin] rows page: %s' % e)
        return None

def in_background(work, done):
    # run work() in a thread and done(result) back in the GUI thread
    def run():
        try:
            res = work()
        except Exception:
            res = None
        try:
            from twisted.internet import reactor
            reactor.callFromThread(done, res)
        except Exception:
            pass
    th = threading.Thread(target=run, name='MohammedSkinRows')
    th.daemon = True
    th.start()

def clear_cache():
    with _lock:
        _memo.clear()
    try:
        for f in os.listdir(CACHE_DIR):
            os.remove(os.path.join(CACHE_DIR, f))
    except Exception:
        pass
SKIN_DIR = '/usr/share/enigma2/MohammedSkin'
THEME_COLORS = (('crimson', 'accent', '00'), ('ember', 'accent2', '00'), ('neonred', 'neon', '00'), ('ink', 'ink', '00'), ('panel', 'ink', '14'), ('line', 'line', '00'), ('ivorydim', 'ivorydim', '00'))

def selection_colors(theme):
    sel = (theme.get('sel_accent') or theme.get('accent') or '#C8102E').lstrip('#')
    try:
        r, g, b = (int(sel[0:2], 16), int(sel[2:4], 16), int(sel[4:6], 16))
        light = (0.299 * r + 0.587 * g + 0.114 * b) / 255.0
    except ValueError:
        light = 0.3
    fg = '#00' + (theme.get('ink', '#050506').lstrip('#').upper() if light > 0.62 else 'FFFFFF')
    return ('#00' + sel.upper(), fg)

def load_themes(base=SKIN_DIR):
    try:
        with open(os.path.join(base, 'themes', 'themes.json')) as f:
            return json.load(f)
    except Exception:
        return {}

def _picture(stem):
    for ext in ('.jpg', '.png'):
        if os.path.isfile(stem + ext):
            return stem + ext
    return None

def theme_preview(name, base=SKIN_DIR):
    return _picture(os.path.join(base, 'themes', name, 'preview')) or _picture(os.path.join(base, 'previews', 'theme', name)) or _picture(os.path.join(base, 'themes', 'red', 'preview')) or ''
RED_ACCENT = '#C8102E'
SHIPPED_THEMES = ('red', 'blue', 'turquoise', 'gold', 'black', 'white')

def theme_missing(name, base=SKIN_DIR):
    if name in SHIPPED_THEMES or name not in load_themes(base):
        return False
    try:
        with open(os.path.join(base, 'themes', name, '.made')) as f:
            return f.read().strip() != _red_stamp(base)
    except Exception:
        return True

def _red_stamp(base=SKIN_DIR):
    import hashlib
    h = hashlib.md5()
    src = os.path.join(base, 'themes', 'red')
    for root, dirs, files in os.walk(src):
        dirs.sort()
        for fn in sorted(files):
            p = os.path.join(root, fn)
            try:
                h.update(('%s:%d;' % (os.path.relpath(p, src), os.path.getsize(p))).encode('utf-8'))
            except Exception:
                pass
    h.update(json.dumps(load_themes(base), sort_keys=True).encode('utf-8'))
    return h.hexdigest()

def _hsv255(hexc):
    import colorsys
    h = hexc.lstrip('#')
    r, g, b = (int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4))
    return tuple((int(round(x * 255)) for x in colorsys.rgb_to_hsv(r, g, b)))

def recolor_png(src, dst, target):
    from PIL import Image, ImageChops
    im = Image.open(src)
    rgba = im.convert('RGBA')
    alpha = rgba.split()[3]
    h, s, v = rgba.convert('RGB').convert('HSV').split()
    rh, rs, rv = _hsv255(RED_ACCENT)
    th, ts, tv = _hsv255(target)
    mask = ImageChops.multiply(h.point(lambda x: 255 if x > 224 or x < 15 else 0), s.point(lambda x: 255 if x > 25 else 0))
    if not os.path.isdir(os.path.dirname(dst)):
        os.makedirs(os.path.dirname(dst))
    if mask.getbbox() is None:
        import shutil
        shutil.copyfile(src, dst + '.part')
        os.rename(dst + '.part', dst)
        return
    h = Image.composite(Image.new('L', h.size, th), h, mask)
    s = Image.composite(s.point(lambda x: min(255, int(x * ts / float(max(rs, 1))))), s, mask)
    v = Image.composite(v.point(lambda x: min(255, int(x * (0.55 + 0.45 * tv / float(max(rv, 1)))))), v, mask)
    out = Image.merge('HSV', (h, s, v)).convert('RGB')
    if not os.path.isdir(os.path.dirname(dst)):
        os.makedirs(os.path.dirname(dst))
    if dst.endswith('.jpg'):
        out.save(dst + '.part', 'JPEG', quality=85)
    else:
        out.putalpha(alpha)
        out.save(dst + '.part', 'PNG', compress_level=1)
    os.rename(dst + '.part', dst)

def make_theme(name, base=SKIN_DIR, progress=None):
    import shutil
    t = load_themes(base).get(name)
    if not t:
        return False
    try:
        from PIL import Image
    except ImportError:
        return False
    for d in [os.path.join(base, 'themes', name), os.path.join(base, 'themes', name + '.part')] + [os.path.join(base, 'clocks', c, n) for c in os.listdir(os.path.join(base, 'clocks')) for n in (name, name + '.part')]:
        if os.path.isdir(d):
            shutil.rmtree(d)
    jobs = []
    src = os.path.join(base, 'themes', 'red')
    for root, dirs, files in os.walk(src):
        for fn in files:
            jobs.append((os.path.join(root, fn), os.path.join(base, 'themes', name + '.part', os.path.relpath(os.path.join(root, fn), src))))
    clocks = []
    for d in [os.path.join(base, 'themes', name + '.part')] + [os.path.join(base, 'clocks', c, name + '.part') for c in clocks]:
        if not os.path.isdir(d):
            os.makedirs(d)
    for i, (sp, dp) in enumerate(jobs):
        fn = os.path.basename(sp)
        if fn.startswith('preview.') or fn.endswith('_4k.jpg'):
            continue
        if fn.endswith('.png') or fn.startswith('menubg_'):
            recolor_png(sp, dp, t.get('sel_accent', t['accent']) if 'sel' in fn else t['accent'])
        else:
            if not os.path.isdir(os.path.dirname(dp)):
                os.makedirs(os.path.dirname(dp))
            shutil.copyfile(sp, dp)
        if progress and i % 20 == 0:
            progress(i, len(jobs))
    for c in clocks:
        os.rename(os.path.join(base, 'clocks', c, name + '.part'), os.path.join(base, 'clocks', c, name))
    with open(os.path.join(base, 'themes', name + '.part', '.made'), 'w') as f:
        f.write(_red_stamp(base))
    os.rename(os.path.join(base, 'themes', name + '.part'), os.path.join(base, 'themes', name))
    return True

def apply_theme(name, base=SKIN_DIR):
    import shutil
    themes = load_themes(base)
    if name not in themes:
        return False
    t = themes[name]
    if theme_missing(name, base) and (not make_theme(name, base)):
        return False
    src = os.path.join(base, 'themes', name)
    dst = os.path.join(base, 'img')
    for root, dirs, files in os.walk(src):
        rel = os.path.relpath(root, src)
        out = os.path.join(dst, rel) if rel != '.' else dst
        if not os.path.isdir(out):
            os.makedirs(out)
        for fn in files:
            if fn.startswith('preview.'):
                continue
            shutil.copyfile(os.path.join(root, fn), os.path.join(out, fn))
    skin = os.path.join(base, 'skin.xml')
    with open(skin) as f:
        xml = f.read()
    for cname, key, alpha in THEME_COLORS:
        value = '#' + alpha + t[key].lstrip('#').upper()
        xml = re.sub('(<color name="%s" value=")#[0-9A-Fa-f]{8}(")' % cname, '\\g<1>%s\\g<2>' % value, xml)
    sel, fg = selection_colors(t)
    for cname, value in (('selbg', sel), ('selfg', fg)):
        if '<color name="%s"' % cname in xml:
            xml = re.sub('(<color name="%s" value=")#[0-9A-Fa-f]{8}(")' % cname, '\\g<1>%s\\g<2>' % value, xml)
        else:
            xml = xml.replace('<colors>', '<colors>\n\t\t<color name="%s" value="%s" />' % (cname, value), 1)
    ink = '#00' + t['ink'].lstrip('#').upper()
    xml = re.sub('fill="#00[0-9A-Fa-f]{6}"', 'fill="%s"' % ink, xml)
    tmp = skin + '.tmp'
    with open(tmp, 'w') as f:
        f.write(_compat(xml, base))
    os.rename(tmp, skin)
    s = dict(settings())
    s['theme'] = name
    save_settings(s)
    clock = s.get('clock', 'royal')
    if os.path.isdir(os.path.join(base, 'clocks', clock)):
        install_clock_files(clock, name, base)
    try:
        apply_plugin_fonts(base)
    except Exception:
        pass
    return True
_tr_cache = {}
_tr_inflight = {}
_tr_lock = threading.Lock()
TR_MAX = 1800
TR_RETRY = 120
_tr_failed = {}

def is_arabic(text):
    return bool(text) and len(_ARABIC.findall(text)) > len(text) * 0.3

def parse_google(data):
    try:
        return ''.join((seg[0] for seg in data[0] if seg and seg[0])).strip()
    except Exception:
        return ''

def parse_mymemory(data):
    try:
        txt = data['responseData']['translatedText'].strip()
        if 'MYMEMORY WARNING' in txt.upper() or 'QUERY LENGTH LIMIT' in txt.upper():
            return ''
        return txt
    except Exception:
        return ''
TR_TIMEOUT = 12

def _chunks(text, size=450):
    text = text[:TR_MAX]
    if len(text) <= size:
        return [text]
    parts, cur = ([], '')
    for piece in re.split('(?<=[.!?\\n])\\s+', text):
        while len(piece) > size:
            cut = piece.rfind(' ', 0, size)
            cut = cut if cut > size // 2 else size
            if cur:
                parts.append(cur)
                cur = ''
            parts.append(piece[:cut])
            piece = piece[cut:].strip()
        if len(cur) + len(piece) + 1 > size and cur:
            parts.append(cur)
            cur = piece
        else:
            cur = (cur + ' ' + piece).strip()
    if cur:
        parts.append(cur)
    return parts

def _google_unused(text, target):
    url = 'https://translate.googleapis.com/translate_a/single?client=gtx&sl=auto&tl=%s&dt=t' % target
    body = ('q=' + quote(text.encode('utf-8'))).encode('ascii')
    out = parse_google(get_json(url, {'Content-Type': 'application/x-www-form-urlencoded;charset=utf-8'}, TR_TIMEOUT, body) or [])
    if not out:
        out = parse_google(get_json(url + '&q=' + quote(text.encode('utf-8')), None, TR_TIMEOUT) or [])
    return out
TR_AGENTS = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36', 'Wget/1.21.4')
_tr_agent = [0]

def _tr_tool(url, raw=False):
    import subprocess
    for cmd in (['wget', '-q', '--no-check-certificate', '-T', str(TR_TIMEOUT), '-U', TR_AGENTS[0], '-O', '-', url], ['curl', '-ksSL', '-m', str(TR_TIMEOUT), '-A', TR_AGENTS[0], url]):
        try:
            p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            out, err = p.communicate()
        except Exception:
            continue
        if p.returncode == 0 and out:
            text = out.decode('utf-8', 'ignore')
            if raw:
                return text
            try:
                return json.loads(text)
            except Exception:
                pass
    return None

def _tr_get(url, raw=False, block=True):
    if _tr_agent[0] == -1:
        data = _tr_tool(url, raw)
        if data is not None:
            return data
    last = None
    for n in range(len(TR_AGENTS)):
        i = n if _tr_agent[0] < 0 else (_tr_agent[0] + n) % len(TR_AGENTS)
        try:
            r = _open(url, {'User-Agent': TR_AGENTS[i], 'Accept': 'application/json,text/html,*/*'}, TR_TIMEOUT)
            text = r.read().decode('utf-8', 'ignore')
            data = text if raw else json.loads(text)
            _tr_agent[0] = i
            return data
        except Exception as e:
            last = e
            if getattr(e, 'code', 0) not in (403, 429):
                break
    if getattr(last, 'code', 0) in (403, 429) and _tr_agent[0] != -1:
        data = _tr_tool(url, raw)
        if data is not None:
            _tr_agent[0] = -1
            return data
    print('[MohammedSkin] translate: %s: %s' % (url.split('?')[0], last))
    if block and getattr(last, 'code', 0) in (403, 429, 503):
        _tr_block['google'] = time.time() + 600
    return None

def _parse_mobile(page):
    m = re.search('class="result-container"[^>]*>(.*?)</div>', page or '', re.S)
    if not m:
        return ''
    try:
        from html import unescape
    except ImportError:
        from HTMLParser import HTMLParser
        unescape = HTMLParser().unescape
    return unescape(re.sub('<[^>]+>', '', m.group(1))).strip()
_bing = {'t': 0, 'ig': '', 'iid': '', 'key': '', 'token': '', 'opener': None}

def _bing_session():
    if _bing['token'] and time.time() - _bing['t'] < 1800:
        return True
    try:
        try:
            from http.cookiejar import CookieJar
            from urllib.request import build_opener, HTTPCookieProcessor, HTTPSHandler
        except ImportError:
            from cookielib import CookieJar
            from urllib2 import build_opener, HTTPCookieProcessor, HTTPSHandler
        ctx = _ssl_ctx or ssl.create_default_context()
        opener = build_opener(HTTPCookieProcessor(CookieJar()), HTTPSHandler(context=ctx))
        opener.addheaders = [('User-Agent', TR_AGENTS[0]), ('Accept-Language', 'en-US,en;q=0.8')]
        page = opener.open('https://www.bing.com/translator', timeout=TR_TIMEOUT).read().decode('utf-8', 'ignore')
        ig = re.search('IG:"([A-Za-z0-9]+)"', page)
        iid = re.search('data-iid="([^"]+)"', page)
        ap = re.search('params_AbusePreventionHelper\\s*=\\s*\\[\\s*(\\d+)\\s*,\\s*"([^"]+)"', page)
        if not (ig and ap):
            print('[MohammedSkin] translate bing: page changed')
            _tr_block['bing'] = time.time() + 3600
            return False
        _bing.update(t=time.time(), ig=ig.group(1), iid=iid.group(1) if iid else 'translator.5028', key=ap.group(1), token=ap.group(2), opener=opener)
        return True
    except Exception as e:
        print('[MohammedSkin] translate bing: %s' % e)
        _tr_block['bing'] = time.time() + 300
        return False

def _bing_translate(text, target):
    if time.time() < _tr_block.get('bing', 0) or not _bing_session():
        return ''
    out = []
    for part in _chunks(text, 900):
        body = ('fromLang=auto-detect&to=%s&text=%s&token=%s&key=%s' % (MS_CODES.get(target, target), quote(part.encode('utf-8')), quote(_bing['token']), _bing['key'])).encode('ascii')
        url = 'https://www.bing.com/ttranslatev3?isVertical=1&&IG=%s&IID=%s.1' % (_bing['ig'], _bing['iid'])
        try:
            r = _bing['opener'].open(Request(url, data=body, headers={'Content-Type': 'application/x-www-form-urlencoded'}), timeout=TR_TIMEOUT)
            data = json.loads(r.read().decode('utf-8', 'ignore'))
            out.append(data[0]['translations'][0]['text'].strip())
        except Exception as e:
            print('[MohammedSkin] translate bing: %s' % e)
            _bing['token'] = ''
            if getattr(e, 'code', 0) in (403, 429):
                _tr_block['bing'] = time.time() + 600
            return ''
    return ' '.join(out)

def _parse_dict(data):
    try:
        out = []
        for seg in data:
            out.append(seg[0] if isinstance(seg, list) else seg)
        return ''.join((x for x in out if isinstance(x, str))).strip()
    except Exception:
        return ''

def _tr_post(name, url, headers, body):
    if time.time() < _tr_block.get(name, 0):
        return None
    try:
        r = _open(url, headers, TR_TIMEOUT, body)
        return json.loads(r.read().decode('utf-8', 'ignore'))
    except Exception as e:
        print('[MohammedSkin] translate %s: %s' % (name, e))
        if getattr(e, 'code', 0) in (401, 403, 429, 503):
            _tr_block[name] = time.time() + (60 if name == 'edge' else 600)
            if name == 'edge':
                _edge_token[:] = []
        return None

def _google(text, target):
    if time.time() < _tr_block.get('google', 0):
        return ''
    out = []
    for part in _chunks(text, 600):
        q = quote(part.encode('utf-8'))
        res = parse_google(_tr_get('https://translate.googleapis.com/translate_a/single?client=gtx&sl=auto&tl=%s&dt=t&q=%s' % (target, q), block=False) or [])
        if not res:
            res = _parse_dict(_tr_get('https://clients5.google.com/translate_a/t?client=dict-chrome-ex&sl=auto&tl=%s&q=%s' % (target, q), block=False) or [])
        if not res:
            res = _parse_mobile(_tr_get('https://translate.google.com/m?sl=auto&tl=%s&hl=%s&q=%s' % (target, target, q), raw=True) or '')
        if not res:
            if time.time() >= _tr_block.get('google', 0):
                _tr_block['google'] = time.time() + 300
            return ''
        out.append(res)
    return ' '.join(out)
_edge_token = []

def _edge(text, target):
    if time.time() < _tr_block.get('edge', 0):
        return ''
    if not _edge_token or time.time() - _edge_token[1] > 480:
        try:
            tok = _open('https://edge.microsoft.com/translate/auth', None, TR_TIMEOUT).read().decode('utf-8', 'ignore').strip()
        except Exception as e:
            print('[MohammedSkin] translate edge auth: %s' % e)
            _tr_block['edge'] = time.time() + (6 * 3600 if getattr(e, 'code', 0) == 404 else 120)
            return ''
        _edge_token[:] = [tok, time.time()]
    body = json.dumps([{'Text': text[:TR_MAX]}]).encode('utf-8')
    data = _tr_post('edge', 'https://api-edge.cognitive.microsofttranslator.com/translate?from=&to=%s&api-version=3.0' % MS_CODES.get(target, target), {'Authorization': 'Bearer ' + _edge_token[0], 'Content-Type': 'application/json'}, body)
    try:
        return data[0]['translations'][0]['text'].strip()
    except Exception:
        return ''

def _own_key(text, target):
    s = settings()
    key = (s.get('tr_key') or '').strip()
    service = s.get('tr_service', 'auto')
    if not key or service == 'auto':
        return ''
    if service == 'deepl':
        host = 'api-free.deepl.com' if key.endswith(':fx') else 'api.deepl.com'
        body = ('text=%s&target_lang=%s' % (quote(text[:TR_MAX].encode('utf-8')), DEEPL_CODES.get(target, target.upper()))).encode('ascii')
        data = _tr_post('deepl', 'https://%s/v2/translate' % host, {'Authorization': 'DeepL-Auth-Key ' + key, 'Content-Type': 'application/x-www-form-urlencoded'}, body)
        try:
            return data['translations'][0]['text'].strip()
        except Exception:
            return ''
    headers = {'Ocp-Apim-Subscription-Key': key, 'Content-Type': 'application/json'}
    region = (s.get('tr_region') or '').strip()
    if region:
        headers['Ocp-Apim-Subscription-Region'] = region
    data = _tr_post('microsoft', 'https://api.cognitive.microsofttranslator.com/translate?api-version=3.0&to=%s' % MS_CODES.get(target, target), headers, json.dumps([{'Text': text[:TR_MAX]}]).encode('utf-8'))
    try:
        return data[0]['translations'][0]['text'].strip()
    except Exception:
        return ''
TR_LANGS = (('ar', u'العربية Arabic'), ('en', 'English'), ('tr', u'Türkçe Turkish'), ('fr', u'Français French'), ('de', 'Deutsch German'), ('es', u'Español Spanish'), ('it', 'Italiano Italian'), ('fa', u'فارسی Persian'), ('ur', u'اردو Urdu'), ('ru', u'Русский Russian'), ('nl', 'Nederlands Dutch'), ('pl', 'Polski Polish'), ('pt', u'Português Portuguese'), ('id', 'Indonesia Indonesian'), ('hi', u'हिन्दी Hindi'), ('uk', u'Українська Ukrainian'), ('zh-CN', u'中文 Chinese'), ('ja', u'日本語 Japanese'), ('el', u'Ελληνικά Greek'), ('ro', u'Română Romanian'), ('cs', u'Čeština Czech'), ('sv', 'Svenska Swedish'), ('hu', 'Magyar Hungarian'), ('bg', u'Български Bulgarian'), ('hr', 'Hrvatski Croatian'))
DEEPL_CODES = {'en': 'EN-GB', 'pt': 'PT-PT', 'zh-CN': 'ZH'}
MS_CODES = {'zh-CN': 'zh-Hans'}
CJK = ('zh', 'zh-CN', 'ja')

def apply_cjk_font(base=SKIN_DIR):
    s = settings()
    need = s.get('ui_lang') in CJK or (s.get('translate') and s.get('tr_lang') in CJK) or (s.get('weather', True) and s.get('weather_lang') in CJK)
    src = os.path.join(base, 'fonts', 'cjk.otf')
    dst = os.path.join(base, 'fonts', 'fallback.font')
    try:
        if need and os.path.isfile(src) and (not os.path.exists(dst)):
            import shutil
            shutil.copyfile(src, dst + '.part')
            os.rename(dst + '.part', dst)
            return True
        if not need and os.path.exists(dst):
            os.remove(dst)
            return True
    except Exception as e:
        print('[MohammedSkin] cjk font: %s' % e)
    return False

def tr_target():
    v = settings().get('tr_lang', 'ar')
    return v if v in [l[0] for l in TR_LANGS] else 'ar'

def translate_now(text, target=None):
    target = target or tr_target()
    "Your own key first (if set), then Google, then Microsoft (Edge). Returns '' when all fail,\n\tso the original stays on screen."
    for fn in (_own_key, _google, _bing_translate):
        try:
            out = fn(text, target)
        except Exception as e:
            print('[MohammedSkin] translate: %s' % e)
            out = ''
        if out and (target != 'ar' or is_arabic(out)):
            return out
    return ''
TR_FILE = '/etc/enigma2/MohammedSkin_translations.json'
TR_KEEP = 3000
_tr_disk = {'loaded': False, 'dirty': 0, 'saved': 0}

def _tr_load():
    if _tr_disk['loaded']:
        return
    _tr_disk['loaded'] = True
    try:
        with open(TR_FILE) as f:
            data = json.load(f)
        for k, v in data.items():
            if v:
                _tr_cache[k] = v
    except Exception:
        pass

def _tr_save(force=False):
    if not _tr_disk['dirty'] or (not force and _tr_disk['dirty'] < 10 and (time.time() - _tr_disk['saved'] < 120)):
        return
    try:
        with _tr_lock:
            items = [(k, v) for k, v in _tr_cache.items() if v][-TR_KEEP:]
        with open(TR_FILE + '.tmp', 'w') as f:
            json.dump(dict(items), f, ensure_ascii=False)
        os.rename(TR_FILE + '.tmp', TR_FILE)
        _tr_disk['dirty'], _tr_disk['saved'] = (0, time.time())
    except Exception as e:
        print('[MohammedSkin] translate save: %s' % e)
_tr_block = {}
_tr_state = {'block_until': 0, 'last': 0, 'worker': None}
_tr_queue = []
_tr_cond = threading.Condition(_tr_lock)
TR_QUEUE_MAX = 8
TR_GAP = 0.35

def _tr_worker():
    while True:
        with _tr_cond:
            while not _tr_queue:
                _tr_cond.wait()
            key, text, target = _tr_queue.pop()
        wait = TR_GAP - (time.time() - _tr_state['last'])
        if wait > 0:
            time.sleep(wait)
        res = ''
        try:
            res = translate_now(text, target)
        except Exception as e:
            print('[MohammedSkin] translate: %s' % e)
        _tr_state['last'] = time.time()
        with _tr_lock:
            if len(_tr_cache) > TR_KEEP + 500:
                for k in list(_tr_cache)[:500]:
                    del _tr_cache[k]
                _tr_failed.clear()
            _tr_cache[key] = res
            if not res:
                _tr_failed[key] = time.time()
            cbs = _tr_inflight.pop(key, [])
        if res:
            _tr_disk['dirty'] += 1
            _tr_save()
        for cb in cbs:
            try:
                from twisted.internet import reactor
                reactor.callFromThread(cb)
            except Exception:
                pass

def translated(text, callback):
    target = tr_target()
    if not text or (target == 'ar' and is_arabic(text)):
        return text
    raw = target + '|' + text if target != 'ar' else text
    key = md5(raw.encode('utf-8') if not isinstance(raw, bytes) else raw).hexdigest()
    if not _tr_disk['loaded']:
        _tr_load()
    with _tr_lock:
        if key in _tr_cache:
            if _tr_cache[key]:
                return _tr_cache[key]
            if time.time() - _tr_failed.get(key, 0) < TR_RETRY:
                return text
            del _tr_cache[key]
        if key in _tr_inflight:
            if callback not in _tr_inflight[key]:
                _tr_inflight[key].append(callback)
            return None
        _tr_inflight[key] = [callback]
        _tr_queue.append((key, text, target))
        while len(_tr_queue) > TR_QUEUE_MAX:
            old = _tr_queue.pop(0)[0]
            _tr_inflight.pop(old, None)
        if _tr_state['worker'] is None:
            th = threading.Thread(target=_tr_worker, name='MohammedSkinTranslate')
            th.daemon = True
            th.start()
            _tr_state['worker'] = th
        _tr_cond.notify()
    return None
CLOCK_ORDER = ('royal', 'arabesque', 'ornate') + tuple(('c%02d' % i for i in range(1, 25))) + ('none',)

def load_clocks(base=SKIN_DIR):
    try:
        with open(os.path.join(base, 'clocks', 'clocks.json')) as f:
            return json.load(f)
    except Exception:
        return {}

def clock_preview(name, theme, base=SKIN_DIR):
    return _picture(os.path.join(base, 'clocks', name, theme, 'preview')) or _picture(os.path.join(base, 'clocks', name, 'red', 'preview')) or _picture(os.path.join(base, 'clocks', name, 'common', 'preview')) or ''

def clock_frames_ready(name, theme, base=SKIN_DIR):
    red = os.path.join(base, 'clocks', name, 'red')
    dst = os.path.join(base, 'clocks', name, theme)
    if not os.path.isdir(red):
        return os.path.isdir(dst)
    need = [fn for fn in os.listdir(red) if not fn.startswith('preview.') and (not os.path.isfile(os.path.join(dst, fn)))]
    if not need:
        return True
    t = load_themes(base).get(theme)
    if not t:
        return False
    try:
        import shutil
        if not os.path.isdir(dst):
            os.makedirs(dst)
        for fn in need:
            if fn.endswith('.png'):
                recolor_png(os.path.join(red, fn), os.path.join(dst, fn), t['accent'])
            else:
                shutil.copyfile(os.path.join(red, fn), os.path.join(dst, fn + '.part'))
                os.rename(os.path.join(dst, fn + '.part'), os.path.join(dst, fn))
        return True
    except Exception as e:
        print('[MohammedSkin] clock colour %s/%s failed: %s' % (name, theme, e))
        return False

def install_clock_files(name, theme, base=SKIN_DIR):
    import shutil
    clocks = load_clocks(base)
    if name not in clocks:
        return False
    src = os.path.join(base, 'clocks', name)
    hands = clocks[name].get('hands')
    frames = hands if hands in clocks else name
    if theme != 'red' and (not clock_frames_ready(frames, theme, base)):
        theme = 'red'
    dst = os.path.join(base, 'clock')
    if os.path.isdir(dst):
        for fn in os.listdir(dst):
            os.remove(os.path.join(dst, fn))
    else:
        os.makedirs(dst)
    dirs = [os.path.join(base, 'clocks', frames, sub) for sub in ('common', theme)]
    if frames != name:
        dirs.append(os.path.join(src, 'common'))
    for d in dirs:
        if not os.path.isdir(d):
            continue
        for fn in os.listdir(d):
            if not fn.startswith('preview.'):
                shutil.copyfile(os.path.join(d, fn), os.path.join(dst, fn))
    return True

def apply_clock(name, base=SKIN_DIR):
    theme = settings().get('theme', 'red')
    if not os.path.isfile(os.path.join(base, 'clocks', name, 'snippet.xml')):
        return False
    if not install_clock_files(name, theme, base):
        return False
    with open(os.path.join(base, 'clocks', name, 'snippet.xml')) as f:
        snippet = f.read()
    skin = os.path.join(base, 'skin.xml')
    with open(skin) as f:
        xml = f.read()
    snippet = shifted(snippet, xml, 'CLOCK')
    new = re.sub('[ \\t]*<!-- CLOCK START.*?<!-- CLOCK END -->\\n?', lambda m: snippet, xml, count=1, flags=re.S)
    tmp = skin + '.tmp'
    with open(tmp, 'w') as f:
        f.write(_compat(new, base))
    os.rename(tmp, skin)
    s = dict(settings())
    s['clock'] = name
    save_settings(s)
    return True
STYLE_MARKERS = {'infobar': 'IB', 'menu': 'MENU', 'channels': 'CHANNELS', 'sib': 'SIB', 'ibposter': 'IBPOSTER', 'image': 'WINDOWSTYLE', 'dots': 'DOTS'}
STYLE_DEFAULTS = {'menu': 'classic', 'channels': 'classic', 'sib': 'classic', 'ibposter': 'left'}

def shifted(snippet, xml, marker):
    m = re.search('<!-- %s OFFSET (-?\\d+),(-?\\d+) -->' % marker, xml)
    if not m:
        return snippet
    dx, dy = (int(m.group(1)), int(m.group(2)))
    return re.sub('position="(\\d+),(\\d+)"', lambda p: 'position="%d,%d"' % (int(p.group(1)) + dx, int(p.group(2)) + dy), snippet)

def load_styles(kind, base=SKIN_DIR):
    try:
        with open(os.path.join(base, 'styles', kind, 'styles.json')) as f:
            data = json.load(f)
        return [(n, data['labels'].get(n, n)) for n in data['order'] if os.path.isfile(os.path.join(base, 'styles', kind, n, 'snippet.xml'))]
    except Exception:
        return [('classic', 'Classic')]

def extra_preview(kind, name, base=SKIN_DIR):
    for ext in ('.jpg', '.png'):
        p = os.path.join(base, 'previews', kind, name + ext)
        if os.path.isfile(p):
            return p
    return None

def style_preview(kind, name, theme, base=SKIN_DIR):
    return _picture(os.path.join(base, 'styles', kind, name, theme)) or _picture(os.path.join(base, 'styles', kind, name, 'red')) or ''

def current_style(kind, base=SKIN_DIR):
    try:
        with open(os.path.join(base, 'skin.xml')) as f:
            m = re.search('<!-- %s START \\((\\w+)\\) -->' % STYLE_MARKERS[kind], f.read())
        return m.group(1) if m else 'classic'
    except Exception:
        return 'classic'

def apply_style(kind, name, base=SKIN_DIR):
    marker = STYLE_MARKERS[kind]
    try:
        with open(os.path.join(base, 'styles', kind, name, 'snippet.xml')) as f:
            snippet = f.read()
    except Exception:
        return False
    theme = load_themes(base).get(settings().get('theme', 'red'))
    if theme:
        snippet = re.sub('fill="#00[0-9A-Fa-f]{6}"', 'fill="#00%s"' % theme['ink'].lstrip('#').upper(), snippet)
    snippet = tune_snippet(kind, snippet, base)
    skin = os.path.join(base, 'skin.xml')
    with open(skin) as f:
        xml = f.read()
    pat = '[ \\t]*<!-- %s START.*?<!-- %s END -->\\n?' % (marker, marker)
    if not re.search(pat, xml, re.S):
        return False
    snippet = shifted(snippet, xml, marker)
    new = re.sub(pat, lambda m: snippet, xml, count=1, flags=re.S)
    tmp = skin + '.tmp'
    with open(tmp, 'w') as f:
        f.write(_compat(new, base))
    os.rename(tmp, skin)
    s = dict(settings())
    s[kind + '_style'] = name
    save_settings(s)
    return True
CH_FONT = (('small', 'Small', 0.85), ('normal', 'Normal', 1.0), ('large', 'Large', 1.15), ('xlarge', 'Extra large', 1.3))
CH_ROWS = (('compact', 'Compact (more channels)', 0.8), ('normal', 'Normal', 1.0), ('large', 'Large', 1.2), ('xlarge', 'Extra large (fewer channels)', 1.4))
PL_FONT = (('small', 'Small', 0.85), ('normal', 'Normal', 1.0), ('large', 'Large', 1.2), ('xlarge', 'Extra large', 1.4))
IB_ALPHA = (('clear', 'Very transparent', 0.45), ('light', 'Transparent', 0.7), ('normal', 'Normal', 1.0), ('dark', 'Dark', 1.35), ('xdark', 'Very dark', 1.75))
TUNE_DIR = 'tune'

def _factor(table, value):
    for n, label, f in table:
        if n == value:
            return f
    return 1.0

def tune_value(key, table):
    v = settings().get(key, 'normal')
    return v if v in [n for n, l, f in table] else 'normal'

def _png_read(path):
    import struct
    import zlib
    with open(path, 'rb') as f:
        data = f.read()
    if data[:8] != b'\x89PNG\r\n\x1a\n':
        raise ValueError('not a png')
    pos, idat, w = (8, [], 0)
    while pos < len(data):
        ln = struct.unpack('>I', data[pos:pos + 4])[0]
        typ = data[pos + 4:pos + 8]
        body = data[pos + 8:pos + 8 + ln]
        if typ == b'IHDR':
            w, h, depth, ctype, comp, filt, inter = struct.unpack('>IIBBBBB', body)
            if depth != 8 or ctype not in (2, 6) or inter:
                raise ValueError('unsupported png')
            bpp = 4 if ctype == 6 else 3
        elif typ == b'IDAT':
            idat.append(body)
        elif typ == b'IEND':
            break
        pos += 12 + ln
    raw = zlib.decompress(b''.join(idat))
    stride = w * bpp
    rows, prev, i = ([], bytearray(stride), 0)
    for y in range(h):
        ft = raw[i]
        line = bytearray(raw[i + 1:i + 1 + stride])
        i += 1 + stride
        if ft == 1:
            for x in range(bpp, stride):
                line[x] = line[x] + line[x - bpp] & 255
        elif ft == 2:
            for x in range(stride):
                line[x] = line[x] + prev[x] & 255
        elif ft == 3:
            for x in range(stride):
                left = line[x - bpp] if x >= bpp else 0
                line[x] = line[x] + (left + prev[x] >> 1) & 255
        elif ft == 4:
            for x in range(stride):
                a = line[x - bpp] if x >= bpp else 0
                b = prev[x]
                c = prev[x - bpp] if x >= bpp else 0
                p = a + b - c
                pa, pb, pc = (abs(p - a), abs(p - b), abs(p - c))
                line[x] = line[x] + (a if pa <= pb and pa <= pc else b if pb <= pc else c) & 255
        if bpp == 3:
            rgba = bytearray(w * 4)
            rgba[0::4], rgba[1::4], rgba[2::4] = (line[0::3], line[1::3], line[2::3])
            rgba[3::4] = b'\xff' * w
            line = rgba
        rows.append(line)
        prev = line if bpp == 4 else bytearray(raw[i - stride:i])
    return (w, h, rows)

def _png_write(path, w, h, rows):
    import struct
    import zlib

    def chunk(t, b):
        return struct.pack('>I', len(b)) + t + b + struct.pack('>I', zlib.crc32(t + b) & 4294967295)
    raw = b''.join((b'\x00' + bytes(r) for r in rows))
    data = b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 6, 0, 0, 0)) + chunk(b'IDAT', zlib.compress(raw, 6)) + chunk(b'IEND', b'')
    with open(path + '.part', 'wb') as f:
        f.write(data)
    os.rename(path + '.part', path)

def _stale(src, out):
    try:
        return not os.path.exists(out) or os.path.getmtime(out) < os.path.getmtime(src)
    except OSError:
        return True

def alpha_png(src, out, factor):
    if not _stale(src, out):
        return out
    d = os.path.dirname(out)
    if not os.path.isdir(d):
        os.makedirs(d)
    lut = bytearray((min(255, int(round(a * factor))) for a in range(256)))
    try:
        from PIL import Image
        im = Image.open(src).convert('RGBA')
        r, g, b, a = im.split()
        im = Image.merge('RGBA', (r, g, b, a.point(list(lut))))
        im.save(out + '.part', 'PNG')
        os.rename(out + '.part', out)
        return out
    except ImportError:
        pass
    except Exception:
        return None
    try:
        w, h, rows = _png_read(src)
        for line in rows:
            line[3::4] = line[3::4].translate(lut)
        _png_write(out, w, h, rows)
        return out
    except Exception:
        return None

def height_png(src, out, height):
    if not _stale(src, out):
        return out
    d = os.path.dirname(out)
    if not os.path.isdir(d):
        os.makedirs(d)
    try:
        from PIL import Image
        im = Image.open(src).convert('RGBA')
        im = im.resize((im.size[0], height), Image.LANCZOS if hasattr(Image, 'LANCZOS') else Image.ANTIALIAS)
        im.save(out + '.part', 'PNG')
        os.rename(out + '.part', out)
        return out
    except ImportError:
        pass
    except Exception:
        return None
    try:
        w, h, rows = _png_read(src)
        edge = min(h // 4, height // 4, 14)
        mid_src, mid_dst = (h - 2 * edge, height - 2 * edge)
        new = rows[:edge]
        for y in range(mid_dst):
            new.append(rows[edge + min(mid_src - 1, int((y + 0.5) * mid_src / mid_dst))])
        new += rows[h - edge:]
        _png_write(out, w, height, new)
        return out
    except Exception:
        return None
_IB_BG = re.compile('(pixmap=")([^"]*/img/)((?:ib_scrim|ibx_\\w+?_bg))(?:_a\\w+)?\\.png(")')
WEATHER_POS = (('top_right', 'Top right', 0, 0), ('top_center', 'Top centre', -715, 0), ('above_right', 'Above the infobar, right', 0, 520), ('above_left', 'Above the infobar, left', -1430, 520))

def _weather_place(snippet):
    pos = settings().get('weather_pos', 'top_right')
    dx, dy = (0, 0)
    for n, l, x, y in WEATHER_POS:
        if n == pos:
            dx, dy = (x, y)
    if not dx and (not dy):
        return snippet

    def move(m):
        return re.sub('position="(\\d+),(\\d+)"', lambda p: 'position="%d,%d"' % (int(p.group(1)) + dx, int(p.group(2)) + dy), m.group(0))
    return re.sub('<!-- WEATHER START \\(card\\) -->.*?<!-- WEATHER END -->', move, snippet, flags=re.S)
IB_CHAN = (('normal', 'Normal', 1.0), ('large', 'Large', 1.25), ('xlarge', 'Extra large', 1.5), ('xxlarge', 'Biggest', 1.75))

def _chan_row(snippet):
    f = _factor(IB_CHAN, tune_value('ib_chan', IB_CHAN))
    if f == 1.0:
        return snippet

    def grow(m):
        block = m.group(0)
        boxes = [tuple(map(int, b)) for b in re.findall('position="(\\d+),(\\d+)" size="(\\d+),(\\d+)"', block)]
        if len(boxes) < 3:
            return block
        (px, py, pw, ph), (nx, ny, nw, nh), (tx, ty, tw, th) = boxes[:3]
        bottom = py + ph
        pw2, ph2 = (int(round(pw * f)), int(round(ph * f)))
        h2 = int(round(nh * f))
        y2 = bottom - ph2 // 2 - h2 // 2
        nx2 = px + pw2 + int(round((nx - px - pw) * f))
        nw2 = int(round(nw * f))
        tx2 = nx2 + nw2 + (tx - nx - nw)
        tw2 = int(round(tw * f))
        new = [(px, bottom - ph2, pw2, ph2), (nx2, y2, nw2, h2), (tx2, y2, tw2, h2)]
        it = iter(new)
        block = re.sub('position="\\d+,\\d+" size="\\d+,\\d+"', lambda _m: 'position="%d,%d" size="%d,%d"' % next(it), block, count=3)
        return re.sub('font="(\\w+);(\\d+)"', lambda fm: 'font="%s;%d"' % (fm.group(1), int(round(int(fm.group(2)) * f))), block)
    return re.sub('<!-- CHANROW START -->.*?<!-- CHANROW END -->', grow, snippet, flags=re.S)
IB_BACKDROP = (('band', 'Wide band at the top'), ('center', 'Box at the top centre'), ('left', 'Box at the top left'), ('right', 'Box at the top right'), ('off', 'Off'))

def ib_backdrop():
    v = settings().get('ib_backdrop', 'band')
    if v is True:
        return 'band'
    if v is False:
        return 'off'
    return v if v in [n for n, l in IB_BACKDROP] else 'band'
IB_METER_COLOR = (('classic', 'Classic (red to blue)'), ('theme', 'Theme colour'), ('amber', 'Yellow (amber)'), ('signal', 'Signal colours (red to green)'), ('green', 'Green'), ('blue', 'Blue'), ('white', 'White'))
IB_METER_SHAPE = (('line', 'Line'), ('blocks', 'Blocks'), ('dots', 'Dots'), ('steps', 'Rising bars'))
_METER_FILL = re.compile('(pixmap="[^"]*/img/)(?:ibx_)?meter_(\\d+)\\.png(")')
_METER_TRACK = re.compile('(<ePixmap pixmap="[^"]*/img/)(?:ibx_)?meter_track_(\\d+)\\.png(" position=")(\\d+),(\\d+)(" size=")(\\d+),6(")')

def _choice(key, table, default):
    v = settings().get(key, default)
    return v if v in [n for n, l in table] else default

def _ib_meters(snippet):
    color = _choice('ib_meter_color', IB_METER_COLOR, 'classic')
    shape = _choice('ib_meter_shape', IB_METER_SHAPE, 'line')
    if (color, shape) != ('classic', 'line'):
        snippet = _ib_meters_shape(snippet, color, shape)
    return _meter_back(snippet) if settings().get('ib_meter_back', True) else snippet
_METER_WIDGET = re.compile('([ \\t]*)(<widget source="session\\.FrontendStatus" render="Progress" pixmap="[^"]*meter_[^"]*" position=")(\\d+),(\\d+)(" size=")(\\d+),(\\d+)(")')

def _meter_back(snippet):

    def one(m):
        x, y, w, h = (int(m.group(3)), int(m.group(4)), int(m.group(6)), int(m.group(7)))
        plate = '%s<eLabel position="%d,%d" size="%d,%d" backgroundColor="#00141318" zPosition="1" />\n' % (m.group(1), x - 5, y - 3, w + 10, h + 6)
        return plate + m.group(0)
    return _METER_WIDGET.sub(one, snippet)

def _ib_meters_shape(snippet, color, shape):
    snippet = _METER_FILL.sub(lambda m: '%smeter_%s_%s_%s.png%s' % (m.group(1), color, shape, m.group(2), m.group(3)), snippet)
    if shape != 'line':
        snippet = _METER_TRACK.sub(lambda m: '%smeter_track_%s_%s.png%s%s,%d%s%s,14%s' % (m.group(1), shape, m.group(2), m.group(3), m.group(4), int(m.group(5)) - 4, m.group(6), m.group(7), m.group(8)), snippet)
    return snippet
_BR_W, _BR_H = (196, 26)
_RECT = re.compile('<(?:widget|ePixmap|eLabel)\\b([^>]*?)position="(\\d+),(\\d+)" size="(\\d+),(\\d+)"')

def _bitrate_spot(snippet, lock, bw=_BR_W, bh=_BR_H, bottom=1076):
    _BR_W, _BR_H = (bw, bh)
    lx, ly, lw, lh = [int(v) for v in lock]
    rects = []
    for m in _RECT.finditer(snippet):
        x, y, w, h = [int(v) for v in m.groups()[1:]]
        tail = snippet[m.end():m.end() + 200].split('>', 1)[0]
        if w >= 1000 and 'font=' not in tail or y >= 1080 or re.search('_bg[^/]*\\.png|scrim|IBBACKDROP', m.group(1)) or ('kind="backdrop"' in m.group(1) and w >= 400):
            continue
        fs = re.search('font="\\w+;(\\d+)"', snippet[m.end():m.end() + 200])
        big = 16 if fs and int(fs.group(1)) >= 40 else 0
        rects.append((x - 6, y - 2, x + w + 6, y + h + 2 + big))

    def free(x, y):
        if x < 20 or x + _BR_W > 1900 or y < 700 or (y + _BR_H > bottom):
            return False
        for a, b, c, d in rects:
            if x < c and a < x + _BR_W and (y < d) and (b < y + _BR_H):
                return False
        return True
    cy = ly + (lh - _BR_H) // 2
    for dy in (0, lh + 8, -(_BR_H + 8), 2 * (lh + 8), -2 * (_BR_H + 8), 3 * (lh + 8)):
        for dx in range(0, 700, 10):
            for x in (lx + lw + 10 + dx, lx - _BR_W - 10 - dx):
                if free(x, cy + dy):
                    return (x, cy + dy)
    for y in range(bottom - _BR_H, 760, -6):
        for x in range(40, 1700, 10):
            if free(x, y):
                return (x, y)
    return None
MENU_BG = (('auto', 'Image style (automatic)'), ('off', 'Off (TV picture)'), ('orbit', 'Orbit and satellites'), ('waves', 'Signal waves'), ('aurora', 'Aurora'), ('honeycomb', 'Honeycomb'), ('deco', 'Art deco'), ('carbon', 'Carbon fibre'), ('bokeh', 'Bokeh lights'), ('prism', 'Glass prism'))
MENU_BG_DEFAULT = 'auto'
MENU_BG_BY_IMAGE = {'openvix': 'honeycomb', 'pure2': 'honeycomb', 'openbh': 'prism', 'openatv': 'deco', 'egami': 'carbon'}

def menu_bg_name(bg):
    if bg == 'auto':
        try:
            return MENU_BG_BY_IMAGE.get(image_key(), 'orbit')
        except Exception:
            return 'orbit'
    return bg

def _screen_4k():
    try:
        from enigma import getDesktop
        return getDesktop(0).size().width() >= 3000
    except Exception:
        return False

def menu_bg_pic(bg, base=SKIN_DIR):
    th = settings().get('theme', 'red')
    if _screen_4k() and os.path.isfile('%s/img/menubg_%s_4k.jpg' % (base, bg)) and os.path.isfile('%s/themes/%s/menubg_%s_4k.jpg' % (base, th, bg)):
        return '%s/img/menubg_%s_4k.jpg' % (SKIN_DIR, bg)
    return '%s/img/menubg_%s.jpg' % (SKIN_DIR, bg)

def menu_bg_extra(bg):
    if bg == 'honeycomb' and settings().get('menu_anim', True) and os.path.isfile(SKIN_DIR + '/img/honeyfx_00.png'):
        return '\n\t\t<widget source="global.CurrentTime" render="MohammedFrames" mode="cycle" frames="%s/img/honeyfx_%%02d.png" count="12" interval="170" position="1600,0" size="320,1080" alphatest="blend" zPosition="1" />' % SKIN_DIR
    return ''

def _tune_menu(snippet, base):
    try:
        if 'mnu_ivory_bg' in snippet:
            acc = (load_themes(base).get(settings().get('theme', 'red')) or {}).get('accent', '#C8102E').lstrip('#')
            if (0.299 * int(acc[0:2], 16) + 0.587 * int(acc[2:4], 16) + 0.114 * int(acc[4:6], 16)) / 255.0 > 0.62:
                snippet = re.sub('(<widget source="(?:Title|global\\.CurrentTime)"[^>]*?foregroundColor=)"white"', '\\1"#00050506"', snippet)
    except Exception:
        pass
    bg = menu_bg_name(_choice('menu_bg', MENU_BG, MENU_BG_DEFAULT))
    if bg == 'off':
        return snippet
    m = re.search('<screen name="Menu" position="center,center" size="(\\d+),(\\d+)"', snippet)
    if not m:
        return snippet
    w, h = (int(m.group(1)), int(m.group(2)))
    ox, oy = ((1920 - w) // 2, (1080 - h) // 2)
    head_end = snippet.index('>', m.start()) + 1
    body_end = snippet.rfind('</screen>')
    body = re.sub('position="(\\d+),(\\d+)"', lambda p: 'position="%d,%d"' % (int(p.group(1)) + ox, int(p.group(2)) + oy), snippet[head_end:body_end])
    head = snippet[m.start():head_end].replace('position="center,center" size="%d,%d"' % (w, h), 'position="0,0" size="1920,1080"').replace('backgroundColor="transparent"', 'backgroundColor="ink"')
    body = body.replace('backgroundColor="panel"', 'backgroundColor="ink"')
    pic = '\n\t\t<ePixmap pixmap="%s" position="0,0" size="1920,1080" zPosition="-3" />' % menu_bg_pic(bg) + menu_bg_extra(bg)
    return snippet[:m.start()] + head + pic + body + snippet[body_end:]
QUALITY = (('sd', 'IsSD'), ('720', 'Is720'), ('1080', 'Is1080'), ('4k', 'Is4K'), ('hdr', 'IsHDR'))
_OLD_RES = re.compile('[ \\t]*<widget source="session.CurrentService" render="Pixmap" pixmap="[^"]*/img/tag_hd\\.png" position="(\\d+),(\\d+)"[^>]*>\\s*<convert type="MohammedInfo">IsHD</convert>.*?</widget>\\s*<widget source="session.CurrentService" render="Pixmap" pixmap="[^"]*/img/tag_uhd\\.png".*?</widget>\\s*(?:<ePixmap pixmap="[^"]*/img/tag_frame70\\.png"[^>]*/>\\s*<widget source="session.CurrentService" render="Label"[^>]*>\\s*<convert type="MohammedInfo">Resolution</convert>\\s*</widget>\\n?)?', re.S)

def _ib_quality(snippet, base, add):
    try:
        with open(os.path.join(base, 'styles', 'infobar', 'quality.json')) as f:
            q = json.load(f)
    except Exception:
        return (snippet, add)
    m = _OLD_RES.search(snippet)
    if not m:
        return (snippet, add)
    x0, y0 = (int(m.group(1)), int(m.group(2)))
    snippet = snippet[:m.start()] + snippet[m.end():]
    widths = dict(q['items'])
    gap, h = (q['gap'], q['h'])
    total = sum(widths.values()) + gap * (len(widths) - 1)
    bar = re.search('/img/(ib_scrim|ibx_\\w+?_bg)\\.png', snippet)
    spot = None
    if not (bar and bar.group(1) in q.get('compact', ())):
        spot = _bitrate_spot(snippet + add, (x0 - 10, y0, 0, h), total, h)
    o = '\t\t<!-- IBQUALITY START -->\n'
    if not spot:
        cell = max((w for k, w in widths.items() if k != 'hdr'))
        for key, cond in QUALITY:
            w = widths.get(key, 44)
            x = x0 + cell + gap if key == 'hdr' else x0 + cell - w
            o += '\t\t<widget source="session.CurrentService" render="Pixmap" pixmap="%s/img/q_%s_on.png" position="%d,%d" size="%d,%d" alphatest="blend" zPosition="7">\n\t\t\t<convert type="MohammedInfo">%s</convert>\n\t\t\t<convert type="ConditionalShowHide" />\n\t\t</widget>\n' % (SKIN_DIR, key, x, y0, w, h, cond)
        return (snippet, add + o + '\t\t<!-- IBQUALITY END -->\n')
    x, y = spot
    for key, cond in QUALITY:
        w = widths.get(key, 44)
        o += '\t\t<ePixmap pixmap="%s/img/q_%s_off.png" position="%d,%d" size="%d,%d" alphatest="blend" zPosition="6" />\n' % (SKIN_DIR, key, x, y, w, h)
        o += '\t\t<widget source="session.CurrentService" render="Pixmap" pixmap="%s/img/q_%s_on.png" position="%d,%d" size="%d,%d" alphatest="blend" zPosition="7">\n\t\t\t<convert type="MohammedInfo">%s</convert>\n\t\t\t<convert type="ConditionalShowHide" />\n\t\t</widget>\n' % (SKIN_DIR, key, x, y, w, h, cond)
        x += w + gap
    return (snippet, add + o + '\t\t<!-- IBQUALITY END -->\n')

def _ib_extras(snippet, base):
    end = snippet.rfind('</screen>')
    if end < 0:
        return snippet
    add = ''
    if 'IBBACKDROP START' not in snippet:
        try:
            with open(os.path.join(base, 'styles', 'infobar', 'backdrop.xml')) as f:
                add += f.read()
        except Exception:
            pass
    if settings().get('ib_led', True) and 'IBLED' not in snippet and ('render="MohammedFrames" mode="once"' not in snippet):
        try:
            with open(os.path.join(base, 'styles', 'infobar', 'led.json')) as f:
                edges = json.load(f)
        except Exception:
            edges = {}
        m = re.search('/img/((?:ib_scrim|ibx_\\w+?_bg))\\.png', snippet)
        y = edges.get(m.group(1)) if m else None
        if y:
            add += '\t\t<!-- IBLED START -->\n\t\t<widget source="session.CurrentService" render="MohammedFrames" mode="once" frames="%s/img/ibled_%%02d.png" count="12" interval="45" cache="1" position="0,%d" size="1920,24" alphatest="blend" zPosition="3" />\n\t\t<!-- IBLED END -->\n' % (SKIN_DIR, y - 12)
    if 'IBQUALITY' not in snippet:
        snippet, add = _ib_quality(snippet, base, add)
    if 'MohammedBitrate' not in snippet:
        m = re.search('pixmap="[^"]*/img/(?:icon_lock|st_lock_on|tag_lock)[^"]*\\.png" position="(\\d+),(\\d+)" size="(\\d+),(\\d+)"', snippet)
        bottom = 1076
        try:
            with open(os.path.join(base, 'styles', 'infobar', 'quality.json')) as f:
                bar = re.search('/img/(ib_scrim|ibx_\\w+?_bg)\\.png', snippet)
                bottom = json.load(f).get('bottom', {}).get(bar.group(1) if bar else '', 1076)
        except Exception:
            pass
        spot = _bitrate_spot(snippet + add, m.groups(), bottom=bottom) if m else None
        if spot:
            x, y = spot
            add += '\t\t<widget source="session.CurrentService" render="Label" position="%d,%d" size="%d,%d" font="Semi;18" valign="center" foregroundColor="ivorydim" backgroundColor="ink" transparent="1" noWrap="1" zPosition="7"><convert type="MohammedBitrate">Both</convert></widget>\n' % (x, y, _BR_W, _BR_H)
    end = snippet.rfind('</screen>')
    line_start = snippet.rfind('\n', 0, end) + 1
    return snippet[:line_start] + add + snippet[line_start:]

def _tune_infobar(snippet, base):
    snippet = _ib_extras(snippet, base)
    snippet = _ib_meters(snippet)
    shape = ib_backdrop()

    def keep(m):
        return m.group(0) if m.group(1) == shape else ''
    snippet = re.sub('[ \\t]*<!-- IBBACKDROP START \\((\\w+)\\) -->.*?<!-- IBBACKDROP END -->\\n?', keep, snippet, flags=re.S)
    snippet = _weather_place(snippet)
    snippet = _chan_row(snippet)
    level = tune_value('ib_alpha', IB_ALPHA)
    if level == 'normal':
        return snippet
    factor = _factor(IB_ALPHA, level)

    def sub(m):
        name = m.group(3)
        src = os.path.join(base, 'img', name + '.png')
        out = alpha_png(src, os.path.join(base, 'img', TUNE_DIR, '%s_a%s.png' % (name, level)), factor)
        if not out:
            return m.group(0)
        return '%s%s%s/%s_a%s.png%s' % (m.group(1), m.group(2), TUNE_DIR, name, level, m.group(4))
    return _IB_BG.sub(sub, snippet)
_FONT_ATTR = re.compile('(service(?:Number|Name|Info|NextInfo|RemainingInfo)Font=")(\\w+);(\\d+)(")')
_ROW_PIX = re.compile('((?:selectionPixmap|backgroundPixmap)=")([^"]*/img/)(\\w+?)\\.png(")')
CH_PREVIEW = (('poster', 'Posters'), ('live', 'Live TV picture'))
_POSTER_TAG = re.compile('<widget source="ServiceEvent" render="MohammedPoster"[^>]*/>')

def ch_preview():
    v = settings().get('ch_preview', 'poster')
    return v if v in [p[0] for p in CH_PREVIEW] else 'poster'
_ELEMENT = re.compile('[ \\t]*<(widget|ePixmap|eLabel)\\b[^>]*?(?:/>|>.*?</widget>)[ \\t]*\\n?', re.S)
_BOX = re.compile('position="(\\d+),(\\d+)" size="(\\d+),(\\d+)"')

def _live_channels(snippet):
    if ch_preview() != 'live' or '<!-- nolive -->' in snippet:
        return snippet
    pig = '<widget source="session.VideoPicture" render="Pig" position="%d,%d" size="%d,%d" backgroundColor="transparent" zPosition="%d" />'

    def overlap(a, b):
        return a[0] < b[0] + b[2] and b[0] < a[0] + a[2] and (a[1] < b[1] + b[3]) and (b[1] < a[1] + a[3])

    def fit(box, z, top=False):
        x, y, w, h = box
        vw, vh = (w, int(round(w * 9 / 16.0)))
        if vh > h:
            vh, vw = (h, int(round(h * 16 / 9.0)))
        return pig % (x + (w - vw) // 2, y if top else y + (h - vh) // 2, vw, vh, z)
    elems = []
    for m in _ELEMENT.finditer(snippet):
        t = m.group(0)
        bm = _BOX.search(t)
        if bm:
            zm = re.search('zPosition="(\\d+)"', t)
            elems.append((t, tuple(map(int, bm.groups())), int(zm.group(1)) if zm else 1))
    now = [e for e in elems if 'render="MohammedPoster"' in e[0] and 'event="now"' in e[0]]
    if not now:
        return snippet
    posters = [e for e in now if 'kind="poster"' in e[0]]
    scenes = [e for e in now if 'kind="scene"' in e[0]]
    for t, box, z in now:
        if 'kind="backdrop"' in t and 500 <= box[2] < 1900 and (not [p for p in posters if overlap(p[1], box)]):
            return snippet.replace(t, fit(box, z), 1)
    if not posters:
        return snippet
    if scenes:
        wheel = posters + scenes
        x0 = min((e[1][0] for e in wheel))
        y0 = min((e[1][1] for e in wheel))
        x1 = max((e[1][0] + e[1][2] for e in wheel))
        y1 = max((e[1][1] + e[1][3] for e in wheel))
        out = snippet
        for e in wheel[1:]:
            out = out.replace(e[0], '', 1)
        return out.replace(wheel[0][0], fit((x0, y0, x1 - x0, y1 - y0), max((e[2] for e in wheel))) + '\n', 1)
    poster = max(posters, key=lambda p: p[1][2] * p[1][3])
    px, py, pw, ph = poster[1]
    desc = [e for e in elems if 'Description</convert>' in e[0] and 'NextDescription' not in e[0] and (e[1][1] >= py + ph // 2)]
    if not desc:
        return snippet
    d = min(desc, key=lambda e: e[1][1])
    dx, dy = (d[1][0], d[1][1])
    area = [e for e in elems if e[1][1] >= dy - 4 and e[1][0] >= dx - 30 and (e[1][1] + e[1][3] <= 1000) and ('source="ServiceEvent"' in e[0] or (e[0].lstrip().startswith('<ePixmap') and e[1][3] <= 4))]
    x0 = min((e[1][0] for e in area))
    x1 = max((e[1][0] + e[1][2] for e in area))
    y1 = max((e[1][1] + e[1][3] for e in area))
    out = snippet
    for e in area:
        if e is not d:
            out = out.replace(e[0], '', 1)
    return out.replace(d[0], fit((x0, dy, x1 - x0, y1 - dy), max(4, d[2]), top=True) + '\n', 1)
EVENT_COLORS = (('default', 'Theme colour', ''), ('white', 'White', '#FFFFFF'), ('red', 'Red', '#FF4B4B'), ('green', 'Green', '#3FDC6E'), ('yellow', 'Yellow', '#FFD93F'), ('orange', 'Orange', '#FF9C33'), ('blue', 'Blue', '#4DA3FF'), ('cyan', 'Turquoise', '#3ADBE8'), ('purple', 'Purple', '#B67CFF'), ('pink', 'Pink', '#FF70B3'), ('gold', 'Gold', '#E9C46A'), ('grey', 'Grey', '#9CA2AA'))
_LIST_TAG = re.compile('<widget name="list"[^>]*serviceItemHeight="\\d+"[^>]*/>')

def event_color():
    v = settings().get('event_color', 'default')
    return v if v in [c[0] for c in EVENT_COLORS] else 'default'

def _list_extras(snippet, base):
    col = [c[2] for c in EVENT_COLORS if c[0] == event_color()][0]
    vix = settings().get('family', 'vix') == 'vix'

    def fix(m):
        tag = m.group(0)
        if col:
            for attr in ('colorServiceDescription', 'foregroundColorEvent'):
                tag = re.sub('(\\s%s=")[^"]*(")' % attr, lambda a: a.group(1) + '#00' + col[1:] + a.group(2), tag)
        hm = re.search('serviceItemHeight="(\\d+)"', tag)
        pm = re.search('selectionPixmap="([^"]*/img/)(?:%s/)?(\\w+?)(?:_h\\d+)?\\.png"' % TUNE_DIR, tag)
        if vix and hm and pm and ('selectionPixmapLarge' not in tag):
            h2 = int(round(int(hm.group(1)) * 1.6))
            out = height_png(os.path.join(base, 'img', pm.group(2) + '.png'), os.path.join(base, 'img', TUNE_DIR, '%s_h%d.png' % (pm.group(2), h2)), h2)
            if out:
                tag = tag.replace(hm.group(0), '%s itemHeightTwoLine="%d" selectionPixmapLarge="%s%s/%s_h%d.png"' % (hm.group(0), h2, pm.group(1), TUNE_DIR, pm.group(2), h2), 1)
        return tag
    return _LIST_TAG.sub(fix, snippet)

def _tune_channels_list(snippet, base):
    snippet = _live_channels(snippet)
    ff = _factor(CH_FONT, tune_value('ch_font', CH_FONT))
    rf = _factor(CH_ROWS, tune_value('ch_rows', CH_ROWS))
    if ff == 1.0 and rf == 1.0:
        return _list_extras(snippet, base)

    def tune_list(m):
        tag = m.group(0)
        if ff != 1.0:
            tag = _FONT_ATTR.sub(lambda f: '%s%s;%d%s' % (f.group(1), f.group(2), max(14, int(round(int(f.group(3)) * ff))), f.group(4)), tag)
        hm = re.search('serviceItemHeight="(\\d+)"', tag)
        if rf != 1.0 and hm:
            old = int(hm.group(1))
            new = max(36, int(round(old * rf)))
            tag = tag.replace(hm.group(0), 'serviceItemHeight="%d"' % new)
            sm = re.search('size="(\\d+),(\\d+)"', tag)
            if sm:
                h = int(sm.group(2))
                tag = tag.replace(sm.group(0), 'size="%s,%d"' % (sm.group(1), max(new, h // new * new)), 1)

            def pix(p):
                src = os.path.join(base, 'img', p.group(3) + '.png')
                out = height_png(src, os.path.join(base, 'img', TUNE_DIR, '%s_h%d.png' % (p.group(3), new)), new)
                if not out:
                    return p.group(0)
                return '%s%s%s/%s_h%d.png%s' % (p.group(1), p.group(2), TUNE_DIR, p.group(3), new, p.group(4))
            tag = _ROW_PIX.sub(pix, tag)
        return tag
    return _list_extras(re.sub('<widget name="list"[^>]*serviceItemHeight="\\d+"[^>]*/>', tune_list, snippet), base)
# The programme picture behind the whole channel list (optional): the list and its frames turn see-through and the
# backdrop of the programme fills the screen, as the cinema rows (19 - 21) already do. Styles 13 - 23 are left alone.
CH_BG_STYLES = ('classic', 'white', 'glass', 'red', 'premium', 'neon', 'carousel', 'coverflow', 'icons', 'futuristic', 'golden', 'lux', 'side')
_CH_BASE = re.compile('[ \\t]*<ePixmap pixmap="[^"]*/img/(?:cl_bg|cls_bg|cl3_bg)\\.png" position="0,0" size="1920,1080"[^>]*?zPosition="0"[^>]*?/>[ \\t]*\n?')
_CH_TAG = re.compile('<(widget|ePixmap|eLabel)\\b([^>]*?)(/?)>')
_CH_ROW = re.compile('((?:backgroundPixmap|\\brow)=")([^"]+\\.png)(")')
_CH_FRAME = re.compile('(<ePixmap pixmap=")([^"]*(?:_listframe|cl4_lux_list|cl4_side_list)\\.png)(")')
CH_BG_ROW = 0.35
CH_BG_FRAME = 0.5

def ch_bgposter():
    st = settings()
    return bool(st.get('ch_bgposter', False)) and bool(st.get('backdrops', True))

def ch_rowart():
    return bool(settings().get('ch_rowart', False))

def _ch_soft(m, base, factor):
    # the same picture with less opaque pixels; the original is kept when anything goes wrong
    path = m.group(2)
    if '/img/' not in path:
        return m.group(0)
    pre, tail = path.split('/img/', 1)
    name = os.path.basename(tail)[:-4]
    src = os.path.join(base, 'img', *tail.split('/'))
    out = alpha_png(src, os.path.join(base, 'img', TUNE_DIR, '%s_bgp.png' % name), factor)
    if not out:
        return m.group(0)
    return '%s%s/img/%s/%s_bgp.png%s' % (m.group(1), pre, TUNE_DIR, name, m.group(3))

def _chan_bg(snippet, base):
    if not ch_bgposter():
        return snippet
    head = re.search('<!-- CHANNELS START \\((\\w+)\\) -->', snippet)
    if not head or head.group(1) not in CH_BG_STYLES:
        return snippet
    bm = _CH_BASE.search(snippet)
    veil = os.path.join(base, 'img', 'cl_bgveil.png')
    if not bm or not os.path.isfile(veil):
        return snippet
    mark = '@@CHBASE@@'
    rest = snippet[:bm.start()] + mark + snippet[bm.end():]

    def need_z(m):
        if 'zPosition=' in m.group(2):
            return m.group(0)
        return '<%s%s zPosition="0"%s>' % (m.group(1), m.group(2).rstrip(), ' /' if m.group(3) else '')
    rest = _CH_TAG.sub(need_z, rest)
    # everything of the style goes three layers up; the layers 0 (its dark base), 1 (the picture) and 2 (a veil) stay below it
    rest = re.sub('zPosition="(\\d+)"', lambda m: 'zPosition="%d"' % (int(m.group(1)) + 3), rest)
    rest = _CH_ROW.sub(lambda m: _ch_soft(m, base, CH_BG_ROW), rest)
    rest = _CH_FRAME.sub(lambda m: _ch_soft(m, base, CH_BG_FRAME), rest)
    layers = (bm.group(0).rstrip('\n') + '\n'
              '\t\t<widget source="ServiceEvent" render="MohammedPoster" kind="backdrop" event="now" delay="700" logo="bg" cover="1" position="0,0" size="1920,1080" zPosition="1" />\n'
              '\t\t<ePixmap pixmap="/usr/share/enigma2/MohammedSkin/img/cl_bgveil.png" position="0,0" size="1920,1080" alphatest="blend" zPosition="2" />\n')
    return rest.replace(mark, layers, 1)

CH_ROWART_SKIP = ('picrows', 'picwide')  # they have it already
_CH_LIST = re.compile('<widget name="list"[^>]*serviceItemHeight="(\\d+)"[^>]*/>')

def _chan_rows(snippet, base):
    # the programme picture of every channel in its own row, behind the (see-through) list, on any style
    if not ch_rowart():
        return snippet
    head = re.search('<!-- CHANNELS START \\((\\w+)\\) -->', snippet)
    if not head or head.group(1) in CH_ROWART_SKIP or 'render="MohammedRowsArt"' in snippet:
        return snippet
    lm = _CH_LIST.search(snippet)
    if not lm:
        return snippet
    tag = lm.group(0)
    box = re.search('position="(\\d+),(\\d+)" size="(\\d+),(\\d+)"', tag)
    zm = re.search('zPosition="(\\d+)"', tag)
    if not box or 'transparent="1"' not in tag:
        return snippet
    lz = int(zm.group(1)) if zm else 1
    rm = re.search('backgroundPixmap="([^"]*)"', tag)
    row = rm.group(1) if rm else ''
    new_tag = tag.replace(rm.group(0) + ' ', '').replace(rm.group(0), '') if rm else tag
    mark = '@@CHLIST@@'
    rest = snippet.replace(tag, mark, 1)
    # everything from the list up moves one layer up; the pictures go in the free layer under the list
    rest = re.sub('zPosition="(\\d+)"', lambda m: 'zPosition="%d"' % (int(m.group(1)) + (1 if int(m.group(1)) >= lz else 0)), rest)
    new_tag = re.sub('zPosition="\\d+"', 'zPosition="%d"' % (lz + 1), new_tag) if zm else new_tag.replace('/>', 'zPosition="%d" />' % (lz + 1))
    art = '<widget source="ServiceEvent" render="MohammedRowsArt" row="%s" rowheight="%s" delay="250" position="%s,%s" size="%s,%s" alphatest="blend" zPosition="%d" />\n\t\t' % (
        row, lm.group(1), box.group(1), box.group(2), box.group(3), box.group(4), lz)
    return rest.replace(mark, art + new_tag, 1)

def _tune_channels(snippet, base):
    return _chan_bg(_chan_rows(_tune_channels_list(snippet, base), base), base)

DATE_FORMAT = (('skin', 'Skin default'), ('ymd', 'Year / month / day'), ('dmy', 'Day / month / year'), ('dots', 'Day.month.year'), ('iso', 'ISO'), ('us', 'Month / day / year'), ('text', 'Day month year'))
DATE_PATTERNS = {'ymd': ('%Y/%m/%d %a', '%m/%d %a'), 'dmy': ('%d/%m/%Y %a', '%d/%m %a'), 'dots': ('%a %d.%m.%Y', '%a %d.%m'), 'iso': ('%Y-%m-%d', '%m-%d'), 'us': ('%a %m/%d/%Y', '%a %m/%d'), 'text': ('%d %b %Y', '%a %d %b')}
_DATE_RE = re.compile('(<convert type="ClockToText">Format:)(%a %d\\.%m\\.%Y|%A %e %B|%a %e %B|%a %d\\.%m|%a %d %b)(</convert>)')

def date_example(key):
    import time
    pat = DATE_PATTERNS.get(key)
    if not pat:
        return ''
    try:
        return time.strftime(pat[0])
    except Exception:
        return pat[0]

def _dates(snippet):
    pat = DATE_PATTERNS.get(_choice('date_format', DATE_FORMAT, 'skin'))
    if not pat:
        return snippet
    return _DATE_RE.sub(lambda m: m.group(1) + (pat[1] if m.group(2) in ('%a %d.%m', '%a %d %b') else pat[0]) + m.group(3), snippet)

def _sib_forecast(snippet):
    if not settings().get('weather_forecast', True) or not settings().get('weather', True) or '<!-- WEATHER END -->' not in snippet:
        return snippet
    rows = []
    for i in range(4):
        x = 90 + i * 215
        rows.append('\t\t<widget source="global.CurrentTime" render="MohammedWeatherIcon" day="%d" icons="/usr/share/enigma2/MohammedSkin/weather/60/%%s.png" position="%d,896" size="60,60" alphatest="blend" zPosition="3" />\n\t\t<widget source="global.CurrentTime" render="Label" position="%d,894" size="140,32" font="Semi;22" foregroundColor="ivory" backgroundColor="ink" transparent="1" noWrap="1" zPosition="3"><convert type="MohammedWeather">DayName:%d</convert></widget>\n\t\t<widget source="global.CurrentTime" render="Label" position="%d,926" size="140,30" font="Regular;22" foregroundColor="smoke" backgroundColor="ink" transparent="1" noWrap="1" zPosition="3"><convert type="MohammedWeather">DayTemp:%d</convert></widget>\n' % (i + 1, x, x + 66, i + 1, x + 66, i + 1))
    return snippet.replace('<!-- WEATHER END -->', ''.join(rows) + '\t\t<!-- WEATHER END -->', 1)

def tune_snippet(kind, snippet, base=SKIN_DIR):
    try:
        if kind == 'infobar':
            snippet = _tune_infobar(snippet, base)
        elif kind == 'channels':
            snippet = _tune_channels(snippet, base)
        elif kind == 'menu':
            snippet = _tune_menu(snippet, base)
        elif kind == 'sib':
            snippet = _sib_forecast(_ib_meters(snippet))
    except Exception as e:
        print('[MohammedSkin] tune %s: %s' % (kind, e))
    try:
        from Components import MohammedLabels
        snippet = MohammedLabels.translate_static(snippet)
        snippet = MohammedLabels.fit_labels(snippet)
    except Exception as e:
        print('[MohammedSkin] labels %s: %s' % (kind, e))
    try:
        if kind in ('infobar', 'channels', 'sib', 'menu'):
            snippet = _dates(snippet)
    except Exception as e:
        print('[MohammedSkin] dates %s: %s' % (kind, e))
    return snippet

def plugin_browser_kind(root=''):
    for fn in ('PluginBrowser.py', 'PluginBrowser.pyc', '__pycache__'):
        path = root + '/usr/lib/enigma2/python/Screens/' + fn
        files = [path]
        if fn == '__pycache__':
            try:
                files = [os.path.join(path, x) for x in os.listdir(path) if x.startswith('PluginBrowser.')]
            except Exception:
                files = []
        for p in files:
            try:
                with open(p, 'rb') as f:
                    data = f.read()
            except Exception:
                continue
            if b'usesTemplatedList' in data:
                return 'vix'
            if b'pluginListLayout' in data:
                return 'atv'
    return ''

PL_STYLES = (('classic', 'Classic'), ('onyx', 'Onyx black'), ('velvet', 'Velvet'), ('glass', 'Frosted glass'), ('gold', 'Royal gold'), ('steel', 'Brushed steel'))
PL_LAYOUTS = (('grid', 'Tiles (full screen)'), ('cards', 'Tall cards'), ('side', 'Tiles + TV picture'), ('strip', 'TV picture + strip below'), ('list', 'List + TV picture'))
PL_THEMED = ('onyx', 'velvet', 'glass', 'steel')
PL_OLD = {'neon': 'velvet', 'aurora': 'glass', 'crystal': 'steel'}  # designs of 2.1.124, renamed

def pl_style():
    v = settings().get('pl_style', 'classic')
    v = PL_OLD.get(v, v)
    return v if v in [n for n, l in PL_STYLES] else 'classic'

def pl_layout():
    v = settings().get('pl_layout', 'grid')
    return v if v in [n for n, l in PL_LAYOUTS] else 'grid'

def _theme_accent_ink(base=SKIN_DIR):
    t = load_themes(base).get(settings().get('theme', 'red')) or {}
    return t.get('accent', '#C8102E'), t.get('ink', '#060304')

def pl_background(style, base=SKIN_DIR):
    # the full-screen picture of a plugin list design: shipped for the shipped themes, drawn here for the others
    theme = settings().get('theme', 'red')
    d = os.path.join(base, 'plstyles')
    name = style + '_' + theme if style in PL_THEMED else style
    if os.path.isfile(os.path.join(d, name + '.jpg')):
        return '%s/plstyles/%s.jpg' % (SKIN_DIR, name)
    accent, ink = _theme_accent_ink(base)
    tname = 'plbg_%s_%s.jpg' % (style, accent.lstrip('#'))
    out = os.path.join(base, 'img', TUNE_DIR, tname)
    try:
        if not os.path.isfile(out):
            im = pl_draw_bg(style, accent, ink)
            if not os.path.isdir(os.path.dirname(out)):
                os.makedirs(os.path.dirname(out))
            im.save(out + '.part', 'JPEG', quality=92)
            os.rename(out + '.part', out)
        return '%s/img/%s/%s' % (SKIN_DIR, TUNE_DIR, tname)
    except Exception as e:
        print('[MohammedSkin] plugin background: %s' % e)
    for name in (style + '_red', style):
        if os.path.isfile(os.path.join(d, name + '.jpg')):
            return '%s/plstyles/%s.jpg' % (SKIN_DIR, name)
    return ''

def _vgrad(w, h, top, bottom):
    from PIL import Image
    g = Image.new('RGBA', (1, h))
    for y in range(h):
        f = y / float(max(1, h - 1))
        g.putpixel((0, y), tuple(int(top[i] + (bottom[i] - top[i]) * f) for i in range(4)))
    return g.resize((w, h))

def _mix(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))

def _grain(im, sigma=3):
    # a fine film grain over the soft gradients: no colour bands on the TV
    from PIL import Image, ImageChops
    n = Image.effect_noise(im.size, sigma * 8).point(lambda v: 128 + (v - 128) // 8)
    return ImageChops.add(im.convert('RGB'), Image.merge('RGB', (n, n, n)), 1.0, -128)

def _soft(size, items, blur, base):
    # soft light fields, drawn small and blurred, then enlarged (fast on a receiver too)
    from PIL import Image, ImageDraw, ImageFilter
    W, H = size
    k = 4
    w, h = W // k, H // k
    im = Image.new('RGBA', (w, h), base + (255,))
    lay = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    for (cx, cy, rx, ry, col) in items:
        d.ellipse(((cx - rx) * w, (cy - ry) * h, (cx + rx) * w, (cy + ry) * h), fill=col)
    im.alpha_composite(lay.filter(ImageFilter.GaussianBlur(blur // k)))
    return im.resize((W, H), Image.BICUBIC)

def _vignette(im, strength):
    from PIL import Image, ImageDraw, ImageFilter
    W, H = im.size
    m = Image.new('L', (W // 4, H // 4), 0)
    ImageDraw.Draw(m).ellipse((-W * .06, -H * .10, W * .31, H * .35), fill=255)
    m = m.filter(ImageFilter.GaussianBlur(40)).resize((W, H), Image.BICUBIC)
    dark = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    dark.putalpha(m.point(lambda v: int((255 - v) * strength / 255)))
    im.alpha_composite(dark)

def _hairline(im, y, col, alpha, x0=60, x1=1860, width=1):
    # a fine line that fades out at both ends
    from PIL import Image
    w = x1 - x0
    line = Image.new('RGBA', (w, width), col + (0,))
    a = Image.new('L', (w, 1))
    for x in range(w):
        t = x / float(w - 1)
        a.putpixel((x, 0), int(alpha * min(1.0, min(t, 1 - t) * 5)))
    line.putalpha(a.resize((w, width)))
    im.alpha_composite(line, (x0, y))

def pl_draw_bg(style, accent='#C8102E', ink='#060304'):
    from PIL import Image, ImageDraw
    W, H = 1920, 1080
    acc, ink = _hex_rgb(accent), _hex_rgb(ink, (6, 3, 4))
    if style == 'onyx':
        im = _soft((W, H), [(.5, -.12, .62, .42, (40, 40, 46, 255)), (.5, 1.12, .55, .22, acc + (34,))], 260, (9, 9, 11))
        _vignette(im, 120)
        _hairline(im, 98, (255, 255, 255), 70)
        _hairline(im, 994, (255, 255, 255), 44)
    elif style == 'velvet':
        deep = _mix(ink, acc, .16)
        im = _soft((W, H), [(.16, .12, .55, .62, _mix(deep, acc, .55) + (255,)), (.92, .96, .45, .45, _mix(deep, acc, .32) + (255,)), (.55, .5, .3, .3, _mix(deep, acc, .2) + (120,))], 340, _mix((0, 0, 0), deep, .7))
        _vignette(im, 165)
        tint = _mix(acc, (255, 255, 255), .55)
        _hairline(im, 98, tint, 90)
        _hairline(im, 994, tint, 55)
    elif style == 'glass':
        import colorsys
        r, g, b = [c / 255.0 for c in acc]
        hh, ll, ss = colorsys.rgb_to_hls(r, g, b)
        comp = tuple(int(c * 255) for c in colorsys.hls_to_rgb((hh + .58) % 1.0 if ss > .15 else .62, .22, .45))
        im = _soft((W, H), [(.18, .28, .36, .5, acc + (190,)), (.84, .74, .4, .55, comp + (200,)), (.62, .12, .26, .3, (150, 160, 182, 60)), (.4, .96, .3, .26, _mix(acc, comp, .5) + (90,))], 320, (7, 9, 14))
        veil = Image.new('RGBA', (W, H), (4, 6, 10, 110))
        im.alpha_composite(veil)
        _vignette(im, 120)
        _hairline(im, 98, (255, 255, 255), 95)
        _hairline(im, 994, (255, 255, 255), 55)
    elif style == 'gold':
        im = _soft((W, H), [(.5, .5, .62, .6, (44, 32, 17, 255)), (.5, -.08, .4, .2, (92, 68, 34, 150))], 320, (8, 6, 4))
        _vignette(im, 175)
        g = (201, 166, 107)
        d = ImageDraw.Draw(im)
        d.rectangle((22, 22, W - 23, H - 23), outline=g + (120,), width=1)
        d.rectangle((28, 28, W - 29, H - 29), outline=g + (46,), width=1)
        _hairline(im, 98, (224, 190, 120), 150)
        _hairline(im, 994, (224, 190, 120), 85)
    else:  # steel
        from PIL import ImageFilter
        im = _vgrad(W, H, (34, 37, 41, 255), (13, 14, 16, 255))
        n = Image.effect_noise((W // 24, H), 60).resize((W, H), Image.BICUBIC).filter(ImageFilter.GaussianBlur(1))
        streak = Image.merge('RGBA', (n, n, n, Image.new('L', (W, H), 13)))
        im.alpha_composite(streak)
        light = _soft((W, H), [(.5, -.1, .55, .35, (70, 74, 80, 255))], 260, (0, 0, 0))
        light.putalpha(light.convert('L').point(lambda v: min(255, v * 2)))
        im.alpha_composite(light)
        _vignette(im, 150)
        _hairline(im, 98, (255, 255, 255), 80)
        _hairline(im, 99, (0, 0, 0), 120)
        _hairline(im, 994, (255, 255, 255), 45)
    return _grain(im)

def pl_cell(style, which, w, h, accent='#C8102E', m=8, out=None):
    # One plugin tile / row picture for a plugin list design: which = 'bg' (every item), 'sel' (the
    # selected item) or 'tv' (the frame around the TV picture, hollow). Drawn inside a margin m.
    from PIL import Image, ImageDraw, ImageFilter
    acc = _hex_rgb(accent)
    im = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    iw, ih = w - 2 * m, h - 2 * m
    if iw < 8 or ih < 8:
        return None
    sel, tv = which == 'sel', which == 'tv'
    r = max(8, min(18, min(iw, ih) // 7))
    mask = Image.new('L', (iw, ih), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, iw - 1, ih - 1), r, fill=255)
    if sel or tv:  # a soft shadow under the lifted tile
        sh = Image.new('RGBA', (w, h), (0, 0, 0, 0))
        ImageDraw.Draw(sh).rounded_rectangle((m, m + 3, m + iw - 1, m + ih + 2), r, fill=(0, 0, 0, 170))
        im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(max(2, m // 2))))
    glow = None
    bar = False
    if style == 'onyx':
        body = Image.new('RGBA', (iw, ih), (40, 40, 46, 246) if sel else (23, 23, 27, 228))
        line, lw = ((255, 255, 255, 215), 2) if sel else ((255, 255, 255, 22), 1)
        bar = sel and ih > 120
        hi = 16
    elif style == 'velvet':
        lite = _mix(acc, (255, 255, 255), .22)
        body = _vgrad(iw, ih, lite + (238,), _mix(acc, (0, 0, 0), .45) + (244,)) if sel else Image.new('RGBA', (iw, ih), (0, 0, 0, 108))
        line, lw = ((255, 255, 255, 120), 1) if sel else (_mix(acc, (255, 255, 255), .6) + (40,), 1)
        glow = acc if sel else None
        hi = 34 if sel else 10
    elif style == 'glass':
        body = _vgrad(iw, ih, (255, 255, 255, 64), (255, 255, 255, 30)) if sel else _vgrad(iw, ih, (255, 255, 255, 26), (255, 255, 255, 9))
        line, lw = ((255, 255, 255, 205), 2) if sel else ((255, 255, 255, 48), 1)
        bar = sel and ih > 120
        hi = 70 if sel else 40
    elif style == 'gold':
        body = _vgrad(iw, ih, (68, 50, 22, 242), (30, 22, 10, 246)) if sel else _vgrad(iw, ih, (22, 18, 12, 222), (11, 9, 6, 228))
        line, lw = ((226, 192, 122, 255), 2) if sel else ((201, 166, 107, 88), 1)
        hi = 22 if sel else 8
    else:  # steel
        body = _vgrad(iw, ih, (72, 76, 82, 242), (40, 43, 48, 246)) if sel else _vgrad(iw, ih, (46, 49, 54, 226), (27, 29, 33, 232))
        line, lw = (acc + (255,), 2) if sel else ((0, 0, 0, 130), 1)
        glow = acc if sel else None
        hi = 60
    if tv:
        body = Image.new('RGBA', (iw, ih), (0, 0, 0, 255))
        line = (line[0], line[1], line[2], max(line[3], 110))
        lw, glow, bar = 2, None, False
    if glow:
        g = Image.new('RGBA', (w, h), (0, 0, 0, 0))
        ImageDraw.Draw(g).rounded_rectangle((m - 1, m - 1, w - m, h - m), r + 1, outline=glow + (210,), width=3)
        im.alpha_composite(g.filter(ImageFilter.GaussianBlur(max(2, m // 2))))
    body.putalpha(Image.composite(body.getchannel('A'), Image.new('L', (iw, ih), 0), mask))
    im.alpha_composite(body, (m, m))
    d = ImageDraw.Draw(im)
    if hi and not tv:  # the light catching the top edge
        top = Image.new('RGBA', (iw - 2 * r, 1), (255, 255, 255, hi))
        im.alpha_composite(top, (m + r, m + 1))
    d.rounded_rectangle((m, m, m + iw - 1, m + ih - 1), r, outline=line, width=lw)
    if style == 'gold' and (sel or tv):
        d.rounded_rectangle((m + 5, m + 5, m + iw - 6, m + ih - 6), max(3, r - 5), outline=(255, 232, 176, 70), width=1)
    if bar:
        bw = max(30, iw - 2 * r - 16)
        bx = m + (iw - bw) // 2
        by = m + ih - 9
        d.rounded_rectangle((bx, by, bx + bw, by + 4), 2, fill=acc + (255,))
    if tv:  # hollow: the TV picture sits inside
        hole = Image.new('L', (w, h), 255)
        ImageDraw.Draw(hole).rounded_rectangle((m + 4, m + 4, m + iw - 5, m + ih - 5), max(2, r - 4), fill=0)
        im.putalpha(Image.composite(im.getchannel('A'), Image.new('L', (w, h), 0), hole))
    if out:
        d2 = os.path.dirname(out)
        if not os.path.isdir(d2):
            os.makedirs(d2)
        im.save(out + '.part', 'PNG')
        os.rename(out + '.part', out)
        return out
    return im

def pl_cell_file(style, which, w, h, m=8, base=SKIN_DIR):
    accent = _theme_accent_ink(base)[0]
    name = 'pl2_%s_%s_%dx%d_%d_%s.png' % (style, which, w, h, m, accent.lstrip('#'))
    out = os.path.join(base, 'img', TUNE_DIR, name)
    try:
        if not os.path.isfile(out) and not pl_cell(style, which, w, h, accent, m, out):
            return None
    except Exception as e:
        print('[MohammedSkin] plugin tile: %s' % e)
        return None
    return '%s/img/%s/%s' % (SKIN_DIR, TUNE_DIR, name)

def _grid_screens_classic(level, kind):
    f = _factor(PL_FONT, level)
    cw, ch = (int(round(296 * f)), int(round(206 * f)))
    area_w, area_h = (1800, 800)
    cols = max(2, area_w // cw)
    cw = area_w // cols
    rows = max(1, area_h // ch)
    gh = rows * ch
    m = 7
    iw, ih = (cw - 2 * m - 40, int(round((cw - 2 * m - 40) / 2.5)))
    ix, iy = ((cw - iw) // 2, m + int(round(18 * f)))
    ty = iy + ih + int(round(10 * f))
    th = ch - ty - m - 6
    fsize = int(round(25 * f))
    ink = _theme_rgb('ink', '#060304')
    tile = 0 | min(255, ink[0] + 30) << 16 | min(255, ink[1] + 28) << 8 | min(255, ink[2] + 30)
    template = '\n\t\t\t\t{\n\t\t\t\t"template":\n\t\t\t\t\t[\n\t\t\t\t\tMultiContentEntryText(pos=(%(m)d, %(m)d), size=(%(tw)d, %(thh)d), font=0, backcolor=0x%(tile)08X),\n\t\t\t\t\tMultiContentEntryPixmapAlphaBlend(pos=(%(ix)d, %(iy)d), size=(%(iw)d, %(ih)d), png=3, flags=BT_SCALE),\n\t\t\t\t\tMultiContentEntryText(pos=(%(tx)d, %(ty)d), size=(%(tww)d, %(th)d), font=0, flags=RT_HALIGN_CENTER | RT_VALIGN_CENTER | RT_WRAP, text=1)\n\t\t\t\t\t],\n\t\t\t\t"fonts": [parseFont("Semi;%(fs)d")],\n\t\t\t\t"itemWidth": %(cw)d,\n\t\t\t\t"itemHeight": %(ch)d%(orient)s\n\t\t\t\t}\n\t\t\t'
    vals = dict(m=m, tw=cw - 2 * m, thh=ch - 2 * m, tile=tile, ix=ix, iy=iy, iw=iw, ih=ih, tx=m + 8, ty=ty, tww=cw - 2 * m - 16, th=th, fs=fsize, cw=cw, ch=ch)
    common = '\t\t<eLabel position="0,0" size="1920,4" backgroundColor="crimson" />\n\t\t<widget source="Title" render="Label" position="60,22" size="1800,56" font="Title;42" foregroundColor="ivory" backgroundColor="panel" transparent="1" />\n\t\t<widget name="description" position="60,%(dy)d" size="1800,40" font="Regular;26" foregroundColor="ivorydim" backgroundColor="panel" valign="center" transparent="1" />\n' % dict(dy=110 + gh + 14)
    out = '\t<screen name="PluginBrowserGrid" title="Plugin Browser" position="0,0" size="1920,1080" backgroundColor="panel" flags="wfNoBorder">\n%(common)s\t\t<widget source="pluginGrid" render="Listbox" position="60,110" size="%(gw)d,%(gh)d" conditional="pluginGrid" listOrientation="grid" scrollbarMode="showOnDemand" backgroundColor="panel" foregroundColor="ivory" backgroundColorSelected="selbg" foregroundColorSelected="selfg" transparent="1">\n\t\t\t<convert type="TemplatedMultiContent">%(tpl)s</convert>\n\t\t</widget>\n\t\t<widget name="quickselect" position="60,110" size="%(gw)d,%(gh)d" font="Title;120" foregroundColor="gold" halign="center" valign="center" transparent="1" zPosition="5" />\n\t\t<widget source="key_red" render="Label" position="88,%(ky)d" size="240,40" font="Regular;24" foregroundColor="ivory" backgroundColor="panel" valign="center" transparent="1" />\n\t\t<widget source="key_green" render="Label" position="388,%(ky)d" size="240,40" font="Regular;24" foregroundColor="ivory" backgroundColor="panel" valign="center" transparent="1" />\n\t\t<widget source="key_yellow" render="Label" position="688,%(ky)d" size="240,40" font="Regular;24" foregroundColor="ivory" backgroundColor="panel" valign="center" conditional="key_yellow" transparent="1" />\n\t\t<widget source="key_blue" render="Label" position="988,%(ky)d" size="240,40" font="Regular;24" foregroundColor="ivory" backgroundColor="panel" valign="center" conditional="key_blue" transparent="1" />\n\t\t<eLabel position="60,%(kd)d" size="18,18" backgroundColor="keyred" />\n\t\t<eLabel position="360,%(kd)d" size="18,18" backgroundColor="keygreen" />\n\t\t<eLabel position="660,%(kd)d" size="18,18" backgroundColor="keyyellow" />\n\t\t<eLabel position="960,%(kd)d" size="18,18" backgroundColor="keyblue" />\n\t\t<widget source="key_menu" render="Label" position="1640,%(ky)d" size="100,40" font="Regular;22" foregroundColor="ivorydim" backgroundColor="panel" halign="center" valign="center" conditional="key_menu" transparent="1" />\n\t\t<widget source="key_help" render="Label" position="1760,%(ky)d" size="100,40" font="Regular;22" foregroundColor="ivorydim" backgroundColor="panel" halign="center" valign="center" conditional="key_help" transparent="1" />\n\t</screen>\n' % dict(common=common, gw=cols * cw, gh=gh, sh=1080, ky=1010, kd=1021, tpl=template % dict(vals, orient=''))
    if kind == 'vix':
        out += '\t<screen name="PluginBrowser" title="Plugin Browser" position="0,0" size="1920,1080" backgroundColor="panel" flags="wfNoBorder">\n%(common)s\t\t<widget source="list" render="Listbox" position="60,110" size="%(gw)d,%(gh)d" scrollbarMode="showOnDemand" backgroundColor="panel" foregroundColor="ivory" backgroundColorSelected="selbg" foregroundColorSelected="selfg" transparent="1">\n\t\t\t<convert type="TemplatedMultiContent">%(tpl)s</convert>\n\t\t</widget>\n\t\t<widget name="key_red" position="88,%(ky)d" size="300,40" font="Regular;24" foregroundColor="ivory" backgroundColor="panel" valign="center" transparent="1" />\n\t\t<widget name="key_green" position="448,%(ky)d" size="300,40" font="Regular;24" foregroundColor="ivory" backgroundColor="panel" valign="center" transparent="1" />\n\t\t<widget name="key_yellow" position="808,%(ky)d" size="360,40" font="Regular;24" foregroundColor="ivory" backgroundColor="panel" valign="center" transparent="1" />\n\t\t<eLabel position="60,%(kd)d" size="18,18" backgroundColor="keyred" />\n\t\t<eLabel position="420,%(kd)d" size="18,18" backgroundColor="keygreen" />\n\t\t<eLabel position="780,%(kd)d" size="18,18" backgroundColor="keyyellow" />\n\t</screen>\n' % dict(common=common.replace('<widget name="description"', '<widget source="description"').replace('font="Regular;26" foregroundColor="ivorydim"', 'render="Label" font="Regular;26" foregroundColor="ivorydim"'), gw=cols * cw, gh=gh, sh=1080, ky=1010, kd=1021, tpl=template % dict(vals, orient=',\n\t\t\t\t"orientation": "orGrid"'))
    return out

def _plugins_block_classic(level):
    layout = settings().get('pl_layout', 'grid')
    kind = plugin_browser_kind()
    grid = _grid_screens_classic(level, kind if layout == 'grid' else '') if kind else ''
    f = _factor(PL_FONT, level)
    f0, f1, rowh = (int(round(30 * f)), int(round(24 * f)), int(round(75 * f)))
    iw, ih = (int(round(150 * f)), int(round(60 * f)))
    ix, iy = (15, (rowh - ih) // 2)
    nx, ny, nh = (ix + iw + 20, int(round(6 * f)), int(round(38 * f)))
    dy, dh = (ny + nh, int(round(30 * f)))
    listh = 820 // rowh * rowh
    return ('\t<!-- PLUGINS START (%(level)s) -->\n\t<parameters>\n\t\t<!-- lists of the image (choice boxes, multiboot, file and selection lists): text boxes sized to the fonts above -->\n\t\t<parameter name="AllowUserDatesAndTimes" value="1,1" />\n\t\t<parameter name="ChoicelistDash" value="0,4,1100,46" />\n\t\t<parameter name="ChoicelistName" value="62,4,1030,46" />\n\t\t<parameter name="ChoicelistNameSingle" value="12,4,1080,46" />\n\t\t<parameter name="ChoicelistIcon" value="10,8,42,34" />\n\t\t<parameter name="SelectionListDescr" value="62,4,1500,46" />\n\t\t<parameter name="SelectionListLock" value="12,10,30,30" />\n\t\t<parameter name="SelectionListLockOff" value="12,10,30,30" />\n\t\t<parameter name="FileListName" value="52,4,1500,46" />\n\t\t<parameter name="FileListIcon" value="12,12,26,26" />\n\t\t<parameter name="FileListMultiName" value="92,4,1460,46" />\n\t\t<parameter name="FileListMultiIcon" value="52,12,26,26" />\n\t\t<parameter name="FileListMultiLock" value="12,10,30,30" />\n\t\t<parameter name="ServiceInfo" value="0,4,450,46" />\n\t\t<parameter name="ServiceInfoLeft" value="0,4,450,46" />\n\t\t<parameter name="ServiceInfoRight" value="460,4,1000,46" />\n\t\t<parameter name="PluginBrowserName" value="%(nx)d,%(ny)d,%(nh)d" />\n\t\t<parameter name="PluginBrowserDescr" value="%(nx)d,%(dy)d,%(dh)d" />\n\t\t<parameter name="PluginBrowserIcon" value="%(ix)d,%(iy)d,%(iw)d,%(ih)d" />\n\t</parameters>\n\t<screen name="PluginBrowserList" title="Plugin Browser" position="0,0" size="1920,1080" backgroundColor="panel" flags="wfNoBorder">\n\t\t<eLabel position="0,0" size="1920,4" backgroundColor="crimson" />\n\t\t<widget source="Title" render="Label" position="60,22" size="1800,56" font="Title;42" foregroundColor="ivory" backgroundColor="panel" transparent="1" />\n\t\t<widget source="pluginList" render="Listbox" position="60,104" size="1800,%(listh)d" conditional="pluginList" listOrientation="vertical" scrollbarMode="showOnDemand" backgroundColor="panel" foregroundColor="ivory" backgroundColorSelected="selbg" foregroundColorSelected="selfg" transparent="1">\n\t\t\t<convert type="TemplatedMultiContent">\n\t\t\t\t{\n\t\t\t\t"template":\n\t\t\t\t\t[\n\t\t\t\t\tMultiContentEntryPixmapAlphaBlend(pos=(%(ix)d, %(iy)d), size=(%(iw)d, %(ih)d), png=3, flags=BT_SCALE),\n\t\t\t\t\tMultiContentEntryText(pos=(%(nx)d, %(ny)d), size=(%(tw)d, %(nh)d), font=0, flags=RT_HALIGN_LEFT | RT_VALIGN_CENTER, text=1),\n\t\t\t\t\tMultiContentEntryText(pos=(%(nx)d, %(dy)d), size=(%(tw)d, %(dh)d), font=1, flags=RT_HALIGN_LEFT | RT_VALIGN_CENTER, text=2)\n\t\t\t\t\t],\n\t\t\t\t"fonts": [parseFont("Semi;%(f0)d"), parseFont("Regular;%(f1)d")],\n\t\t\t\t"itemHeight": %(rowh)d\n\t\t\t\t}\n\t\t\t</convert>\n\t\t</widget>\n\t\t<widget name="quickselect" position="60,104" size="1800,%(listh)d" font="Title;120" foregroundColor="gold" halign="center" valign="center" transparent="1" zPosition="5" />\n\t\t<widget name="description" position="60,950" size="1800,40" font="Regular;26" foregroundColor="ivorydim" backgroundColor="panel" valign="center" transparent="1" />\n\t\t<eLabel position="60,1021" size="18,18" backgroundColor="keyred" />\n\t\t<widget source="key_red" render="Label" position="88,1010" size="260,40" font="Regular;24" foregroundColor="ivory" backgroundColor="panel" valign="center" transparent="1" />\n\t\t<eLabel position="360,1021" size="18,18" backgroundColor="keygreen" />\n\t\t<widget source="key_green" render="Label" position="388,1010" size="260,40" font="Regular;24" foregroundColor="ivory" backgroundColor="panel" valign="center" transparent="1" />\n\t\t<eLabel position="660,1021" size="18,18" backgroundColor="keyyellow" />\n\t\t<widget source="key_yellow" render="Label" position="688,1010" size="260,40" font="Regular;24" foregroundColor="ivory" backgroundColor="panel" valign="center" conditional="key_yellow" transparent="1" />\n\t\t<eLabel position="960,1021" size="18,18" backgroundColor="keyblue" />\n\t\t<widget source="key_blue" render="Label" position="988,1010" size="260,40" font="Regular;24" foregroundColor="ivory" backgroundColor="panel" valign="center" conditional="key_blue" transparent="1" />\n\t\t<widget source="key_menu" render="Label" position="1640,1010" size="100,40" font="Regular;22" foregroundColor="ivorydim" backgroundColor="panel" halign="center" valign="center" conditional="key_menu" transparent="1" />\n\t\t<widget source="key_help" render="Label" position="1760,1010" size="100,40" font="Regular;22" foregroundColor="ivorydim" backgroundColor="panel" halign="center" valign="center" conditional="key_help" transparent="1" />\n\t</screen>\n%(grid)s\t<!-- PLUGINS END -->\n' % dict(grid=grid, level=level, nx=nx, ny=ny, nh=nh, dy=dy, dh=dh, ix=ix, iy=iy, iw=iw, ih=ih, tw=1800 - nx - 30, f0=f0, f1=f1, rowh=rowh, listh=listh), f0, f1, rowh)

_PL_END = '\t<!-- PLUGINS END -->\n'

def _pl_keys(vix, ky=1010, kd=1021):
    # colour keys exactly as the image's screen names them (OpenViX: Button widgets, others: StaticText sources)
    if vix:
        return ('\t\t<widget name="key_red" position="88,%(ky)d" size="300,40" font="Regular;24" foregroundColor="ivory" backgroundColor="panel" valign="center" transparent="1" />\n'
            '\t\t<widget name="key_green" position="448,%(ky)d" size="300,40" font="Regular;24" foregroundColor="ivory" backgroundColor="panel" valign="center" transparent="1" />\n'
            '\t\t<widget name="key_yellow" position="808,%(ky)d" size="360,40" font="Regular;24" foregroundColor="ivory" backgroundColor="panel" valign="center" transparent="1" />\n'
            '\t\t<eLabel position="60,%(kd)d" size="18,18" backgroundColor="keyred" />\n\t\t<eLabel position="420,%(kd)d" size="18,18" backgroundColor="keygreen" />\n'
            '\t\t<eLabel position="780,%(kd)d" size="18,18" backgroundColor="keyyellow" />\n') % dict(ky=ky, kd=kd)
    return ('\t\t<eLabel position="60,%(kd)d" size="18,18" backgroundColor="keyred" />\n'
        '\t\t<widget source="key_red" render="Label" position="88,%(ky)d" size="260,40" font="Regular;24" foregroundColor="ivory" backgroundColor="panel" valign="center" transparent="1" />\n'
        '\t\t<eLabel position="360,%(kd)d" size="18,18" backgroundColor="keygreen" />\n'
        '\t\t<widget source="key_green" render="Label" position="388,%(ky)d" size="260,40" font="Regular;24" foregroundColor="ivory" backgroundColor="panel" valign="center" transparent="1" />\n'
        '\t\t<eLabel position="660,%(kd)d" size="18,18" backgroundColor="keyyellow" />\n'
        '\t\t<widget source="key_yellow" render="Label" position="688,%(ky)d" size="260,40" font="Regular;24" foregroundColor="ivory" backgroundColor="panel" valign="center" conditional="key_yellow" transparent="1" />\n'
        '\t\t<eLabel position="960,%(kd)d" size="18,18" backgroundColor="keyblue" />\n'
        '\t\t<widget source="key_blue" render="Label" position="988,%(ky)d" size="260,40" font="Regular;24" foregroundColor="ivory" backgroundColor="panel" valign="center" conditional="key_blue" transparent="1" />\n'
        '\t\t<widget source="key_menu" render="Label" position="1640,%(ky)d" size="100,40" font="Regular;22" foregroundColor="ivorydim" backgroundColor="panel" halign="center" valign="center" conditional="key_menu" transparent="1" />\n'
        '\t\t<widget source="key_help" render="Label" position="1760,%(ky)d" size="100,40" font="Regular;22" foregroundColor="ivorydim" backgroundColor="panel" halign="center" valign="center" conditional="key_help" transparent="1" />\n') % dict(ky=ky, kd=kd)

_PL_PLAIN = ' backgroundColor="panel" foregroundColor="ivory" backgroundColorSelected="selbg" foregroundColorSelected="selfg"'

def _pl_look(style, w, h, m):
    # list widget colours and pictures for a design; classic (or no python3-pillow) keeps the plain colours
    if style == 'classic':
        return _PL_PLAIN, True
    bg = pl_cell_file(style, 'bg', w, h, m)
    sel = pl_cell_file(style, 'sel', w, h, m)
    if not (bg and sel):
        return _PL_PLAIN, True
    return ' backgroundPixmap="%s" selectionPixmap="%s" foregroundColor="ivory" foregroundColorSelected="white"' % (bg, sel), False

def _pl_head(style, name):
    top = '\t\t<eLabel position="0,0" size="1920,4" backgroundColor="crimson" />\n' if style == 'classic' else ''
    return ('\t<screen name="%s" title="Plugin Browser" position="0,0" size="1920,1080" backgroundColor="panel" flags="wfNoBorder">\n%s'
        '\t\t<widget source="Title" render="Label" position="60,22" size="1480,60" font="Title;42" foregroundColor="ivory" backgroundColor="panel" valign="center" noWrap="1" transparent="1" />\n'
        '\t\t<widget source="global.CurrentTime" render="Label" position="1600,22" size="260,60" font="Title;42" halign="right" valign="center" foregroundColor="ivory" backgroundColor="panel" transparent="1">\n'
        '\t\t\t<convert type="ClockToText">Format:%%H:%%M</convert>\n\t\t</widget>\n') % (name, top)

def _pl_desc(vix, x, y, w, h=40, font='Regular;26'):
    if vix:
        return '\t\t<widget source="description" render="Label" position="%d,%d" size="%d,%d" font="%s" foregroundColor="ivorydim" backgroundColor="panel" valign="top" transparent="1" />\n' % (x, y, w, h, font)
    return '\t\t<widget name="description" position="%d,%d" size="%d,%d" font="%s" foregroundColor="ivorydim" backgroundColor="panel" valign="top" transparent="1" />\n' % (x, y, w, h, font)

def _pl_tv(style, x, y, w, h):
    # the live TV picture in a frame of the design
    pad = 12
    fr = pl_cell_file(style, 'tv', w + 2 * pad, h + 2 * pad, 8) if style != 'classic' else None
    if fr:
        frame = '\t\t<ePixmap pixmap="%s" position="%d,%d" size="%d,%d" alphatest="blend" zPosition="1" />\n' % (fr, x - pad, y - pad, w + 2 * pad, h + 2 * pad)
    else:
        frame = '\t\t<eLabel position="%d,%d" size="%d,%d" backgroundColor="line" zPosition="1" />\n' % (x - 3, y - 3, w + 6, h + 6)
    return frame + '\t\t<widget source="session.VideoPicture" render="Pig" position="%d,%d" size="%d,%d" backgroundColor="transparent" zPosition="2" />\n' % (x, y, w, h)

# where everything sits for each layout: the list area, the size each item aims for, the TV picture and the description
_PL_GEO = {
    'grid': dict(area=(60, 112, 1800, 846), aim=(300, 212), item='tile', tv=None, desc=(60, 966, 1800, 40, 'Regular;26')),
    'cards': dict(area=(60, 112, 1800, 846), aim=(250, 270), item='card', tv=None, desc=(60, 966, 1800, 40, 'Regular;26')),
    'side': dict(area=(740, 112, 1120, 870), aim=(276, 214), item='tile', tv=(60, 128, 640, 360), desc=(60, 520, 640, 440, 'Regular;28')),
    'strip': dict(area=(60, 742, 1800, 250), aim=(270, 250), item='tile', rows=1, tv=(60, 124, 1040, 585), desc=(1140, 136, 720, 560, 'Regular;30')),
}

def _pl_items(item, cw, ch, f, m, plain):
    ink = _theme_rgb('ink', '#060304')
    tile = 0 | min(255, ink[0] + 30) << 16 | min(255, ink[1] + 28) << 8 | min(255, ink[2] + 30)
    back = 'MultiContentEntryText(pos=(%d, %d), size=(%d, %d), font=0, backcolor=0x%08X),\n\t\t\t\t\t' % (m, m, cw - 2 * m, ch - 2 * m, tile) if plain else ''
    pic = 'MultiContentEntryPixmapAlphaBlend(pos=(%d, %d), size=(%d, %d), png=3, flags=BT_SCALE | BT_KEEP_ASPECT_RATIO | BT_HALIGN_CENTER | BT_VALIGN_CENTER),\n\t\t\t\t\t'
    if item == 'card':
        f0, f1 = int(round(24 * f)), int(round(19 * f))
        pad = int(round(18 * f))
        iw = cw - 2 * m - 28
        ih = int(round(iw / 2.5))
        ix, iy = (cw - iw) // 2, m + pad
        ny = iy + ih + int(round(12 * f))
        nh = int(round(f0 * 2.5))
        dy = ny + nh + int(round(2 * f))
        dh = max(f1 + 4, ch - dy - m - 16)
        tx, tw = m + 12, cw - 2 * m - 24
        items = (pic + 'MultiContentEntryText(pos=(%d, %d), size=(%d, %d), font=0, flags=RT_HALIGN_CENTER | RT_VALIGN_CENTER | RT_WRAP, text=1),\n\t\t\t\t\t'
            'MultiContentEntryText(pos=(%d, %d), size=(%d, %d), font=1, flags=RT_HALIGN_CENTER | RT_VALIGN_TOP | RT_WRAP, text=2, color=0x00B9B3AB, color_sel=0x00FFFFFF)') % (ix, iy, iw, ih, tx, ny, tw, nh, tx, dy, tw, dh)
        return back + items, '[parseFont("Semi;%d"), parseFont("Regular;%d")]' % (f0, f1)
    fs = int(round(25 * f))
    nh = int(round(fs * 2.6))
    gap = int(round(10 * f))
    iw = cw - 2 * m - 40
    ih = int(round(iw / 2.5))
    room = ch - 2 * m - 16 - nh - gap - 12  # 16: the line along the bottom of the selected tile
    if ih > room:
        ih = max(20, room)
        iw = int(ih * 2.5)
    iy = m + max(8, (ch - 2 * m - 16 - (ih + gap + nh)) // 2)
    ix = (cw - iw) // 2
    ny = iy + ih + gap
    items = (pic + 'MultiContentEntryText(pos=(%d, %d), size=(%d, %d), font=0, flags=RT_HALIGN_CENTER | RT_VALIGN_CENTER | RT_WRAP, text=1)') % (ix, iy, iw, ih, m + 10, ny, cw - 2 * m - 20, nh)
    return back + items, '[parseFont("Semi;%d")]' % fs

def _pl_tpl(items, fonts, h, w=None, grid=False):
    extra = ',\n\t\t\t\t"itemWidth": %d' % w if w else ''
    orient = ',\n\t\t\t\t"orientation": "orGrid"' if grid else ''
    return '\n\t\t\t\t{\n\t\t\t\t"template":\n\t\t\t\t\t[\n\t\t\t\t\t%s\n\t\t\t\t\t],\n\t\t\t\t"fonts": %s%s,\n\t\t\t\t"itemHeight": %d%s\n\t\t\t\t}\n\t\t\t' % (items, fonts, extra, h, orient)

def _pl_cells(layout, level):
    # columns and rows that fill the whole area: the items grow a little so no empty band is left
    f = _factor(PL_FONT, level)
    g = _PL_GEO[layout]
    ax, ay, aw, ah = g['area']
    tw, th = int(round(g['aim'][0] * f)), int(round(g['aim'][1] * f))
    if g.get('rows') == 1:
        th = ah
    cols = max(1, aw // tw)
    rows = 1 if g.get('rows') == 1 else max(1, ah // th)
    cw, ch = aw // cols, ah // rows
    return f, g, cols, rows, cw, ch

def _pl_grid_screens(level, kind, layout, style):
    f, g, cols, rows, cw, ch = _pl_cells(layout, level)
    ax, ay, aw, ah = g['area']
    m = 8
    gw, gh = cols * cw, rows * ch
    x, y = ax + (aw - gw) // 2, ay
    look, plain = _pl_look(style, cw, ch, m)
    items, fonts = _pl_items(g['item'], cw, ch, f, m, plain)
    extra = _pl_tv(style, *g['tv']) if g['tv'] else ''
    dx, dy, dw, dh, dfont = g['desc']
    out = _pl_head(style, 'PluginBrowserGrid') + extra + _pl_desc(False, dx, dy, dw, dh, dfont)
    out += ('\t\t<widget source="pluginGrid" render="Listbox" position="%d,%d" size="%d,%d" conditional="pluginGrid" listOrientation="grid" scrollbarMode="showNever"%s transparent="1" zPosition="3">\n'
        '\t\t\t<convert type="TemplatedMultiContent">%s</convert>\n\t\t</widget>\n'
        '\t\t<widget name="quickselect" position="%d,%d" size="%d,%d" font="Title;120" foregroundColor="gold" halign="center" valign="center" transparent="1" zPosition="5" />\n') % (
        x, y, gw, gh, look, _pl_tpl(items, fonts, ch, cw), x, y, gw, gh)
    out += _pl_keys(False) + '\t</screen>\n'
    if kind == 'vix':
        out += _pl_head(style, 'PluginBrowser') + extra + _pl_desc(True, dx, dy, dw, dh, dfont)
        out += ('\t\t<widget source="list" render="Listbox" position="%d,%d" size="%d,%d" scrollbarMode="showNever"%s transparent="1" zPosition="3">\n'
            '\t\t\t<convert type="TemplatedMultiContent">%s</convert>\n\t\t</widget>\n') % (x, y, gw, gh, look, _pl_tpl(items, fonts, ch, cw, True))
        out += _pl_keys(True) + '\t</screen>\n'
    return out

def _pl_list_screens(level, kind, style):
    # the list: plugins on the left, the TV picture and the description on the right in the designed looks
    f = _factor(PL_FONT, level)
    f0, f1 = int(round(30 * f)), int(round(24 * f))
    rowh = max(int(round(75 * f)), int(round(80 * f)))
    m = 4 if style == 'classic' else 6
    iw, ih = int(round(150 * f)), int(round(60 * f))
    ix, iy = m + 16, (rowh - ih) // 2
    nx, ny, nh = ix + iw + 22, int(round(8 * f)), int(round(38 * f))
    dy, dh = ny + nh, int(round(30 * f))
    designed = style != 'classic'
    lw = 1110 if designed else 1800
    listh = 846 // rowh * rowh
    look, plain = _pl_look(style, lw, rowh, m)
    items = ('MultiContentEntryPixmapAlphaBlend(pos=(%d, %d), size=(%d, %d), png=3, flags=BT_SCALE | BT_KEEP_ASPECT_RATIO | BT_HALIGN_CENTER | BT_VALIGN_CENTER),\n\t\t\t\t\t'
        'MultiContentEntryText(pos=(%d, %d), size=(%d, %d), font=0, flags=RT_HALIGN_LEFT | RT_VALIGN_CENTER, text=1),\n\t\t\t\t\t'
        'MultiContentEntryText(pos=(%d, %d), size=(%d, %d), font=1, flags=RT_HALIGN_LEFT | RT_VALIGN_CENTER, text=2, color=0x00B9B3AB, color_sel=0x00FFFFFF)') % (ix, iy, iw, ih, nx, ny, lw - nx - 30, nh, nx, dy, lw - nx - 30, dh)
    tpl = _pl_tpl(items, '[parseFont("Semi;%d"), parseFont("Regular;%d")]' % (f0, f1), rowh)
    side = _pl_tv(style, 1210, 128, 650, 366) if designed else ''
    names = [('PluginBrowser', True)] if kind == 'vix' else [('PluginBrowserList', False)]
    out = ''
    for name, vix in names:
        src = 'source="list"' if vix else 'source="pluginList" conditional="pluginList"'
        out += _pl_head(style, name)
        out += ('\t\t<widget %s render="Listbox" position="60,112" size="%d,%d" listOrientation="vertical" scrollbarMode="showOnDemand"%s transparent="1" zPosition="3">\n'
            '\t\t\t<convert type="TemplatedMultiContent">%s</convert>\n\t\t</widget>\n') % (src, lw, listh, look, tpl)
        if not vix:
            out += '\t\t<widget name="quickselect" position="60,112" size="%d,%d" font="Title;120" foregroundColor="gold" halign="center" valign="center" transparent="1" zPosition="5" />\n' % (lw, listh)
        out += side
        out += _pl_desc(vix, 1210, 530, 650, 430, 'Regular;28') if designed else _pl_desc(vix, 60, 966, 1800)
        out += _pl_keys(vix) + '\t</screen>\n'
    return out

def plugins_block(level):
    block, f0, f1, rowh = _plugins_block_classic(level)
    style = pl_style()
    layout = pl_layout()
    kind = plugin_browser_kind()
    if style == 'classic' and layout in ('grid', 'list'):
        if layout == 'list' and kind == 'vix':
            # OpenViX opens "PluginBrowser" in list mode too: without it the image's own plain screen showed
            block = block.replace(_PL_END, _pl_list_screens(level, kind, 'classic') + _PL_END, 1)
        return (block, f0, f1, rowh)
    m = re.search('\t<parameters>.*?</parameters>\n', block, re.S)
    params = m.group(0) if m else ''
    if layout == 'list':
        screens = _pl_list_screens(level, kind, style)
    else:
        screens = _pl_grid_screens(level, kind, layout, style) if kind else ''
        if kind != 'vix':
            screens += _pl_list_screens(level, '', style)  # the other images keep a list screen beside the grid, as before
    return ('\t<!-- PLUGINS START (%s) -->\n%s%s%s' % (level, params, screens, _PL_END), f0, f1, rowh)

def apply_plugin_fonts(base=SKIN_DIR):
    level = tune_value('pl_font', PL_FONT)
    block, f0, f1, rowh = plugins_block(level)
    bg = menu_bg_name(_choice('menu_bg', MENU_BG, MENU_BG_DEFAULT))
    style = pl_style()
    plbg = pl_background(style, base) if style != 'classic' else ''
    if plbg:  # a plugin list design: its own picture behind the plugin screens
        block = re.sub('(<screen name="PluginBrowser\\w*"[^>]*>)', lambda m: m.group(1) + '\n\t\t<ePixmap pixmap="%s" position="0,0" size="1920,1080" zPosition="-3" />' % plbg, block)
    elif bg != 'off':
        block = re.sub('(<screen name="PluginBrowser\\w*"[^>]*>)', lambda m: m.group(1) + '\n\t\t<ePixmap pixmap="%s" position="0,0" size="1920,1080" zPosition="-3" />' % menu_bg_pic(bg), block)
    skin = os.path.join(base, 'skin.xml')
    with open(skin) as f:
        xml = f.read()
    new = re.sub('<alias name="PluginBrowser0"[^>]*/>', '<alias name="PluginBrowser0" font="Semi" size="%d" height="%d" />' % (f0, rowh), xml)
    new = re.sub('<alias name="PluginBrowser1"[^>]*/>', '<alias name="PluginBrowser1" font="Regular" size="%d" />' % f1, new)
    pat = '[ \\t]*<!-- PLUGINS START.*?<!-- PLUGINS END -->\\n?'
    if re.search(pat, new, re.S):
        new = re.sub(pat, lambda m: block, new, count=1, flags=re.S)
    else:
        new = new.replace('\t<!-- IB START', block + '\n\t<!-- IB START', 1)
    if new != xml:
        tmp = skin + '.tmp'
        with open(tmp, 'w') as f:
            f.write(_compat(new, base))
        os.rename(tmp, skin)
    return True

def apply_tuning(base=SKIN_DIR):
    apply_style('channels', current_style('channels', base), base)
    apply_style('menu', current_style('menu', base), base)
    apply_style('sib', current_style('sib', base), base)
    apply_infobar(current_style('infobar', base), base)
    apply_plugin_fonts(base)
    apply_labels(base)
    return True

def apply_labels(base=SKIN_DIR):
    try:
        from Components import MohammedLabels
        skin = os.path.join(base, 'skin.xml')
        with open(skin) as f:
            xml = f.read()
        new = MohammedLabels.translate_static(xml)
        if new != xml:
            tmp = skin + '.tmp'
            with open(tmp, 'w') as f:
                f.write(_compat(new, base))
            os.rename(tmp, skin)
    except Exception as e:
        print('[MohammedSkin] labels: %s' % e)
AR_TEXT_FONTS = (('tajawal', 'Tajawal', 'fonts/ar-text.ttf', 'fonts/ar-text-bold.ttf'), ('cairo', 'Cairo', 'fonts/arabic/cairo-regular.ttf', 'fonts/arabic/cairo-bold.ttf'), ('almarai', 'Almarai', 'fonts/arabic/almarai-regular.ttf', 'fonts/arabic/almarai-bold.ttf'), ('notokufi', 'Noto Kufi', 'fonts/arabic/notokufi-regular.ttf', 'fonts/arabic/notokufi-bold.ttf'), ('plex', 'IBM Plex Arabic', 'fonts/arabic/plex-regular.ttf', 'fonts/arabic/plex-bold.ttf'), ('amiri', 'Amiri (classic naskh)', 'fonts/arabic/amiri-regular.ttf', 'fonts/arabic/amiri-bold.ttf'), ('dejavu', 'DejaVu (widest glyph cover)', 'fonts/moh-arabic.ttf', 'fonts/moh-arabic.ttf'))
AR_TITLE_FONTS = (('lalezar', 'Lalezar', 'fonts/ar-title.ttf'), ('cairo', 'Cairo Black', 'fonts/arabic/cairo-black.ttf'), ('changa', 'Changa', 'fonts/arabic/changa-bold.ttf'), ('elmessiri', 'El Messiri', 'fonts/arabic/elmessiri-bold.ttf'), ('ruqaa', 'Aref Ruqaa', 'fonts/arabic/arefruqaa-bold.ttf'), ('rakkas', 'Rakkas', 'fonts/arabic/rakkas.ttf'))

def font_value(key, table, default):
    v = settings().get(key, default)
    return v if v in [t[0] for t in table] else default

def apply_arabic_fonts(base=SKIN_DIR):
    text = font_value('ar_text_font', AR_TEXT_FONTS, 'tajawal')
    title = font_value('ar_title_font', AR_TITLE_FONTS, 'lalezar')
    t = [f for f in AR_TEXT_FONTS if f[0] == text][0]
    ti = [f for f in AR_TITLE_FONTS if f[0] == title][0]
    files = {'ArText': t[2], 'ArTextBold': t[3], 'ArTitle': ti[2]}
    skin = os.path.join(base, 'skin.xml')
    with open(skin) as f:
        xml = f.read()
    new = xml
    for name, rel in files.items():
        if not os.path.isfile(os.path.join(base, rel)):
            continue
        new = re.sub('(<font name="%s" filename=")[^"]*(")' % name, '\\g<1>%s/%s\\g<2>' % (SKIN_DIR, rel), new)
    if os.path.isfile(os.path.join(base, t[2])):
        new = re.sub('(<font name="Replacement" filename=")[^"]*(")', '\\g<1>%s/%s\\g<2>' % (SKIN_DIR, t[2]), new)
    if new != xml:
        tmp = skin + '.tmp'
        with open(tmp, 'w') as f:
            f.write(_compat(new, base))
        os.rename(tmp, skin)
    return True
WEATHER_TTL = 30 * 60
_weather = {'t': 0, 'data': None, 'busy': False, 'cbs': [], 'loc': None}
WMO = {0: ('clear', 'Clear', u'صافٍ'), 1: ('partly', 'Mostly clear', u'صافٍ غالباً'), 2: ('partly', 'Partly cloudy', u'غائم جزئياً'), 3: ('cloudy', 'Cloudy', u'غائم'), 45: ('fog', 'Fog', u'ضباب'), 48: ('fog', 'Fog', u'ضباب'), 51: ('drizzle', 'Drizzle', u'رذاذ'), 53: ('drizzle', 'Drizzle', u'رذاذ'), 55: ('drizzle', 'Drizzle', u'رذاذ'), 56: ('drizzle', 'Freezing drizzle', u'رذاذ متجمد'), 57: ('drizzle', 'Freezing drizzle', u'رذاذ متجمد'), 61: ('rain', 'Light rain', u'مطر خفيف'), 63: ('rain', 'Rain', u'مطر'), 65: ('rain', 'Heavy rain', u'مطر غزير'), 66: ('rain', 'Freezing rain', u'مطر متجمد'), 67: ('rain', 'Freezing rain', u'مطر متجمد'), 71: ('snow', 'Light snow', u'ثلج خفيف'), 73: ('snow', 'Snow', u'ثلج'), 75: ('snow', 'Heavy snow', u'ثلج كثيف'), 77: ('snow', 'Snow grains', u'حبيبات ثلج'), 80: ('rain', 'Showers', u'زخات مطر'), 81: ('rain', 'Showers', u'زخات مطر'), 82: ('rain', 'Heavy showers', u'زخات غزيرة'), 85: ('snow', 'Snow showers', u'زخات ثلج'), 86: ('snow', 'Snow showers', u'زخات ثلج'), 95: ('storm', 'Thunderstorm', u'عاصفة رعدية'), 96: ('storm', 'Thunderstorm', u'عاصفة رعدية'), 99: ('storm', 'Thunderstorm', u'عاصفة رعدية')}
WEATHER_LANGS = (('ar', u'العربية'), ('en', 'English'), ('zh', u'简体中文'), ('uk', u'Українська'), ('ru', u'Русский'), ('de', 'Deutsch'), ('fr', u'Français'), ('es', u'Español'), ('it', 'Italiano'), ('pt', u'Português'), ('nl', 'Nederlands'), ('pl', 'Polski'), ('tr', u'Türkçe'), ('fa', u'فارسی'), ('ja', u'日本語'), ('el', u'Ελληνικά'), ('hr', 'Hrvatski'))
WX_WORDS = {'hr': {'Clear': u'Vedro', 'Mostly clear': u'Pretežno vedro', 'Partly cloudy': u'Djelomice oblačno', 'Cloudy': u'Oblačno', 'Fog': u'Magla', 'Drizzle': u'Rominjanje', 'Freezing drizzle': u'Ledeno rominjanje', 'Light rain': u'Slaba kiša', 'Rain': u'Kiša', 'Heavy rain': u'Jaka kiša', 'Freezing rain': u'Ledena kiša', 'Light snow': u'Slab snijeg', 'Snow': u'Snijeg', 'Heavy snow': u'Jak snijeg', 'Snow grains': u'Snježna zrnca', 'Showers': u'Pljuskovi', 'Heavy showers': u'Jaki pljuskovi', 'Snow showers': u'Snježni pljuskovi', 'Thunderstorm': u'Grmljavina', 'Humidity': u'Vlažnost'}, 'el': {'Clear': u'Αίθριος', 'Mostly clear': u'Κυρίως αίθριος', 'Partly cloudy': u'Λίγες νεφώσεις', 'Cloudy': u'Συννεφιά', 'Fog': u'Ομίχλη', 'Drizzle': u'Ψιχάλες', 'Freezing drizzle': u'Παγωμένες ψιχάλες', 'Light rain': u'Ασθενής βροχή', 'Rain': u'Βροχή', 'Heavy rain': u'Ισχυρή βροχή', 'Freezing rain': u'Παγωμένη βροχή', 'Light snow': u'Ασθενής χιονόπτωση', 'Snow': u'Χιόνι', 'Heavy snow': u'Ισχυρή χιονόπτωση', 'Snow grains': u'Κόκκοι χιονιού', 'Showers': u'Βροχοπτώσεις', 'Heavy showers': u'Ισχυρές βροχοπτώσεις', 'Snow showers': u'Χιονοπτώσεις', 'Thunderstorm': u'Καταιγίδα', 'Humidity': u'Υγρασία'}, 'zh': {'Clear': u'晴', 'Mostly clear': u'大部晴朗', 'Partly cloudy': u'多云', 'Cloudy': u'阴', 'Fog': u'雾', 'Drizzle': u'毛毛雨', 'Freezing drizzle': u'冻毛毛雨', 'Light rain': u'小雨', 'Rain': u'雨', 'Heavy rain': u'大雨', 'Freezing rain': u'冻雨', 'Light snow': u'小雪', 'Snow': u'雪', 'Heavy snow': u'大雪', 'Snow grains': u'米雪', 'Showers': u'阵雨', 'Heavy showers': u'强阵雨', 'Snow showers': u'阵雪', 'Thunderstorm': u'雷暴', 'Humidity': u'湿度'}, 'ja': {'Clear': u'快晴', 'Mostly clear': u'おおむね晴れ', 'Partly cloudy': u'晴れ時々曇り', 'Cloudy': u'曇り', 'Fog': u'霧', 'Drizzle': u'霧雨', 'Freezing drizzle': u'着氷性の霧雨', 'Light rain': u'小雨', 'Rain': u'雨', 'Heavy rain': u'大雨', 'Freezing rain': u'着氷性の雨', 'Light snow': u'小雪', 'Snow': u'雪', 'Heavy snow': u'大雪', 'Snow grains': u'霧雪', 'Showers': u'にわか雨', 'Heavy showers': u'強いにわか雨', 'Snow showers': u'にわか雪', 'Thunderstorm': u'雷雨', 'Humidity': u'湿度'}, 'uk': {'Clear': u'Ясно', 'Mostly clear': u'Переважно ясно', 'Partly cloudy': u'Мінлива хмарність', 'Cloudy': u'Хмарно', 'Fog': u'Туман', 'Drizzle': u'Мряка', 'Freezing drizzle': u'Крижана мряка', 'Light rain': u'Невеликий дощ', 'Rain': u'Дощ', 'Heavy rain': u'Сильний дощ', 'Freezing rain': u'Крижаний дощ', 'Light snow': u'Невеликий сніг', 'Snow': u'Сніг', 'Heavy snow': u'Сильний сніг', 'Snow grains': u'Снігова крупа', 'Showers': u'Злива', 'Heavy showers': u'Сильна злива', 'Snow showers': u'Снігопад', 'Thunderstorm': u'Гроза', 'Humidity': u'Вологість'}, 'ru': {'Clear': u'Ясно', 'Mostly clear': u'Преимущественно ясно', 'Partly cloudy': u'Переменная облачность', 'Cloudy': u'Облачно', 'Fog': u'Туман', 'Drizzle': u'Морось', 'Freezing drizzle': u'Ледяная морось', 'Light rain': u'Небольшой дождь', 'Rain': u'Дождь', 'Heavy rain': u'Сильный дождь', 'Freezing rain': u'Ледяной дождь', 'Light snow': u'Небольшой снег', 'Snow': u'Снег', 'Heavy snow': u'Сильный снег', 'Snow grains': u'Снежная крупа', 'Showers': u'Ливень', 'Heavy showers': u'Сильный ливень', 'Snow showers': u'Снегопад', 'Thunderstorm': u'Гроза', 'Humidity': u'Влажность'}, 'de': {'Clear': u'Klar', 'Mostly clear': u'Überwiegend klar', 'Partly cloudy': u'Teilweise bewölkt', 'Cloudy': u'Bewölkt', 'Fog': u'Nebel', 'Drizzle': u'Nieselregen', 'Freezing drizzle': u'Gefrierender Niesel', 'Light rain': u'Leichter Regen', 'Rain': u'Regen', 'Heavy rain': u'Starker Regen', 'Freezing rain': u'Gefrierender Regen', 'Light snow': u'Leichter Schnee', 'Snow': u'Schnee', 'Heavy snow': u'Starker Schnee', 'Snow grains': u'Schneegriesel', 'Showers': u'Schauer', 'Heavy showers': u'Starke Schauer', 'Snow showers': u'Schneeschauer', 'Thunderstorm': u'Gewitter', 'Humidity': u'Luftfeuchte'}, 'fr': {'Clear': u'Dégagé', 'Mostly clear': u'Plutôt dégagé', 'Partly cloudy': u'Partiellement nuageux', 'Cloudy': u'Nuageux', 'Fog': u'Brouillard', 'Drizzle': u'Bruine', 'Freezing drizzle': u'Bruine verglaçante', 'Light rain': u'Pluie faible', 'Rain': u'Pluie', 'Heavy rain': u'Forte pluie', 'Freezing rain': u'Pluie verglaçante', 'Light snow': u'Neige faible', 'Snow': u'Neige', 'Heavy snow': u'Forte neige', 'Snow grains': u'Neige en grains', 'Showers': u'Averses', 'Heavy showers': u'Fortes averses', 'Snow showers': u'Averses de neige', 'Thunderstorm': u'Orage', 'Humidity': u'Humidité'}, 'es': {'Clear': u'Despejado', 'Mostly clear': u'Mayormente despejado', 'Partly cloudy': u'Parcialmente nublado', 'Cloudy': u'Nublado', 'Fog': u'Niebla', 'Drizzle': u'Llovizna', 'Freezing drizzle': u'Llovizna helada', 'Light rain': u'Lluvia ligera', 'Rain': u'Lluvia', 'Heavy rain': u'Lluvia fuerte', 'Freezing rain': u'Lluvia helada', 'Light snow': u'Nieve ligera', 'Snow': u'Nieve', 'Heavy snow': u'Nieve fuerte', 'Snow grains': u'Granos de nieve', 'Showers': u'Chubascos', 'Heavy showers': u'Chubascos fuertes', 'Snow showers': u'Chubascos de nieve', 'Thunderstorm': u'Tormenta', 'Humidity': u'Humedad'}, 'it': {'Clear': u'Sereno', 'Mostly clear': u'Prevalentemente sereno', 'Partly cloudy': u'Parzialmente nuvoloso', 'Cloudy': u'Nuvoloso', 'Fog': u'Nebbia', 'Drizzle': u'Pioviggine', 'Freezing drizzle': u'Pioviggine gelata', 'Light rain': u'Pioggia debole', 'Rain': u'Pioggia', 'Heavy rain': u'Pioggia forte', 'Freezing rain': u'Pioggia gelata', 'Light snow': u'Neve debole', 'Snow': u'Neve', 'Heavy snow': u'Neve forte', 'Snow grains': u'Neve granulosa', 'Showers': u'Rovesci', 'Heavy showers': u'Forti rovesci', 'Snow showers': u'Rovesci di neve', 'Thunderstorm': u'Temporale', 'Humidity': u'Umidità'}, 'pt': {'Clear': u'Limpo', 'Mostly clear': u'Maioritariamente limpo', 'Partly cloudy': u'Parcialmente nublado', 'Cloudy': u'Nublado', 'Fog': u'Nevoeiro', 'Drizzle': u'Chuvisco', 'Freezing drizzle': u'Chuvisco gelado', 'Light rain': u'Chuva fraca', 'Rain': u'Chuva', 'Heavy rain': u'Chuva forte', 'Freezing rain': u'Chuva gelada', 'Light snow': u'Neve fraca', 'Snow': u'Neve', 'Heavy snow': u'Neve forte', 'Snow grains': u'Grãos de neve', 'Showers': u'Aguaceiros', 'Heavy showers': u'Aguaceiros fortes', 'Snow showers': u'Aguaceiros de neve', 'Thunderstorm': u'Trovoada', 'Humidity': u'Humidade'}, 'nl': {'Clear': u'Helder', 'Mostly clear': u'Overwegend helder', 'Partly cloudy': u'Half bewolkt', 'Cloudy': u'Bewolkt', 'Fog': u'Mist', 'Drizzle': u'Motregen', 'Freezing drizzle': u'IJzel-motregen', 'Light rain': u'Lichte regen', 'Rain': u'Regen', 'Heavy rain': u'Zware regen', 'Freezing rain': u'IJzel', 'Light snow': u'Lichte sneeuw', 'Snow': u'Sneeuw', 'Heavy snow': u'Zware sneeuw', 'Snow grains': u'Motsneeuw', 'Showers': u'Buien', 'Heavy showers': u'Zware buien', 'Snow showers': u'Sneeuwbuien', 'Thunderstorm': u'Onweer', 'Humidity': u'Vochtigheid'}, 'pl': {'Clear': u'Bezchmurnie', 'Mostly clear': u'Przeważnie bezchmurnie', 'Partly cloudy': u'Częściowe zachmurzenie', 'Cloudy': u'Pochmurno', 'Fog': u'Mgła', 'Drizzle': u'Mżawka', 'Freezing drizzle': u'Marznąca mżawka', 'Light rain': u'Słaby deszcz', 'Rain': u'Deszcz', 'Heavy rain': u'Ulewa', 'Freezing rain': u'Marznący deszcz', 'Light snow': u'Słaby śnieg', 'Snow': u'Śnieg', 'Heavy snow': u'Intensywny śnieg', 'Snow grains': u'Śnieg ziarnisty', 'Showers': u'Przelotne opady', 'Heavy showers': u'Silne przelotne opady', 'Snow showers': u'Przelotny śnieg', 'Thunderstorm': u'Burza', 'Humidity': u'Wilgotność'}, 'tr': {'Clear': u'Açık', 'Mostly clear': u'Çoğunlukla açık', 'Partly cloudy': u'Parçalı bulutlu', 'Cloudy': u'Bulutlu', 'Fog': u'Sis', 'Drizzle': u'Çisenti', 'Freezing drizzle': u'Donan çisenti', 'Light rain': u'Hafif yağmur', 'Rain': u'Yağmur', 'Heavy rain': u'Şiddetli yağmur', 'Freezing rain': u'Donan yağmur', 'Light snow': u'Hafif kar', 'Snow': u'Kar', 'Heavy snow': u'Yoğun kar', 'Snow grains': u'Kar taneleri', 'Showers': u'Sağanak', 'Heavy showers': u'Kuvvetli sağanak', 'Snow showers': u'Kar sağanağı', 'Thunderstorm': u'Gök gürültülü fırtına', 'Humidity': u'Nem'}, 'fa': {'Clear': u'صاف', 'Mostly clear': u'عمدتاً صاف', 'Partly cloudy': u'نیمه ابری', 'Cloudy': u'ابری', 'Fog': u'مه', 'Drizzle': u'نم\u200cنم باران', 'Freezing drizzle': u'نم\u200cنم یخ\u200cزده', 'Light rain': u'باران سبک', 'Rain': u'باران', 'Heavy rain': u'باران شدید', 'Freezing rain': u'باران یخ\u200cزده', 'Light snow': u'برف سبک', 'Snow': u'برف', 'Heavy snow': u'برف سنگین', 'Snow grains': u'دانه\u200cهای برف', 'Showers': u'رگبار', 'Heavy showers': u'رگبار شدید', 'Snow showers': u'رگبار برف', 'Thunderstorm': u'رعد و برق', 'Humidity': u'رطوبت'}}
DAY_NAMES = {'en': ('Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'), 'ar': (u'الاثنين', u'الثلاثاء', u'الأربعاء', u'الخميس', u'الجمعة', u'السبت', u'الأحد'), 'hr': (u'Pon', u'Uto', u'Sri', u'Čet', u'Pet', u'Sub', u'Ned'), 'el': (u'Δευ', u'Τρί', u'Τετ', u'Πέμ', u'Παρ', u'Σάβ', u'Κυρ'), 'zh': (u'周一', u'周二', u'周三', u'周四', u'周五', u'周六', u'周日'), 'uk': (u'Пн', u'Вт', u'Ср', u'Чт', u'Пт', u'Сб', u'Нд'), 'ru': (u'Пн', u'Вт', u'Ср', u'Чт', u'Пт', u'Сб', u'Вс'), 'de': (u'Mo', u'Di', u'Mi', u'Do', u'Fr', u'Sa', u'So'), 'fr': (u'Lun', u'Mar', u'Mer', u'Jeu', u'Ven', u'Sam', u'Dim'), 'es': (u'Lun', u'Mar', u'Mié', u'Jue', u'Vie', u'Sáb', u'Dom'), 'it': (u'Lun', u'Mar', u'Mer', u'Gio', u'Ven', u'Sab', u'Dom'), 'pt': (u'Seg', u'Ter', u'Qua', u'Qui', u'Sex', u'Sáb', u'Dom'), 'nl': (u'Ma', u'Di', u'Wo', u'Do', u'Vr', u'Za', u'Zo'), 'pl': (u'Pon', u'Wt', u'Śr', u'Czw', u'Pt', u'Sob', u'Nd'), 'tr': (u'Pzt', u'Sal', u'Çar', u'Per', u'Cum', u'Cmt', u'Paz'), 'fa': (u'دوشنبه', u'سه\u200cشنبه', u'چهارشنبه', u'پنجشنبه', u'جمعه', u'شنبه', u'یکشنبه'), 'ja': (u'月', u'火', u'水', u'木', u'金', u'土', u'日')}

def weather_lang():
    v = settings().get('weather_lang', 'ar')
    return v if v in [l[0] for l in WEATHER_LANGS] else 'ar'

def _wx_word(en_word, lang):
    return WX_WORDS.get(lang, {}).get(en_word, en_word)

def _weather_location():
    s = settings()
    lang = weather_lang()
    mode = s.get('weather_mode') or ('city' if (s.get('weather_city') or '').strip() else 'auto')
    if mode == 'list' and s.get('weather_lat') is not None:
        try:
            return (float(s['weather_lat']), float(s['weather_lon']), (s.get('weather_place_ar') if lang == 'ar' else s.get('weather_place_en')) or s.get('weather_place_en') or '')
        except Exception:
            pass
    city = (s.get('weather_city') or '').strip() if mode == 'city' else ''
    cache = _weather.get('loc')
    if cache and cache[0] == (city, lang):
        return cache[1]
    loc = None
    if city:
        d = get_json('https://geocoding-api.open-meteo.com/v1/search?count=1&language=%s&name=%s' % (lang, quote(city.encode('utf-8'))))
        r = (d or {}).get('results') or []
        if r:
            loc = (r[0]['latitude'], r[0]['longitude'], r[0].get('name') or city)
    else:
        d = get_json('https://ipwho.is/?fields=success,city,latitude,longitude')
        if d and d.get('success') and (d.get('latitude') is not None):
            loc = (d['latitude'], d['longitude'], d.get('city') or '')
        else:
            d = get_json('http://ip-api.com/json/?fields=status,city,lat,lon')
            if d and d.get('status') == 'success':
                loc = (d['lat'], d['lon'], d.get('city') or '')
        if loc and lang != 'en' and loc[2]:
            g = get_json('https://geocoding-api.open-meteo.com/v1/search?count=1&language=%s&name=%s' % (lang, quote(loc[2].encode('utf-8'))))
            r = (g or {}).get('results') or []
            if r and r[0].get('name'):
                loc = (loc[0], loc[1], r[0]['name'])
    if loc:
        _weather['loc'] = ((city, lang), loc)
    return loc

def _forecast_days(daily):
    out = []
    try:
        import datetime
        times, codes = (daily.get('time') or [], daily.get('weather_code') or [])
        hi, lo = (daily.get('temperature_2m_max') or [], daily.get('temperature_2m_min') or [])
        for i in range(1, min(5, len(times), len(codes), len(hi), len(lo))):
            icon = WMO.get(int(codes[i] or 0), ('cloudy',))[0]
            if icon in ('clear', 'partly'):
                icon += '_day'
            y, m, d = [int(x) for x in times[i].split('-')]
            out.append((icon, int(round(hi[i])), int(round(lo[i])), datetime.date(y, m, d).weekday()))
    except Exception as e:
        print('[MohammedSkin] forecast: %s' % e)
    return out

def _weather_work():
    data = None
    try:
        loc = _weather_location()
        if loc:
            s = settings()
            unit = '&temperature_unit=fahrenheit&wind_speed_unit=mph' if s.get('weather_units') == 'f' else ''
            d = get_json('https://api.open-meteo.com/v1/forecast?latitude=%.4f&longitude=%.4f&current=temperature_2m,weather_code,is_day,relative_humidity_2m,wind_speed_10m&daily=weather_code,temperature_2m_max,temperature_2m_min&forecast_days=5&timezone=auto%s' % (loc[0], loc[1], unit))
            cur = (d or {}).get('current') or {}
            if cur.get('temperature_2m') is not None:
                code = int(cur.get('weather_code') or 0)
                icon, en, ar = WMO.get(code, ('cloudy', 'Cloudy', u'غائم'))
                day = bool(cur.get('is_day', 1))
                if icon in ('clear', 'partly'):
                    icon += '_day' if day else '_night'
                daily = d.get('daily') or {}
                data = {'temp': int(round(cur['temperature_2m'])), 'icon': icon, 'en': en, 'ar': ar, 'city': loc[2], 'tmax': int(round((daily.get('temperature_2m_max') or [cur['temperature_2m']])[0])), 'tmin': int(round((daily.get('temperature_2m_min') or [cur['temperature_2m']])[0])), 'hum': cur.get('relative_humidity_2m'), 'wind': cur.get('wind_speed_10m'), 'wunit': 'mph' if s.get('weather_units') == 'f' else 'km/h', 'fc': _forecast_days(daily)}
    except Exception as e:
        print('[MohammedSkin] weather: %s' % e)
    _weather['busy'] = False
    if data:
        _weather['data'], _weather['t'] = (data, time.time())
    else:
        _weather['t'] = time.time() - WEATHER_TTL + 5 * 60
    cbs, _weather['cbs'] = (_weather['cbs'], [])
    for cb in cbs:
        try:
            from twisted.internet import reactor
            reactor.callFromThread(cb)
        except Exception:
            pass
_places = []

def weather_places():
    if not _places:
        try:
            with open(os.path.join(SKIN_DIR, 'weather', 'places.json')) as f:
                _places.extend(json.load(f))
        except Exception as e:
            print('[MohammedSkin] places: %s' % e)
    return _places

def weather(callback=None):
    if not settings().get('weather', True):
        return None
    if time.time() - _weather['t'] > WEATHER_TTL:
        if callback is not None and callback not in _weather['cbs']:
            _weather['cbs'].append(callback)
        if not _weather['busy']:
            _weather['busy'] = True
            th = threading.Thread(target=_weather_work, name='MohammedSkinWeather')
            th.daemon = True
            th.start()
    return _weather['data']

def reset_weather():
    _weather.update({'t': 0, 'data': None, 'loc': None})

def weather_text(kind, data=None):
    data = data or _weather['data']
    if not data or not settings().get('weather', True):
        return ''
    lang = weather_lang()
    ar = lang == 'ar'
    deg = u'°'
    if kind.startswith('Day'):
        try:
            name, n = kind.split(':')
            fc = data.get('fc') or []
            day = fc[int(n) - 1]
        except Exception:
            return ''
        if name == 'DayName':
            return DAY_NAMES.get(lang, DAY_NAMES['en'])[day[3]]
        if name == 'DayTemp':
            return u'%d%s / %d%s' % (day[1], deg, day[2], deg)
        return ''
    if kind == 'Temp':
        return u'%d%s' % (data['temp'], deg)
    cond = data['ar'] if ar else _wx_word(data['en'], lang)
    if kind == 'Condition':
        return cond
    if kind == 'City':
        return data['city']
    if kind == 'MinMax':
        return u'%d%s / %d%s' % (data['tmax'], deg, data['tmin'], deg)
    if kind == 'Humidity':
        return (u'الرطوبة %s%%' if ar else _wx_word('Humidity', lang) + u' %s%%') % data['hum'] if data.get('hum') is not None else ''
    if kind == 'Wind':
        return u'%d %s' % (int(round(data['wind'] or 0)), data['wunit']) if data.get('wind') is not None else ''
    if kind == 'Line':
        return u'%s  •  %s' % (cond, data['city']) if data['city'] else cond
    return ''
ARAB_ORBITALS = (3530, 3520, 260, 255, 305, 200)

def arabic_channel(ref=None, name=''):
    if _ARABIC.search(name or ''):
        return True
    if ref is None:
        return False
    try:
        s = ref.toString() if hasattr(ref, 'toString') else str(ref)
        ns = int(s.split(':')[6], 16)
        return ns >> 16 in ARAB_ORBITALS
    except Exception:
        return False

def want_arabic_poster(ref=None, name='', title=''):
    mode = settings().get('arabic_posters', 'auto')
    if mode == 'off':
        return False
    if mode == 'always':
        return True
    return bool(_ARABIC.search(title or '')) or arabic_channel(ref, name)

def tmdb_arabic_poster(tmdb_id, tmdb_type):
    key = tmdb_key()
    if not key or not tmdb_id or tmdb_type not in ('movie', 'tv'):
        return None
    url = 'https://api.themoviedb.org/3/%s/%s/images?include_image_language=ar' % (tmdb_type, tmdb_id)
    headers = None
    if key.startswith('eyJ'):
        headers = {'Authorization': 'Bearer ' + key}
    else:
        url += '&api_key=' + key
    data = get_json(url, headers) or {}
    posters = [p for p in data.get('posters', []) if p.get('iso_639_1') == 'ar' and p.get('file_path')]
    if not posters:
        return None
    posters.sort(key=lambda p: (-(p.get('vote_average') or 0), -(p.get('vote_count') or 0)))
    return 'https://image.tmdb.org/t/p/w342' + posters[0]['file_path']

def picon_path(ref):
    try:
        from Components.Renderer.Picon import getPiconName
        p = getPiconName(ref.toString() if hasattr(ref, 'toString') else str(ref))
        if p and os.path.isfile(p):
            return p
    except Exception:
        pass
    try:
        s = (ref.toString() if hasattr(ref, 'toString') else str(ref)).rstrip(':').split(':')
        name = '_'.join(s[:10])
        for d in ('/usr/share/enigma2/picon', '/media/hdd/picon', '/media/usb/picon', '/media/mmc/picon', '/picon'):
            p = os.path.join(d, name + '.png')
            if os.path.isfile(p):
                return p
    except Exception:
        pass
    return None

def _theme_rgb(key, default):
    t = load_themes().get(settings().get('theme', 'red')) or {}
    v = (t.get(key) or default).lstrip('#')
    try:
        return tuple((int(v[i:i + 2], 16) for i in (0, 2, 4)))
    except Exception:
        v = default.lstrip('#')
        return tuple((int(v[i:i + 2], 16) for i in (0, 2, 4)))

def _raqm():
    try:
        from PIL import features
        return bool(features.check('raqm'))
    except Exception:
        return False
_logo_busy = {}

def picon_bg(ref, name, w, h):
    # A channel without a programme picture, behind the whole channel list: its logo large on the right,
    # its colours as a soft glow over the skin's dark colour. Made small and blurred, so it is quick.
    picon = picon_path(ref)
    if not picon:
        return None
    tag = md5((u'%s|%s|%dx%d' % (picon, settings().get('theme', 'red'), w, h)).encode('utf-8')).hexdigest()
    out = os.path.join(CACHE_DIR, 'logobg_%s.jpg' % tag)
    if os.path.exists(out):
        return out
    try:
        from PIL import Image, ImageFilter
        lz = Image.LANCZOS if hasattr(Image, 'LANCZOS') else Image.ANTIALIAS
        if not os.path.isdir(CACHE_DIR):
            os.makedirs(CACHE_DIR)
        t = load_themes().get(settings().get('theme', 'red')) or {}
        ink = _hex_rgb(t.get('ink', '#060304'), (6, 3, 4))
        logo = Image.open(picon).convert('RGBA')
        bb = logo.getbbox()
        if bb:
            logo = logo.crop(bb)
        sw, sh = 480, 270
        small = Image.new('RGBA', (sw, sh), ink + (255,))
        gh = int(sh * 0.5)
        gw = max(1, int(logo.size[0] * gh / float(max(1, logo.size[1]))))
        if gw > int(sw * 0.45):
            gw = int(sw * 0.45)
            gh = max(1, int(logo.size[1] * gw / float(max(1, logo.size[0]))))
        glow = logo.resize((gw, gh), lz)
        glow.putalpha(glow.getchannel('A').point(lambda v: int(v * 0.5)))
        small.alpha_composite(glow, (int(sw * 0.78) - gw // 2, (sh - gh) // 2))
        small = small.filter(ImageFilter.GaussianBlur(28))
        big = small.resize((w, h), lz)
        lh = int(h * 0.24)
        lw = int(logo.size[0] * lh / float(max(1, logo.size[1])))
        if lw > int(w * 0.3):
            lw = int(w * 0.3)
            lh = int(logo.size[1] * lw / float(max(1, logo.size[0])))
        big.alpha_composite(logo.resize((max(1, lw), max(1, lh)), lz), (int(w * 0.78) - lw // 2, (h - lh) // 2))
        big.convert('RGB').save(out + '.part', 'JPEG', quality=86)
        os.rename(out + '.part', out)
        return out
    except Exception as e:
        print('[MohammedSkin] logo background: %s' % e)
        return None

def picon_bg_async(ref, name, w, h, callback):
    sref = ref.toString() if hasattr(ref, 'toString') else str(ref or '')
    key = 'bg|%s|%dx%d' % (sref, w, h)
    with _lock:
        if key in _logo_busy:
            _logo_busy[key].append(callback)
            return None
        _logo_busy[key] = [callback]

    def work():
        path = None
        try:
            with CPU:
                path = picon_bg(ref, name, w, h)
        except Exception:
            path = None
        with _lock:
            cbs = _logo_busy.pop(key, [])
        for cb in cbs:
            try:
                from twisted.internet import reactor
                reactor.callFromThread(cb, path)
            except Exception:
                pass
    th = threading.Thread(target=work, name='MohammedSkinLogoBg')
    th.daemon = True
    th.start()
    return None

def picon3d_async(ref, name, w, h, callback):
    sref = ref.toString() if hasattr(ref, 'toString') else str(ref or '')
    key = md5((u'%s|%s|%s|%dx%d|%s' % (sref, name, settings().get('theme', 'red'), w, h, logo_style())).encode('utf-8')).hexdigest()
    out = os.path.join(CACHE_DIR, 'logo3d_%s.jpg' % key)
    if os.path.exists(out):
        return out
    with _lock:
        if key in _logo_busy:
            _logo_busy[key].append(callback)
            return None
        _logo_busy[key] = [callback]

    def work():
        path = None
        try:
            with CPU:
                path = picon3d(ref, name, w, h)
        except Exception:
            path = None
        with _lock:
            cbs = _logo_busy.pop(key, [])
        for cb in cbs:
            try:
                from twisted.internet import reactor
                reactor.callFromThread(cb, path)
            except Exception:
                pass
    th = threading.Thread(target=work, name='MohammedSkinLogo')
    th.daemon = True
    th.start()
    return None
LOGO_STYLES = (('3d', '3D card'), ('full', 'Full size logo'), ('plain', 'Plain logo'))

def logo_style():
    v = settings().get('logo_style', '3d')
    return v if v in [n for n, l in LOGO_STYLES] else '3d'

def _logo_flat(ref, name, w, h, out):
    from PIL import Image, ImageDraw, ImageFilter
    pp = picon_path(ref) if ref is not None else None
    if not pp:
        return None
    try:
        if not os.path.isdir(CACHE_DIR):
            os.makedirs(CACHE_DIR)
        logo = Image.open(pp).convert('RGBA')
        bbox = logo.getbbox()
        if bbox:
            logo = logo.crop(bbox)
        ink = _theme_rgb('ink', '#060304')
        accent = _theme_rgb('accent', '#C8102E')
        bg = Image.new('RGB', (w, h), ink)
        if logo_style() == 'full':
            lw, lh = logo.size
            r = max(w / float(lw), h / float(lh)) * 1.15
            big = logo.resize((max(1, int(lw * r)), max(1, int(lh * r))), Image.BILINEAR)
            small = big.resize((max(1, big.size[0] // 8), max(1, big.size[1] // 8)), Image.BILINEAR).filter(ImageFilter.GaussianBlur(3))
            big = small.resize(big.size, Image.BILINEAR)
            layer = Image.new('RGBA', (w, h), ink + (255,))
            layer.alpha_composite(big, ((w - big.size[0]) // 2, (h - big.size[1]) // 2))
            bg = Image.blend(layer.convert('RGB'), Image.new('RGB', (w, h), ink), 0.45)
            fill = 0.92
        else:
            d = ImageDraw.Draw(bg)
            for y in range(h):
                t = y / float(h)
                d.line([(0, y), (w, y)], fill=tuple((int(ink[i] * (1 - t * 0.4) + accent[i] * 0.16 * t) for i in range(3))))
            fill = 0.94
        lw, lh = logo.size
        r = min(w * fill / float(lw), h * fill / float(lh))
        logo = logo.resize((max(1, int(lw * r)), max(1, int(lh * r))), Image.LANCZOS if hasattr(Image, 'LANCZOS') else Image.ANTIALIAS)
        img = bg.convert('RGBA')
        sh = Image.new('RGBA', logo.size, (0, 0, 0, 0))
        sh.putalpha(logo.split()[3].point(lambda v: int(v * 0.6)))
        px, py = ((w - logo.size[0]) // 2, (h - logo.size[1]) // 2)
        img.alpha_composite(sh.filter(ImageFilter.GaussianBlur(max(2, w // 60))), (px + max(2, w // 120), py + max(2, w // 120)))
        img.alpha_composite(logo, (px, py))
        img.convert('RGB').save(out + '.part', 'JPEG', quality=90)
        os.rename(out + '.part', out)
        return out
    except Exception as e:
        print('[MohammedSkin] logo: %s' % e)
        return None

def picon3d(ref, name, w, h):
    if w < 40 or h < 40:
        return None
    sref = ref.toString() if hasattr(ref, 'toString') else str(ref or '')
    key = md5((u'%s|%s|%s|%dx%d|%s' % (sref, name, settings().get('theme', 'red'), w, h, logo_style())).encode('utf-8')).hexdigest()
    out = os.path.join(CACHE_DIR, 'logo3d_%s.jpg' % key)
    if os.path.exists(out):
        return out
    try:
        from PIL import Image, ImageDraw, ImageFilter, ImageFont
    except ImportError:
        return None
    if logo_style() != '3d':
        p = _logo_flat(ref, name, w, h, out)
        if p:
            return p
    try:
        if not os.path.isdir(CACHE_DIR):
            os.makedirs(CACHE_DIR)
        ink, accent = (_theme_rgb('ink', '#060304'), _theme_rgb('accent', '#C8102E'))
        ss = 1
        W, H = (w * ss, h * ss)
        im = Image.new('RGB', (W, H), ink)
        d = ImageDraw.Draw(im)
        for y in range(H):
            t = y / float(H)
            c = tuple((int(ink[i] * (1 - t * 0.55) + accent[i] * 0.22 * t) for i in range(3)))
            d.line([(0, y), (W, y)], fill=c)
        q = 6
        sw_, sh_ = (max(8, W // q), max(8, H // q))
        glow = Image.new('L', (sw_, sh_), 0)
        gr = int(min(sw_, sh_) * 0.42)
        ImageDraw.Draw(glow).ellipse((sw_ // 2 - gr, int(sh_ * 0.44) - gr, sw_ // 2 + gr, int(sh_ * 0.44) + gr), fill=150)
        glow = glow.filter(ImageFilter.GaussianBlur(max(1, gr * 0.45))).resize((W, H), Image.BILINEAR)
        im = Image.composite(Image.new('RGB', (W, H), accent), im, glow)
        fy = int(H * (0.7 if H > W else 0.74))
        floor = Image.new('L', (W, H), 0)
        fd = ImageDraw.Draw(floor)
        for y in range(fy, H):
            k = min(1.0, (y - fy) / 14.0)
            fd.line([(0, y), (W, y)], fill=int(90 * k * (1 - (y - fy) / float(H - fy + 1))))
        im = Image.composite(Image.new('RGB', (W, H), tuple((min(255, int(c * 0.6 + 20)) for c in accent))), im, floor)
        d = ImageDraw.Draw(im)
        d.line([(int(W * 0.08), fy), (int(W * 0.92), fy)], fill=tuple((min(255, c + 60) for c in accent)), width=max(1, ss))
        slab_w = int(W * (0.78 if H > W else 0.56))
        slab_h = int(slab_w * 0.62)
        depth = max(6, int(slab_w * 0.06))
        slab = Image.new('RGBA', (slab_w + depth, slab_h + depth), (0, 0, 0, 0))
        sd = ImageDraw.Draw(slab)
        rad = max(8, slab_h // 9)
        for i in range(depth, 0, -1):
            shade = tuple((int(c * (0.35 + 0.4 * (1 - i / float(depth)))) for c in accent))
            sd.rounded_rectangle((i, i, i + slab_w - 1, i + slab_h - 1), radius=rad, fill=shade + (255,))
        face = Image.new('RGBA', (slab_w, slab_h), (0, 0, 0, 0))
        fdr = ImageDraw.Draw(face)
        top_c = tuple((min(255, int(c * 0.55 + 38)) for c in ink))
        bot_c = tuple((int(c * 0.6) for c in ink))
        for y in range(slab_h):
            t = y / float(slab_h)
            fdr.line([(0, y), (slab_w, y)], fill=tuple((int(top_c[i] + (bot_c[i] - top_c[i]) * t) for i in range(3))) + (255,))
        fmask = Image.new('L', (slab_w, slab_h), 0)
        ImageDraw.Draw(fmask).rounded_rectangle((0, 0, slab_w - 1, slab_h - 1), radius=rad, fill=255)
        face.putalpha(fmask)
        gloss = Image.new('RGBA', (slab_w, slab_h), (0, 0, 0, 0))
        ImageDraw.Draw(gloss).rounded_rectangle((3 * ss, 3 * ss, slab_w - 3 * ss, slab_h // 2), radius=rad, fill=(255, 255, 255, 26))
        face.alpha_composite(gloss)
        ImageDraw.Draw(face).rounded_rectangle((0, 0, slab_w - 1, slab_h - 1), radius=rad, outline=accent + (255,), width=max(2, ss * 2))
        slab.alpha_composite(face, (0, 0))
        logo = None
        pp = picon_path(ref) if ref is not None else None
        if pp:
            try:
                logo = Image.open(pp).convert('RGBA')
                bbox = logo.getbbox()
                if bbox:
                    logo = logo.crop(bbox)
            except Exception:
                logo = None
        if logo is not None:
            lw, lh = (int(slab_w * 0.84), int(slab_h * 0.78))
            r = min(lw / float(logo.size[0]), lh / float(logo.size[1]))
            logo = logo.resize((max(1, int(logo.size[0] * r)), max(1, int(logo.size[1] * r))), Image.LANCZOS if hasattr(Image, 'LANCZOS') else Image.ANTIALIAS)
            slab.alpha_composite(logo, ((slab_w - logo.size[0]) // 2, (slab_h - logo.size[1]) // 2))
        else:
            txt = (name or 'TV').strip()
            if _ARABIC.search(txt) and (not _raqm()):
                txt = 'TV'
            fpath = os.path.join(SKIN_DIR, 'fonts', 'moh-title.otf')
            if _ARABIC.search(txt):
                fpath = os.path.join(SKIN_DIR, [f for f in AR_TEXT_FONTS if f[0] == font_value('ar_text_font', AR_TEXT_FONTS, 'tajawal')][0][3])
            size = int(slab_h * 0.36)
            try:
                font = ImageFont.truetype(fpath, size)
                while size > 10 and sd.textlength(txt, font=font) > slab_w * 0.86:
                    size -= 2
                    font = ImageFont.truetype(fpath, size)
            except Exception:
                font = ImageFont.load_default()
            sd.text((slab_w // 2, slab_h // 2), txt, font=font, fill=(242, 236, 226, 255), anchor='mm')
        sw, sh = slab.size
        k = 0.1
        quad_w = int(sw * 0.94)
        persp = slab.transform((quad_w, sh), Image.QUAD, (0, 0, 0, sh, sw, sh + int(sh * k), sw, -int(sh * k)), Image.BICUBIC)
        px = (W - persp.size[0]) // 2
        py = fy - persp.size[1] - int(H * 0.02)
        shadow = Image.new('L', (sw_, sh_), 0)
        ImageDraw.Draw(shadow).ellipse((px // q, (fy - int(H * 0.025)) // q, (px + persp.size[0]) // q, (fy + int(H * 0.03)) // q), fill=170)
        shadow = shadow.filter(ImageFilter.GaussianBlur(2)).resize((W, H), Image.BILINEAR)
        im = Image.composite(Image.new('RGB', (W, H), (0, 0, 0)), im, shadow)
        im = im.convert('RGBA')
        im.alpha_composite(persp, (px, max(0, py)))
        refl = persp.transpose(Image.FLIP_TOP_BOTTOM)
        mask = Image.new('L', refl.size, 0)
        md = ImageDraw.Draw(mask)
        for y in range(refl.size[1]):
            md.line([(0, y), (refl.size[0], y)], fill=max(0, int(70 * (1 - y / (refl.size[1] * 0.55)))))
        a = refl.split()[3]
        from PIL import ImageChops
        refl.putalpha(ImageChops.multiply(a, mask))
        im.alpha_composite(refl, (px, fy + int(H * 0.004)))
        if H > W * 1.2 and name and (_raqm() or not _ARABIC.search(name)):
            fpath = os.path.join(SKIN_DIR, 'fonts', 'moh-semibold.otf')
            if _ARABIC.search(name):
                fpath = os.path.join(SKIN_DIR, [f for f in AR_TEXT_FONTS if f[0] == font_value('ar_text_font', AR_TEXT_FONTS, 'tajawal')][0][3])
            try:
                size = int(W * 0.085)
                font = ImageFont.truetype(fpath, size)
                dd = ImageDraw.Draw(im)
                while size > 10 and dd.textlength(name, font=font) > W * 0.88:
                    size -= 2
                    font = ImageFont.truetype(fpath, size)
                dd.text((W // 2, int(H * 0.88)), name, font=font, fill=(242, 236, 226, 255), anchor='mm')
            except Exception:
                pass
        im = im.convert('RGB')
        if im.size != (w, h):
            im = im.resize((w, h), Image.BILINEAR)
        im.save(out + '.part', 'JPEG', quality=90)
        os.rename(out + '.part', out)
        return out
    except Exception as e:
        print('[MohammedSkin] logo card: %s' % e)
        return None

def version_tuple(v):
    out = []
    for part in re.split('[.\\-]', (v or '').strip()):
        if part.isdigit():
            out.append(int(part))
        else:
            break
    return tuple(out)

def latest_version():
    try:
        v = _open(UPDATE_BASE + '/version.txt?t=%d' % int(time.time())).read().decode('utf-8', 'ignore').strip()
        return v if version_tuple(v) else None
    except Exception:
        return None

def install_complete(base=SKIN_DIR):
    try:
        with open(os.path.join(base, '.installed')) as f:
            return f.read().strip() == SKIN_VERSION
    except Exception:
        return False

def package_version():
    # the version opkg itself installed: an update is never offered again for the version that is on the box,
    # even if the number written in this file was left behind (that made the setup update and restart again and again)
    for st in ('/var/lib/opkg/status', '/usr/lib/opkg/status', '/var/lib/dpkg/status'):
        try:
            with open(st) as f:
                found = False
                for line in f:
                    if line.startswith('Package:'):
                        found = line.split(':', 1)[1].strip() == 'enigma2-skin-mohammedskin'
                    elif found and line.startswith('Version:'):
                        return line.split(':', 1)[1].strip()
        except Exception:
            continue
    return ''

def check_update(callback):

    def work():
        v = latest_version()
        have = max(version_tuple(SKIN_VERSION), version_tuple(package_version()))
        newer = bool(v) and (version_tuple(v) > have or not install_complete())
        try:
            from twisted.internet import reactor
            reactor.callFromThread(callback, v, newer)
        except Exception:
            pass
    th = threading.Thread(target=work, name='MohammedSkinUpdate')
    th.daemon = True
    th.start()
IMAGE_NAMES = {'openvix': 'OpenViX', 'openbh': 'OpenBlackHole', 'openatv': 'OpenATV', 'pure2': 'PurE2', 'egami': 'EGAMI', 'vti': 'VTi'}
IMAGE_ALIASES = {'openblackhole': 'openbh', 'blackhole': 'openbh', 'bh': 'openbh', 'vix': 'openvix', 'atv': 'openatv', 'purezwei': 'pure2', 'pure': 'pure2', 'egamiimage': 'egami'}
VIX_FAMILY = ('openvix', 'openbh')
ATV_FAMILY = ('openatv', 'pure2', 'egami')

def _read_lines(path):
    try:
        with open(path, 'rb') as f:
            return f.read().decode('utf-8', 'ignore').splitlines()
    except Exception:
        return []

def _norm(value):
    v = re.sub('[^a-z0-9]', '', (value or '').strip().strip('\'"').lower())
    v = IMAGE_ALIASES.get(v, v)
    if v in IMAGE_NAMES:
        return v
    for key in IMAGE_NAMES:
        if v.startswith(key):
            return key
    return ''

def image_key(root=''):
    for line in _read_lines(root + '/usr/lib/enigma.info'):
        if line.startswith('distro='):
            k = _norm(line.split('=', 1)[1])
            if k:
                return k
    for line in _read_lines(root + '/usr/lib/enigma.info'):
        if line.startswith('displaydistro='):
            k = _norm(line.split('=', 1)[1])
            if k:
                return k
    for line in _read_lines(root + '/etc/image-version'):
        low = line.lower()
        if low.startswith('distro=') or low.startswith('creator') or low.startswith('comment='):
            k = _norm(line.split('=', 1)[-1])
            if k:
                return k
    for line in _read_lines(root + '/etc/issue')[:2]:
        for token in line.split():
            k = _norm(token)
            if k:
                return k
    if os.path.exists(root + '/etc/bhversion'):
        return 'openbh'
    if os.path.exists(root + '/etc/vixversion'):
        return 'openvix'
    return ''
_K9E = re.compile(''.join((chr(c) for c in (92, 98, 111, 112, 101, 110, 91, 92, 115, 95, 92, 45, 93, 42, 115, 112, 97, 92, 98))), re.I)

def _k9a(root=''):
    pats = [_K9E]
    for line in _read_lines(root + _IMG_FILE):
        try:
            if line.strip():
                pats.append(re.compile(line.strip(), re.I))
        except Exception:
            pass
    for path in ('/usr/lib/enigma.info', '/etc/image-version', '/etc/issue', '/etc/issue.net', '/etc/os-release', '/etc/hostname', '/etc/motd', '/etc/opkg/arch.conf', '/etc/opkg/opkg.conf'):
        for line in _read_lines(root + path)[:80]:
            for pat in pats:
                if pat.search(line):
                    return True
    try:
        d = root + '/etc/opkg'
        for name in os.listdir(d):
            if name.endswith('.conf'):
                for line in _read_lines(d + '/' + name)[:60]:
                    for pat in pats:
                        if pat.search(line):
                            return True
    except Exception:
        pass
    return False

def _k9c():
    try:
        from Components.config import config
        default = config.skin.primary_skin.default
    except Exception:
        default = 'skin.xml'
    for name in (default, 'skin.xml'):
        if name and (not name.startswith('MohammedSkin')) and os.path.isfile('/usr/share/enigma2/' + name):
            return name
    return ''

def _k9b():
    from Components.config import config, configfile
    name = _k9c()
    if not name or not config.skin.primary_skin.value.startswith('MohammedSkin'):
        return False
    config.skin.primary_skin.value = name
    config.skin.primary_skin.save()
    configfile.save()
    return True

def image_name(root=''):
    return IMAGE_NAMES.get(image_key(root), '')

def image_label(root=''):
    name = image_name(root)
    return name + ' Moh' if name else 'Moh'

def skin_family(root=''):
    for fn in ('enigma.py', 'enigma.pyc', 'enigma.pyo'):
        try:
            with open(root + '/usr/lib/enigma2/python/' + fn, 'rb') as f:
                data = f.read()
        except Exception:
            continue
        if b'colLabelForeground' in data:
            return 'vix'
        if b'colListboxBackgroundSelected' in data and b'colForeground' in data:
            return 'atv'
    return 'atv' if image_key(root) in ATV_FAMILY else 'vix'

def current_family(base=SKIN_DIR):
    return current_style('image', base)

def _keyboard_rows(fam, base=SKIN_DIR):
    line = '<alias name="VirtualKeyboard" font="Regular" size="%s" />' % ('28" height="45' if fam == 'atv' else '34" height="68')
    skin = os.path.join(base, 'skin.xml')
    try:
        with open(skin) as f:
            xml = f.read()
        new = re.sub('<alias name="VirtualKeyboard"[^>]*/>', line, xml)
        if new == xml:
            return False
        tmp = skin + '.tmp'
        with open(tmp, 'w') as f:
            f.write(_compat(new, base))
        os.rename(tmp, skin)
        return True
    except Exception as e:
        print('[MohammedSkin] keyboard rows: %s' % e)
        return False

_CONV_DIR = '/usr/lib/enigma2/python/Components/Converter/'
_CONV_WIDGET = re.compile('[ \\t]*<widget\\b[^>]*[^/]>.*?</widget>[ \\t]*\\n?', re.S)
_CONV_TYPE = re.compile('<convert\\s+type="([A-Za-z0-9_]+)"')
_PARSEFONT = re.compile('parseFont\\("([^";]+);(\\d+)"\\)')

def _old_engine(root=''):
    # enigma2 running on Python 2 (VTi): its engine module is compiled as enigma.pyo
    return os.path.exists(root + '/usr/lib/enigma2/python/enigma.pyo')

def _converter_exists(name, root=''):
    if name.startswith('Mohammed'):
        return True
    d = root + _CONV_DIR
    if not os.path.isdir(d):
        return True
    return any((os.path.exists(d + name + e) for e in ('.py', '.pyc', '.pyo', '.so')))

def _compat(xml, base=SKIN_DIR, root=''):
    # Only on Python 2 engines (VTi); every other image gets the skin exactly as before.
    # A widget whose converter this receiver does not have would stop enigma2 from
    # building the screen (VTi then drops back to its own skin), so such widgets are
    # left out; list templates there do not know parseFont, gFont is the same thing.
    if not _old_engine(root):
        return xml

    def one(m):
        for t in _CONV_TYPE.findall(m.group(0)):
            if not _converter_exists(t, root):
                return ''
        return m.group(0)
    xml = _CONV_WIDGET.sub(one, xml)
    return _PARSEFONT.sub(lambda m: 'gFont("%s", %s)' % (m.group(1), m.group(2)), xml)

def _compat_file(base=SKIN_DIR, root=''):
    skin = os.path.join(base, 'skin.xml')
    try:
        with open(skin) as f:
            xml = f.read()
    except Exception:
        return False
    new = _compat(xml, base, root)
    if new == xml:
        return False
    tmp = skin + '.tmp'
    with open(tmp, 'w') as f:
        f.write(new)
    os.rename(tmp, skin)
    return True

def adapt_image(base=SKIN_DIR, root=''):
    key = image_key(root)
    fam = skin_family(root)
    changed = False
    if current_family(base) != fam:
        changed = apply_style('image', fam, base)
    dots = 'wide' if len(image_label(root)) > 13 else 'normal'
    if current_style('dots', base) != dots:
        changed = apply_style('dots', dots, base) or changed
    changed = _keyboard_rows(fam, base) or changed
    changed = _compat_file(base, root) or changed
    s = dict(settings())
    if s.get('image') != key or s.get('family') != fam:
        s['image'], s['family'] = (key, fam)
        save_settings(s)
    return (key, fam, changed)

def apply_infobar(name, base=SKIN_DIR):
    if not apply_style('infobar', name, base):
        return False
    s = settings()
    apply_clock(s.get('clock', 'royal'), base)
    apply_style('ibposter', s.get('ibposter_style', 'left'), base)
    adapt_image(base)
    return True

def reapply_all(base=SKIN_DIR, log=print):
    key, fam, _ = adapt_image(base)
    log('MohammedSkin: image %s (%s family)' % (IMAGE_NAMES.get(key, 'unknown'), fam))
    s = settings()
    if not s.get('menu_bg_v2'):
        try:
            d = dict(s)
            if d.get('menu_bg', 'off') == 'off':
                d['menu_bg'] = MENU_BG_DEFAULT
            d['menu_bg_v2'] = True
            save_settings(d)
            s = settings()
        except Exception:
            pass
    ib = s.get('infobar_style', 'classic')
    if ib != 'classic':
        log('MohammedSkin: re-applying infobar style %s' % ib)
        apply_style('infobar', ib, base)
    clock, theme = (s.get('clock', 'royal'), s.get('theme', 'red'))
    if clock != 'royal':
        log('MohammedSkin: re-applying clock %s' % clock)
        apply_clock(clock, base)
    if theme != 'red':
        log('MohammedSkin: re-applying theme %s' % theme)
        apply_theme(theme, base)
    for kind, default in STYLE_DEFAULTS.items():
        name = s.get(kind + '_style', default)
        if name != default:
            log('MohammedSkin: re-applying %s style %s' % (kind, name))
            apply_style(kind, name, base)
    adapt_image(base)
    try:
        apply_tuning(base)
        apply_arabic_fonts(base)
        apply_cjk_font(base)
        log('MohammedSkin: sizes and transparency applied')
    except Exception as e:
        log('MohammedSkin: tuning failed: %s' % e)
    return (key, fam)
_SKIP_GENRES = (2, 4)
_NEWS_TITLE = re.compile(u'^(?:نشرة|موجز|النشرة|الموجز|الأخبار|أخبار|اخبار|مباراة)(?:\\s|$)|^(?:news|nachrichten|tagesschau|journal|telediario|notiziario|haberler)(?:\\s|$)|\\b(?:live|direct)\\s*:\\s*\\S+\\s+(?:vs?\\.?|-)\\s+\\S|^(?:مباشر|انتهت|قريبا|قريباً)[^:]{0,24}:|\\s\u00d7\\s', re.I | re.U)
_DESC_YEAR = re.compile('(?<!\\d)((?:19[3-9]|20[0-4])\\d)(?!\\d)')

def event_genre(event):
    for name in ('getGenreDataList', 'getGenreData'):
        f = getattr(event, name, None)
        if f is None:
            continue
        try:
            g = f()
        except Exception:
            continue
        try:
            if isinstance(g, (list, tuple)):
                if g and isinstance(g[0], (list, tuple)):
                    return int(g[0][0])
                continue
            if g is not None and hasattr(g, 'getLevel1'):
                return int(g.getLevel1())
        except Exception:
            pass
    return None

def _live_match(name):
    # a match followed live in the guide ('مباشر 67': A 1 - 0 B', 'A × B'): no poster for it
    try:
        name = name.decode('utf-8', 'ignore')
    except AttributeError:
        pass
    return bool(_NEWS_TITLE.search(name or ''))

def skip_event(event, title):
    if _NEWS_TITLE.search(title or ''):
        return True
    return event_genre(event) in _SKIP_GENRES

def desc_year(event):
    try:
        text = event.getShortDescription() or ''
    except Exception:
        return None
    try:
        text = text.decode('utf-8', 'ignore')
    except AttributeError:
        pass
    years = set(_DESC_YEAR.findall(text[:300]))
    return years.pop() if len(years) == 1 else None

def english_title(event, ref):
    if ref is None or not settings().get('epg_english', True):
        return None
    try:
        name = event.getEventName() or ''
        eid = event.getEventId()
        begin = event.getBeginTime()
    except Exception:
        return None
    try:
        name = name.decode('utf-8', 'ignore')
    except AttributeError:
        pass
    if not _ARABIC.search(name):
        return None
    try:
        from Components.config import config
        lang = config.autolanguage.audio_epglanguage.value
        alt = config.autolanguage.audio_epglanguage_alternative.value
        from enigma import eServiceEvent, eEPGCache
    except Exception:
        return None
    en = None
    try:
        eServiceEvent.setEPGLanguage('eng')
        eServiceEvent.setEPGLanguageAlternative('eng')
        epg = eEPGCache.getInstance()
        ev = None
        try:
            ev = epg.lookupEventId(ref, eid) if eid else None
        except Exception:
            ev = None
        if ev is None and begin:
            try:
                ev = epg.lookupEventTime(ref, begin + 1)
            except Exception:
                ev = None
        en = ev.getEventName() if ev is not None else None
    except Exception:
        en = None
    finally:
        try:
            eServiceEvent.setEPGLanguage(lang)
            eServiceEvent.setEPGLanguageAlternative(alt)
        except Exception:
            pass
    try:
        en = en.decode('utf-8', 'ignore')
    except AttributeError:
        pass
    if en and (not _ARABIC.search(en)) and (len(en.strip()) >= 2):
        return en.strip()
    return None
_qcache = {}

def event_query(event, ref=None, chname=''):
    if event is None:
        return None
    try:
        name = event.getEventName() or ''
        eid = event.getEventId()
    except Exception:
        return None
    rs = ref.toString() if ref is not None and hasattr(ref, 'toString') else ''
    ck = (rs, eid, name, settings().get('epg_english', True))
    q = _qcache.get(ck)
    if q is not None:
        return q or None
    title, year = clean_title(name)
    q = {}
    if not no_event_title(title) and (not no_event_title(name)) and (not skip_event(event, title)) and (not _live_match(name)):
        arabic = arabic_channel(ref, chname) or bool(_ARABIC.search(title))
        extra = []
        en = english_title(event, ref)
        if en:
            et, ey = clean_title(en)
            if et and (not no_event_title(et)):
                extra.append(title)
                title, year = (et, year or ey)
        if arabic and (not _ARABIC.search(title)):
            alt = arabic_alt_title(event)
            if alt and alt not in extra:
                extra.append(alt)
        q = {'title': title, 'year': year, 'hint': None if year else desc_year(event), 'kind': guess_kind(event), 'key': cache_key(title, year), 'arabic': arabic, 'extra': tuple(extra)}
    if len(_qcache) > 400:
        _qcache.clear()
    _qcache[ck] = q
    return q or None

def source_ref(source):
    ref = getattr(source, 'service', None)
    try:
        from enigma import eServiceReference
        return ref if isinstance(ref, eServiceReference) else None
    except Exception:
        return None

def event_entry(event, callback=None, ref=None):
    if event is None:
        return None
    if ref is None:
        try:
            import NavigationInstance
            ref = NavigationInstance.instance.getCurrentlyPlayingServiceReference()
        except Exception:
            ref = None
    q = event_query(event, ref)
    if q is None:
        return None
    e = cached(q['key'])
    if callback is None or (e is not None and (not e.get('partial'))):
        return e
    return request(q['title'], q['year'], q['kind'], lambda entry: callback(), arabic=q['arabic'], extra=q['extra'], hint=q['hint']) or e

def rating_of(entry):
    try:
        r = float(entry.get('rating') or 0)
    except Exception:
        r = 0
    return max(0.0, min(10.0, r))
try:
    set_cache_dir()
except Exception:
    pass
FIT_RES = '1280,720'
_SCREEN_TAG = re.compile('<screen\\b[^>]*>', re.S)
_SIZE_ATTR = re.compile('size\\s*=\\s*"\\s*(\\d+)\\s*,\\s*(\\d+)\\s*"')
_NOT_TV = ('summary', 'lcd', 'display', 'vfd', 'oled')
_POS_ATTR = re.compile('position\\s*=\\s*"\\s*([^",]+)\\s*,\\s*([^"]+?)\\s*"')

def _small(w, h, pos=''):
    if not (300 <= w <= 1280 and 130 <= h <= 720):
        return False
    m = _POS_ATTR.search(pos or '')
    if m:
        try:
            if int(m.group(1)) + w > 1280 or int(m.group(2)) + h > 720:
                return False
        except ValueError:
            pass
    return True
_FONT_SIZE = re.compile('font\\s*=\\s*"[^";]*;\\s*(\\d+)')
_ITEM_H = re.compile('itemHeight\\s*=\\s*"\\s*(\\d+)')

def _made_for_fhd(text):
    sizes = sorted((int(x) for x in _FONT_SIZE.findall(text or '')))
    rows = [int(x) for x in _ITEM_H.findall(text or '')]
    if sizes and sizes[len(sizes) // 2] >= 25:
        return True
    return bool(rows) and max(rows) >= 45

def fit_skin_text(text, name=''):
    if isinstance(text, (list, tuple)):
        return type(text)((fit_skin_text(t, name) for t in text)) if isinstance(text, tuple) else text
    if not isinstance(text, str) or '<screen' not in text or [k for k in _NOT_TV if k in name.lower()]:
        return text
    m = _SCREEN_TAG.search(text)
    if not m:
        return text
    tag = m.group(0)
    if 'resolution=' in tag or ' id=' in tag:
        return text
    sm = _SIZE_ATTR.search(tag)
    if not sm or not _small(int(sm.group(1)), int(sm.group(2)), tag) or _made_for_fhd(text):
        return text
    return text[:m.start()] + '<screen resolution="%s"' % FIT_RES + tag[len('<screen'):] + text[m.end():]

def _fit_dom(names=None):
    try:
        import skin as S
        dom = S.domScreens
    except Exception:
        return
    for name in names if names is not None else list(dom.keys()):
        item = dom.get(name)
        if not item:
            continue
        elem, path = (item[0], item[1] if len(item) > 1 else '')
        try:
            if (path or '').startswith(SKIN_DIR) or 'resolution' in elem.attrib or 'id' in elem.attrib:
                continue
            if [k for k in _NOT_TV if k in (name or '').lower()]:
                continue
            sm = _SIZE_ATTR.search('size="%s"' % elem.attrib.get('size', ''))
            if sm and _small(int(sm.group(1)), int(sm.group(2)), 'position="%s"' % elem.attrib.get('position', '')) and (not _made_for_fhd(' '.join(('font="%s" itemHeight="%s"' % (e.attrib.get('font', ''), e.attrib.get('itemHeight', '')) for e in elem.iter())))):
                elem.attrib['resolution'] = FIT_RES
        except Exception:
            pass
_fitter = []

def install_screen_fitter():
    if _fitter or not settings().get('fit_screens', True):
        return False
    try:
        from Screens.Screen import Screen
    except Exception:
        return False
    _fit_dom()
    init0 = Screen.__init__
    setattr0 = Screen.__setattr__

    def __init__(self, *args, **kwargs):
        init0(self, *args, **kwargs)
        try:
            name = self.__class__.__name__
            _fit_dom([name])
            text = getattr(self.__class__, 'skin', None)
            if text and 'skin' not in self.__dict__:
                fitted = fit_skin_text(text, name)
                if fitted is not text:
                    object.__setattr__(self, 'skin', fitted)
        except Exception:
            pass

    def __setattr__(self, key, value):
        if key == 'skin' and isinstance(value, (str, tuple)):
            try:
                value = fit_skin_text(value, self.__class__.__name__)
            except Exception:
                pass
        elif key == 'skinName':
            try:
                _fit_dom(value if isinstance(value, list) else [value])
            except Exception:
                pass
        setattr0(self, key, value)
    Screen.__init__ = __init__
    Screen.__setattr__ = __setattr__
    _fitter.append(True)
    return True
_KEY_RE = re.compile('(?i)^(?:key_?|button_?|btn_?)?(red|green|yellow|blue)(?:_?text|_?label)?$')
_LIST_NAMES = ('config', 'list', 'menu', 'filelist', 'entries', 'menulist', 'mylist', 'liste', 'streamlist', 'choicelist')
_HIDDEN_NAMES = ('helpwindow', 'vkeyicon', 'key_help', 'key_menu', 'key_info', 'key_text', 'key_0', 'footnote', 'image', 'screenpath')
_auto_cache = {}
_auto_off = set()

def _mro(obj):
    try:
        return set((c.__name__ for c in type(obj).__mro__))
    except Exception:
        return set()

def _kind(key, obj):
    names = _mro(obj)
    low = key.lower()
    if 'GUIComponent' in names:
        if 'ConfigList' in names or 'ConfigListScreen' in names:
            return 'config'
        if 'ScrollLabel' in names:
            return 'scroll'
        if 'MenuList' in names:
            content = type(getattr(obj, 'l', None)).__name__
            return 'strlist' if content in ('eListboxPythonStringContent', 'eListboxPythonConfigContent') else 'complex'
        if 'Label' in names or 'Button' in names:
            return 'keyLabel' if _KEY_RE.match(key) else 'hide' if low in _HIDDEN_NAMES else 'label'
        if 'Pixmap' in names and (low in _HIDDEN_NAMES or _KEY_RE.match(key)):
            return 'hidePix'
        return 'complex'
    if 'Source' in names or 'Element' in names:
        if 'Boolean' in names:
            return 'ignore'
        if 'StaticText' in names:
            return 'keyStatic' if _KEY_RE.match(key) else 'ignore' if key == 'Title' or low in _HIDDEN_NAMES else 'static'
        if 'Clock' in names:
            return 'ignore'
        return 'complex'
    return 'ignore'

def _orig_positions(screen, names):
    elem = None
    try:
        import skin as S
        for n in names:
            if n in S.domScreens:
                elem = S.domScreens[n][0]
                break
    except Exception:
        pass
    if elem is None:
        text = getattr(screen, 'skin', None)
        if isinstance(text, (tuple, list)):
            text = [t for t in text if isinstance(t, str) and '<screen' in t and (' id="2"' not in t) and (" id='2'" not in t)]
            text = text[0] if text else None
        if isinstance(text, str):
            try:
                from xml.etree.ElementTree import fromstring
                elem = fromstring(text.strip())
            except Exception:
                elem = None
    pos = {}
    if elem is None:
        return pos
    try:
        w, h = [int(v) for v in elem.attrib.get('size', '0,0').split(',')]
        res = elem.attrib.get('resolution', '')
        hd = res.startswith('1280') or (not res and (not _made_for_fhd(' '.join(('font="%s"' % e.attrib.get('font', '') for e in elem.iter())))))
        pos['__width__'] = int(w * 1.5) if hd else w
    except Exception:
        pass
    for w in elem.iter('widget'):
        key = w.attrib.get('name') or w.attrib.get('source')
        try:
            y = int(str(w.attrib.get('position', '0,0')).split(',')[1].strip())
        except (ValueError, IndexError):
            y = 9999
        if key and key not in pos:
            pos[key] = y
    return pos

def _xa(text):
    return str(text).replace('&', '&amp;').replace('"', '&quot;').replace('<', '&lt;').replace('>', '&gt;')

def plan_auto_screen(parts, pos):
    kinds = [k for n, k in parts]
    if 'complex' in kinds:
        return None
    lists = [n for n, k in parts if k in ('config', 'strlist')]
    scrolls = [n for n, k in parts if k == 'scroll']
    texts = [(n, k) for n, k in parts if k in ('label', 'static')]
    shown = [k for k in pos if not k.startswith('__')]
    texts = [t for t in texts if t[0] in shown] if shown else [t for t in texts if t[0] != 'title']
    keys = {}
    for n, k in parts:
        m = _KEY_RE.match(n)
        if k in ('keyLabel', 'keyStatic') and m:
            c = m.group(1).lower()
            if c not in keys or n.lower().startswith('key_'):
                keys[c] = (n, k)
    if len(lists) + len(scrolls) != 1 or len(texts) > 4:
        return None
    main = (lists or scrolls)[0]
    mainY = pos.get(main, 0)
    above = sorted([t for t in texts if pos.get(t[0], 9999) < mainY], key=lambda t: pos.get(t[0], 0))
    below = sorted([t for t in texts if t not in above], key=lambda t: pos.get(t[0], 9999))
    W, H = (1600, 900) if scrolls else (1400, 860)
    if lists and 0 < pos.get('__width__', 9999) < 1000:
        W, H = (1150, 740)
    x, w = (50, W - 100)
    out = ['<screen name="MohammedAuto" position="center,center" size="%d,%d" backgroundColor="transparent" flags="wfNoBorder">' % (W, H), '<eLabel position="0,0" size="%d,%d" backgroundColor="panel" zPosition="-1" />' % (W, H), '<eLabel position="0,0" size="%d,4" backgroundColor="crimson" zPosition="1" />' % W, '<widget source="Title" render="Label" position="%d,26" size="%d,64" font="Title;44" foregroundColor="ivory" backgroundColor="panel" transparent="1" noWrap="1" zPosition="1" />' % (x, w), '<eLabel position="%d,104" size="%d,1" backgroundColor="line" zPosition="1" />' % (x, w)]

    def text(n, k, y, h, font, color, extra=''):
        attr = 'source="%s" render="Label"' % _xa(n) if k == 'static' else 'name="%s"' % _xa(n)
        return '<widget %s position="%d,%d" size="%d,%d" font="%s" foregroundColor="%s" backgroundColor="panel" transparent="1" zPosition="2"%s />' % (attr, x, y, w, h, font, color, extra)
    y = 120
    for n, k in above:
        out.append(text(n, k, y, 40, 'Semi;28', 'gold', ' noWrap="1"'))
        y += 46
    keysY = H - 56
    bottom = keysY - 16
    lows = []
    for i, (n, k) in enumerate(reversed(below)):
        last = i == len(below) - 1
        h = 76 if last else 36
        bottom -= h + 6
        lows.append((n, k, bottom, h, 'Regular;24' if last else 'Regular;22', 'smoke' if last else 'ivorydim', '' if last else ' noWrap="1"'))
    mainBottom = bottom - 14 if below else keysY - 20
    if lists:
        out.append('<widget name="%s" position="%d,%d" size="%d,%d" backgroundColor="panel" foregroundColor="ivory" backgroundColorSelected="selbg" foregroundColorSelected="selfg" scrollbarMode="showOnDemand" transparent="1" zPosition="2" />' % (_xa(main), x, y + 6, w, mainBottom - y - 6))
    else:
        out.append('<widget name="%s" position="%d,%d" size="%d,%d" font="Regular;26" foregroundColor="ivory" backgroundColor="panel" transparent="1" zPosition="2" />' % (_xa(main), x, y + 6, w, mainBottom - y - 6))
    if below:
        out.append('<eLabel position="%d,%d" size="%d,1" backgroundColor="line" zPosition="1" />' % (x, mainBottom + 6, w))
    for n, k, ty, h, font, color, extra in lows:
        out.append(text(n, k, ty, h, font, color, extra))
    step = w // 4
    for i, c in enumerate(('red', 'green', 'yellow', 'blue')):
        if c not in keys:
            continue
        n, k = keys[c]
        kx = x + i * step
        attr = 'source="%s" render="Label"' % _xa(n) if k == 'keyStatic' else 'name="%s"' % _xa(n)
        out.append('<eLabel position="%d,%d" size="18,18" backgroundColor="key%s" zPosition="1" />' % (kx, keysY + 11, c))
        out.append('<widget %s position="%d,%d" size="%d,40" font="Regular;24" foregroundColor="ivory" backgroundColor="panel" valign="center" transparent="1" noWrap="1" zPosition="2" />' % (attr, kx + 28, keysY, step - 40))
    for n, k in parts:
        if k == 'hidePix':
            out.append('<widget name="%s" position="0,1100" size="4,4" pixmap="%s/img/blank.png" alphatest="on" zPosition="-1" />' % (_xa(n), SKIN_DIR))
        elif k == 'hide':
            out.append('<widget name="%s" position="0,1100" size="4,4" font="Regular;10" transparent="1" zPosition="-1" />' % _xa(n))
    out.append('</screen>')
    return '\n'.join(out)

def _ours(names):
    try:
        import skin as S
    except Exception:
        return True
    for n in names:
        item = S.domScreens.get(n)
        if item:
            path = (item[1] if len(item) > 1 else '') or ''
            image_default = '/skin_default' in path or path.rstrip('/') == '/usr/share/enigma2'
            return not (image_default or '/Plugins/' in path)
    return False

def auto_window(screen, names):
    cls = screen.__class__
    tag = (cls.__module__, cls.__name__, tuple(names))
    if tag in _auto_off or [n for n in names if n.startswith(_CORE_PREFIXES)]:
        return None
    if _ours(names):
        return None
    parts = []
    for key in list(screen.keys()):
        parts.append((key, _kind(key, screen[key])))
    sig = tag + (tuple(parts),)
    name = _auto_cache.get(sig)
    if name:
        return name
    xml = plan_auto_screen(parts, _orig_positions(screen, names))
    if not xml:
        _auto_off.add(tag) if len(_auto_off) < 500 else None
        return None
    import skin as S
    from xml.etree.ElementTree import fromstring
    name = 'MohammedAuto_%d' % (len(_auto_cache) + 1)
    elem = fromstring(xml)
    elem.attrib['name'] = name
    S.domScreens[name] = (elem, SKIN_DIR + '/')
    _auto_cache[sig] = name
    return name
_KEYS4 = ('red', 'green', 'yellow', 'blue')
_keys_done = set()

def ensure_keys(screen, names):
    try:
        import skin as S
        from xml.etree.ElementTree import SubElement
    except Exception:
        return
    elem = None
    for n in names:
        item = S.domScreens.get(n)
        if item:
            if (item[1] or '').startswith(SKIN_DIR):
                elem = item[0]
            break
    if elem is None or id(elem) in _keys_done:
        return
    used = set()
    for w in elem.iter('widget'):
        used.add(w.attrib.get('name') or w.attrib.get('source') or '')
    if any(('key_' + c in used for c in _KEYS4)):
        _keys_done.add(id(elem))
        return
    keys = []
    for c in _KEYS4:
        k = 'key_' + c
        if k in screen:
            kind = _kind(k, screen[k])
            if kind in ('keyLabel', 'keyStatic'):
                keys.append((c, k, kind))
    if not keys:
        return
    try:
        w, h = [int(v) for v in elem.attrib.get('size', '0,0').split(',')]
    except ValueError:
        return
    pos = elem.attrib.get('position', '')
    if w < 700 or h < 300 or h > 1000 or (not pos.replace(' ', '').startswith('center')):
        _keys_done.add(id(elem))
        return
    for e in list(elem):
        if e.tag == 'eLabel' and e.attrib.get('size', '').replace(' ', '') == '%d,%d' % (w, h):
            e.attrib['size'] = '%d,%d' % (w, h + 56)
    elem.attrib['size'] = '%d,%d' % (w, h + 56)
    step = (w - 100) // 4
    for i, (c, k, kind) in enumerate(keys):
        x = 50 + i * step
        SubElement(elem, 'eLabel', {'position': '%d,%d' % (x, h + 15), 'size': '18,18', 'backgroundColor': 'key' + c, 'zPosition': '3'})
        a = {'position': '%d,%d' % (x + 28, h + 4), 'size': '%d,40' % (step - 40), 'font': 'Regular;24', 'foregroundColor': 'ivory', 'backgroundColor': 'panel', 'valign': 'center', 'transparent': '1', 'noWrap': '1', 'zPosition': '3'}
        if kind == 'keyStatic':
            a.update({'source': k, 'render': 'Label'})
        else:
            a['name'] = k
        SubElement(elem, 'widget', a)
    _keys_done.add(id(elem))
_CORE_PREFIXES = ('PluginBrowser', 'PluginDownloadBrowser', 'ChannelSelection', 'InfoBar', 'SecondInfoBar', 'Menu', 'menu_', 'EPGSelection', 'GraphMultiEPG', 'GraphicalEPG', 'MovieSelection', 'MoviePlayer', 'EventView', 'MessageBox', 'ChoiceBox', 'Volume', 'Mute', 'Standby', 'SimpleChannelSelection', 'SlimChannelSelection')
_win = {'ready': False, 'screens': {}, 'thread': None, 'dir': ''}
_OUR_FONTS = {'Regular': 'moh-regular.otf', 'Semi': 'moh-semibold.otf', 'Title': 'moh-title.otf', 'Fixed': 'moh-mono.ttf', 'Console': 'moh-mono.ttf'}

def _base_path():
    try:
        import skin as S
        name = getattr(S, 'DEFAULT_SKIN', '') or ''
    except Exception:
        return ''
    if not name or name.startswith('MohammedSkin') or 'skin_default' in name:
        return ''
    path = '/usr/share/enigma2/' + name
    return path if os.path.isfile(path) else ''

def _our_font_file(name):
    low = name.lower()
    if 'mono' in low or 'console' in low or 'fixed' in low or ('lcd' in low):
        f = 'moh-mono.ttf'
    elif 'title' in low or 'head' in low:
        f = 'moh-title.otf'
    elif 'bold' in low or 'semi' in low or 'medium' in low or ('black' in low):
        f = 'moh-semibold.otf'
    else:
        f = 'moh-regular.otf'
    return os.path.join(SKIN_DIR, 'fonts', f)

def _color_target(value, name=''):
    low = name.lower()
    for c in ('red', 'green', 'yellow', 'blue'):
        if c in low and ('key' in low or 'button' in low or 'btn' in low):
            return 'key' + c
    if 'select' in low or 'cursor' in low or 'focus' in low or ('highlight' in low):
        if 'fg' in low or 'fore' in low or 'text' in low or ('font' in low):
            return 'selfg'
        return 'selbg'
    v = value.strip().lstrip('#')
    if len(v) == 6:
        v = '00' + v
    try:
        a, r, g, b = (int(v[0:2], 16), int(v[2:4], 16), int(v[4:6], 16), int(v[6:8], 16))
    except ValueError:
        return None
    if a >= 240:
        return None
    hi, lo = (max(r, g, b), min(r, g, b))
    light = (hi + lo) / 510.0
    sat = 0 if hi == 0 else (hi - lo) / float(hi)
    if sat > 0.45 and 0.2 < light < 0.85:
        return 'crimson'
    if light < 0.22:
        return 'panel'
    if light > 0.8:
        return 'ivory'
    if light > 0.55:
        return 'ivorydim'
    return 'line' if light < 0.38 else 'smoke'

def _read_base(path):
    from xml.etree.ElementTree import parse
    base = os.path.dirname(path) + '/'
    screens, colors, fonts, aliases = ({}, {}, {}, {})
    todo, seen = ([path], set())
    while todo and len(seen) < 25:
        f = todo.pop(0)
        if f in seen or not os.path.isfile(f):
            continue
        seen.add(f)
        try:
            root = parse(f).getroot()
        except Exception as e:
            print('[MohammedSkin] windows %s: %s' % (f, e))
            continue
        for out in root.findall('output'):
            if out.attrib.get('id', '0') == '0':
                r = out.find('resolution')
                if r is not None and r.attrib.get('xres') and (not _win.get('res')):
                    _win['res'] = '%s,%s' % (r.attrib['xres'], r.attrib.get('yres', '720'))
        for inc in root.findall('include'):
            fn = inc.attrib.get('filename', '')
            if fn:
                if fn.startswith('/'):
                    todo.append(fn)
                else:
                    todo.append(base + fn if os.path.isfile(base + fn) else os.path.dirname(base.rstrip('/')) + '/' + fn)
        for c in root.iter('color'):
            if c.attrib.get('name') and c.attrib.get('value') and (',' not in c.attrib['value']):
                colors.setdefault(c.attrib['name'], c.attrib['value'])
        for fo in root.iter('font'):
            if fo.attrib.get('name') and fo.attrib.get('filename'):
                fonts.setdefault(fo.attrib['name'], fo.attrib.get('scale', '100'))
        for al in root.iter('alias'):
            if al.attrib.get('name') and al.attrib.get('font'):
                aliases.setdefault(al.attrib['name'], al.attrib)
        for s in root.findall('screen'):
            n = s.attrib.get('name')
            sid = s.attrib.get('id')
            if n and (not sid or sid == '0'):
                screens.setdefault(n, s)
    return (base, screens, colors, fonts, aliases)

def _load_win():
    try:
        path = _base_path()
        if not path:
            return
        base, screens, colors, fonts, aliases = _read_base(path)
        _win.update({'dir': base, 'screens': screens, 'colors': colors, 'fonts': fonts, 'aliases': aliases})
        print('[MohammedSkin] windows %s: %d ready' % (path, len(screens)))
    except Exception as e:
        print('[MohammedSkin] windows: %s' % e)
    finally:
        _win['ready'] = True

def _win_styles():
    if _win.get('styled'):
        return
    _win['styled'] = True
    try:
        import skin as S
        for name, value in _win.get('colors', {}).items():
            if name in S.colors:
                continue
            target = _color_target(value, name)
            if target == 'white' and 'white' not in S.colors:
                target = 'ivory'
            if target and target in S.colors:
                S.colors[name] = S.colors[target]
            else:
                try:
                    S.colors[name] = S.parseColor(value)
                except Exception:
                    pass
        try:
            from enigma import addFont
        except Exception:
            addFont = None
        for name, scale in _win.get('fonts', {}).items():
            if addFont and name not in _OUR_FONTS and (name not in ('Replacement', 'Subtitlefont', 'ArTitle', 'ArText', 'ArTextBold')):
                try:
                    addFont(to_s(_our_font_file(name)), to_s(name), int(scale) if str(scale).isdigit() else 100, False, 0)
                except Exception:
                    pass
        for name, a in _win.get('aliases', {}).items():
            if name not in S.fonts:
                try:
                    S.fonts[name] = (a['font'], int(a.get('size', 20)), int(a.get('height', 25)), int(a.get('width', 18)))
                except Exception:
                    pass
    except Exception as e:
        print('[MohammedSkin] window styles: %s' % e)
_KEYPIX = re.compile('(?i)(?:^|[/_-])(red|green|yellow|blue)\\d*(?:[_-]?(?:button|key|small|big|hd|fhd|panel|off|on|dot|btn|round|circle))?\\.(?:png|svg)$')
_FONT_SPEC = re.compile('^\\s*([^;]+);\\s*(\\d+)\\s*$')
_COLOR_ATTRS = ('foregroundColor', 'backgroundColor', 'foregroundColorSelected', 'backgroundColorSelected', 'borderColor', 'shadowColor', 'scrollbarSliderForegroundColor', 'scrollbarSliderBorderColor', 'scrollbarBackgroundColor', 'scrollbarForegroundColor', 'scrollbarBorderColor')
_LIST_RENDERS = ('Listbox', 'ChannelSelectionHorizontal')

def _our_font(spec, title=False):
    m = _FONT_SPEC.match(spec or '')
    if not m:
        return spec
    fam, size = (m.group(1).strip().lower(), m.group(2))
    if title:
        return 'Title;%s' % size
    if 'mono' in fam or 'console' in fam or 'fixed' in fam:
        return 'Fixed;%s' % size
    if 'bold' in fam or 'semi' in fam or 'medium' in fam or ('title' in fam) or ('head' in fam) or ('black' in fam):
        return 'Semi;%s' % size
    return 'Regular;%s' % size

def _wh(e):
    try:
        w, h = [int(v) for v in e.attrib.get('size', '0,0').split(',')]
        return (w, h)
    except ValueError:
        return (0, 0)
_OVERLAY_WORDS = ('subtitle', 'scart', 'standby', 'infobar', 'volume', 'mute', 'pvrstate', 'timeshiftstate', 'pip', 'display', 'summary', 'resolutionlabel', 'unhandledkey', 'rdsinfo', 'videowindow', 'screensaver', 'dimmer', 'fullscreen', 'seekbar', 'bufferindicator', 'lcd', 'vfd', 'oled', 'clock', 'notification', 'toast', 'osd3d', 'dish', 'permanent', 'player', 'quickzap', 'numberzap', 'videomode', 'preview')

def _has_background(elem, depth=0):
    bg = elem.attrib.get('backgroundColor', '')
    if depth == 0 and bg != 'transparent' and (not bg.lower().startswith('#ff')):
        return True
    W, H = _wh(elem)
    if not W and elem.attrib.get('position', '').strip() == 'fill':
        W, H = (1920, 1080)
    for e in elem:
        w, h = _wh(e)
        if e.tag in ('eLabel', 'ePixmap') and (not e.attrib.get('text')):
            if W and H and (w >= W * 0.6) and (h >= H * 0.4) or (not W and w >= 600 and (h >= 300)):
                if e.tag == 'ePixmap' or not e.attrib.get('backgroundColor', '').lower().startswith('#ff'):
                    return True
        if e.tag == 'panel' and depth < 4:
            pe = _win['screens'].get(e.attrib.get('name', ''))
            if pe is not None and _has_background(pe, depth + 1):
                return True
    return False

def _restyle(elem, panel=False):
    W, H = _wh(elem)
    if not W and elem.attrib.get('position', '').strip() == 'fill':
        W, H = [int(v) for v in (_win.get('res') or '1920,1080').split(',')]
    backed = panel or _has_background(elem)
    if not panel:
        elem.attrib['backgroundColor'] = 'transparent'
        elem.attrib['flags'] = 'wfNoBorder'
    for e in list(elem):
        tag = e.tag
        w, h = _wh(e)
        if tag == 'ePixmap':
            m = _KEYPIX.search(e.attrib.get('pixmap', ''))
            elem.remove(e)
            if m and w and h and (max(w, h) <= 140):
                try:
                    x, y = [int(v) for v in e.attrib.get('position', '0,0').split(',')]
                except ValueError:
                    continue
                d = 18
                dot = {'position': '%d,%d' % (x + 2, y + max(0, (h - d) // 2)), 'size': '%d,%d' % (d, d), 'backgroundColor': 'key' + m.group(1).lower(), 'zPosition': '1'}
                if e.attrib.get('objectTypes'):
                    dot['objectTypes'] = e.attrib['objectTypes']
                from xml.etree.ElementTree import Element
                elem.append(Element('eLabel', dot))
            continue
        if tag == 'eLabel':
            big = W and H and (w >= W * 0.6) and (h >= H * 0.4) or (panel and (not W) and (w >= 600) and (h >= 300))
            if big and (not e.attrib.get('text')):
                elem.remove(e)
                continue
            if e.attrib.get('text'):
                e.attrib['font'] = _our_font(e.attrib.get('font', 'Regular;24'))
                e.attrib['foregroundColor'] = 'ivorydim'
                e.attrib['backgroundColor'] = 'panel'
                e.attrib['transparent'] = '1'
            elif h and h <= 4 or (w and w <= 4):
                e.attrib['backgroundColor'] = 'line'
            else:
                c = e.attrib.get('backgroundColor', '')
                val = _win.get('colors', {}).get(c, c if c.startswith('#') else '')
                e.attrib['backgroundColor'] = 'crimson' if val and _color_target(val, c) == 'crimson' and (min(w or 0, h or 0) <= 12) else 'panel'
            for a in ('backgroundPixmap', 'pixmap'):
                e.attrib.pop(a, None)
            continue
        if tag == 'widget':
            a = e.attrib
            title = a.get('source') == 'Title'
            if 'font' in a:
                a['font'] = _our_font(a['font'], title)
            render = a.get('render', '')
            km = _KEYPIX.search(a.get('pixmap', '')) if render == 'Pixmap' else None
            if km:
                a['pixmap'] = SKIN_DIR + '/img/keydot_%s.png' % km.group(1).lower()
                a['alphatest'] = 'blend'
                continue
            is_list = render in _LIST_RENDERS or a.get('name') in ('list', 'config', 'menu', 'filelist', 'entries', 'menulist') or 'itemHeight' in a
            for k in ('selectionPixmap', 'selectionPixmapLarge', 'backgroundPixmap', 'scrollbarSliderPicture', 'scrollbarbackgroundPicture', 'scrollbarBackgroundPicture', 'sliderPixmap', 'itemCornerRadius', 'itemCornerRadiusSelected', 'cornerRadius'):
                a.pop(k, None)
            signal = [c for c in e.iter('convert') if c.attrib.get('type') in ('FrontendInfo', 'Frontend')] or a.get('source', '') in ('Frontend', 'session.FrontendStatus', 'FrontendStatus') or re.search('(?i)snr|agc|ber|signal', a.get('name', ''))
            if render in ('Progress', 'PositionGauge', '') and signal and (render or a.get('pixmap') or 'Bar' in a.get('name', '') or ('bar' in a.get('name', ''))):
                for k in ('backgroundPixmap', 'sliderPixmap'):
                    a.pop(k, None)
                a['pixmap'] = SKIN_DIR + '/img/signal_grad.png'
                a.pop('foregroundColor', None)
                a['backgroundColor'] = '#00302C28'
                continue
            if render == 'Progress' or render == 'PositionGauge':
                a.pop('pixmap', None)
                a['foregroundColor'] = 'crimson'
                a['backgroundColor'] = 'line'
                continue
            if is_list:
                a['foregroundColor'] = 'ivory'
                a['backgroundColor'] = 'panel'
                a['foregroundColorSelected'] = 'selfg'
                a['backgroundColorSelected'] = 'selbg'
                a['transparent'] = '1'
            elif 'font' in a or render in ('Label', 'FixedLabel', 'VRunningText', 'RunningText') or (not render and (not a.get('pixmap')) and (not a.get('pixmaps'))):
                a['foregroundColor'] = 'ivory' if title or 'font' not in a or int((_FONT_SPEC.match(a['font']) or [0, 0, '0'])[2]) >= 30 else 'ivorydim'
                a['backgroundColor'] = 'panel'
                a['transparent'] = '1'
                a.pop('backgroundColorSelected', None)
            for k in ('borderColor', 'shadowColor'):
                a.pop(k, None)
            continue
    try:
        from xml.etree.ElementTree import Element
        have = set((x.attrib.get('backgroundColor') for x in elem if x.tag == 'eLabel'))
        for e in list(elem):
            if e.tag != 'widget':
                continue
            nm = (e.attrib.get('name') or e.attrib.get('source') or '').lower()
            m = re.match('key_?(red|green|yellow|blue)$', nm)
            if not m or 'key' + m.group(1) in have or 'position' not in e.attrib:
                continue
            x, y = [int(v) for v in e.attrib['position'].split(',')]
            w, h = _wh(e)
            if w and h and (x >= 26):
                e.attrib['position'] = '%d,%d' % (x + 0, y)
                elem.append(Element('eLabel', {'position': '%d,%d' % (x - 24, y + max(0, (h - 18) // 2)), 'size': '18,18', 'backgroundColor': 'key' + m.group(1), 'zPosition': '1'}))
                have.add('key' + m.group(1))
    except Exception as ex:
        print('[MohammedSkin] key dots: %s' % ex)
    if not panel and W and H and backed:
        from xml.etree.ElementTree import Element
        elem.insert(0, Element('eLabel', {'position': '0,0', 'size': '%d,%d' % (W, H), 'backgroundColor': 'panel', 'zPosition': '-1'}))
        elem.insert(1, Element('eLabel', {'position': '0,0', 'size': '%d,4' % W, 'backgroundColor': 'crimson', 'zPosition': '1'}))
    return elem

def _register_win(name):
    import skin as S
    from copy import deepcopy
    src = _win['screens'].get(name)
    if src is None:
        return False
    _win_styles()
    elem = _restyle(deepcopy(src))
    todo = [elem]
    while todo:
        e = todo.pop()
        for p in e.iter('panel'):
            pn = p.attrib.get('name')
            if pn and pn in _win['screens'] and (not pn.startswith('msimg_')):
                new = 'msimg_' + pn
                p.attrib['name'] = new
                if new not in S.domScreens:
                    pe = _restyle(deepcopy(_win['screens'][pn]), panel=True)
                    S.domScreens[new] = (pe, _win['dir'])
                    todo.append(pe)
    res = _win.get('res')
    if res and res != '1920,1080':
        for e in [elem] + [S.domScreens[k][0] for k in list(S.domScreens) if k.startswith('msimg_')]:
            e.attrib.setdefault('resolution', res)
    S.domScreens[name] = (elem, _win['dir'])
    return True

def system_window(names):
    if not _win['ready']:
        th = _win.get('thread')
        if th is not None:
            th.join(10)
        if not _win['ready']:
            return None
    for n in names:
        if [w for w in _OVERLAY_WORDS if w in n.lower()]:
            return None
        if n.startswith(_CORE_PREFIXES):
            return None
        if n in _win['screens']:
            return n if _register_win(n) else None
    return None

def start_windows():
    if _win.get('thread') is None and (not _win['ready']):
        _win['thread'] = threading.Thread(target=_load_win, name='MohammedSkinWindows')
        _win['thread'].daemon = True
        _win['thread'].start()
_reader = []

def install_auto_windows():
    if _reader or not settings().get('fit_screens', True):
        return False
    try:
        import sys
        import skin as S
        orig = S.readSkin
    except Exception:
        return False

    def readSkin(screen, skin, names, desktop):
        try:
            if not isinstance(names, list):
                names = [names]
            small = desktop.size().width() < 1000
            overlay = [w for w in _OVERLAY_WORDS for n in names + [screen.__class__.__name__] if w in n.lower()]
            if not small and (not overlay):
                if not _ours(names):
                    own = [n for n in names if n == 'Setup' and _ours([n])]
                    if own:
                        ensure_keys(screen, own)
                        return orig(screen, skin, own + names, desktop)
                    got = system_window(names)
                    if got:
                        ensure_keys(screen, [got])
                        return orig(screen, skin, names, desktop)
                auto = auto_window(screen, names)
                if auto:
                    return orig(screen, skin, [auto] + names, desktop)
                ensure_keys(screen, names)
        except Exception as e:
            print('[MohammedSkin] auto window: %s' % e)
        return orig(screen, skin, names, desktop)
    start_windows()
    S.readSkin = readSkin
    for mod in list(sys.modules.values()):
        try:
            if getattr(mod, 'readSkin', None) is orig:
                mod.readSkin = readSkin
        except Exception:
            pass
    _reader.append(True)
    return True
_k9h = {'timer': None, 'tries': 0, 'shown': False, 'autoupdate_busy': False}

def _k9n():
    return ''.join((chr(c) for c in (79, 112, 101, 110, 83, 80, 65)))

def _k9j():
    try:
        from Screens.InfoBar import InfoBar
        return InfoBar.instance.session if InfoBar.instance else None
    except Exception:
        return None

def _k9k(latest, newer):
    # A new version installs by itself only while the receiver is starting up (the first minutes
    # after boot), never in the middle of watching: later checks leave it to the next start or to
    # the setup plugin, which updates as soon as it is opened.
    boot = time.time() - _k9h.get('t0', 0) < 15 * 60
    if not latest and boot and _k9h['timer'] is not None:
        _k9h['timer'].start(60 * 1000, True)  # the network is not up yet: look again in a minute
        return
    if not newer or not boot or _k9h['autoupdate_busy']:
        return
    # Only a really newer version, and each version is tried by itself once: the update restarts
    # the GUI, so it must never run again and again (a failed or half finished one is left to the
    # blue button in the setup plugin).
    if version_tuple(latest) <= max(version_tuple(SKIN_VERSION), version_tuple(package_version())):
        return
    mark = '/etc/enigma2/MohammedSkin.autoupdate'
    try:
        with open(mark) as f:
            last = f.read().split()
        if last and last[0] == latest:
            return
        if len(last) > 1 and time.time() - float(last[1]) < 3 * 3600:
            return  # at most one automatic update every three hours
    except Exception:
        pass
    try:
        with open(mark, 'w') as f:
            f.write('%s %d' % (latest, int(time.time())))
    except Exception:
        return  # cannot remember the try: better not to update by itself at all

    def work():
        _k9h['autoupdate_busy'] = True
        try:
            os.system(UPDATE_CMD)
        except Exception as e:
            print('[MohammedSkin] guard update: %s' % e)
        finally:
            _k9h['autoupdate_busy'] = False
    th = threading.Thread(target=work, name='MohammedSkinGuardUpdate')
    th.daemon = True
    th.start()

def _k9i():
    _k9h['timer'].start(20 * 60 * 1000, True)
    try:
        refresh_blocklist()
    except Exception:
        pass
    try:
        check_update(_k9k)
    except Exception:
        pass
    try:
        from Components.config import config
        if not config.skin.primary_skin.value.startswith('MohammedSkin'):
            return
    except Exception:
        return
    if _k9h['shown'] or not _k9a():
        return
    session = _k9j()
    _k9h['tries'] += 1
    if session is None:
        if _k9h['tries'] < 150:
            _k9h['timer'].start(4000, True)
        return
    _k9h['tries'] = 0
    _k9h['shown'] = True
    try:
        from Plugins.Extensions.MohammedSkin.plugin import _p4s
        _p4s(session)
        return
    except Exception as e:
        print('[MohammedSkin] guard notice: %s' % e)
    try:
        from Screens.MessageBox import MessageBox

        def done(*args):
            try:
                if _k9b():
                    restart_gui(session)
            except Exception as e:
                print('[MohammedSkin] guard original skin: %s' % e)
        nm = _k9n()
        session.openWithCallback(done, MessageBox, "This skin does not work with this image (%s).\nThe image's own skin will be restored and the GUI will restart.\n\n" % nm + 'السكن لا يعمل مع هذه الصورة (%s).' % nm, MessageBox.TYPE_INFO, timeout=15)
    except Exception as e:
        print('[MohammedSkin] guard message: %s' % e)

def _k9d():
    if _k9h['timer'] is not None:
        return
    try:
        from enigma import eTimer
        t = eTimer()
        try:
            t.callback.append(_k9i)
        except AttributeError:
            t.conn = t.timeout.connect(_k9i)
        _k9h['timer'] = t
        _k9h['t0'] = time.time()
        t.start(8000, True)
    except Exception as e:
        print('[MohammedSkin] guard: %s' % e)
_k9d()
