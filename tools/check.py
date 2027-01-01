"""[check]: no machine paths in any file; every assembly source has its page in docs/asm, and every
routine that is called is described there; the links between the documents exist."""
import glob,os,re,sys
bad=[]
files=[f for p in ('*.md','*.sh','src/*','tools/*.*','docs/*.md','docs/asm/*.md','data/README.md') for f in glob.glob(p)]
for f in files:
    s=open(f).read()
    if f!='tools/check.py':
        for m in re.findall(r'(?<![\w.])/(?:home|root|opt|mnt|media|tmp|Users)/[\w./-]*',s):bad.append(f'{f}: {m}')
    if f.endswith('.md'):
        for t in re.findall(r'\]\(([^)#]+)(?:#[^)]*)?\)',s):
            if '://' not in t and not os.path.exists(os.path.join(os.path.dirname(f),t)):bad.append(f'{f}: no {t}')
for f in glob.glob('src/*.asm'):
    page='docs/asm/'+os.path.basename(f)+'.md'
    if not os.path.exists(page):bad.append(f'{f}: no page');continue
    doc=''.join(open(p).read() for p in glob.glob('docs/asm/*.md'))
    for r in set(re.findall(r'^\s*call (?:n?[zc],)?([a-z]\w*)',open(f).read(),re.M)):
        if f'`{r}`' not in doc:bad.append(f'{f}: {r} is not described')
print('\n'.join(bad));print('[check]','DIVERGED' if bad else 'VERIFIED');sys.exit(bool(bad))
