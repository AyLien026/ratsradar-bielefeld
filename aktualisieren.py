#!/usr/bin/env python3
"""RatsRadar: öffentliche SessionNet-Daten abrufen; keine externen Pakete nötig."""
import argparse, concurrent.futures, datetime as dt, html, json, re, sys, time
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin
from urllib.request import urlopen, Request
BASE='https://anwendungen.bielefeld.de/bi/'
ROOT=Path(__file__).resolve().parent
GROUPS={'Schul- u. Sportausschuss':'Schule & Sport','Jugendhilfeausschuss':'Kita & Familie','Kinder- und Jugendrat':'Kinder & Jugend','Bezirksvertretung Heepen':'Heepen & Altenhagen','Rat der Stadt Bielefeld':'Rat & Finanzen','Finanz- und Personalausschuss':'Rat & Finanzen','Beirat für Behindertenfragen':'Inklusion','Sozial- und Gesundheitsausschuss':'Soziales','Ausschuss für Umwelt und Klimaschutz':'Umwelt & Energie','Stadtentwicklungsausschuss':'Stadtentwicklung','Bielefelder Klimabeirat':'Umwelt & Energie','Betriebsausschuss Immobilienservicebetrieb':'Stadtentwicklung'}
FOCUS={'Schule & Sport':r'schul|sport|schwimm|bäder|sporthall|turnhall|sportunterricht|ganztag|ogs|mensa|schulweg','Kita & Familie':r'kita|kindertag|familienzentrum|familienbüro|frühe hilfen|chancenkita|betreuungszeit|herforder straße|lehmstich|villa wundervoll','Heepen & Altenhagen':r'heepen|altenhagen|baumheide|brake|wellbach','Inklusion':r'inklusion|behinder|eingliederungshilfe|förderbedarf|barrierefrei|förderschul','Rat & Finanzen':r'haushalt|gebühr|grundsteuer|satzung|finanzierung|fördermittel','Umwelt & Energie':r'photovoltaik|solar|klima|energiewende|wärmeplan|strom|wärmeversorgung'}
class Tables(HTMLParser):
 def __init__(self): super().__init__(convert_charrefs=True); self.rows=[]; self.row=None;self.cell=None;self.a=None;self.ign=0
 def handle_starttag(self,tag,attrs):
  a=dict(attrs)
  if tag in ('script','style'): self.ign+=1
  if tag=='tr': self.row=[]
  elif tag in ('td','th') and self.row is not None: self.cell={'parts':[],'links':[]};self.row.append(self.cell)
  elif tag=='a' and self.cell is not None: self.a={'href':a.get('href',''),'parts':[]};self.cell['links'].append(self.a)
  elif tag in ('br','p','div','li') and self.cell is not None:self.cell['parts'].append(' ')
 def handle_endtag(self,tag):
  if tag in ('script','style'): self.ign=max(0,self.ign-1)
  elif tag=='a':self.a=None
  elif tag in ('td','th'):self.cell=None;self.a=None
  elif tag=='tr' and self.row is not None:
   for c in self.row:
    c['text']=clean(' '.join(c.pop('parts')))
    for a in c['links']:a['text']=clean(' '.join(a.pop('parts')))
   self.rows.append(self.row);self.row=None;self.cell=None;self.a=None
 def handle_data(self,data):
  if self.ign:return
  if self.cell is not None:self.cell['parts'].append(data)
  if self.a is not None:self.a['parts'].append(data)
def clean(s):return ' '.join(s.split())
def fetch(url):
 if not url.startswith(BASE):raise ValueError('Unzulässige Quelle')
 req=Request(url,headers={'User-Agent':'RatsRadar-Bielefeld/1.0 (persoenlicher Ratsinformationsmonitor)'})
 with urlopen(req, timeout=25) as r:
  if not r.geturl().startswith(BASE):raise ValueError('Unerwartete Weiterleitung')
  body=r.read(8_000_000).decode(r.headers.get_content_charset() or 'utf-8',errors='replace')
 p=Tables();p.feed(body);return p.rows

def iso(s):
 m=re.search(r'(\d{2})\.(\d{2})\.(\d{4})',s)
 return f'{m[3]}-{m[2]}-{m[1]}' if m else ''
def links(row):return [a for c in row for a in c['links']]
def url(a):return urljoin(BASE,a['href'])
def day(s):return dt.date.fromisoformat(s)
def topics(title,group):
 tags=[k for k,p in FOCUS.items() if re.search(p,title,re.I)]
 default=GROUPS[group]
 if default not in tags:tags.append(default)
 return tags

def parse_calendar(rows):
 out=[];date=''
 for row in rows:
  if len(row)<2:continue
  date=iso(row[0]['text']) or date
  if not date:continue
  all_links=links(row); group=None; href=None
  for a in all_links:
   if 'si0057.asp?' in a['href'] and a['text'] in GROUPS:group=a['text'];href=url(a);break
  if not group:
   for g in GROUPS:
    if row[1]['text'].startswith(g):group=g;break
  if group:
   out.append({'date':date,'group':group,'category':GROUPS[group],'url':href,'details':row[1]['text'][len(group):].strip(),'published':bool(href)})
 return out

