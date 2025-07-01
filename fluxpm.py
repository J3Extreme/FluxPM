import os
import sys
import requests
import subprocess
import tempfile
import json
import threading
import time
import ctypes
import shutil

REPO_URL = "https://raw.githubusercontent.com/J3Extreme/FluxPM_Repo/main/packages.json"
FLUXPM_INSTALL_DIR = r"C:\FluxPM"
USER_BIN_DIR = os.path.expandvars(r"%LOCALAPPDATA%\fluxpm_bin")
LAUNCHER_BAT = os.path.join(USER_BIN_DIR, "fluxpm.bat")
NEW_FLUXPM_PATH = os.path.join(FLUXPM_INSTALL_DIR, "fluxpm.py")

def is_admin():
    try:
        return ctypes.windll.shell32.IsUserAnAdmin()
    except:
        return False

def run_as_admin():
    params = " ".join([f'"{x}"' for x in sys.argv])
    try:
        ctypes.windll.shell32.ShellExecuteW(None, "runas", sys.executable, params, None, 1)
    except Exception as e:
        print("Failed to elevate:", e)
    sys.exit(0)

class Spinner:
    def __init__(self, message="..."):
        self.message = message
        self.done = False
        self.spinner = threading.Thread(target=self._spin)

    def start(self):
        self.done = False
        self.spinner.start()

    def stop(self):
        self.done = True
        self.spinner.join()
        print("\r" + " " * (len(self.message) + 10) + "\r", end="")

    def _spin(self):
        chars = "|/-\\"
        i = 0
        while not self.done:
            print(f"\r{self.message} {chars[i % len(chars)]}", end="", flush=True)
            time.sleep(0.1)
            i += 1

def fetch_repo():
    try:
        spinner = Spinner("Syncing repo")
        spinner.start()
        r = requests.get(REPO_URL)
        r.raise_for_status()
        spinner.stop()
        return r.json()
    except Exception as e:
        spinner.stop()
        print("Error: could not sync repo:", e)
        return []

def download_file(url, dest_path):
    try:
        with requests.get(url, stream=True) as r:
            r.raise_for_status()
            total_length = r.headers.get('content-length')
            if total_length is None:
                with open(dest_path, 'wb') as f:
                    f.write(r.content)
            else:
                total_length = int(total_length)
                downloaded = 0
                with open(dest_path, 'wb') as f:
                    for chunk in r.iter_content(chunk_size=8192):
                        if chunk:
                            f.write(chunk)
                            downloaded += len(chunk)
                            percent = downloaded * 100 // total_length
                            print(f"\rDownloading... {percent}%", end="", flush=True)
                print()
        return True
    except Exception as e:
        print(f"\nDownload failed: {e}")
        return False

def confirm(prompt):
    while True:
        ans = input(prompt + " (y/n): ").strip().lower()
        if ans in ['y', 'yes']:
            return True
        elif ans in ['n', 'no']:
            return False
        else:
            print("Please answer y or n.")

def save_app_info(app_folder, app_info):
    filename = os.path.join(app_folder, f"{app_info['id']}_fluxpm.txt")
    try:
        with open(filename, "w", encoding="utf-8") as f:
            json.dump(app_info, f)
        print(f"Saved app info to {filename}")
    except Exception as e:
        print(f"Failed to save app info: {e}")

def find_installed_app_folder(app_name):
    pf32 = os.environ.get("ProgramFiles", r"C:\Program Files")
    pf64 = os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")

    for base_path in [pf32, pf64]:
        if not base_path or not os.path.exists(base_path):
            continue
        for root, dirs, files in os.walk(base_path):
            for d in dirs:
                if d.lower() == app_name.lower():
                    return os.path.join(root, d)
    return None

def get_user_path():
    import winreg
    try:
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, r'Environment', 0, winreg.KEY_READ)
        value, _ = winreg.QueryValueEx(key, "Path")
        winreg.CloseKey(key)
        return value
    except Exception:
        return ""

def set_user_path(new_path):
    import winreg
    try:
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, r'Environment', 0, winreg.KEY_SET_VALUE)
        winreg.SetValueEx(key, "Path", 0, winreg.REG_EXPAND_SZ, new_path)
        winreg.CloseKey(key)
        import ctypes
        HWND_BROADCAST = 0xFFFF
        WM_SETTINGCHANGE = 0x1A
        SMTO_ABORTIFHUNG = 0x0002
        result = ctypes.c_long()
        ctypes.windll.user32.SendMessageTimeoutW(HWND_BROADCAST, WM_SETTINGCHANGE, 0, "Environment", SMTO_ABORTIFHUNG, 5000, ctypes.byref(result))
        return True
    except Exception as e:
        print("Failed to set user PATH:", e)
        return False

