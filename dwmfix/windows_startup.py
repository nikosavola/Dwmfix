import sys
import os
import winreg


def is_startup_enabled():
    try:
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run", 0, winreg.KEY_READ)
        value, _ = winreg.QueryValueEx(key, "DWMfix")
        winreg.CloseKey(key)
        return True
    except WindowsError:
        return False


def toggle_startup(state):
    key_path = r"Software\Microsoft\Windows\CurrentVersion\Run"

    if getattr(sys, 'frozen', False):
        exe_path = f'"{sys.executable}" --startup'
    else:
        script_path = os.path.abspath(sys.argv[0])
        exe_path = f'"{sys.executable}" "{script_path}" --startup'

    try:
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path, 0, winreg.KEY_ALL_ACCESS)
        if state == 2:
            winreg.SetValueEx(key, "DWMfix", 0, winreg.REG_SZ, exe_path)
            try:
                approve_key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\Run", 0, winreg.KEY_ALL_ACCESS)
                winreg.DeleteValue(approve_key, "DWMfix")
                winreg.CloseKey(approve_key)
            except Exception:
                pass
        else:
            try:
                winreg.DeleteValue(key, "DWMfix")
            except FileNotFoundError:
                pass
        winreg.CloseKey(key)
    except Exception:
        pass
