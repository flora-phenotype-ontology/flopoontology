import re,sys
M={13:16,14:17,15:19,16:20,17:21,18:22,19:23}
P='/mnt/data2/leechuck/flopoontology/paper/flopovision/'
for f in ('main.tex','supplement.tex'):
    s=open(P+f).read(); n=[0]
    def rep(m):
        a=int(m.group(3)); out=m.group(1)+m.group(2)+str(M.get(a,a))
        if m.group(4):
            b=int(m.group(6)); out+=m.group(5)+str(M.get(b,b))
        if M.get(a,a)!=a or (m.group(4) and M.get(int(m.group(6)),0)): n[0]+=1
        return out
    s2=re.sub(r'(Notes?)([~ ])(\d+)(( and[~ ])(\d+))?',rep,s)
    open(P+f,'w').write(s2); print(f,n[0])
