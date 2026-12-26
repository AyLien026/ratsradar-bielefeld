import json,re,xml.etree.ElementTree as ET
from pathlib import Path
s=Path('template.html').read_text()
d=json.loads(Path('daten.json').read_text())
k=s.index('const [news,all,meet,xml]=')+len('const [news,all,meet,xml]=')
old,n=json.JSONDecoder().raw_decode(s[k:])
news=old[0]
rows=[[i['title'],i['top']+' '+i['ref'],i['group'],i['date'],i['url'],i['url'],i['status']] for i in d['items']]
meet=[[m['date'],m['details'],m['group']] for m in d['meetings'] if m['date']>=d['reference_date']]
assert rows and all(x[4].startswith('https://anwendungen.bielefeld.de/bi/si0057.asp?__ksinr=') and x[4].split('=')[-1].isdigit() for x in rows)
r=ET.Element('rss',version='2.0');c=ET.SubElement(r,'channel')
for key,v in dict(title='RatsRadar Bielefeld',link='https://anwendungen.bielefeld.de/bi/',description='Öffentliche Tagesordnungspunkte in Auswahl').items():ET.SubElement(c,key).text=v
for h,t,g,date,u,v,status in rows[:100]:
 i=ET.SubElement(c,'item')
 for key,val in dict(title=h,description=' · '.join([date,g,t,status]),link=u).items():ET.SubElement(i,key).text=val
 ET.SubElement(i,'guid',isPermaLink='false').text=u+'#'+t+'-'+status
xml=ET.tostring(r,encoding='unicode')
s=s[:k]+json.dumps([news,rows,meet,xml]).replace('<','\\u003c')+s[k+n:]
s=re.sub('Unabhängige Vorschau · Auswahl vom .*?</small>',f"Unabhängig · Abruf {d['updated']} · {d['checked']} Sitzungen geprüft · Auswahl</small>",s)
s=s.replace('let tab=3','let tab=1').replace('<title>','<meta name="robots" content="noindex,nofollow"><link rel="alternate" type="application/rss+xml" href="feed.xml"><title>').replace('die zwölf Kurzmeldungen dieser Ausgabe','bis zu 100 Tagesordnungspunkte').replace('Kurzmeldungen\',','Kurzmeldungen 12/26\',').replace('Wer bringt was in den Rat?', 'Rat vom 17.12.2026 · Archiv').replace('Ratsmitglieder und Funktionen','Ratsmitglieder und Funktionen · Stand 26.12.2026')
Path('public').mkdir(exist_ok=True)
Path('public/index.html').write_text(s)
Path('public/feed.xml').write_text(xml)
ET.parse('public/feed.xml')
print(len(rows),'TOPs,',len(meet),'Termine')
