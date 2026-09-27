import collections
import re
import subprocess
import unittest
from pathlib import Path
from typing import Counter, List


ROOT = Path(__file__).resolve().parents[1]
BINARY = ROOT / "codexion"
LOG_PATTERN = re.compile(r"^(\d+) (\d+) (.+)$")


class CodexionBlackBoxTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        subprocess.run(
            ["make", "re"],
            cwd=ROOT,
            check=True,
            capture_output=True,
            text=True,
        )

    def run_codexion(self, arguments: List[str]) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [str(BINARY), *arguments],
            cwd=ROOT,
            check=False,
            capture_output=True,
            text=True,
            timeout=5,
        )

    def assert_completed_schedule(self, scheduler: str) -> None:
        result = self.run_codexion(
            ["5", "5000", "5", "2", "2", "3", "1", scheduler]
        )

        self.assertEqual(result.returncode, 0)
        self.assertNotIn("burned out", result.stdout)
        compile_counts: Counter[int] = collections.Counter()
        dongle_counts: Counter[int] = collections.Counter()
        previous_timestamp = -1

        for line in result.stdout.splitlines():
            match = LOG_PATTERN.fullmatch(line)
            self.assertIsNotNone(match, line)
            assert match is not None
            timestamp = int(match.group(1))
            coder_id = int(match.group(2))
            message = match.group(3)
            self.assertGreaterEqual(timestamp, previous_timestamp)
            previous_timestamp = timestamp
            if message == "is compiling":
                compile_counts[coder_id] += 1
            elif message == "has taken a dongle":
                dongle_counts[coder_id] += 1

        self.assertEqual(compile_counts, collections.Counter({
            1: 3,
            2: 3,
            3: 3,
            4: 3,
            5: 3,
        }))
        self.assertEqual(dongle_counts, collections.Counter({
            1: 6,
            2: 6,
            3: 6,
            4: 6,
            5: 6,
        }))

    def test_fifo_reaches_compile_target(self) -> None:
        self.assert_completed_schedule("fifo")

    def test_edf_reaches_compile_target(self) -> None:
        self.assert_completed_schedule("edf")

    def test_single_coder_burns_out(self) -> None:
        result = self.run_codexion(
            ["1", "50", "5", "2", "2", "1", "1", "fifo"]
        )

        self.assertEqual(result.returncode, 0)
        lines = result.stdout.splitlines()
        self.assertEqual(len(lines), 1)
        self.assertRegex(lines[0], r"^\d+ 1 burned out$")

    def test_invalid_arguments_are_rejected(self) -> None:
        invalid_cases = [
            [],
            ["0", "100", "5", "2", "2", "1", "1", "fifo"],
            ["5", "100", "5", "2", "2", "1", "1", "invalid"],
            ["5", "-1", "5", "2", "2", "1", "1", "fifo"],
        ]

        for arguments in invalid_cases:
            with self.subTest(arguments=arguments):
                result = self.run_codexion(arguments)
                self.assertNotEqual(result.returncode, 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