def create_fluxpm_launcher(script_path):
    if not os.path.exists(USER_BIN_DIR):
        os.makedirs(USER_BIN_DIR)
    with open(LAUNCHER_BAT, "w") as f:
        f.write(f'@echo off\npython "{script_path}" %*\n')

def remove_old_launcher():
    if os.path.exists(LAUNCHER_BAT):
        try:
            os.remove(LAUNCHER_BAT)
            print("Removed old fluxpm launcher.")
        except Exception as e:
            print(f"Failed to remove old launcher: {e}")

def install_fluxpm_command():
    create_fluxpm_launcher(NEW_FLUXPM_PATH)

    current_path = get_user_path()
    current_paths = [p.strip().lower() for p in current_path.split(';')]
    if USER_BIN_DIR.lower() not in current_paths:
        new_path = current_path + ";" + USER_BIN_DIR if current_path else USER_BIN_DIR
        if set_user_path(new_path):
            print(f"fluxpm command installed! Restart CMD or PC to apply PATH changes.")
        else:
            print("Failed to update PATH. Add this folder manually to your PATH:")
            print(USER_BIN_DIR)
    else:
        print("fluxpm command is already installed.")

def uninstall_app(app_id):
    # Simple uninstall for fluxpm itself
    if app_id == "fluxpm":
        # Remove old launcher
        remove_old_launcher()
        # Remove old install folder except C:\FluxPM (optional)
        print("Uninstall of fluxpm handled by overwriting during install.")
        return
    # Existing uninstall logic (if needed) for other apps
    print(f"Uninstall for {app_id} not implemented in this context.")

def install_package(repo, pkg_id):
    pkg = next((p for p in repo if p["id"] == pkg_id), None)
    if not pkg:
        print("Error: Package not found.")
        return

    # Special case: self-upgrade
    if pkg_id == "fluxpm":
        print(f"Upgrading fluxpm to v{pkg.get('version', '')} ...")
        if not confirm("Proceed with upgrading fluxpm?"):
            print("Upgrade cancelled.")
            return

        # Download new fluxpm.py to C:\FluxPM
        if not os.path.exists(FLUXPM_INSTALL_DIR):
            os.makedirs(FLUXPM_INSTALL_DIR)

        temp_path = os.path.join(tempfile.gettempdir(), "fluxpm_new.py")
        print("Downloading new fluxpm.py...")
        if not download_file(pkg["url"], temp_path):
            print("Failed to download new fluxpm.py")
            return

        # Remove old launcher
        remove_old_launcher()

        # Copy downloaded file to install dir as fluxpm.py
        shutil.copy2(temp_path, NEW_FLUXPM_PATH)
        print(f"Installed new fluxpm to {NEW_FLUXPM_PATH}")

        # Install launcher bat and PATH
        install_fluxpm_command()

        # Relaunch new fluxpm.py with same args after "install fluxpm"
        print("Relaunching new fluxpm...")
        args = sys.argv[1:]
        # Remove the first two args: 'install' and 'fluxpm' for clean restart
        new_args = args[2:] if len(args) > 2 else []
        subprocess.Popen([sys.executable, NEW_FLUXPM_PATH] + new_args)
        print("Exiting old fluxpm...")
        sys.exit(0)

    # Normal package install (existing logic)
    print(f"Package: {pkg['name']} v{pkg.get('version', '')}")
    if not confirm("Do you want to install this package?"):
        print("Install cancelled.")
        return

    print("Downloading", pkg["name"])
    temp_path = os.path.join(tempfile.gettempdir(), os.path.basename(pkg["url"]))
    if not download_file(pkg["url"], temp_path):
        return

    print("Installing", pkg["name"])
    try:
        if temp_path.lower().endswith(".msi"):
            args = pkg.get("silentArgs", "/quiet").split()
            subprocess.run(["msiexec", "/i", temp_path] + args, check=True)
        else:
            subprocess.run([temp_path] + pkg.get("silentArgs", "").split(), check=True)
        print("Install complete.")

        installed_folder = find_installed_app_folder(pkg["name"])
        if installed_folder:
            save_app_info(installed_folder, {
                "id": pkg["id"],
                "name": pkg["name"],
                "version": pkg.get("version", "")
            })
        else:
            print("Warning: Could not find installed app folder to save app info.")

    except Exception as e:
        print("Install failed:", e)

