from compare import diff
import unittest, io


class Comparison(unittest.TestCase):
    def run_diff(self, a, b):
        return list(diff(io.StringIO(a), io.StringIO(b), "id"))

    def test_order(self):
        self.assertFalse(self.run_diff("id,x\n1,a\n2,b", "x,id\nb,2\na,1"))

    def test_changes(self):
        results = self.run_diff('id,x\n1,"a,b"\n3,d', "id,x\n1,c\n2,d")
        self.assertEqual(results[0]["before"], "a,b")
        self.assertIn("added", results[1])
        self.assertIn("removed", results[2])

    def test_duplicate(self):
        self.assertRaises(ValueError, self.run_diff, "id\n1\n1", "id")
