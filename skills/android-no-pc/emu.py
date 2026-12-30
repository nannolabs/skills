"""Controla o emulador Android (e instala, se faltar). Uso: python -I -X utf8 emu.py <comando> ...

Rode sem argumentos para ver os comandos. Só biblioteca padrão; o Pillow é opcional (print --grade).
Variáveis opcionais: EMU_AVD (nome do aparelho, padrão "android-geral"), ANDROID_HOME (pasta do SDK).
"""
import argparse
import ctypes
import hashlib
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unicodedata
import urllib.request
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

AVD = os.environ.get("EMU_AVD") or "android-geral"
if not re.fullmatch(r"[A-Za-z0-9_-][A-Za-z0-9_.-]*", AVD):
    sys.exit("Nome inválido em EMU_AVD. Use letras ASCII, números, ponto, hífen ou sublinhado.")
SDK = Path(os.environ.get("ANDROID_HOME") or Path(os.environ["LOCALAPPDATA"]) / "Android" / "Sdk")
if not os.environ.get("ANDROID_HOME") and not (SDK / "emulator/emulator.exe").is_file():
    _claude = Path.home() / "AppData/Local/Packages/Claude_pzs8sxrjxfjjc/LocalCache/Local/Android/Sdk"
    if (_claude / "emulator/emulator.exe").is_file():
        SDK = _claude
ADB = SDK / "platform-tools" / "adb.exe"
EMULADOR = SDK / "emulator" / "emulator.exe"
FERRAMENTAS = SDK / "cmdline-tools" / "latest" / "bin"
IMAGEM = "system-images;android-34;google_apis_playstore;x86_64"
REPO = "https://dl.google.com/android/repository/"
SAIDA = Path(tempfile.gettempdir()) / "emulador"
APPS = {"instagram": "com.instagram.android", "play": "com.android.vending", "ajustes": "com.android.settings"}
TECLAS = {"voltar": 4, "inicio": 3, "recentes": 187, "enter": 66, "apagar": 67, "del": 112, "tab": 61, "colar": 279,
          "ligar-tela": 224}
SEM_JANELA = subprocess.CREATE_NO_WINDOW


def erro(msg):
    sys.exit("ERRO: " + msg)


def ambiente():
    return {**os.environ, "ANDROID_HOME": str(SDK), "ANDROID_SDK_ROOT": str(SDK)}


# ---------- conversa com o aparelho ----------

def adb_puro(*args, timeout=60):
    if not ADB.exists():
        erro("o emulador não está instalado. Veja: emu.py instalar")
    return subprocess.run([str(ADB), *args], capture_output=True, timeout=timeout, creationflags=SEM_JANELA)


def serial():
    """Serial do aparelho AVD, ou None. Pode haver outros emuladores e celulares ligados ao mesmo tempo."""
    for linha in adb_puro("devices").stdout.decode().splitlines()[1:]:
        p = linha.split()
        if len(p) == 2 and p[1] == "device" and p[0].startswith("emulator-"):
            nome = adb_puro("-s", p[0], "emu", "avd", "name").stdout.decode().split()
            if nome and nome[0] == AVD:
                return p[0]
    return None


_serial = None


def adb(*args, binario=False, timeout=60):
    global _serial
    _serial = _serial or serial()
    if not _serial:
        erro(f'o emulador "{AVD}" está desligado. Rode: emu.py ligar')
    r = adb_puro("-s", _serial, *args, timeout=timeout)
    if r.returncode:
        erro(f"adb {' '.join(args)[:120]}: {(r.stderr or r.stdout).decode('utf-8', 'replace').strip()}")
    return r.stdout if binario else r.stdout.decode("utf-8", "replace")


def aspas(s):
    """Protege um texto para o shell do Android."""
    return "'" + s.replace("'", "'\\''") + "'"


def shell(cmd, **k):
    return adb("shell", cmd, **k)


def ligou():
    s = serial()
    return bool(s) and adb_puro("-s", s, "shell", "getprop sys.boot_completed").stdout.strip() == b"1"


# ---------- instalar, ligar, desligar ----------

def java_ok():
    exe = shutil.which("java")
    if not exe and os.environ.get("JAVA_HOME"):
        exe = str(Path(os.environ["JAVA_HOME"]) / "bin" / "java.exe")
    if not exe or not Path(exe).exists():
        return False
    v = re.search(r'version "(\d+)', subprocess.run([exe, "-version"], capture_output=True, text=True).stderr)
    return bool(v) and int(v[1]) >= 17


