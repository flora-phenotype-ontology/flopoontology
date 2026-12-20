import re
P='/mnt/data2/leechuck/flopoontology/paper/flopovision/'
m=open(P+'main.tex').read(); body=m[:m.index('\\section*{Methods}')]
first={}
for x in re.finditer(r'Notes?[~ ](\d+)(?: and[~ ](\d+))?',m):
    for g in x.groups():
        if g and int(g) not in first: first[int(g)]=(x.start(), 'main text' if x.start()<len(body) else 'Methods or later')
order=[k for k,_ in sorted(first.items(),key=lambda kv:kv[1][0])]
print('first citations in main.tex, in order:',order); print('in numerical order:',order==sorted(order),'; all first cited before Methods:',all(v[1]=='main text' for v in first.values()))
s=open(P+'supplement.tex').read(); heads=[int(x) for x in re.findall(r'\\suppsection\{Supplementary Note (\d+):',s)]
print('note headings:',heads,'consecutive:',heads==list(range(1,len(heads)+1))); print('cited but no heading:',sorted(set(first)-set(heads)),'heading never cited in main:',sorted(set(heads)-set(first)))
for x in re.finditer(r'Notes?[~ ](\d+)',s):
    if int(x.group(1)) not in heads: print('bad ref in supplement',x.group(0))
figs=re.findall(r'\\ref\{(fig:[^}]+)\}',body); seen=[]; [seen.append(f) for f in figs if f not in seen]
labs=re.findall(r'\\label\{(fig:[^}]+)\}',m); print('main figures first cited:',seen,'defined order:',labs,'match:',seen==labs)
for doc,t in (('supplement',s),):
    labs=re.findall(r'\\label\{((?:fig|tab):[^}]+)\}',t); pos={l:t.index('\\label{'+l+'}') for l in labs}
    for kind in ('fig','tab'):
        refs=[]; [refs.append(r) for r in re.findall(r'\\ref\{('+kind+r':[^}]+)\}',t) if r not in refs]
        d=[l for l in labs if l.startswith(kind)]; r2=[r for r in refs if r in d]
        print(doc,kind,'labels',len(d),'first-cited order equals numbering:',r2==[l for l in d if l in r2],'uncited:',[l for l in d if l not in refs])
