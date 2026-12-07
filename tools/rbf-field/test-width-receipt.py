"""Exercise the JavaScript receipt producer against the Python scorer, offline."""
import importlib.util
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

import numpy as np

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("scorer", HERE/"decoder-width-score.py")
scorer = importlib.util.module_from_spec(spec)
spec.loader.exec_module(scorer)


class TestReceipt(unittest.TestCase):
    def test_cross_language_and_mismatches(self):
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            original = np.ones((2,1024),dtype="<f4")
            returned = original*2
            predictions = [dict(term="A",text="café\n一"),dict(term="B",text="β")]
            rows = b'[{"term":"A"},{"term":"B"}]'
            (work/"bank").write_bytes(original.tobytes())
            (work/"returned").write_bytes(returned.tobytes())
            (work/"rows").write_bytes(rows)
            (work/"preds").write_text(json.dumps(predictions))
            code = """
              import fs from 'node:fs';
              import {widthReceipt} from './width-receipt.mjs';
              const read=name=>fs.readFileSync(process.argv[1]+'/'+name);
              console.log(JSON.stringify(widthReceipt('ambient',JSON.parse(read('preds')),
                  read('bank'),read('rows'),read('returned'))));
            """
            receipt = subprocess.check_output(["node","--input-type=module","-e",code,tmp],cwd=HERE)
            args = [work,"ambient",predictions,original,returned,rows]
            with self.assertRaisesRegex(ValueError,"receipt mismatch"):
                scorer.verify_receipt(*args)
            for arm in ("ambient","48"):
                (work/f"returned-{arm}.receipt.json").write_bytes(receipt)
            scorer.verify_receipt(*args)
            for i,value in [(1,"48"),(2,predictions[::-1]),(2,[dict(term="A",text="edited"),predictions[1]]),
                            (3,original+1),(4,returned+1),(5,rows+b" ")]:
                changed = args.copy()
                changed[i] = value
                with self.subTest(argument=i), self.assertRaisesRegex(ValueError,"receipt mismatch"):
                    scorer.verify_receipt(*changed)


if __name__ == "__main__":
    unittest.main()