def avds():
    if not EMULADOR.exists():
        return []
    r = subprocess.run([str(EMULADOR), "-list-avds"], capture_output=True, text=True, env=ambiente())
    return r.stdout.split()


def aceleracao():
    r = subprocess.run([str(EMULADOR), "-accel-check"], capture_output=True, text=True)
    return "usable" in r.stdout, " ".join(r.stdout.split())


def partes():
    imagem = SDK.joinpath(*IMAGEM.split(";"))
    return [
        ("Java 17 ou mais novo", java_ok()),
        ("ferramentas do SDK (cerca de 150 MB)", (FERRAMENTAS / "sdkmanager.bat").exists()),
        ("adb (8 MB)", ADB.exists()),
        ("emulador (cerca de 460 MB)", EMULADOR.exists()),
        ("Android 14 com Play Store (cerca de 1,5 GB)", (imagem / "system.img").exists()),
        (f'aparelho "{AVD}"', AVD in avds()),
    ]


def cmd_status(a):
    ps = partes()
    for nome, tem in ps:
        print(("ok     " if tem else "FALTA  ") + nome)
    if EMULADOR.exists():
        usa, txt = aceleracao()
        print(("ok     " if usa else "FALTA  ") + "aceleração do Windows: " + txt)
    if not all(t for _, t in ps):
        print("situação: incompleto. Rode: emu.py instalar")
    elif ligou():
        print(f"situação: ligado ({serial()})")
        print("na frente:", janela())
    else:
        print("situação: instalado e desligado. Rode: emu.py ligar")


def rodar_bat(nome, *args, entrada=None):
    # O ";" dos nomes de pacote separa argumentos no cmd: cada argumento vai entre aspas.
    linha = " ".join(f'"{x}"' for x in (FERRAMENTAS / nome, *args))
    r = subprocess.run(linha, input=entrada, text=True, env=ambiente(), stdout=subprocess.PIPE,
                       stderr=subprocess.STDOUT, encoding="utf-8", errors="replace")
    if r.returncode:
        erro(f"{nome} falhou:\n" + r.stdout[-1500:])
    return r.stdout


def baixar_ferramentas():
    raiz = ET.fromstring(urllib.request.urlopen(REPO + "repository2-3.xml", timeout=30).read())
    for p in raiz.iter("remotePackage"):
        if p.get("path") == "cmdline-tools;latest" and p.find("channelRef").get("ref") == "channel-0":
            for arq in p.iter("archive"):
                if arq.findtext("host-os") == "windows":
                    c = arq.find("complete")
                    return c.findtext("url"), c.findtext("checksum")
    erro("não achei as ferramentas do SDK no repositório do Google")


def cmd_instalar(a):
    falta = [n for n, tem in partes() if not tem]
    if not falta:
        print("tudo instalado, nada a fazer")
        return
    print("falta:", "; ".join(falta))
    if not a.ok:
        print(f"destino: {SDK}\nInstalar baixa esses arquivos do Google e pode pedir a revisão de licenças do Android SDK "
              "(https://developer.android.com/studio/terms).\nCom o sim da pessoa, rode: emu.py instalar --ok")
        return
    if not java_ok():
        erro("falta o Java. Instale com:\n  winget install --id EclipseAdoptium.Temurin.21.JRE -e\n"
             "e abra um terminal novo antes de continuar")
    if not (FERRAMENTAS / "sdkmanager.bat").exists():
        url, soma = baixar_ferramentas()
        with tempfile.TemporaryDirectory() as tmp:
            zipe = Path(tmp) / "ferramentas.zip"
            print("baixando", url, flush=True)
            urllib.request.urlretrieve(REPO + url, zipe)
            if hashlib.sha1(zipe.read_bytes()).hexdigest() != soma:
                erro("o arquivo baixado não confere com a soma do Google")
            zipfile.ZipFile(zipe).extractall(tmp)
            # O zip traz "cmdline-tools/"; o sdkmanager só funciona em "cmdline-tools/latest/".
            FERRAMENTAS.parent.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(Path(tmp) / "cmdline-tools"), str(FERRAMENTAS.parent))
    # Só o que falta: pedir um pacote já instalado atualizaria o emulador, talvez com ele aberto.
    pacotes = [p for p, arq in (("platform-tools", ADB), ("emulator", EMULADOR),
                                (IMAGEM, SDK.joinpath(*IMAGEM.split(";")) / "system.img")) if not arq.exists()]
    if pacotes:
        print("baixando (alguns minutos):", ", ".join(pacotes), flush=True)
        if not sys.stdin.isatty():
            erro("Para revisar as licenças, execute instalar --ok em um terminal interativo.")
        subprocess.run([str(FERRAMENTAS / "sdkmanager.bat"), *pacotes], env=ambiente(), check=True)
    if AVD not in avds():
        print(f'criando o aparelho "{AVD}"', flush=True)
        saida = rodar_bat("avdmanager.bat", "create", "avd", "-n", AVD, "-k", IMAGEM, "-d", "pixel_6")
        if AVD not in avds():
            erro("o aparelho não apareceu na lista:\n" + saida[-800:])
        ajustar_config()
    usa, txt = aceleracao()
    if not usa:
        print("ATENÇÃO: sem aceleração do Windows o emulador não abre ou fica muito lento.\n  " + txt)
    print("instalado. Rode: emu.py ligar")


