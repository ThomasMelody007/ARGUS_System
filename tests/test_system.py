import os
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch
from argus_system import monitor, management, storage, benchmarks, fps

class MonitorTests(unittest.TestCase):
    def test_live_metrics(self):
        d=monitor.fast_snapshot()
        self.assertTrue(0 <= d["cpu"] <= 100)
        self.assertTrue(0 <= d["ram"] <= 100)
        self.assertGreater(d["ram_total"],0)
    def test_gpu(self):
        d=monitor.parse_nvidia("RTX 5070, 68, 3200, 8192, 58, 555.1\nBroken, N/A, N/A, N/A, N/A, 1")
        self.assertEqual(d[0]["load"],68)
        self.assertEqual(d[0]["temperature"],58)
        self.assertIsNone(d[1]["load"])
        self.assertIsNone(monitor.number("NaN"))
    def test_engines(self):
        data=[{"Name":"pid_1_luid_0x0_0x1_phys_0_eng_0_engtype_3D","UtilizationPercentage":70},
              {"Name":"pid_2_luid_0x0_0x1_phys_0_eng_0_engtype_3D","UtilizationPercentage":40},
              {"Name":"pid_2_luid_0x0_0x1_phys_0_eng_1_engtype_Copy","UtilizationPercentage":50}]
        self.assertEqual(monitor.parse_gpu_engines(data),100)
        self.assertIsNone(monitor.parse_gpu_engines([]))
    def test_bytes(self):
        self.assertEqual(monitor.bytes_text(2**30),"1.0 GiB")

class FPSTests(unittest.TestCase):
    def test_fps_math_and_filter(self):
        text="Application,MsBetweenPresents\ngame.exe,10\ngame.exe,20\nother.exe,100\n"
        self.assertEqual(fps.parse_csv(text,"game.exe")["fps"],66.7)
        self.assertIsNone(fps.parse_csv(text,"none.exe"))
        self.assertEqual(fps.parse_csv("Application,FrameTime\ngame.exe,16\n")["fps"],62.5)
    def test_stale_capture(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"test.csv"
            p.write_text("Application,FrameTime\ngame.exe,16\n",encoding="utf-8")
            self.assertEqual(fps.read_live(p)["fps"],62.5)
            os.utime(p,(time.time()-60,time.time()-60))
            self.assertIsNone(fps.read_live(p))
    def test_partial_and_bad_rows(self):
        self.assertIsNone(fps.parse_csv("Application,FrameTime\ngame.exe,NaN\n"))
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"capture.csv"
            p.write_text("Application,FrameTime\ngame.exe,10\ngame.exe,9",encoding="utf-8")
            self.assertEqual(fps.read_live(p)["fps"],100)

class StorageTests(unittest.TestCase):
    def test_scan_and_limits(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp);(p/"folder").mkdir()
            (p/"folder"/"file").write_bytes(b"x"*123);(p/"other").write_bytes(b"x"*42)
            data=storage.scan_folder(p)
            self.assertEqual(dict(data["sizes"]),{"folder":123,"(files in root)":42})
            self.assertTrue(storage.scan_folder(p,limit=1)["truncated"])
            self.assertTrue(storage.scan_folder(p,cancelled=lambda:True)["truncated"])
    def test_benchmark(self):
        with tempfile.TemporaryDirectory() as tmp:
            d=benchmarks.run_suite(tmp,duration=0.06,size_mib=1)
            self.assertEqual(len(d),4)
            self.assertTrue(all(v>0 for v in d.values()))
            self.assertEqual(list(Path(tmp).iterdir()),[])
        with self.assertRaises(ValueError):benchmarks.run_suite(size_mib=100)

class ManagementTests(unittest.TestCase):
    def test_settings(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"nested"/"settings.json"
            with patch.object(management,"SETTINGS",path):
                self.assertEqual(management.settings(),{})
                management.save({"restore_plan":"abc"})
                self.assertEqual(management.settings()["restore_plan"],"abc")
    def test_plans(self):
        text="Power Scheme GUID: 381b4222-f694-41f0-9685-ff5bb260df2e  (Balanced) *\nPower Scheme GUID: 8c5e7fda-e8bf-4a96-9a85-a6e23a8c635c  (High performance)"
        rows=management.parse_plans(text)
        self.assertEqual(len(rows),2)
        self.assertTrue(rows[0]["active"]);self.assertFalse(rows[1]["active"])
        with patch.object(management,"plans",return_value=rows):
            with self.assertRaises(ValueError):management.apply_plan("00000000-0000-0000-0000-000000000000")
    def test_readonly_startup(self):
        with self.assertRaises(ValueError):management.set_startup({"editable":False},False)

if __name__=="__main__":unittest.main()
