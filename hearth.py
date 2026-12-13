#!/usr/bin/python3
import gi, os, re, signal, subprocess, threading
from pathlib import Path
from urllib.parse import urlsplit, parse_qs
gi.require_version("Gtk","3.0")
gi.require_version("Gdk","3.0")
from gi.repository import Gtk, Gdk, GLib, GdkPixbuf

ROOT = Path(__file__).resolve().parent
ENV = Path.home()/".local/share/hearth/youtube"
DEMO = ROOT/"alpine.mp4"

def source(value):
    value=value.strip()
    if value.startswith("/"):
        file=Path(value)
        if file.is_file() and file.suffix.lower() in (".mp4",".mkv",".webm",".mov",".m4v"):
            return value
        raise ValueError("Bitte eine vorhandene Videodatei auswählen.")
    url=urlsplit(value)
    key=None
    if url.scheme=="https":
        if url.hostname=="youtu.be":
            key=url.path.strip("/")
        elif url.hostname in ("youtube.com","www.youtube.com","m.youtube.com","music.youtube.com"):
            if url.path=="/watch":
                key=parse_qs(url.query).get("v",[""])[0]
            elif url.path.startswith(("/live/","/shorts/","/embed/")):
                key=url.path.strip("/").split("/")[-1]
    if not key or not re.fullmatch(r"[a-zA-Z0-9_-]{11}",key):
        raise ValueError("Bitte einen YouTube-Videolink mit https:// einfügen.")
    return "https://www.youtube.com/watch?v="+key

def command(value, volume, loop, quality):
    opts=["volume="+str(volume),"loop-file="+("inf" if loop else "no"),
          "hwdec=auto-safe","panscan=1","osc=no","osd-level=0","sub-auto=no","audio-file-auto=no"]
    if value.startswith("https:"):
        opts+=["ytdl=yes",f"ytdl-format=bv*[height<={quality}]+ba/b[height<={quality}]/b"]
    else:
        opts+=["ytdl=no"]
    return [str(ROOT/"player"),"-l","background","-o"," ".join(opts),"ALL",value]

def setup():
    ENV.parent.mkdir(parents=True,exist_ok=True)
    subprocess.run(["/usr/bin/python3","-m","venv",str(ENV)],check=True)
    subprocess.run([str(ENV/"bin/python"),"-m","pip","--disable-pip-version-check","install",
                    "--upgrade","--only-binary=:all:","yt-dlp[default]","deno>=2.3"],
                   check=True,stdout=subprocess.DEVNULL)
    for name in ("yt-dlp","deno"):
        subprocess.run([str(ENV/"bin"/name),"--version"],check=True,stdout=subprocess.DEVNULL)