def ajustar_config():
    casa = Path(os.environ.get("ANDROID_AVD_HOME") or Path.home() / ".android" / "avd")
    ini = casa / f"{AVD}.avd" / "config.ini"
    conf = dict(l.split("=", 1) for l in ini.read_text("utf-8").splitlines() if "=" in l)
    conf = {k.strip(): v.strip() for k, v in conf.items()}
    conf.update({"hw.keyboard": "yes", "hw.ramSize": "3072", "disk.dataPartition.size": "8G", "hw.cpu.ncore": "4"})
    ini.write_text("".join(f"{k}={v}\n" for k, v in conf.items()), "utf-8")


def memoria_livre():
    class M(ctypes.Structure):
        _fields_ = [("tam", ctypes.c_ulong), ("uso", ctypes.c_ulong)] + [
            (n, ctypes.c_ulonglong) for n in ("total", "livre", "tp", "lp", "tv", "lv", "le")]
    m = M(tam=ctypes.sizeof(M))
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
    return m.livre / 2**30


def abrindo():
    """O processo existe, mesmo que o adb ainda não o veja."""
    cmd = "(Get-CimInstance Win32_Process -Filter \"Name like 'qemu-system%'\").CommandLine"
    r = subprocess.run(["powershell", "-NoProfile", "-Command", cmd], capture_output=True, text=True,
                       creationflags=SEM_JANELA)
    return bool(re.search(rf"-avd {re.escape(AVD)}(\s|$)", r.stdout, re.M))


def esperar(limite, processo=None, log=None):
    inicio = time.time()
    while time.time() - inicio < limite:
        time.sleep(2)
        if ligou():
            print(f"ligado em {time.time() - inicio:.0f} s: {serial()}")
            return
        if processo and processo.poll() not in (None, 0):
            erro(f"o emulador fechou sozinho. Fim do log ({log}):\n" +
                 "\n".join(log.read_text(errors="replace").splitlines()[-12:]))
    erro(f"ainda não terminou de ligar em {limite} s (a primeira vez demora mais). Para continuar esperando, rode "
         "de novo: emu.py ligar")


def cmd_ligar(a):
    if ligou():
        print("já estava ligado:", serial())
        return
    if AVD not in avds():
        erro(f'o aparelho "{AVD}" não existe. Rode: emu.py status')
    if abrindo():
        print("já está abrindo; só vou esperar", flush=True)
        esperar(a.espera)
        return
    livre = memoria_livre()
    if livre < 4 and not a.mesmo_assim:
        erro(f"só há {livre:.1f} GB de memória livre e o emulador usa cerca de 3 GB. Feche algo (outro emulador, "
             "por exemplo) ou rode: emu.py ligar --mesmo-assim")
    SAIDA.mkdir(exist_ok=True)
    log = SAIDA / f"{AVD}.log"
    args = [str(EMULADOR), "-avd", AVD] + (["-no-window", "-no-audio"] if a.sem_janela else [])
    # Sem console próprio: assim não abre uma janela de terminal que, se fechada, derruba o emulador.
    p = subprocess.Popen(args, stdin=subprocess.DEVNULL, stdout=open(log, "w"), stderr=subprocess.STDOUT,
                         env=ambiente(), creationflags=SEM_JANELA | subprocess.CREATE_NEW_PROCESS_GROUP)
    esperar(a.espera, p, log)


