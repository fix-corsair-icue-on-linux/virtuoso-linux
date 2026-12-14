"""Small headset silhouette tinted by charge level, with a charging bolt."""
from pathlib import Path
from PIL import Image, ImageDraw

def color(level):
    if level is None:
        return (150,160,174)
    stops = [(0,(239,55,66)),(15,(255,72,57)),(30,(255,148,30)),
             (50,(255,206,45)),(75,(145,211,49)),(100,(34,202,105))]
    level=max(0,min(100,level))
    for (lo,a),(hi,b) in zip(stops,stops[1:]):
        if level<=hi:
            return tuple(round(x+(y-x)*(level-lo)/(hi-lo)) for x,y in zip(a,b))

def render(level,charging):
    img=Image.new('RGBA',(128,128))
    d=ImageDraw.Draw(img)
    tint=color(level)
    d.arc((8,6,119,119),180,360,fill=tint,width=18)
    for x in (8,92):
        d.rounded_rectangle((x,57,x+27,113),radius=9,fill=tint)
    if charging and level is not None:
        points=[(66,33),(86,33),(68,64),(86,64),(49,120),(57,82),(40,82)]
        d.line(points+[points[0]],fill='#182331',width=7,joint='curve')
        d.polygon(points,fill='#fff6bd')
    return img.resize((64,64),Image.Resampling.LANCZOS)

def icon_path(level=None,charging=False):
    cache=Path.home()/'.cache/virtuoso/icons'
    cache.mkdir(parents=True,exist_ok=True)
    percent=None if level is None else int(level)
    path=cache/f'headset-{percent}-{int(charging)}.png'
    if not path.exists():
        render(percent,charging).save(path)
    return str(path)
