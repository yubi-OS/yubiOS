"""Offline checks for exact source transport, vector rounding and bare inference."""

import base64
import hashlib
import io
import tempfile
import unittest
import zlib
from contextlib import redirect_stderr
from pathlib import Path
from unittest.mock import Mock, patch

import numpy as np
import ssm_codec as codec
import vector_codec as rbf

TEXT = "\ufeffWho sent what?\r\n\tZoë → 李: e\u0301, é. 🦊\0\r\n"


def tagged(body):
    return body + hashlib.sha256(body).digest()


class Transport(unittest.TestCase):
    def setUp(self):
        self.v = np.random.default_rng(54).normal(size=1024).astype("<f4")
        self.v[:3] = [0, -0.0, 1e-45]

    def test_exact_binary_and_printable(self):
        expected = self.v.tobytes()
        for source in ("", TEXT, "\n", "é" * (codec.MAX_TEXT // 2)):
            packet = codec.pack(source, self.v)
            text, row = codec.unpack(packet)
            self.assertEqual(text.encode(), source.encode())
            self.assertEqual(expected, row.tobytes())
        armored = codec.armor(self.v)
        self.assertTrue(armored.isascii() and armored.isprintable())
        self.assertEqual(armored, codec.armor(self.v))
        self.assertEqual(expected, codec.unarmor(armored).tobytes())

    def test_compact_rounding(self):
        for row in (
            self.v,
            self.v * np.float32(1e-45),
            self.v * np.float32(1e37),
            self.v * 0,
        ):
            packet = codec.pack(TEXT, row, compact=True)
            self.assertEqual(len(packet), 4096)
            text, restored = codec.unpack(packet)
            self.assertEqual(text, TEXT)
            self.assertEqual(restored.dtype, np.dtype("<f4"))
            peak = float(np.max(np.abs(row)))
            bound = peak * (0.5 / 32767 + np.finfo(np.float32).eps) + 2**-150
            self.assertLessEqual(np.max(np.abs(row.astype(float) - restored)), bound)
            self.assertEqual(float(np.max(np.abs(restored))), peak)

    def test_oversize_refused(self):
        noisy = base64.b64encode(np.random.default_rng(0).bytes(4096)).decode()
        with self.assertRaisesRegex(ValueError, "compressed"):
            codec.pack(noisy, self.v, True)
        self.assertEqual(codec.unpack(codec.pack(noisy, self.v))[0], noisy)
        with self.assertRaisesRegex(ValueError, "1 MiB"):
            codec.pack("é" * (codec.MAX_TEXT // 2 + 1), self.v)

    def test_refuse_coercion(self):
        for row in (
            self.v[:-1],
            self.v[None],
            self.v.astype(float),
            self.v.astype(">f4"),
            np.full_like(self.v, np.nan),
            np.full_like(self.v, np.inf),
        ):
            with self.assertRaises(ValueError):
                codec.pack(TEXT, row)
            with self.assertRaises(ValueError):
                codec.armor(row)

    def test_corrupt_frame(self):
        for compact in (False, True):
            packet = codec.pack(TEXT, self.v, compact)
            for p in (
                packet[:-1],
                packet + b"!",
                b"SSM2" + packet[4:],
                packet[:16] + bytes([packet[16] ^ 1]) + packet[17:],
                tagged(packet[: -codec.TAG - 1]),
                tagged(packet[: -codec.TAG] + b"x"),
                tagged(b"SSM1\x02" + packet[5 : -codec.TAG]),
            ):
                with self.assertRaises(ValueError):
                    codec.unpack(p)

    def test_valid_checksum_still_rejects_bad_content(self):
        compressed = zlib.compress(b"ab")
        raw = rbf.encode(self.v[None])
        for source in (
            compressed + b"!",
            compressed[:-1],
            b"bad",
            zlib.compress(b"\xff\xff"),
            zlib.compress(b"x" * 100000),
        ):
            body = codec.HEADER.pack(codec.MAGIC, 0, 2, len(source)) + source + raw
            with self.assertRaises(ValueError):
                codec.unpack(tagged(body))
        body = codec.pack(TEXT, self.v, True)[: -codec.TAG]
        start = codec.HEADER.size + codec.HEADER.unpack_from(body)[3]
        for bad in (
            body[:-1] + b"!",
            body[:start] + codec.PEAK.pack(0.0) + body[start + 4 :],
            body[:start] + codec.PEAK.pack(float("nan")) + body[start + 4 :],
            body[: start + 4] + b"\0\x80" + body[start + 6 :],
        ):
            with self.assertRaises(ValueError):
                codec.unpack(tagged(bad))

    def test_corrupt_armor(self):
        good = codec.armor(self.v)
        for text in (
            "",
            good[:-5],
            good + "!",
            good + "\n",
            good + "=",
            good[1:],
            codec.PREFIX + base64.b64encode(rbf.encode(self.v[None, :3])).decode(),
            codec.PREFIX
            + base64.b64encode(rbf.encode(self.v[None])[:-4] + b"oops").decode(),
        ):
            with self.assertRaises(ValueError):
                codec.unarmor(text)


class Commands(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.row = np.arange(1024, dtype="<f4")
        (self.root / "source").write_bytes(TEXT.encode())
        (self.root / "raw").write_bytes(self.row.tobytes())

    def cli(self, command, expected=0):
        argv = [
            x if x.startswith("--") else str(self.root / x) for x in command.split()
        ]
        argv[0] = command.split()[0]
        err = io.StringIO()
        with redirect_stderr(err):
            self.assertEqual(codec.main(argv), expected, err.getvalue())
        return err.getvalue()

    def test_offline_round_trip(self):
        self.cli("pack source packet --embedding raw")
        self.cli("unpack packet text restored")
        self.cli("armor restored ascii")
        self.cli("unarmor ascii row")
        self.assertEqual((self.root / "text").read_bytes(), TEXT.encode())
        self.assertEqual((self.root / "row").read_bytes(), self.row.tobytes())
        self.cli("pack source small --compact --embedding raw")
        self.assertEqual((self.root / "small").stat().st_size, 4096)
        self.assertIn("quantized", self.cli("unpack small text2 row2"))
        self.assertEqual((self.root / "text2").read_bytes(), TEXT.encode())
        self.assertNotEqual((self.root / "row2").read_bytes(), self.row.tobytes())

    def test_preserve_existing_outputs_and_no_partial_files(self):
        self.cli("pack source packet --embedding raw")
        self.cli("unpack packet created raw", 2)
        self.cli("unpack packet repeated repeated", 2)
        self.cli("pack source raw --embedding raw", 2)
        self.cli("armor source invalid", 2)
        for name in ("created", "repeated", "invalid"):
            self.assertFalse((self.root / name).exists())
        self.assertEqual((self.root / "raw").read_bytes(), self.row.tobytes())

    def test_opt_in_embedding(self):
        with patch("ssm_text.cloudflare", return_value=[self.row.tolist()]) as embed:
            self.cli("embed source vector --cloudflare")
            embed.assert_called_once_with([TEXT])
            self.cli("pack source packet --cloudflare")
            embed.assert_called_with([TEXT])
            self.assertEqual(embed.call_count, 2)
            embed.return_value = [[float("inf")] * 1024]
            self.cli("embed source bad --cloudflare", 2)
        self.assertEqual((self.root / "vector").read_bytes(), self.row.tobytes())
        self.assertEqual(codec.unpack((self.root / "packet").read_bytes())[0], TEXT)
        self.assertFalse((self.root / "bad").exists())

    def test_describe_uses_only_the_vector_and_weights(self):
        module = Mock()
        module.decode.return_value = ["Uncertain summary"]
        with patch.dict("sys.modules", {"q54_decoder": module}):
            err = self.cli("describe raw gloss --weights model")
        self.assertIn("Unverified", err)
        self.assertEqual((self.root / "gloss").read_bytes(), b"Uncertain summary")
        weights, raw = module.decode.call_args.args
        self.assertEqual(weights, self.root / "model")
        np.testing.assert_array_equal(raw, self.row[None])


if __name__ == "__main__":
    unittest.main()
