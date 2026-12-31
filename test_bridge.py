import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock
import bridge


class Template(unittest.TestCase):
    def test_unique(self):
        with TemporaryDirectory() as d:
            a, b = (json.loads(bridge.export(Path(d)).read_text("utf8"))["macro"] for _ in range(2))
        self.assertNotEqual(a["m_GUID"], b["m_GUID"])
        self.assertNotEqual(a["m_triggerList"], b["m_triggerList"])
        self.assertNotIn("https://", json.dumps(a))
        self.assertTrue(a["m_constraintList"][0]["m_screenOn"])
        for action in a["m_actionList"][2::2]:
            rules = action["m_constraintList"]
            self.assertEqual(rules[0]["m_packageNameList"], ["tv.danmaku.bili"])
            self.assertTrue(rules[0]["m_foreground"] and rules[1]["m_screenOn"])

    def test_action(self):
        self.assertEqual(bridge.validate({"action": bridge.ACTION}), bridge.PLAN)
        for msg in (None, {}, [], {"action": "other"}, {"action": bridge.ACTION, "url": "test"}):
            with self.assertRaises(ValueError):
                bridge.validate(msg)

    def test_request(self):
        factory = Mock()
        client = factory.return_value
        client.getresponse.return_value.status = 200
        url = "https://" + bridge.HOST + "/dummy-device/Bili0123456789abcdef"
        bridge.deliver(url, factory)
        client.request.assert_called_once_with("GET", "/dummy-device/Bili0123456789abcdef")
        client.getresponse.return_value.status = 302
        with self.assertRaises(ValueError):
            bridge.deliver(url, factory)
        self.assertEqual(client.request.call_count, 2)
        factory.reset_mock()
        for invalid in (url.replace("https", "http"), url+"?key=x", url+"#z", url.replace(".com", ".com.evil"), url+"/extra"):
            with self.assertRaises(ValueError):
                bridge.deliver(invalid, factory)
        factory.assert_not_called()
