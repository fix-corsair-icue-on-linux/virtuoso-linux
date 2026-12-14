import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock
from receiver import Receiver
from profile_store import save,read,changed
from tray_icon import color

class Tests(unittest.TestCase):
    def test_battery(self):
        r=Receiver()
        r.get=Mock(side_effect=[980,1])
        self.assertEqual(r.battery(),(98,1))
        self.assertNotEqual(color(0),color(100))

    def test_idle_time(self):
        r=Receiver()
        r.get=Mock(side_effect=[0,1,0,1200000,1,400,1200000])
        self.assertEqual(r.settings(),dict(bright=40,sleep=True,minutes=20))

    def test_brightness_only(self):
        profile=dict(bright=40,sleep=True,minutes=20,side=True,volume=23,eq='Pure Direct',led='Off')
        with TemporaryDirectory() as d:
            path=Path(d)/'profile.json'
            save(path,profile)
            self.assertEqual(changed(read(path),dict(profile,bright=0)),{'bright':40})
