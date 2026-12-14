import os, sys, signal, fcntl, queue, traceback
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import tkinter as tk
from tkinter import ttk
import gi
gi.require_version('Gtk','3.0')
gi.require_version('XApp','1.0')
from gi.repository import Gtk, XApp, GLib
from profile_store import read,save,changed,atomic
from tray_icon import icon_path
from receiver import Receiver,mixer
from audio import Equalizer,presets,pactl

home=Path.home()
folder=home/'.config/virtuoso'
folder.mkdir(exist_ok=True,parents=True)
lock=open(folder/'app.pid','a+')
try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
except BlockingIOError:
    lock.seek(0)
    pid=int(lock.read())
    if b'app.py' in Path(f'/proc/{pid}/cmdline').read_bytes():os.kill(pid,signal.SIGUSR1)
    sys.exit()
signal.signal(signal.SIGUSR1,signal.SIG_IGN)
lock.seek(0);lock.truncate();lock.write(str(os.getpid()));lock.flush()
desktop=home/'.local/share/applications/virtuoso.desktop'
startup=home/'.config/autostart/virtuoso.desktop'
prefs=folder/'settings.json'
eq=Equalizer()
pool=ThreadPoolExecutor(1)
events=queue.Queue()
led_mode=None

def inspect(full):
    with Receiver() as r:
        level,state=r.battery()
        values={}
        if full:
            values.update(r.settings())
            values.update(mixer())
    return level,state,values

def lighting(choice):
    global led_mode
    with Receiver() as r:
        if choice=='Hardware':
            if led_mode is not None:r.set(3,led_mode)
            led_mode=None
            return
        current_session = led_mode is None or r.get(3)!=2
        if current_session:led_mode=None
        if led_mode is None:
            current=r.get(3)
            if current not in (1,2):raise OSError('Unknown lighting mode')
            if current==1:r.set(3,2)
            led_mode=current
        # The receiver carries three RGB zones in separate R, G and B planes.
        # Use a fixed white source for the earcup RGB and let property 2 set brightness.
        try:
            frame=bytes([6,0,9,0,0,0,255,0,0,255,128,255 if choice=='On' else 0,255,0,0])
            # A lighting handle can survive hardware mode and app restarts.
            try:
                r.exchange(frame)
            except OSError as err:
                if 'status 3)' not in str(err):raise
                r.exchange(bytes([13,0,1]))
                r.exchange(frame)
        except Exception:
            r.set(3,led_mode);led_mode=None
            raise

def write_settings(changes):
    props={}
    if 'bright' in changes:props[2]=changes['bright']*10
    if 'sleep' in changes:props[13]=int(changes['sleep'])
    if 'minutes' in changes:props[14]=changes['minutes']*60000
    if props:
        with Receiver() as r:r.update(props)
    if 'side' in changes or 'volume' in changes:mixer(changes)
    if 'led' in changes:lighting(changes['led'])
    if 'eq' in changes:
        eq.apply(changes['eq'])
    
def login(enabled):
    if enabled:
        atomic(startup,desktop.read_text().replace('run"','run" --tray'))
    else:startup.unlink(missing_ok=True)

def commit(current):
    profile=current.copy()
    enabled=profile.pop('startup')
    profile['minutes']=int(profile['minutes'])
    old=saved.copy()
    old['minutes']=int(old['minutes'])
    delta=changed(profile,old)
    if 'bright' in delta and profile['led']!='Hardware':
        delta['led']=profile['led']
    write_settings(delta)
    result=inspect(True)
    if any(profile[k]!=result[2][k] for k in ('minutes','sleep','bright')):
        raise OSError('Headset settings changed. Reload and retry.')
    login(enabled)
    save(prefs,profile)
    return result

def restore():
    data=inspect(True)
    actual=dict(data[2],led='Hardware',eq=eq.name)
    if not prefs.exists():
        save(prefs,actual)
        return data
    profile=read(prefs)
    if eq.proc and eq.proc.poll() is not None:
        eq.close()
        actual['eq']=eq.name
    delta=changed(profile,actual)
    if delta:
        write_settings(delta)
        data=inspect(True)
    return data

def submit(fn,cb):
    def done(f):
        events.put((cb,f))
    pool.submit(fn).add_done_callback(done)

