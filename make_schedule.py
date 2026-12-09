import json, datetime as dt
spec = {e['id']: e for e in json.load(open('./shorts.json'))}
AS = "https://apps.apple.com/us/app/fileroom/id6769040956"
GP = "https://play.google.com/store/apps/details?id=app.fileroom"
RAW = "https://raw.githubusercontent.com/Shrayyef/fileroom-shorts/main/out/{}.mp4"
TAG = {'open-rar': 'rar', 'open-7z': '7zip', 'zip-password': 'zip', 'pdf-unlock': 'pdf', 'pdf-split': 'pdf',
       'mkv-mp4': 'mkv', 'avi-mp4': 'avi', 'gif-mp4': 'gif', 'mov-mp4': 'mov'}
# priority = search volume; one reel per topic per day before repeating a topic
ORDER = ['open-rar', 'zip-password', 'mkv-mp4', 'open-7z', 'avi-mp4', 'gif-mp4', 'pdf-unlock', 'pdf-split', 'mov-mp4']
LOC_ORDER = ['en', 'ru', 'ja', 'es', 'de', 'tr', 'ko', 'it', 'fr', 'ar', 'pt-BR']
ASIA = {'ja', 'ko'}
def loc(i): return '-'.join(i.split('-')[2:]) or 'en'
reels = sorted([i for i in spec if '-'.join(i.split('-')[:2]) in ORDER],
               key=lambda i: (LOC_ORDER.index(loc(i)), ORDER.index('-'.join(i.split('-')[:2]))))
# rounds: one reel per language, each picking its highest-volume topic left
by_loc = {l: sorted([i for i in reels if loc(i) == l], key=lambda i: ORDER.index('-'.join(i.split('-')[:2]))) for l in LOC_ORDER}
seq = []
while any(by_loc.values()):
    for l in LOC_ORDER:
        if by_loc[l]: seq.append(by_loc[l].pop(0))
asia = [i for i in seq if loc(i) in ASIA]; west = [i for i in seq if loc(i) not in ASIA]
start = dt.datetime(2026, 12, 9, 15, tzinfo=dt.timezone.utc)
rows, day = [], 0
while asia or west:
    d = start + dt.timedelta(days=day)
    if west: rows.append((d, west.pop(0)))                              # 15:00 UTC = 18:00 Istanbul
    nxt = (asia or west)
    if nxt: rows.append((d + dt.timedelta(hours=12), nxt.pop(0)))       # 03:00 UTC = 12:00 Tokyo
    day += 1
out = []
for when, i in rows:
    e = spec[i]; l = loc(i); topic = '-'.join(i.split('-')[:2])
    cta = e['cta'].rsplit('. ', 1)[0] if '. ' in e['cta'] else e['cta'].split('。')[0]
    cap = f"{e['hook']} {e['title']}.\n\n{cta}\nApp Store: {AS}\nGoogle Play: {GP}\n\n#Fileroom #{TAG[topic]} #iPhone"
    out.append({'when_utc': when.isoformat(), 'id': i, 'lang': l, 'video_url': RAW.format(i),
                'yt_title': f"{e['title']} #Shorts", 'caption': cap})
json.dump(out, open('./schedule.json', 'w'), ensure_ascii=False, indent=2)
for o in out: print(o['when_utc'][:16], o['lang'], o['id'])
print(len(out))
