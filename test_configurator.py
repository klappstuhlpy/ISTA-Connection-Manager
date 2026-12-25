"""Run with: python -m unittest"""
import tempfile
import unittest
from pathlib import Path

from ista_configurator import adapter, ediabas, enet, locate

INI = (
    "; Interface = STD:OBD (comment)\r\n"
    "[Configuration]\r\nInterface        =STD:OBD\r\nSimulation = 0\r\n"
    "[TCP]\r\nRemoteHost = LMUC203404\r\n"
    "[XEthernet]\r\nRemoteHost =\r\nHeader\r\nHeaderFormat = 0\r\n"
)


class IniTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.ini = Path(tmp.name) / "EDIABAS.ini"
        self.obd = Path(tmp.name) / "obd.ini"
        self.ini.write_bytes(INI.encode("latin-1"))
        self.obd.write_bytes(b"[OBD]\r\nPort=Com4\r\n[UNIT_A]\r\nPort=Com2\r\n")

    def switch(self, mode):
        return list(ediabas.switch_steps(mode, [self.ini]))

    def test_steps_are_announced_before_writing(self):
        steps = ediabas.switch_steps("STD:OBD", [self.ini])
        self.assertEqual(next(steps)[:2], (1, 2))
        self.assertIn(b"Port=Com4", self.obd.read_bytes())
        self.assertEqual(next(steps)[:2], (2, 2))
        self.assertIn(b"Port=Com4", self.obd.read_bytes())
        self.assertEqual(list(steps), [])
        self.assertIn(b"Port=Com1", self.obd.read_bytes())

    def test_enet_changes_only_what_it_should(self):
        self.switch("ENET")
        expected = (
            INI.replace("=STD:OBD", "=ENET")
            .replace("RemoteHost =\r\nHeader\r\n", "RemoteHost =Autodetect\r\n")
        )
        self.assertEqual(self.ini.read_bytes().decode("latin-1"), expected)
        self.assertIn(b"Port=Com4", self.obd.read_bytes())

    def test_obd_sets_com_port_and_keeps_first_backup(self):
        self.switch("ENET")
        self.switch("STD:OBD")
        self.assertEqual(ediabas.read_interfaces([self.ini]), {self.ini: "STD:OBD"})
        self.assertEqual(self.obd.read_bytes(), b"[OBD]\r\nPort=Com1\r\n[UNIT_A]\r\nPort=Com2\r\n")
        self.assertEqual(Path(f"{self.ini}.bak").read_bytes(), INI.encode("latin-1"))

    def test_missing_section_and_no_files(self):
        self.ini.write_bytes(b"; empty")
        self.switch("ENET")
        self.assertEqual(ediabas.read_interfaces([self.ini]), {self.ini: "ENET"})
        with self.assertRaises(FileNotFoundError):
            list(ediabas.switch_steps("ENET", [self.ini.with_name("nope.ini")]))


class LocateTest(unittest.TestCase):
    def test_scan_remember_and_warn(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ini = root / "EC-APPS" / "INPA" / "BIN" / "EDIABAS.INI"
            custom = root / "custom" / "EDIABAS.ini"
            for path in (ini, custom):
                path.parent.mkdir(parents=True)
                path.write_text("[Configuration]\nInterface=ENET\n")
            self.assertEqual(len(locate.scan([root])), 1)
            self.assertEqual(len(locate.scan([root], str(custom.parent))), 2)

            store = root / "settings" / "files.json"
            locate.save(store, [ini, custom])
            self.assertEqual(locate.load(store), [ini, custom])
            self.assertEqual(locate.load(root / "none.json"), [])

            custom.unlink()
            notes = ediabas.warnings([ini, custom])
            self.assertEqual(notes[0], f"Missing: {custom}")
            self.assertIn("obd.ini", notes[1])
            self.assertIn("No EDIABAS.ini", ediabas.warnings([])[0])


class EnetTest(unittest.TestCase):
    def test_status(self):
        router = enet.Nic("Ethernet", False, True, ("192.168.1.5",))
        virtual = enet.Nic("vEthernet", False, True, ("172.19.64.1",))
        dongle = enet.Nic("Ethernet 5", True, False, ("169.254.1.2",))
        onboard = enet.Nic("Ethernet", False, True, ("169.254.9.9",))
        self.assertIn("not plugged in", enet.status([router, virtual])[0])
        self.assertIn("no link", enet.status([router, dongle])[1])
        self.assertTrue(enet.status([dongle._replace(up=True)])[2])
        self.assertTrue(enet.status([onboard])[2])
        self.assertIn("not a car", enet.status([dongle._replace(up=True, ips=("192.168.1.9",))])[1])

        self.assertIsNone(enet.suggest([router], False))
        self.assertEqual(enet.suggest([dongle], False)[0], "ENET")
        self.assertEqual(enet.suggest([dongle], True)[0], "STD:OBD")
        self.assertEqual(enet.suggest([dongle._replace(up=True)], True)[0], "ENET")


class AdapterTest(unittest.TestCase):
    def test_problems(self):
        good = adapter.Adapter("a", "COM1", 1)
        reset = adapter.Adapter("b", "COM5", 16)
        ports = {r"\Device\VCP0": "COM5"}
        self.assertEqual(adapter.present([good, reset], ports), [reset])
        self.assertEqual(adapter.problems([good]), [])
        self.assertEqual(len(adapter.problems([reset])), 2)
        self.assertTrue(adapter.fixable([reset]))
        self.assertFalse(adapter.fixable([]))

    def test_elevated_script(self):
        script = adapter.elevated_script(r"FTDIBUS\VID_0403+PID_6001+A50285BIA\0000")
        self.assertIn("/d COM1 /f", script)
        self.assertIn("LatencyTimer /t REG_DWORD /d 1 /f", script)
        with self.assertRaises(RuntimeError):
            adapter.elevated_script(r"FTDIBUS\VID_0403'; calc; '\0000")


if __name__ == "__main__":
    unittest.main()
