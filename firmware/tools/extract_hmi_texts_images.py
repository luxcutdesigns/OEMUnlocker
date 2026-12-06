# OEMUnlocker — (c) Realslow.7 — 7.wolslaeR   (copied from sandbox/tools; paths set by extract_emulator_data.py)
"""Texts and pictures of every HMI app for the sandbox MMI.

  py -3 extract_hmi_texts_images.py
    -> sandbox/web/hmi/fw/texts_en.json   {module: [string, ...]}   (text id = module * 10000 + index)
    -> sandbox/web/hmi/fw/img/<id>.png      every lsd image (image id = file name; id // 10000 = module)
    -> sandbox/web/hmi/fw/modules.json      {module: resource folder}
Text renames the packages make on the car (sandbox/text_renames.json, Car strings) are applied so the
sandbox shows what the car shows.
"""
import json, os, re, shutil, sys, zipfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from langdata import read_strings

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, '..', '..'))
FW = os.path.join(ROOT, 'work', 'firmware_extract', 'app70', 'eso', 'hmi', 'lsd')
OUT = os.path.join(ROOT, 'sandbox', 'web', 'hmi', 'fw')
TEXT_RENAMES = None   # optional {carStrings:{idx:text}} file; the stock profile applies none


def main():
    os.makedirs(os.path.join(OUT, 'img'), exist_ok=True)
    apps = json.load(open(os.path.join(OUT, 'apps.json'))) if os.path.exists(os.path.join(OUT, 'apps.json')) else {}
    z = zipfile.ZipFile(os.path.join(FW, 'jars', 'lang_data.zip'))
    folders = {}
    for n in z.namelist():
        m = re.match(r'resources/([^/]+)/strings_en_US\.data$', n)
        if m: folders[m.group(1)] = n
    # module -> folder: from the screens each app's factory builds (screen id // 10000), else from the images
    mod2folder = {}
    for app, info in apps.items():
        cand = [f for f in folders if f.lower().startswith(('hmi' + app).lower())]
        for mod in info.get('modules', []):
            if cand: mod2folder[mod] = cand[0]
    imgdir = os.path.join(FW, 'images')
    for f in os.listdir(imgdir):
        p = os.path.join(imgdir, f)
        if not os.path.isdir(p): continue
        mods = {int(x[:-4]) // 10000 for x in os.listdir(p) if x[:-4].isdigit()}
        for mod in mods:
            if mod not in mod2folder and f in folders: mod2folder[mod] = f
    texts = {}
    for mod, f in sorted(mod2folder.items()):
        texts[str(mod)] = read_strings(z.read(folders[f]))[0]
    # the car's renamed Car texts
    tr = TEXT_RENAMES or ''
    car = next((m for m, f in mod2folder.items() if f == 'HMICarMIBHigh3D'), None)
    if os.path.exists(tr) and car is not None:
        for k, v in json.load(open(tr)).get('carStrings', {}).items():
            if int(k) < len(texts[str(car)]): texts[str(car)][int(k)] = v
    json.dump(texts, open(os.path.join(OUT, 'texts_en.json'), 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    json.dump({str(k): v for k, v in sorted(mod2folder.items())}, open(os.path.join(OUT, 'modules.json'), 'w'), indent=1)
    # pictures
    n = 0; clash = 0
    for f in os.listdir(imgdir):
        p = os.path.join(imgdir, f)
        if not os.path.isdir(p): continue
        for x in os.listdir(p):
            if not x.endswith('.png'): continue
            dst = os.path.join(OUT, 'img', x)
            if os.path.exists(dst) and os.path.getsize(dst) != os.path.getsize(os.path.join(p, x)): clash += 1
            shutil.copyfile(os.path.join(p, x), dst); n += 1
    print('modules:', {k: v for k, v in sorted(mod2folder.items())})
    print('texts:', {k: len(v) for k, v in texts.items()}, '| images copied:', n, 'id clashes:', clash)


if __name__ == '__main__':
    main()