def main():
    if not is_admin():
        print("Restarting as admin...")
        run_as_admin()

    args = sys.argv[1:]
    if not args:
        show_help()
        return

    cmd = args[0]
    repo = []

    if cmd == "settings":
        settings_menu()
        return

    if cmd == "sync":
        repo = fetch_repo()
        if repo:
            print("Repo synced.")
    elif cmd == "search":
        repo = fetch_repo()
        if not repo:
            return
        if len(args) < 2:
            print("Usage: fluxpm search <query>")
        else:
            search(repo, args[1])
    elif cmd == "install":
        repo = fetch_repo()
        if not repo:
            return
        if len(args) < 2:
            print("Usage: fluxpm install <id>")
        else:
            install_package(repo, args[1])
    elif cmd == "list":
        list_installed_programs()
    elif cmd == "uninstall":
        if len(args) < 2:
            print("Usage: fluxpm uninstall <app_id>")
        else:
            uninstall_app(args[1])
    elif cmd == "upgrade":
        repo = fetch_repo()
        if not repo:
            return
        print("Starting GUI app upgrades...")
        upgrade_gui_apps(repo)
        print("Starting pip package upgrades...")
        upgrade_pip_packages()
    elif cmd == "pip":
        if len(args) < 2:
            print("Usage: fluxpm pip <args>")
        else:
            run_pip_command(args[1:])
    elif cmd in ["help", "-h", "--help"]:
        show_help()
    else:
        print("Unknown command. Use 'fluxpm help'.")

# Other functions from your original script (search, list_installed_programs, etc.) need to be included here too.
# For brevity, you can just copy your existing ones without changes.

def show_help():
    print("""
FluxPM - Flux Package Manager

Usage:
  fluxpm sync                 - Sync package repo
  fluxpm search <query>       - Search packages
  fluxpm install <id>         - Install package by ID
  fluxpm uninstall <id>       - Uninstall app by ID
  fluxpm list                 - List installed apps
  fluxpm upgrade              - Upgrade all apps + pip packages
  fluxpm pip <args>           - Run pip command
  fluxpm settings             - FluxPM settings menu
  fluxpm help                 - Show this help
""")

def search(repo, query):
    results = [p for p in repo if query.lower() in p.get("name", "").lower()]
    if not results:
        print("No results found.")
        return
    for p in results:
        print(f"{p['id']}: {p['name']} v{p.get('version','')}")

def list_installed_programs():
    pf32 = os.environ.get("ProgramFiles", r"C:\Program Files")
    pf64 = os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")
    search_paths = [pf32, pf64]
    print("Installed apps tracked by FluxPM:")
    found = False

    for base_path in search_paths:
        if not base_path or not os.path.exists(base_path):
            continue
        for root, dirs, files in os.walk(base_path):
            for f in files:
                if f.endswith("_fluxpm.txt"):
                    try:
                        path = os.path.join(root, f)
                        with open(path, "r", encoding="utf-8") as file:
                            info = json.load(file)
                        print(f"- {info.get('name')} (ID: {info.get('id')}, Version: {info.get('version')})")
                        found = True
                    except Exception:
                        pass
    if not found:
        print("No installed apps found.")

def upgrade_gui_apps(repo):
    print("Upgrading installed GUI apps:")
    pf32 = os.environ.get("ProgramFiles", r"C:\Program Files")
    pf64 = os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")
    search_paths = [pf32, pf64]

    installed_ids = []

    for base_path in search_paths:
        if not base_path or not os.path.exists(base_path):
            continue
        for root, dirs, files in os.walk(base_path):
            for f in files:
                if f.endswith("_fluxpm.txt"):
                    try:
                        path = os.path.join(root, f)
                        with open(path, "r", encoding="utf-8") as file:
                            info = json.load(file)
                        installed_ids.append(info.get("id"))
                    except Exception:
                        pass

    for app_id in installed_ids:
        print(f"Upgrading app ID: {app_id}")
        uninstall_app(app_id)
        pkg = next((p for p in repo if p["id"] == app_id), None)
        if pkg:
            install_package(repo, app_id)
        else:
            print(f"No package found in repo with ID {app_id}")

def upgrade_pip_packages():
    print("Upgrading pip packages...")
    try:
        subprocess.run([sys.executable, "-m", "pip", "install", "--upgrade", "pip"], check=True)
        outdated = subprocess.run([sys.executable, "-m", "pip", "list", "--outdated", "--format=json"], capture_output=True, text=True)
        packages = json.loads(outdated.stdout)
        for pkg in packages:
            print(f"Upgrading {pkg['name']}...")
            subprocess.run([sys.executable, "-m", "pip", "install", "--upgrade", pkg['name']], check=True)
        print("Pip packages upgraded.")
    except Exception as e:
        print("Error upgrading pip packages:", e)

def run_pip_command(args):
    print(f"Running pip with arguments: {' '.join(args)}")
    subprocess.run([sys.executable, "-m", "pip"] + args)

def settings_menu():
    while True:
        print("""
FluxPM Settings:

1. Install 'fluxpm' command (usable anywhere in CMD)
2. Remove 'fluxpm' command
3. Exit
""")
        choice = input("Choose option (1-3): ").strip()
        if choice == "1":
            install_fluxpm_command()
        elif choice == "2":
            remove_old_launcher()
            # Remove from PATH is manual here - you can add code for that if needed
        elif choice == "3":
            break
        else:
            print("Invalid option. Try again.")

if __name__ == "__main__":
    main()
