"""Punto de entrada: arranca el servidor local y abre la ventana de escritorio.

    python main.py                 abre la aplicación
    python main.py --sin-ventana   solo el servidor (útil para depurar)
"""
import os
import shutil
import subprocess
import sys
import threading
import webbrowser
from pathlib import Path

try:
<<<<<<< HEAD
    from backend import config, db, estados, mejoras
=======
    from backend import config, db, estados
    from backend.modulos import basedatos
>>>>>>> 4bc2c2a139b5cf2b2d9dab29d16f09b4a50bd1f8
    from backend.servidor import crear_servidor
except ImportError as e:
    sys.exit(f"Falta una dependencia ({e}). Ejecuta: python -m pip install -r requirements.txt")


def navegador_modo_app():
    """Busca Edge, Chrome o Chromium, que permiten abrir una ventana sin barras."""
    rutas = []
    for base in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA"):
        if os.environ.get(base):
            rutas += [Path(os.environ[base]) / "Microsoft/Edge/Application/msedge.exe",
                      Path(os.environ[base]) / "Google/Chrome/Application/chrome.exe"]
    rutas += [Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"),
              Path("/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge")]
    for r in rutas:
        if r.is_file():
            return str(r)
    for nombre in ("google-chrome", "chromium", "chromium-browser", "microsoft-edge"):
        if shutil.which(nombre):
            return shutil.which(nombre)
    return None


def main():
    cfg = config.cargar()
    try:
        with db.transaccion() as conn:
            conn.execute("SELECT 1 FROM usuario LIMIT 1")
            estados.verificar(conn)
<<<<<<< HEAD
            if not mejoras.instaladas(conn):
                mejoras.instalar(conn)
                print("Se instalaron los procedimientos, la auditoría con usuario y sus índices (database/mejoras.sql).")
=======
            if not basedatos.mejoras_instaladas(conn):
                basedatos.instalar_mejoras(conn)
                print("Se instalaron los procedimientos y la auditoría con usuario (database/mejoras.sql).")
>>>>>>> 4bc2c2a139b5cf2b2d9dab29d16f09b4a50bd1f8
    except Exception as e:
        print(f"AVISO: no pude leer la base de datos: {e}\nRevisa config.ini.")

    try:
        servidor = crear_servidor(cfg["puerto"])
    except OSError:
        sys.exit(f"El puerto {cfg['puerto']} está ocupado. ¿Ya está abierta la aplicación?")
    url = f"http://127.0.0.1:{cfg['puerto']}/"
    print(f"{cfg['nombre']} en {url}  (Ctrl+C para salir)")
    hilo = threading.Thread(target=servidor.serve_forever, daemon=True)
    hilo.start()

    try:
        navegador = None if "--sin-ventana" in sys.argv else navegador_modo_app()
        if navegador:
            # Perfil propio: así el proceso vive mientras la ventana esté abierta.
            perfil = Path.home() / ".heladeria_app"
            subprocess.run([navegador, f"--app={url}", f"--user-data-dir={perfil}",
                            "--window-size=1366,820", "--no-first-run",
                            "--no-default-browser-check"], check=False)
        else:
            if "--sin-ventana" not in sys.argv:
                webbrowser.open(url)
            hilo.join()
    except KeyboardInterrupt:
        pass
    finally:
        servidor.shutdown()


if __name__ == "__main__":
    main()
