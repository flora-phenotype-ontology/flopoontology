import json,urllib.request,time,html,re
out=[]
def tex(s):
    s=html.unescape(re.sub(r'<[^>]+>','',s)); s=re.sub(r'\s+',' ',s).strip()
    for a,b in (('&','\\&'),('%','\\%'),('_','\\_'),('#','\\#'),('–','--'),('—','--'),('‐','-'),('‘','`'),('’',"'"),('“','``'),('”',"''"),('°','$^\\circ$'),('\u00a0',' ')): s=s.replace(a,b)
    return s
for l in open('dois.txt'):
    k,d=l.split()
    try:
        r=urllib.request.Request('https://api.crossref.org/works/'+urllib.request.quote(d),headers={'User-Agent':'bibfetch/1.0'})
        m=json.load(urllib.request.urlopen(r,timeout=40))['message']
    except Exception as e:
        print('FAIL',k,d,e); continue
    au=m.get('author',[]); names=[]
    for a in au[:6]:
        ini=''.join(p[0] for p in re.split(r'[ \-.]+',a.get('given','')) if p); names.append((a.get('family',a.get('name',''))+' '+ini).strip())
    A=', '.join(names)+(', et al' if len(au)>6 else '')
    t=tex(m.get('title',[''])[0]).rstrip('.'); j=tex((m.get('container-title') or [''])[0]); y=(m.get('published-print') or m.get('published') or m.get('issued'))['date-parts'][0][0]
    v=m.get('volume',''); i=m.get('issue',''); p=(m.get('page') or m.get('article-number') or '').replace('-','--')
    loc=v+(f'({i})' if i else '')+(':'+p if p else '')
    if j: s=f"\\bibitem{{{k}}} {tex(A)}. {t}. \\emph{{{j}}} {loc}, {y}. doi:{d}."
    else: s=f"\\bibitem{{{k}}} {tex(A)}. {t}. {tex(m.get('publisher',''))}, {y}. doi:{d}."
    out.append(s); time.sleep(0.2)
open('bib_new.tex','w').write('\n'.join(out)+'\n'); print(len(out))
