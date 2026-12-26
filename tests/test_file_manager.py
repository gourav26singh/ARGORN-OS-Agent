"""
Tests for operations/file_manager.py
"""

import os
import shutil
import sys
import tempfile
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from operations.file_manager import FileManager


def test_path_validation():
    with tempfile.TemporaryDirectory() as tmpdir:
        fm = FileManager(allowed_dirs=[tmpdir])
        assert fm._is_allowed(os.path.join(tmpdir, "file.txt")) is True
        assert fm._is_allowed("C:\\Windows\\System32\\calc.exe") is False
        assert fm._is_allowed("C:\\NonExistentPath\\secret.doc") is False


def test_create_and_search_folder():
    with tempfile.TemporaryDirectory() as tmpdir:
        fm = FileManager(allowed_dirs=[tmpdir])
        res = fm.create_folder(tmpdir, "auric_test_subfolder")
        assert res["success"] is True
        assert os.path.isdir(os.path.join(tmpdir, "auric_test_subfolder"))

        # Create a file inside
        test_file = os.path.join(tmpdir, "auric_test_subfolder", "auric_sample.txt")
        with open(test_file, "w") as f:
            f.write("hello auric")

        found = fm.search_files("auric_sample", directory=tmpdir)
        assert len(found) >= 1
        assert any("auric_sample.txt" in p for p in found)


def test_delete_file_confirmation():
    with tempfile.TemporaryDirectory() as tmpdir:
        fm = FileManager(allowed_dirs=[tmpdir])
        test_file = os.path.join(tmpdir, "to_delete.txt")
        with open(test_file, "w") as f:
            f.write("sample")

        # Without confirmation, must require confirmation
        unconfirmed = fm.delete_file(test_file, confirmed=False)
        assert unconfirmed.get("requires_confirmation") is True
        assert os.path.exists(test_file)

        # With confirmation, must delete
        confirmed = fm.delete_file(test_file, confirmed=True)
        assert confirmed.get("success") is True
        assert not os.path.exists(test_file)


def test_copy_and_move():
    with tempfile.TemporaryDirectory() as tmpdir:
        fm = FileManager(allowed_dirs=[tmpdir])
        src = os.path.join(tmpdir, "src.txt")
        dst_copy = os.path.join(tmpdir, "copy.txt")
        dst_move = os.path.join(tmpdir, "moved.txt")

        with open(src, "w") as f:
            f.write("copy move test")

        copy_res = fm.copy_file(src, dst_copy)
        assert copy_res["success"] is True
        assert os.path.exists(dst_copy)

        move_res = fm.move_file(src, dst_move)
        assert move_res["success"] is True
        assert os.path.exists(dst_move)
        assert not os.path.exists(src)
