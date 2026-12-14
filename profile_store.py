import json,os,tempfile
from pathlib import Path
from audio import presets
def validate(data):
    for k in ('side','sleep'):
        if type(data[k])!=bool:raise ValueError('Invalid '+k)
    for k,lo,hi in [('volume',0,23),('bright',0,100),('minutes',1,90)]:
        if type(data[k])!=int or not lo<=data[k]<=hi:raise ValueError('Invalid '+k)
    if data['eq'] not in presets or data['led'] not in ('Hardware','On','Off'):
        raise ValueError('Invalid preset')
    return data

def atomic(path,text):
    path.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(mode='w',dir=path.parent,delete=False) as f:
        f.write(text)
        f.flush()
        os.fsync(f.fileno())
    os.replace(f.name,path)

def save(path,data):
    atomic(path,json.dumps(validate(data),indent=2)+'\n')

def read(path):
    return validate(json.loads(path.read_text()))

def changed(profile,current):
    return {k:v for k,v in profile.items() if k!='startup' and current.get(k)!=v}
