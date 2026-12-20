import re,sys
f=sys.argv[1] if len(sys.argv)>1 else '/mnt/data2/leechuck/flopoontology/paper/flopovision/main.tex'
s=open(f).read()
def clean(t):
    t=re.sub(r'(?m)^%.*$','',t); t=re.sub(r'~?\\cite\{[^}]*\}','',t); t=re.sub(r'\\(ref|label)\{[^}]*\}','X',t)
    t=re.sub(r'\\(sub)?section\*\{([^}]*)\}',r'\2',t); t=re.sub(r'\\url\{[^}]*\}','URL',t)
    t=re.sub(r'\\[a-zA-Z]+\*?',' ',t); t=re.sub(r'[{}$]','',t); t=t.replace('~',' ').replace('\\,','')
    return [w for w in t.split() if re.search(r'[A-Za-z0-9]',w)]
ab=s[s.index('\\begin{abstract}')+16:s.index('\\end{abstract}')]
body=s[s.index('\\end{abstract}')+14:s.index('\\section*{Methods}')]
print('abstract',len(clean(ab)),'main text',len(clean(body)))
for h in re.split(r'(?=\\subsection\*|\\section\*)',body):
    print('  ',len(clean(h)),h.strip()[:70].replace('\n',' '))
