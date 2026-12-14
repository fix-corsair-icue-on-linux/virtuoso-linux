import os, json, subprocess, time, tempfile
from pathlib import Path
eq=json.loads(Path(__file__).with_name('eq.json').read_text())
presets=eq['gains_db']
def pactl(*cmd):
    return subprocess.check_output(['pactl',*cmd],text=True,timeout=3).strip()
def sink():
    for line in pactl('list','short','sinks').splitlines():
        if 'virtuoso_wireless' in line.lower():return line.split()[1]
    raise OSError('Wireless audio output unavailable')

def graph(name,target):
    gains=presets[name]
    nodes=[dict(type='builtin',name=f'b{i}',label='bq_peaking',control={'Freq':float(f),'Q':1.414,'Gain':float(g)})
           for i,(f,g) in enumerate(zip(eq['frequencies_hz'],gains))]
    links=[{'output':f'b{i}:Out','input':f'b{i+1}:In'} for i in range(9)]
    nodes.append(dict(type='builtin',name='trim',label='mixer',control={'Gain 1':10**(-max(gains)/20)}))
    links.append({'output':'b9:Out','input':'trim:In 1'})
    graph={'nodes':nodes,'links':links,'outputs':['trim:Out'],'inputs':['b0:In']}
    args={'node.description':'Virtuoso EQ','media.name':'Virtuoso EQ','audio.channels':2,
          'audio.position':['FL','FR'],'filter.graph':graph,
          'capture.props':{'node.name':'virtuoso_eq','media.class':'Audio/Sink'},
          'playback.props':{'node.name':'virtuoso_eq_out','node.passive':True,'target.object':target,'node.dont-fallback':True}}
    base=Path('/usr/share/pipewire/filter-chain.conf').read_text()
    i=base.rfind(']')
    return base[:i]+json.dumps({'name':'libpipewire-module-filter-chain','args':args})+'\n]\n'

class Equalizer:
    proc=None
    name='Pure Direct'
    def close(self):
        if self.proc:
            try:
                if pactl('get-default-sink')=='virtuoso_eq':pactl('set-default-sink',self.target)
            finally:
                self.proc.terminate()
                self.proc.wait(timeout=3)
                self.proc=None
                self.name='Pure Direct'
    def apply(self,name,activate=True):
        self.close()
        if name=='Pure Direct':return
        self.target=sink()
        default=pactl('get-default-sink')
        with tempfile.NamedTemporaryFile(mode='w',suffix='.conf') as f:
            f.write(graph(name,self.target));f.flush()
            self.proc=subprocess.Popen(['pipewire','-c',f.name])
            for _ in range(30):
                time.sleep(.1)
                if self.proc.poll() is not None:break
                if any(s.split()[1]=='virtuoso_eq' for s in pactl('list','short','sinks').splitlines()):
                    self.name=name
                    if activate and default==self.target:pactl('set-default-sink','virtuoso_eq')
                    return
            self.close()
            raise OSError('PipeWire could not create the EQ output')
