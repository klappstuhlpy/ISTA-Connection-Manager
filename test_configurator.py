"""Run with: python -m unittest"""
import tempfile
import unittest
from pathlib import Path

from ista_configurator import adapter, ediabas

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

    def test_enet_changes_only_what_it_should(self):
        ediabas.switch("ENET", [self.ini], self.obd)
        expected = (
            INI.replace("=STD:OBD", "=ENET")
            .replace("RemoteHost =\r\nHeader\r\n", "RemoteHost =Autodetect\r\n")
        )
        self.assertEqual(self.ini.read_bytes().decode("latin-1"), expected)
        self.assertIn(b"Port=Com4", self.obd.read_bytes())

    def test_obd_sets_com_port_and_keeps_first_backup(self):
        ediabas.switch("ENET", [self.ini], self.obd)
        ediabas.switch("STD:OBD", [self.ini], self.obd)
        self.assertEqual(ediabas.read_interfaces([self.ini]), {self.ini: "STD:OBD"})
        self.assertEqual(self.obd.read_bytes(), b"[OBD]\r\nPort=Com1\r\n[UNIT_A]\r\nPort=Com2\r\n")
        self.assertEqual(Path(f"{self.ini}.bak").read_bytes(), INI.encode("latin-1"))

    def test_missing_section_and_no_files(self):
        self.ini.write_bytes(b"; empty")
        ediabas.switch("ENET", [self.ini], self.obd)
        self.assertEqual(ediabas.read_interfaces([self.ini]), {self.ini: "ENET"})
        with self.assertRaises(FileNotFoundError):
            ediabas.switch("ENET", [self.ini.with_name("nope.ini")], self.obd)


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