def cmd_desligar(a):
    if not serial():
        print("já estava desligado")
        return
    adb("emu", "kill")
    for _ in range(45):
        time.sleep(1)
        if not serial():
            print("desligado")
            return
    erro("mandei desligar, mas ele continua na lista do adb")


# ---------- ver a tela ----------

def janela():
    # mFocusedApp e não mCurrentFocus: com um aviso aberto, a janela em foco vem sem o nome do app.
    m = re.search(r"mFocusedApp=ActivityRecord\{\S+ \S+ (\S+)", shell("dumpsys window"))
    return m[1] if m else "(nenhuma)"


def cmd_print(a):
    destino = Path(a.arquivo) if a.arquivo else SAIDA / f"tela-{time.strftime('%H%M%S')}.png"
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_bytes(adb("exec-out", "screencap", "-p", binario=True))
    if a.grade:
        from PIL import Image, ImageDraw, ImageFont
        im = Image.open(destino).convert("RGB")
        d = ImageDraw.Draw(im)
        fonte = ImageFont.load_default(28)
        for x in range(0, im.width, 100):
            d.line([(x, 0), (x, im.height)], fill="red", width=1 + 2 * (x % 200 == 0))
        for y in range(0, im.height, 100):
            d.line([(0, y), (im.width, y)], fill="red", width=1 + 2 * (y % 200 == 0))
        for x in range(0, im.width, 200):
            for y in range(0, im.height, 200):
                d.text((x + 4, y + 2), f"{x},{y}", fill="yellow", font=fonte, stroke_width=3, stroke_fill="black")
        im.save(destino)
    print(destino)