GLib.set_prgname('virtuoso')
root=tk.Tk(className='Virtuoso')
root.withdraw()
root.title('Virtuoso')
root.resizable(False,False)
root.configure(bg='#f4f6fa')
style=ttk.Style()
style.theme_use('clam')
bg='#f4f6fa';ink='#17283b';muted='#54677a';blue='#185ac1'
root.option_add('*Font','{DejaVu Sans} 10')
style.configure('.',background=bg,foreground=ink,font=('DejaVu Sans',10))
style.configure('TButton',padding=(11,6),borderwidth=0,background='#e2e8ef')
style.map('TButton',background=[('active','#d6e0ed')])
style.configure('Apply.TButton',foreground='white',background=blue)
style.map('Apply.TButton',background=[('disabled','#8194ad'),('active','#134ca7')])
style.configure('TCheckbutton',background=bg)
style.map('TCheckbutton',background=[('active',bg)])
style.configure('TCombobox',padding=5)
style.map('TCombobox',fieldbackground=[('readonly','white')])
style.configure('TSpinbox',padding=5)
style.configure('TScale',background=blue,troughcolor='#d8e1ee',sliderlength=16)
panel=ttk.Frame(root,padding=(22,18,22,18));panel.pack()
panel.columnconfigure(1,weight=1)
def put(w,row,col=0,span=1,sticky='w',pad=6):
    w.grid(row=row,column=col,columnspan=span,sticky=sticky,pady=pad)
    return w
def label(text,row):
    return put(ttk.Label(panel,text=text,width=18),row)
def line(row):put(ttk.Separator(panel),row,0,3,'ew',10)
put(ttk.Label(panel,text='VIRTUOSO',font=('DejaVu Sans',15,'bold')),0)
battery=tk.StringVar(value='Connecting…')
put(ttk.Label(panel,textvariable=battery,foreground=blue,font=('DejaVu Sans',11,'bold')),0,1,2,'e')
line(1)
v={k:tk.BooleanVar() for k in ('side','sleep','startup')}
v.update(volume=tk.IntVar(),bright=tk.IntVar(),minutes=tk.StringVar(value='10'),
         eq=tk.StringVar(value='Pure Direct'),led=tk.StringVar(value='Hardware'))
v['startup'].set(startup.exists())
def combo(key,items,row):
    return put(ttk.Combobox(panel,textvariable=v[key],values=list(items),state='readonly',width=23),row,1,2,'ew')
label('Equalizer',2);combo('eq',presets,2)
def check(k,title,row):
    put(ttk.Checkbutton(panel,variable=v[k],text=title),row,0,3)
def slider(k,maximum,row,fmt):
    display=tk.StringVar()
    def change(*_):
        display.set(fmt(v[k].get()))
    v[k].trace_add('write',change);change()
    scale=tk.Scale(panel,variable=v[k],from_=0,to=maximum,orient='horizontal',resolution=1,
                   length=152,showvalue=False,bg=bg,activebackground=blue,highlightthickness=0,
                   troughcolor='#d6dfec',bd=0,width=12,sliderlength=16)
    put(scale,row,1,1,'ew')
    put(ttk.Label(panel,textvariable=display,width=8,anchor='e'),row,2,1,'e')
check('side','Sidetone',3)
label('Sidetone level',4);slider('volume',23,4,lambda x:f'{2*x-42:+d} dB')
line(5)
label('RGB brightness',6);slider('bright',100,6,lambda x:f'{x}%')
label('Mic LED',7);combo('led',['Hardware','On','Off'],7)
put(ttk.Label(panel,text='Manual mic LED mode uses white earcup lights.',foreground=muted,font=('DejaVu Sans',9)),8,0,3,pad=1)
line(9)
check('sleep','Automatic standby',10)
label('Idle time (min)',11)
put(ttk.Spinbox(panel,from_=1,to=90,width=6,textvariable=v['minutes']),11,1)

line(12)
check('startup','Start in tray at login',13)
note=tk.StringVar(value='Reading headset…')
put(ttk.Label(panel,textvariable=note,foreground=muted,wraplength=390,justify='left'),14,0,3,'ew',8)
buttons=ttk.Frame(panel);put(buttons,15,0,3,'ew')
tray=XApp.StatusIcon.new()
tray.set_name('virtuoso')
tray.set_icon_name(icon_path())
tray.set_label('—')
tray.set_tooltip_text('Virtuoso • Connecting')
tray.set_visible(True)
saved={}
busy=False
closing=False
connected=False
restoring=False
def snapshot():
    return {k:x.get() for k,x in v.items()}
