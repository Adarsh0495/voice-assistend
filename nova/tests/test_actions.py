import os
import shutil
import tempfile
import pytest
from nova.actions import filesystem, system_monitor, terminal

@pytest.fixture
def temp_dir():
    dirpath = tempfile.mkdtemp()
    yield dirpath
    shutil.rmtree(dirpath)

def test_filesystem_operations(temp_dir):
    # Test Create File
    file_path = os.path.join(temp_dir, "test.txt")
    res = filesystem.create_file(file_path, "Hello Nova")
    assert "Created file" in res
    assert os.path.exists(file_path)

    # Test Read File
    content = filesystem.read_file_content(file_path)
    assert content == "Hello Nova"

    # Test Find File
    found = filesystem.find_files(temp_dir, ".txt")
    assert len(found) == 1
    assert found[0] == file_path

    # Test Search in Files
    search_res = filesystem.search_in_files(temp_dir, "Nova")
    assert len(search_res) == 1
    assert search_res[0]["file"] == file_path
    assert search_res[0]["line"] == 1
    assert search_res[0]["content"] == "Hello Nova"

    # Test Rename File
    res_rename = filesystem.rename_path(file_path, "new_test.txt")
    assert "Renamed" in res_rename
    assert not os.path.exists(file_path)
    assert os.path.exists(os.path.join(temp_dir, "new_test.txt"))

    # Test Delete File
    res_del = filesystem.delete_file_or_folder(os.path.join(temp_dir, "new_test.txt"))
    assert "Deleted file" in res_del
    assert not os.path.exists(os.path.join(temp_dir, "new_test.txt"))

def test_system_status():
    status = system_monitor.get_system_status()
    assert "cpu" in status
    assert "ram" in status
    assert "disk" in status
    assert "network" in status
    assert "percent" in status["cpu"]
    assert "percent" in status["ram"]

    slowness = system_monitor.analyze_slowness()
    assert isinstance(slowness, str)

def test_terminal_error_analysis():
    # Mock compile error
    out = "[ERROR] /src/App.java:[12,4] class, interface, or enum expected"
    err = "exit status 1"
    analysis = terminal.analyze_errors("mvn clean install", out, err)
    assert "Compilation Failure" in analysis

    # Mock python module missing error
    out = ""
    err = "ModuleNotFoundError: No module named 'invalid_module'"
    analysis_py = terminal.analyze_errors("python test.py", out, err)
    assert "Missing dependency: Python module 'invalid_module'" in analysis_py

    # Mock command not found
    analysis_cmd = terminal.analyze_errors("invalidcmd", "", "bash: invalidcmd: command not found")
    assert "Command not found" in analysis_cmd