def elementos(obrigatorio=True):
    for _ in range(3 if obrigatorio else 1):
        xml = adb("exec-out", "uiautomator", "dump", "/dev/tty")
        fim = xml.rfind("</hierarchy>")
        if fim > 0:
            break
        time.sleep(1)
    else:
        if not obrigatorio:
            return []
        erro("não deu para ler os elementos (tela com vídeo ou animação). Use: emu.py print --grade")
    lista = []
    for n in ET.fromstring(xml[xml.index("<?xml"):fim + 12]).iter("node"):
        x1, y1, x2, y2 = map(int, re.findall(r"-?\d+", n.get("bounds")))
        texto = n.get("text") or n.get("content-desc") or ""
        ident = n.get("resource-id", "").split("/")[-1]
        if x2 > x1 and y2 > y1 and (texto or (n.get("clickable") == "true" and ident)):
            marcas = "".join(m for m, c in (("T", "clickable"), ("S", "selected"), ("X", "checked"), ("F", "focused"))
                             if n.get(c) == "true") + ("" if n.get("enabled") == "true" else "-")
            lista.append(((x1 + x2) // 2, (y1 + y2) // 2, marcas, " ".join(texto.split()), ident))
    return lista


def simples(s):
    return unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower().strip()


def cmd_tela(a):
    print("janela:", janela())
    for x, y, marcas, texto, ident in elementos():
        linha = f"{x:>5},{y:<5} {marcas:<3} {texto[:110]}" + (f"  #{ident}" if ident else "")
        if not a.filtro or simples(a.filtro) in simples(linha):
            print(linha)


# ---------- agir ----------

def achar(alvo, n):
    """Aceita "x y", o texto do elemento ou #id. Texto exato ganha do que só contém."""
    if len(alvo) == 2 and all(p.lstrip("-").isdigit() for p in alvo):
        return int(alvo[0]), int(alvo[1])
    q = " ".join(alvo)
    todos = elementos()
    if q.startswith("#"):
        achados = [e for e in todos if e[4] == q[1:]]
    else:
        achados = [e for e in todos if simples(e[3]) == simples(q)] or \
                  [e for e in todos if simples(q) in simples(e[3])]
    unicos = list({(e[0], e[1]): e for e in achados}.values())
    if not unicos:
        erro(f'"{q}" não está na tela. Veja com: emu.py tela')
    if len(unicos) > 1 and not n:
        erro(f'"{q}" aparece {len(unicos)} vezes; escolha com -n:\n' + "\n".join(
            f"  -n {i}: {e[0]},{e[1]} {e[3][:80]} #{e[4]}" for i, e in enumerate(unicos, 1)))
    if n and n > len(unicos):
        erro(f"só há {len(unicos)}")
    return unicos[(n or 1) - 1][:2]


def cmd_tocar(a):
    x, y = achar(a.alvo, a.n)
    onde = janela()
    shell(f"input tap {x} {y}")
    print(f"toquei em {x},{y} de {onde}")


def cmd_segurar(a):
    x, y = achar(a.alvo, a.n)
    onde = janela()
    shell(f"input swipe {x} {y} {x} {y} 900")
    print(f"segurei em {x},{y} de {onde}")


def cmd_deslizar(a):
    prontos = {"cima": "540 1700 540 700", "baixo": "540 700 540 1700", "esquerda": "900 1200 180 1200",
               "direita": "180 1200 900 1200"}
    c = prontos.get(a.para[0]) or " ".join(a.para)
    if not re.fullmatch(r"\d+ \d+ \d+ \d+", c):
        erro("use cima, baixo, esquerda, direita ou x1 y1 x2 y2")
    shell(f"input swipe {c} 400")


def area_do_windows(texto=None):
    if texto is None:
        cmd = "[Console]::OutputEncoding=[Text.Encoding]::UTF8; Get-Clipboard -Raw"
    else:
        cmd = ("[Console]::InputEncoding=New-Object Text.UTF8Encoding $false; "
               "Set-Clipboard -Value ([Console]::In.ReadToEnd())")
    r = subprocess.run(["powershell", "-NoProfile", "-Command", cmd], input=(texto or "").encode("utf-8"),
                       capture_output=True, creationflags=SEM_JANELA)
    return r.stdout.decode("utf-8", "replace").rstrip("\r\n")


def cmd_texto(a):
    t = a.texto
    if a.arquivo:
        t = Path(a.arquivo).read_text("utf-8").strip()
    if not t:
        erro("passe o texto ou --arquivo")
    if t.isascii() and "\n" not in t and len(t) < 200:
        shell("input text " + aspas(t.replace("%s", "% s").replace(" ", "%s")))
        print("digitei")
        return
    # O "input text" não aceita acento, emoji nem quebra de linha: vai pela área de transferência.
    antes = area_do_windows()
    area_do_windows(t)
    time.sleep(2)
    shell("input keyevent 279")
    time.sleep(1)
    if antes:
        area_do_windows(antes)
    print("colei. Confira com: emu.py tela")


def cmd_limpar(a):
    shell("input keycombination 113 29")
    shell("input keyevent 67")


def cmd_tecla(a):
    if a.nome not in TECLAS and not a.nome.isdigit():
        erro("teclas: " + ", ".join(TECLAS))
    shell(f"input keyevent {TECLAS.get(a.nome, a.nome)}")


def pacote_app(app):
    pacote = APPS.get(app, app)
    if not re.fullmatch(r"[a-zA-Z][a-zA-Z0-9_]*(?:[.][a-zA-Z][a-zA-Z0-9_]*)*", pacote):
        erro("nome de pacote inválido")
    return pacote


def cmd_abrir(a):
    pacote = pacote_app(a.app)
    r = shell(f"cmd package resolve-activity --brief -c android.intent.category.LAUNCHER {pacote}").split()
    if not r or "/" not in r[-1]:
        erro(f"{pacote} não está instalado no aparelho. Instale pela Play Store: emu.py abrir play")
    shell(f"am start -n {aspas(r[-1])}")
    for _ in range(40):
        time.sleep(1)
        if janela().startswith(pacote + "/"):
            time.sleep(3)
            print("na frente:", janela())
            return
    # Falha alto: se seguisse, o próximo toque cairia em outro app.
    erro(f"{pacote} não veio para a frente; quem está é {janela()}")


def cmd_fechar(a):
    shell(f"am force-stop {pacote_app(a.app)}")


def mandar(arq, album):
    arq = Path(arq)
    if not arq.is_file():
        erro(f"não existe: {arq}")
    if album in ("", ".", "..") or not re.fullmatch(r"[\w.-]+", album + arq.name, re.ASCII):
        erro("use nome de arquivo e de álbum sem espaço nem acento")
    alvo = f"/sdcard/Pictures/{album}/{arq.name}"
    shell(f"mkdir -p /sdcard/Pictures/{album}")
    adb("push", str(arq), alvo, timeout=300)
    shell(f"touch {alvo}")
    shell("content call --uri content://media --method scan_volume --arg external_primary")
    tipo = "video" if arq.suffix.lower() in (".mp4", ".mov") else "images"
    for _ in range(10):
        r = shell(f"content query --uri content://media/external/{tipo}/media --projection _id "
                  f"--where \"_data='{alvo.replace('/sdcard', '/storage/emulated/0')}'\"")
        m = re.search(r"_id=(\d+)", r)
        if m:
            return f"content://media/external/{tipo}/media/{m[1]}"
        time.sleep(1)
    erro(f"copiei para {alvo}, mas a galeria não reconheceu o arquivo")


def cmd_enviar(a):
    # A galeria mostra o mais novo primeiro: manda do último para o primeiro, e o 1º da lista fica no topo.
    for arq in reversed(a.arquivos):
        print(mandar(arq, a.album), Path(arq).name)
        time.sleep(1.1)


def cmd_story(a):
    if Path(a.arquivo).suffix.lower() not in (".png", ".jpg", ".jpeg"):
        erro("o Instagram só aceita imagem por aqui; vídeo cai na câmera vazia. Veja o SKILL.md")
    uri = mandar(a.arquivo, "stories")
    ig = APPS["instagram"]
    shell(f"am force-stop {ig}")
    time.sleep(1)
    shell(f"am start -a android.intent.action.SEND -t 'image/*' --eu android.intent.extra.STREAM {uri} "
          f"--grant-read-uri-permission -n {ig}/com.instagram.share.handleractivity.StoryShareHandlerActivity")
    # A abertura a frio passa de 10 s. Pronto é quando aparece a barra de compartilhar do editor.
    for _ in range(12):
        time.sleep(3)
        if any(e[4] == "story_share_controls_action_bar" for e in elementos(obrigatorio=False)):
            print("story aberto no editor, NADA publicado. Confira com: emu.py print")
            return
    erro(f"o editor não apareceu ({janela()}). Veja com: emu.py print")


def main():
    for s in (sys.stdout, sys.stderr):
        s.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(prog="emu.py", description="Controla o emulador Android.")
    s = p.add_subparsers(dest="cmd", required=True, metavar="comando")

    def novo(nome, ajuda):
        c = s.add_parser(nome, help=ajuda)
        c.set_defaults(f=globals()["cmd_" + nome])
        return c

    novo("status", "o que está instalado e se está ligado")
    novo("instalar", "mostra o que falta; com --ok, baixa e instala").add_argument("--ok", action="store_true")
    c = novo("ligar", "abre o emulador e espera o Android ligar")
    c.add_argument("--sem-janela", action="store_true")
    c.add_argument("--mesmo-assim", action="store_true", help="liga mesmo com pouca memória livre")
    c.add_argument("--espera", type=int, default=100, help="segundos")
    novo("desligar", "fecha o emulador, guardando o estado")
    c = novo("print", "salva um print da tela")
    c.add_argument("arquivo", nargs="?")
    c.add_argument("--grade", action="store_true", help="desenha as coordenadas por cima")
    novo("tela", "lista os textos e botões, com a posição").add_argument("filtro", nargs="?")
    for nome, ajuda in (("tocar", "toca num texto, #id ou x y"), ("segurar", "toque longo")):
        c = novo(nome, ajuda)
        c.add_argument("alvo", nargs="+")
        c.add_argument("-n", type=int, help="qual, quando aparece mais de um")
    novo("deslizar", "cima, baixo, esquerda, direita ou x1 y1 x2 y2").add_argument("para", nargs="+")
    c = novo("texto", "escreve no campo em foco (aceita acento)")
    c.add_argument("texto", nargs="?")
    c.add_argument("--arquivo", help="lê o texto de um .txt em UTF-8")
    novo("limpar", "apaga o campo em foco")
    novo("tecla", ", ".join(TECLAS)).add_argument("nome")
    novo("abrir", "abre um app: " + ", ".join(APPS) + " ou o pacote").add_argument("app")
    novo("fechar", "força o fechamento do app").add_argument("app")
    c = novo("enviar", "copia fotos ou vídeos para um álbum da galeria")
    c.add_argument("arquivos", nargs="+")
    c.add_argument("--album", default="enviados")
    novo("story", "abre uma imagem no editor de story, sem publicar").add_argument("arquivo")
    a = p.parse_args()
    a.f(a)


if __name__ == "__main__":
    main()