def display(data,error,full,applied=False):
    global saved,busy,connected,restoring
    was_restoring=restoring
    if full:busy=restoring=False
    if error:
        if not applied:
            connected=False
            tray.set_icon_name(icon_path())
            tray.set_label('—');tray.set_tooltip_text('Virtuoso • '+str(error))
            battery.set('Unavailable')
        note.set(('Check settings: ' if applied else '')+str(error))
        applybtn.configure(state='normal' if saved and not busy and not was_restoring else 'disabled')
        return
    level,state,values=data
    pct=f'{level:g}%'
    title=pct+('  ·  Charging' if state==1 else '')
    tray.set_icon_name(icon_path(level,state==1))
    battery.set(title);tray.set_label(f'{int(level)}%')
    tray.set_tooltip_text('Virtuoso • '+title)
    if full:
        connected=True
        for k,x in values.items():v[k].set(x)
        if was_restoring:v['led'].set(read(prefs)['led'])
        v['startup'].set(startup.exists())
        v['eq'].set(eq.name)
        saved=snapshot()
        applybtn.configure(state='normal')
        note.set('Saved and applied.' if applied else ('Profile loaded.' if was_restoring else 'Connected via wireless receiver'))
        if eq.name!='Pure Direct' and pactl('get-default-sink')!='virtuoso_eq':
            note.set('Select Virtuoso EQ as your sound output to use the preset.')
    elif not connected and not busy:refresh(True)
def refresh(recover=False):
    global busy,restoring
    if busy or closing:return
    busy=True
    note.set('Reading headset…');applybtn.configure(state='disabled')
    restoring=recover or not connected
    submit(restore if restoring else lambda:inspect(True),lambda d,e:display(d,e,True))
def apply():
    global busy
    if busy or not saved:return
    current=snapshot()
    minutes=current['minutes'].strip()
    if not (minutes.isascii() and minutes.isdigit() and len(minutes)<=2 and 1<=int(minutes)<=90):
        note.set('Enter a standby time from 1 to 90 minutes.');return
    current['minutes']=minutes
    busy=True
    note.set('Applying settings…');applybtn.configure(state='disabled')
    submit(lambda:commit(current),lambda d,e:display(d,e,True,True))
def show(*args):
    root.deiconify();root.lift();root.focus_force()
    if not connected:refresh()
def cleanup():
    try:eq.close()
    finally:
        if led_mode is not None:lighting('Hardware')
def quitapp(*args):
    global closing
    if closing:return
    closing=True
    tray.set_visible(False);root.withdraw()
    submit(cleanup,lambda d,e:root.destroy())
def poll():
    if not busy and not closing:
        if not connected:refresh(True)
        else:submit(lambda:inspect(False),lambda d,e:display(d,e,False))
    root.after(15000,poll)
def pump():
    context=GLib.MainContext.default()
    for _ in range(20):
        if not context.pending():break
        context.iteration(False)
    root.after(60,pump)
    while not events.empty():
        cb,f=events.get()
        err=f.exception()
        if err:traceback.print_exception(err)
        cb(None if err else f.result(),err)
ttk.Button(buttons,text='Quit',command=quitapp).pack(side='left')
applybtn=ttk.Button(buttons,text='Apply',style='Apply.TButton',command=apply,state='disabled')
applybtn.pack(side='right')
ttk.Button(buttons,text='Hide',command=root.withdraw).pack(side='right',padx=7)
ttk.Button(buttons,text='Reload',command=refresh).pack(side='right')
root.protocol('WM_DELETE_WINDOW',root.withdraw)
root.bind('<Escape>',lambda e:root.withdraw())
tray.connect('activate',show)
menu=Gtk.Menu()
for text,func in [('Settings',show),('Quit',quitapp)]:
    item=Gtk.MenuItem(label=text);item.connect('activate',func);menu.append(item)
menu.show_all();tray.set_secondary_menu(menu)
signal.signal(signal.SIGUSR1,lambda *_:root.after_idle(show))
signal.signal(signal.SIGTERM,lambda *_:root.after_idle(quitapp))
pump();refresh()
if '--tray' not in sys.argv:show()
root.after(15000,poll)
root.mainloop()
pool.shutdown()