CSS=b"""
window,dialog {background:#151922;color:#f6eee5}
#body label {color:#e6e9ef}
#body #title {font-size:26px;font-weight:800;color:#ffbb83}
#body #small {color:#b4bdce;font-size:13px}
#body button,#body entry {border:1px solid #394150;border-radius:9px;background-image:none;background-color:#242a36;color:#f9f5ef;box-shadow:none;text-shadow:none;padding:8px 13px}
#body button:hover {background-color:#354052}
#body button:disabled label {color:#7d8798}
#body #start {background:#ffb579;border-color:#ffb579}
#body #start label {color:#291809;font-weight:bold}
#body #start:hover {background:#ffca9d}
#body highlight {background:#ffb579}
#body #status {color:#ffcb9f}
"""
class Hearth(Gtk.Window):
    def __init__(self):
        super().__init__(title="Hearth  •  0.1")
        self.set_icon_name("hearth")
        self.set_default_size(546,-1)
        self.set_position(Gtk.WindowPosition.CENTER)
        style=Gtk.CssProvider()
        style.load_from_data(CSS)
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(),style,800)
        self.proc=None
        self.busy=False
        self.log=[]
        box=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=13,margin=21)
        box.set_name("body")
        self.add(box)
        def row():
            r=Gtk.Box(spacing=9)
            box.add(r)
            return r
        def button(r,title,fn,expand=False):
            b=Gtk.Button(label=title)
            b.connect("clicked",lambda _:fn())
            r.pack_start(b,expand,expand,0)
            return b
        def label(r,t,name="small"):
            a=Gtk.Label(label=t,xalign=0)
            a.set_name(name)
            r.pack_start(a,True,True,0)
            return a
        r=row()
        label(r,"Hearth","title")
        button(r,"Diagnose",self.details)
        pic=GdkPixbuf.Pixbuf.new_from_file_at_scale(str(ROOT/"alpine.png"),504,-1,True)
        box.add(Gtk.Image.new_from_pixbuf(pic.new_subpixbuf(0,43,504,174)))
        r=row()
        label(r,"Alpenabend  ·  Schnee und Wind")
        button(r,"Testfilm starten",self.demo)
        self.entry=Gtk.Entry(placeholder_text="YouTube-Link einfügen oder Datei auswählen")
        self.entry.connect("activate",lambda _:self.play())
        r=row()
        r.pack_start(self.entry,True,True,0)
        button(r,"Datei …",self.browse)
        r=row()
        self.loop=Gtk.CheckButton(label="Endlosschleife",active=True)
        r.add(self.loop)
        label(r,"   YouTube bis")
        self.quality=Gtk.ComboBoxText()
        for q in ["720","1080","1440","2160"]:
            self.quality.append(q,q+"p")
        self.quality.set_active(1)
        r.add(self.quality)
        r=row()
        r.add(Gtk.Label(label="Ton"))
        self.level=Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL,0,100,1)
        self.level.set_value(30)
        self.level.set_value_pos(Gtk.PositionType.RIGHT)
        self.level.connect("value-changed",lambda s:self.send(int(s.get_value())))
        r.pack_start(self.level,True,True,0)
        r=row()
        button(r,"Hintergrund starten",self.play,True).set_name("start")
        self.pause=button(r,"Pause",self.toggle)
        self.end=button(r,"Stopp",self.stop)
        self.status=label(row(),"Bereit  ·  Minimieren lässt den Hintergrund weiterlaufen.","status")
        self.status.set_line_wrap(True)
        self.status.set_max_width_chars(54)
        self.soft=Gtk.CheckButton(label="Softwaremodus bei schwarzem Bild (höhere CPU-Last)")
        box.add(self.soft)
        self.controls(False)
        self.connect("delete-event",self.close_app)

    def controls(self,on):
        self.pause.set_sensitive(on)
        self.end.set_sensitive(on)
        self.pause.set_label("Pause")

    def browse(self):
        d=Gtk.FileChooserNative.new("Video auswählen",self,Gtk.FileChooserAction.OPEN,"Öffnen","Abbrechen")
        if d.run()==Gtk.ResponseType.ACCEPT:
            self.entry.set_text(d.get_filename())
        d.destroy()

    def demo(self):
        self.play(str(DEMO))

    def play(self,value=None):
        if self.busy:return
        try:value=source(value or self.entry.get_text())
        except ValueError as exc:
            self.status.set_text(str(exc));return
        if not os.getenv("WAYLAND_DISPLAY"):
            self.status.set_text("Bitte in einer COSMIC-Wayland-Sitzung starten.");return
        if value.startswith("https:") and not all((ENV/"bin"/n).is_file() for n in ("yt-dlp","deno")):
            self.install(value);return
        self.stop()
        self.log=[]
        env=os.environ.copy()
        env["PATH"]=str(ENV/"bin")+":"+env["PATH"]
        args=command(value,int(self.level.get_value()),self.loop.get_active(),self.quality.get_active_id())
        if self.soft.get_active():
            env["LIBGL_ALWAYS_SOFTWARE"]="1"
            mesa="/usr/share/glvnd/egl_vendor.d/50_mesa.json"
            if Path(mesa).exists():env["__EGL_VENDOR_LIBRARY_FILENAMES"]=mesa
            args[4]=args[4].replace("hwdec=auto-safe","hwdec=no")
        try:
            p=subprocess.Popen(args,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,
                               env=env,start_new_session=True)
        except OSError as exc:
            self.status.set_text(str(exc));return
        self.proc=p
        self.controls(True)
        self.status.set_text("Lade Video …")
        threading.Thread(target=self.monitor,args=(p,),daemon=True).start()

    def monitor(self,p):
        for line in p.stdout:
            s=line.decode(errors="replace").strip()
            if "HEARTH_READY" in s:
                GLib.idle_add(self.ready,p)
            elif s and self.proc is p:
                self.log=(self.log+[s[-500:]])[-35:]
        GLib.idle_add(self.finished,p,p.wait())

    def ready(self,p):
        if self.proc is p:
            self.status.set_text("Wiedergabe aktiv  ·  Zum Weiterhören minimieren.")

    def finished(self,p,code):
        if self.proc is p:
            self.proc=None
            self.controls(False)
            self.status.set_text("Wiedergabe beendet." if code==0 else f"Start oder Wiedergabe fehlgeschlagen ({code}). Siehe Diagnose.")

    def send(self,n):
        if self.proc:
            try:
                self.proc.stdin.write(bytes([n]))
                self.proc.stdin.flush()
            except OSError:pass

    def toggle(self):
        pause=self.pause.get_label()=="Pause"
        self.send(101 if pause else 102)
        self.pause.set_label("Weiter" if pause else "Pause")
        self.status.set_text("Pausiert." if pause else "Wiedergabe aktiv.")

    def stop(self):
        p,self.proc=self.proc,None
        if p:
            try:os.killpg(p.pid,signal.SIGTERM)
            except ProcessLookupError:pass
            try:p.wait(timeout=.6)
            except subprocess.TimeoutExpired:
                try:os.killpg(p.pid,signal.SIGKILL)
                except ProcessLookupError:pass
            self.controls(False)
            self.status.set_text("Gestoppt  ·  Standardhintergrund aktiv.")

    def close_app(self,*args):
        if self.busy:return True
        self.stop()
        Gtk.main_quit()
        return False

    def install(self,url=None):
        if self.busy:return
        d=Gtk.MessageDialog(transient_for=self,modal=True,buttons=Gtk.ButtonsType.OK_CANCEL,
                            text="YouTube-Unterstützung einrichten oder aktualisieren?")
        d.format_secondary_text("Hearth installiert yt-dlp, Deno und Abhängigkeiten über PyPI in ~/.local/share/hearth/youtube. Dafür sind Internet und zusätzlicher Speicher nötig. Keine Administratorrechte erforderlich.")
        ok=d.run()==Gtk.ResponseType.OK
        d.destroy()
        if not ok:return
        self.stop()
        self.busy=True
        self.status.set_text("Installiere YouTube-Unterstützung … Bitte warten.")
        def worker():
            try:setup()
            except Exception as exc:GLib.idle_add(self.installed,url,str(exc))
            else:GLib.idle_add(self.installed,url,None)
        threading.Thread(target=worker,daemon=True).start()

    def installed(self,url,error):
        self.busy=False
        if error:
            self.log.append(error)
            self.status.set_text("Einrichtung fehlgeschlagen. Siehe Diagnose.")
        elif url:self.play(url)
        else:self.status.set_text("YouTube-Unterstützung aktualisiert.")

    def details(self):
        d=Gtk.Dialog(title="Hearth · Diagnose",transient_for=self,modal=True)
        d.add_buttons("YouTube einrichten / aktualisieren",1,"Schließen",0)
        view=Gtk.TextView(editable=False,wrap_mode=Gtk.WrapMode.WORD_CHAR)
        info=[k+" = "+os.getenv(k,"–") for k in ("XDG_CURRENT_DESKTOP","XDG_SESSION_TYPE","WAYLAND_DISPLAY")]
        view.get_buffer().set_text("\n".join(info+["","Vor dem Teilen auf persönliche Daten prüfen."]+self.log))
        scroll=Gtk.ScrolledWindow()
        scroll.set_size_request(520,300)
        scroll.add(view)
        d.get_content_area().add(scroll)
        d.show_all()
        result=d.run()
        d.destroy()
        if result==1:self.install()

if __name__=="__main__":
    window=Hearth()
    window.show_all()
    Gtk.main()