def parse_agenda(meeting):
 rows=fetch(meeting['url']);items=[]
 for row in rows:
  if len(row)<2:continue
  top=row[0]['text'];t=row[1]['text']
  if not re.match(r'^Ö\s*\d',top) or not t:continue
  if re.match(r'^(Mitteilungen|Anfragen|Anträge|Sonstiges|Öffentliche Sitzung.*|Beschlüsse aus vorangegangenen Sitzungen.*|Genehmigung der Niederschrift.*|Genehmigung des öffentlichen Teils.*|Fragestunde.*|Einwohnerfragen|Mündliche Einwohnerfragen|Schriftliche Einwohnerfragen)$',t.split('Beschluss:')[0].strip(),re.I):continue
  status='Tagesordnungspunkt'; title=t
  if 'Beschluss:' in t:title,status=t.split('Beschluss:',1);status=clean(status)
  title=clean(title)
  if not title:continue
  docs=[];seen=set();vorlage=''
  if len(row)>2:vorlage=row[2]['text']
  for a in links(row):
   if ('getfile.asp?' in a['href'] or 'vo0050.asp?' in a['href']) and a['text'] and url(a) not in seen:
    seen.add(url(a));docs.append({'label':a['text'],'url':url(a)})
  tags=topics(title,meeting['group'])
  items.append({'id':meeting['url'].split('=')[-1]+'-'+top,'title':title,'top':top,'date':meeting['date'],'group':meeting['group'],'tags':tags,'status':status,'ref':vorlage,'url':meeting['url'],'docs':docs})
 return items

def load_old():
 p=ROOT/'daten.json'
 return json.loads(p.read_text()) if p.exists() else {}
def save(data):
 if data['errors']:raise RuntimeError(str(data['errors']))
 for i in data['items']:
  for k in ['brief','first_seen','new','changed']:i.pop(k,None)
 (ROOT/'daten.json').write_text(json.dumps(data,ensure_ascii=False,indent=1))
def main():
 ap=argparse.ArgumentParser();ap.add_argument('--date',help='Stichtag YYYY-MM-DD (nur für Test/Archiv)');ap.add_argument('--max-meetings',type=int,default=22);args=ap.parse_args()
 today=day(args.date) if args.date else dt.date.today();start=today.replace(day=1);start=(start-dt.timedelta(days=1)).replace(day=1)
 cal=BASE+f'si0046.asp?__canz=4&__cjahr={start.year}&__cmonat={start.month}&__cselect=147456&__osidat=a&__osisb=a'
 print('Lese öffentlichen Sitzungskalender …',flush=True)
 meets=parse_calendar(fetch(cal));dedup={}
 for m in meets:dedup[(m['date'],m['group'],m['url'] or m['details'])]=m
 meets=list(dedup.values())
 recent=[m for m in meets if m['url'] and day(m['date'])>=today-dt.timedelta(days=55)]
 priority={'Schul- u. Sportausschuss':0,'Jugendhilfeausschuss':0,'Bezirksvertretung Heepen':0,'Rat der Stadt Bielefeld':1,'Beirat für Behindertenfragen':1,'Kinder- und Jugendrat':1}
 recent.sort(key=lambda m:(priority.get(m['group'],2),-day(m['date']).toordinal()));recent=recent[:max(1,min(30,args.max_meetings))]
 print(f'{len(meets)} Termine; prüfe {len(recent)} veröffentlichte Tagesordnungen …',flush=True)
 errors=[]; collected=[];ok=0
 # Maximal zwei gleichzeitige Abrufe; ausschließlich öffentliche Sitzungsseiten.
 with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
  fs={pool.submit(parse_agenda,m):m for m in recent}
  for f in concurrent.futures.as_completed(fs):
   m=fs[f]
   try:collected.extend(f.result());ok+=1
   except Exception as e:errors.append(f"{m['date']} {m['group']}: {e}")
 if not ok or not collected:raise RuntimeError('Keine Tagesordnungen erkannt; bisherige Daten unverändert.')
 old=load_old();old_items={i['id']:i for i in old.get('items',[])};stamp=dt.datetime.now().astimezone().isoformat(timespec='minutes')
 for i in collected:
  prev=old_items.get(i['id'])
  if prev and prev.get('brief') and prev['docs']==i['docs'] and prev['title']==i['title']:i['brief']=prev['brief']
  i['first_seen']=prev.get('first_seen',stamp) if prev else stamp;i['changed']=bool(prev and any(i.get(k)!=prev.get(k) for k in ('title','status','docs','ref')));i['new']=bool(old_items and not prev)
 # Bei Teilausfällen und nicht erneut erfassten Sitzungen Archiv beibehalten.
 merged={**{k:v for k,v in old_items.items() if v['url'] not in {m['url'] for m in recent}},**{i['id']:i for i in collected}}
 data={'updated':stamp,'reference_date':str(today),'calendar_url':cal,'items':sorted(merged.values(),key=lambda i:(i['date'],i['id']),reverse=True),'meetings':sorted(meets,key=lambda i:i['date']),'errors':errors,'checked':ok,'total_checked':len(recent),'note':'Öffentliche SessionNet-Tagesordnungen, automatisch kategorisiert. Keine vollständige PDF-Inhaltsanalyse.'}
 save(data);print(f"Fertig: {len(data['items'])} Tagesordnungspunkte, {ok} Sitzungen geprüft, {len(errors)} Fehler.")
if __name__=='__main__':
 try: main()
 except Exception as e: print('Aktualisierung fehlgeschlagen: '+str(e),file=sys.stderr);sys.exit(1)
